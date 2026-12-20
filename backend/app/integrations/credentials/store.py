from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...database import utcnow
from ...models import IntegrationCredential


@dataclass(frozen=True)
class CredentialMetadata:
    """Non-secret credential metadata safe for service/status responses."""

    id: str
    owner_scope: str
    provider: str
    scopes: tuple[str, ...]
    created_at: datetime
    updated_at: datetime
    last_validation_status: str | None
    last_error_category: str | None
    last_retry_after_seconds: int | None
    last_validated_at: datetime | None
    last_validation_attempt_at: datetime | None


def _metadata(row: IntegrationCredential) -> CredentialMetadata:
    return CredentialMetadata(
        id=row.id,
        owner_scope=row.owner_scope,
        provider=row.provider,
        scopes=tuple(row.scopes or ()),
        created_at=row.created_at,
        updated_at=row.updated_at,
        last_validation_status=row.last_validation_status,
        last_error_category=row.last_error_category,
        last_retry_after_seconds=row.last_retry_after_seconds,
        last_validated_at=row.last_validated_at,
        last_validation_attempt_at=row.last_validation_attempt_at,
    )


class CredentialStore:
    """Owner-scoped persistence for encrypted integration credentials."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def _find(self, owner_scope: str, provider: str) -> IntegrationCredential | None:
        statement = select(IntegrationCredential).where(
            IntegrationCredential.owner_scope == owner_scope,
            IntegrationCredential.provider == provider,
        )
        return self.session.scalars(statement).first()

    def save(
        self,
        owner_scope: str,
        provider: str,
        encrypted_credential: str,
        scopes: list[str],
    ) -> CredentialMetadata:
        now = utcnow()
        row = self._find(owner_scope, provider)
        if row is None:
            row = IntegrationCredential(
                id=str(uuid.uuid4()),
                owner_scope=owner_scope,
                provider=provider,
                encrypted_credential=encrypted_credential,
                scopes=list(scopes),
                created_at=now,
                updated_at=now,
            )
            self.session.add(row)
        else:
            row.encrypted_credential = encrypted_credential
            row.scopes = list(scopes)
            row.last_validation_status = None
            row.last_error_category = None
            row.last_retry_after_seconds = None
            row.last_validated_at = None
            row.last_validation_attempt_at = None
            row.updated_at = now
        self.session.commit()
        self.session.refresh(row)
        return _metadata(row)

    def get_metadata(self, owner_scope: str, provider: str) -> CredentialMetadata | None:
        row = self._find(owner_scope, provider)
        return _metadata(row) if row is not None else None

    def get_encrypted(self, owner_scope: str, provider: str) -> str | None:
        row = self._find(owner_scope, provider)
        return row.encrypted_credential if row is not None else None

    def delete(self, owner_scope: str, provider: str) -> bool:
        row = self._find(owner_scope, provider)
        if row is None:
            return False
        self.session.delete(row)
        self.session.commit()
        return True

    def update_validation(
        self,
        owner_scope: str,
        provider: str,
        *,
        status: str,
        error_category: str | None,
        retry_after_seconds: int | None,
        succeeded: bool,
        attempted_at: datetime | None = None,
    ) -> CredentialMetadata | None:
        row = self._find(owner_scope, provider)
        if row is None:
            return None
        now = attempted_at or utcnow()
        row.last_validation_status = status
        row.last_error_category = error_category
        row.last_retry_after_seconds = retry_after_seconds
        row.last_validation_attempt_at = now
        if succeeded:
            row.last_validated_at = now
        row.updated_at = now
        self.session.commit()
        self.session.refresh(row)
        return _metadata(row)
