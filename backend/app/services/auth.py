from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import exists, func, insert, literal, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..config import Settings
from ..database import utcnow
from ..errors import (
    AppError,
    InvalidCredentialsError,
    SetupAlreadyCompletedError,
    UnauthorizedError,
)
from ..models import (
    Conversation,
    IntegrationCredential,
    Message,
    ToolExecution,
    User,
    UserSession,
)
from ..schemas import normalize_email_identifier, validate_new_email, validate_new_password
from ..security import (
    generate_csrf_token,
    generate_session_token,
    hash_password,
    hash_session_token,
    password_needs_rehash,
    verify_dummy_password,
    verify_password,
)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


@dataclass(frozen=True)
class AuthContext:
    """Verified server-side session identity for the current request."""

    user: User
    session: UserSession
    raw_session_token: str


class AuthService:
    """Account setup, credential verification, and opaque server-side sessions."""

    def __init__(self, session: Session, settings: Settings) -> None:
        self.session = session
        self.settings = settings

    def setup_required(self) -> bool:
        count = self.session.scalar(select(func.count()).select_from(User))
        return not bool(count)

    def create_initial_account(
        self, email: str, password: str
    ) -> tuple[User, str, str]:
        try:
            validated_email = validate_new_email(email)
            validated_password = validate_new_password(password)
            if not isinstance(validated_password, str):
                raise ValueError("Password must be a string.")
        except ValueError as exc:
            raise AppError(str(exc), code="validation_error", status_code=422) from exc
        normalized_email = validated_email
        user_id = str(uuid.uuid4())
        now = utcnow()
        password_hash = hash_password(validated_password)
        statement = insert(User).from_select(
            [
                "id",
                "email",
                "password_hash",
                "is_active",
                "created_at",
                "updated_at",
            ],
            select(
                literal(user_id),
                literal(normalized_email),
                literal(password_hash),
                literal(True),
                literal(now),
                literal(now),
            ).where(~exists(select(User.id))),
        )
        try:
            result = self.session.execute(statement)
            if result.rowcount != 1:
                self.session.rollback()
                raise SetupAlreadyCompletedError()
            self._migrate_legacy_local_rows(user_id)
            raw_token, raw_csrf, _session_row = self._issue_session(user_id)
            self.session.commit()
        except IntegrityError as exc:
            self.session.rollback()
            raise SetupAlreadyCompletedError() from exc
        user = self.session.get(User, user_id)
        if user is None:  # pragma: no cover - defensive invariant
            raise RuntimeError("Initial account was not persisted.")
        return user, raw_token, raw_csrf

    def _migrate_legacy_local_rows(self, user_id: str) -> dict[str, int]:
        """Reassign unambiguous legacy ``local`` owner rows to the initial owner.

        Before Phase 3.4 there was one implicit local owner. The first authentic
        JARVIS account is that owner, so bootstrap migrates those rows in the
        same transaction that creates the account. Encrypted credential values
        and metadata are untouched. Running again is an idempotent no-op.
        """
        counts: dict[str, int] = {}
        for model in (Conversation, Message, ToolExecution, IntegrationCredential):
            result = self.session.execute(
                update(model).where(model.owner_scope == "local").values(owner_scope=user_id)
            )
            counts[model.__tablename__] = int(result.rowcount or 0)
        return counts

    def migrate_legacy_owner_scope(self, user_id: str) -> dict[str, int]:
        """Explicit/admin migration entry point; commits and is idempotent."""
        counts = self._migrate_legacy_local_rows(user_id)
        self.session.commit()
        return counts

    def authenticate(self, email: str, password: str) -> User:
        try:
            normalized = normalize_email_identifier(email)
        except ValueError:
            verify_dummy_password(password)
            raise InvalidCredentialsError() from None
        user = self.session.scalars(
            select(User).where(User.email == normalized)
        ).first()
        if user is None:
            verify_dummy_password(password)
            raise InvalidCredentialsError()
        if not verify_password(password, user.password_hash):
            raise InvalidCredentialsError()
        if not user.is_active:
            raise InvalidCredentialsError()
        now = utcnow()
        if password_needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)
        user.last_login_at = now
        user.updated_at = now
        self.session.commit()
        self.session.refresh(user)
        return user

    def create_session(self, user_id: str) -> tuple[str, str]:
        raw_token, raw_csrf, _row = self._issue_session(user_id)
        self.session.commit()
        return raw_token, raw_csrf

    def _issue_session(self, user_id: str) -> tuple[str, str, UserSession]:
        raw_token = generate_session_token()
        raw_csrf = generate_csrf_token()
        now = utcnow()
        expires_at = now + timedelta(seconds=self.settings.session_lifetime_seconds)
        row = UserSession(
            id=str(uuid.uuid4()),
            user_id=user_id,
            token_hash=hash_session_token(raw_token),
            csrf_token=raw_csrf,
            created_at=now,
            updated_at=now,
            expires_at=expires_at,
        )
        self.session.add(row)
        self.session.flush()
        return raw_token, raw_csrf, row

    def resolve_session(self, raw_token: str | None) -> AuthContext | None:
        if not raw_token or len(raw_token) > 512:
            return None
        token_hash = hash_session_token(raw_token)
        statement = (
            select(UserSession)
            .options(joinedload(UserSession.user))
            .where(UserSession.token_hash == token_hash)
        )
        session_row = self.session.scalars(statement).first()
        if session_row is None:
            return None
        if session_row.revoked_at is not None:
            return None
        if _as_utc(session_row.expires_at) <= utcnow():
            return None
        user = session_row.user
        if user is None or not user.is_active:
            return None
        return AuthContext(user=user, session=session_row, raw_session_token=raw_token)

    def rotate_session(self, context: AuthContext) -> tuple[str, str]:
        new_token = generate_session_token()
        new_csrf = generate_csrf_token()
        now = utcnow()
        new_expiry = now + timedelta(seconds=self.settings.session_lifetime_seconds)
        old_hash = hash_session_token(context.raw_session_token)
        statement = (
            update(UserSession)
            .where(
                UserSession.id == context.session.id,
                UserSession.token_hash == old_hash,
                UserSession.revoked_at.is_(None),
            )
            .values(
                token_hash=hash_session_token(new_token),
                csrf_token=new_csrf,
                expires_at=new_expiry,
                updated_at=now,
            )
        )
        result = self.session.execute(statement)
        if result.rowcount != 1:
            self.session.rollback()
            raise UnauthorizedError()
        self.session.commit()
        return new_token, new_csrf

    def revoke_session(self, session_id: str) -> None:
        now = utcnow()
        self.session.execute(
            update(UserSession)
            .where(UserSession.id == session_id, UserSession.revoked_at.is_(None))
            .values(revoked_at=now, updated_at=now)
        )
        self.session.commit()
