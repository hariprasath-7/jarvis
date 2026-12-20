import { useState, type FormEvent } from "react";

export type AuthMode = "setup" | "login";

interface AuthScreenProps {
  mode: AuthMode;
  pending: boolean;
  error: string | null;
  notice: string | null;
  onSubmit: (email: string, password: string, bootstrapToken?: string) => Promise<boolean>;
}

const EMAIL_PATTERN = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export function AuthScreen({
  mode,
  pending,
  error,
  notice,
  onSubmit,
}: AuthScreenProps) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [setupCode, setSetupCode] = useState("");
  const [clientError, setClientError] = useState<string | null>(null);
  const isSetup = mode === "setup";
  const alertText = clientError ?? error;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) {
      return;
    }
    const cleanedEmail = email.trim();
    if (!EMAIL_PATTERN.test(cleanedEmail)) {
      setClientError("Enter a valid email address.");
      return;
    }
    if (isSetup && !setupCode.trim()) {
      setClientError("Enter the setup code configured on the JARVIS server.");
      return;
    }
    if (isSetup && password.length < 12) {
      setClientError("Password must be at least 12 characters long.");
      return;
    }
    if (!isSetup && !password) {
      setClientError("Enter your password.");
      return;
    }
    setClientError(null);
    const succeeded = await onSubmit(
      cleanedEmail,
      password,
      isSetup ? setupCode.trim() : undefined,
    );
    if (succeeded) {
      setPassword("");
      setSetupCode("");
    }
  }

  return (
    <div className="auth-shell">
      <div className="auth-ambient" aria-hidden="true" />
      <main className="auth-card" aria-labelledby="auth-title">
        <div className="auth-brand">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" role="presentation" focusable="false">
              <path d="M12 2.5 4.5 6.7v10.6L12 21.5l7.5-4.2V6.7L12 2.5Zm0 2.3 5.3 3v2.4L12 7.2 6.7 10.2V7.8L12 4.8Zm-4.6 8.1L12 15.8l4.6-2.9v2.6L12 18.5l-4.6-3v-2.6Z" />
            </svg>
          </span>
          <div>
            <p className="auth-kicker">JARVIS</p>
            <p className="auth-tagline">Local-first assistant</p>
          </div>
        </div>

        <div className="auth-heading">
          <h1 id="auth-title">{isSetup ? "Create your JARVIS account" : "Sign in to JARVIS"}</h1>
          <p>
            {isSetup
              ? "This is the first-run owner setup for this JARVIS instance. It can only be completed once."
              : "Sign in with the account configured for this JARVIS instance."}
          </p>
        </div>

        {notice ? (
          <p className="auth-notice" role="status">
            {notice}
          </p>
        ) : null}
        {alertText ? (
          <p className="auth-error" role="alert">
            {alertText}
          </p>
        ) : null}

        <form className="auth-form" onSubmit={handleSubmit} noValidate>
          {isSetup ? (
            <div className="auth-field">
              <label htmlFor="auth-setup-code">Setup code</label>
              <input
                id="auth-setup-code"
                name="setup-code"
                type="password"
                autoComplete="off"
                spellCheck={false}
                value={setupCode}
                onChange={(event) => {
                  setSetupCode(event.target.value);
                  if (clientError) {
                    setClientError(null);
                  }
                }}
                disabled={pending}
                aria-describedby="auth-setup-code-help"
                required
              />
              <p id="auth-setup-code-help" className="auth-help">
                Enter the one-time setup code configured on the JARVIS server
                (<code>JARVIS_BOOTSTRAP_TOKEN</code>).
              </p>
            </div>
          ) : null}
          <div className="auth-field">
            <label htmlFor="auth-email">Email</label>
            <input
              id="auth-email"
              name="email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(event) => {
                setEmail(event.target.value);
                if (clientError) {
                  setClientError(null);
                }
              }}
              disabled={pending}
              required
            />
          </div>
          <div className="auth-field">
            <label htmlFor="auth-password">Password</label>
            <input
              id="auth-password"
              name="password"
              type="password"
              autoComplete={isSetup ? "new-password" : "current-password"}
              value={password}
              onChange={(event) => {
                setPassword(event.target.value);
                if (clientError) {
                  setClientError(null);
                }
              }}
              disabled={pending}
              minLength={isSetup ? 12 : undefined}
              aria-describedby={isSetup ? "auth-password-help" : undefined}
              required
            />
            {isSetup ? (
              <p id="auth-password-help" className="auth-help">
                Use at least 12 characters. A long passphrase works well. Passwords are hashed with
                Argon2id and never stored or logged in plain text.
              </p>
            ) : null}
          </div>
          <button type="submit" className="auth-submit" disabled={pending}>
            {pending
              ? isSetup
                ? "Creating account…"
                : "Signing in…"
              : isSetup
                ? "Create account"
                : "Sign in"}
          </button>
        </form>

        <p className="auth-footnote">
          Session credentials are kept in a secure HttpOnly cookie. JARVIS never stores your
          password in browser storage.
        </p>
      </main>
    </div>
  );
}
