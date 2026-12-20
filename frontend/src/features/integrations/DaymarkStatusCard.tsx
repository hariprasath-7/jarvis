import { useEffect, useState, type FormEvent } from "react";

import {
  DaymarkApiError,
  configureDaymarkCredential,
  disconnectDaymark,
  getDaymarkStatus,
  validateDaymarkConnection,
  type DaymarkConnectionState,
  type DaymarkIntegrationStatus,
} from "./daymark";

const INPUT_ID = "daymark-credential-input";
const HELP_ID = "daymark-credential-help";

const STATUS_LABELS: Record<DaymarkConnectionState, string> = {
  not_configured: "Not connected",
  configured: "Configured · not validated",
  connected: "Connected",
  invalid_credentials: "Credential rejected",
  insufficient_scope: "Missing scope",
  account_disabled: "Account disabled",
  unavailable: "DAYMARK unavailable",
  error: "Connection error",
};

const CAPABILITY_LABELS: Record<string, string> = {
  "tasks:read": "Tasks",
  "projects:read": "Projects",
  "milestones:read": "Milestones",
};

const MESSAGES = {
  intro:
    "Connect a read-only DAYMARK credential to let JARVIS read your tasks, projects, and milestones. DAYMARK credentials cannot change or delete data.",
  invalidCredentials:
    "DAYMARK rejected this credential. It may be invalid, expired, or revoked — replace it with a new read-only credential from DAYMARK.",
  insufficientScope:
    "This credential is missing the daymark:read scope required for read-only access.",
  accountDisabled: "The DAYMARK account associated with this credential is disabled.",
  unavailable:
    "DAYMARK is unavailable right now. JARVIS did not retry automatically; try again later.",
  configuration:
    "JARVIS encryption is not configured, so DAYMARK credentials cannot be stored or read. Ask the operator to set JARVIS_DAYMARK_CREDENTIAL_ENCRYPTION_KEY and restart JARVIS.",
  credentialUnreadable:
    "The stored DAYMARK credential could not be read. Replace it with a new read-only credential.",
  genericError:
    "DAYMARK connection validation failed. Check the credential and the DAYMARK API URL.",
  invalidResponse:
    "DAYMARK returned an unexpected response. Check the DAYMARK API URL configuration.",
  network:
    "Could not reach the JARVIS backend. Ensure the backend is running, then try again.",
  validation:
    "Enter a complete read-only DAYMARK credential (dmi_…) and try again.",
} as const;

type PendingAction = "save" | "validate" | "disconnect" | null;

function statusAlert(status: DaymarkIntegrationStatus): string | null {
  if (!status.credential_storage_ready) {
    return MESSAGES.configuration;
  }
  if (status.status === "unavailable") {
    if (
      status.last_error_category === "rate_limited" &&
      status.retry_after_seconds !== null
    ) {
      return `DAYMARK is rate limiting requests. Try again in ${status.retry_after_seconds} seconds.`;
    }
    return MESSAGES.unavailable;
  }
  if (status.status === "invalid_credentials") {
    return MESSAGES.invalidCredentials;
  }
  if (status.status === "insufficient_scope") {
    return MESSAGES.insufficientScope;
  }
  if (status.status === "account_disabled") {
    return MESSAGES.accountDisabled;
  }
  if (status.status === "error") {
    if (status.last_error_category === "configuration_error") {
      return MESSAGES.configuration;
    }
    if (status.last_error_category === "credential_unreadable") {
      return MESSAGES.credentialUnreadable;
    }
    if (
      status.last_error_category === "invalid_response" ||
      status.last_error_category === "unexpected_redirect" ||
      status.last_error_category === "unexpected_status" ||
      status.last_error_category === "not_found" ||
      status.last_error_category === "method_not_allowed" ||
      status.last_error_category === "invalid_request"
    ) {
      return MESSAGES.invalidResponse;
    }
    return MESSAGES.genericError;
  }
  return null;
}

function actionErrorMessage(error: unknown): string {
  if (error instanceof DaymarkApiError) {
    if (error.code === "integration_configuration_error") {
      return MESSAGES.configuration;
    }
    if (error.code === "network_error") {
      return MESSAGES.network;
    }
    if (error.code === "validation_error" || error.status === 422) {
      return MESSAGES.validation;
    }
    if (error.code === "integration_not_configured") {
      return "Save a DAYMARK credential before validating the connection.";
    }
  }
  return "The DAYMARK request failed. Check the JARVIS backend and try again.";
}

function formatTimestamp(value: string | null): string | null {
  if (!value) {
    return null;
  }
  const hasZone = /(?:z|[+-]\d{2}:\d{2})$/i.test(value);
  const parsed = new Date(hasZone ? value : `${value}Z`);
  if (Number.isNaN(parsed.getTime())) {
    return null;
  }
  return parsed.toLocaleString();
}

export function DaymarkStatusCard({
  onBrowseData,
}: {
  onBrowseData?: () => void;
} = {}) {
  const [status, setStatus] = useState<DaymarkIntegrationStatus | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [credentialInput, setCredentialInput] = useState("");
  const [showReplaceForm, setShowReplaceForm] = useState(false);
  const [pending, setPending] = useState<PendingAction>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [confirmDisconnect, setConfirmDisconnect] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    getDaymarkStatus(controller.signal)
      .then((next) => {
        setStatus(next);
        setLoadFailed(false);
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") {
          return;
        }
        setLoadFailed(true);
      });
    return () => controller.abort();
  }, []);

  const connected = status?.connected === true;
  const configured = status?.credential_configured === true;
  const storageReady = status?.credential_storage_ready !== false;
  const readOnly = status?.read_only !== false;
  const showCredentialForm =
    status?.status === "not_configured" || (configured && showReplaceForm);
  const busy = pending !== null;

  const statusLabel = status
    ? STATUS_LABELS[status.status] ?? "Connection error"
    : loadFailed
      ? "Unavailable"
      : "Checking…";
  const primaryMessage = status
    ? status.status === "not_configured"
      ? MESSAGES.intro
      : statusAlert(status) ?? status.message
    : loadFailed
      ? "DAYMARK status is unavailable. JARVIS continues to work without it."
      : "Checking optional DAYMARK integration status…";
  const alertText =
    actionError ??
    (status && status.status === "not_configured" && !storageReady
      ? MESSAGES.configuration
      : null);
  const lastValidated = formatTimestamp(status?.last_validated_at ?? null);
  const lastAttempt = formatTimestamp(status?.last_validation_attempt_at ?? null);
  const capabilityLabels = (status?.supported_capabilities ?? []).map(
    (capability) => CAPABILITY_LABELS[capability] ?? capability,
  );

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const credential = credentialInput.trim();
    if (!credential) {
      return;
    }
    setPending("save");
    setActionError(null);
    setFeedback(null);
    try {
      const next = await configureDaymarkCredential(credential);
      setStatus(next);
      setCredentialInput("");
      setShowReplaceForm(false);
      setConfirmDisconnect(false);
      setFeedback("Credential saved securely. Validate the connection to confirm it works.");
    } catch (error) {
      setActionError(actionErrorMessage(error));
    } finally {
      setPending(null);
    }
  }

  async function handleValidate() {
    setPending("validate");
    setActionError(null);
    setFeedback(null);
    try {
      const next = await validateDaymarkConnection();
      setStatus(next);
      if (next.connected) {
        setFeedback("Connection validated. DAYMARK read-only access is ready.");
      }
    } catch (error) {
      setActionError(actionErrorMessage(error));
    } finally {
      setPending(null);
    }
  }

  async function handleConfirmDisconnect() {
    setPending("disconnect");
    setActionError(null);
    setFeedback(null);
    try {
      await disconnectDaymark();
      setCredentialInput("");
      setShowReplaceForm(false);
      setConfirmDisconnect(false);
      try {
        const next = await getDaymarkStatus();
        setStatus(next);
        setLoadFailed(false);
      } catch {
        setStatus(null);
        setLoadFailed(true);
      }
      setFeedback("DAYMARK disconnected and the stored credential was deleted.");
    } catch (error) {
      setActionError(actionErrorMessage(error));
    } finally {
      setPending(null);
    }
  }

  function startReplace() {
    setShowReplaceForm(true);
    setCredentialInput("");
    setActionError(null);
    setFeedback(null);
    setConfirmDisconnect(false);
  }

  function cancelReplace() {
    setShowReplaceForm(false);
    setCredentialInput("");
  }

  return (
    <section className="integration-card" aria-label="DAYMARK integration">
      <div className="integration-card-head">
        <span className="integration-name">DAYMARK</span>
        <span className="integration-pill">{readOnly ? "Read-only" : "Integration"}</span>
      </div>
      <p className="integration-status">
        <span
          className={`integration-dot${connected ? " is-connected" : ""}`}
          aria-hidden="true"
        />
        {statusLabel}
      </p>
      <p className="integration-note integration-message">{primaryMessage}</p>

      {connected && lastValidated ? (
        <p className="integration-meta">Last validated: {lastValidated}</p>
      ) : null}
      {status && !connected && lastAttempt && status.status !== "configured" ? (
        <p className="integration-meta">Last attempt: {lastAttempt}</p>
      ) : null}
      {connected && capabilityLabels.length > 0 ? (
        <p className="integration-meta">
          Read-only access: {capabilityLabels.join(", ")}
        </p>
      ) : null}

      {alertText ? (
        <p className="integration-error" role="alert">
          {alertText}
        </p>
      ) : null}
      {feedback ? (
        <p className="integration-feedback" role="status">
          {feedback}
        </p>
      ) : null}

      {connected && onBrowseData ? (
        <div className="integration-actions">
          <button
            type="button"
            className="integration-button integration-button-primary"
            onClick={onBrowseData}
            disabled={busy}
          >
            Browse DAYMARK data
          </button>
        </div>
      ) : null}

      {showCredentialForm ? (
        <form className="integration-form" onSubmit={handleSave}>
          <label className="integration-label" htmlFor={INPUT_ID}>
            {configured ? "New DAYMARK credential" : "DAYMARK credential"}
          </label>
          <input
            id={INPUT_ID}
            className="integration-input"
            type="password"
            value={credentialInput}
            onChange={(event) => setCredentialInput(event.target.value)}
            autoComplete="off"
            spellCheck={false}
            placeholder="dmi_…"
            disabled={busy || !storageReady}
            aria-describedby={HELP_ID}
          />
          <p id={HELP_ID} className="integration-help">
            Paste a read-only credential created in DAYMARK. It is stored encrypted on the
            JARVIS server, never shown again, and cannot modify or delete DAYMARK data.
          </p>
          <div className="integration-actions">
            <button
              type="submit"
              className="integration-button integration-button-primary"
              disabled={busy || !storageReady || !credentialInput.trim()}
            >
              {pending === "save"
                ? "Saving…"
                : configured
                  ? "Save replacement"
                  : "Connect DAYMARK"}
            </button>
            {configured ? (
              <button
                type="button"
                className="integration-button"
                onClick={cancelReplace}
                disabled={busy}
              >
                Cancel
              </button>
            ) : null}
          </div>
        </form>
      ) : null}

      {status && configured && !showCredentialForm && !confirmDisconnect ? (
        <div className="integration-actions">
          <button
            type="button"
            className="integration-button integration-button-primary"
            onClick={handleValidate}
            disabled={busy}
          >
            {pending === "validate" ? "Validating…" : "Validate connection"}
          </button>
          <button
            type="button"
            className="integration-button"
            onClick={startReplace}
            disabled={busy}
          >
            Replace credential
          </button>
          <button
            type="button"
            className="integration-button integration-button-danger"
            onClick={() => {
              setConfirmDisconnect(true);
              setActionError(null);
              setFeedback(null);
            }}
            disabled={busy}
          >
            Disconnect
          </button>
        </div>
      ) : null}

      {status && configured && !showCredentialForm && confirmDisconnect ? (
        <div
          className="integration-confirm"
          role="group"
          aria-label="Confirm DAYMARK disconnect"
        >
          <p className="integration-help">
            Disconnect DAYMARK? The stored credential will be deleted from JARVIS. You can
            revoke it in DAYMARK separately.
          </p>
          <div className="integration-actions">
            <button
              type="button"
              className="integration-button integration-button-danger"
              onClick={handleConfirmDisconnect}
              disabled={busy}
            >
              {pending === "disconnect" ? "Disconnecting…" : "Confirm disconnect"}
            </button>
            <button
              type="button"
              className="integration-button"
              onClick={() => setConfirmDisconnect(false)}
              disabled={busy}
            >
              Cancel
            </button>
          </div>
        </div>
      ) : null}
    </section>
  );
}
