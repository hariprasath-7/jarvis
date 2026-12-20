import { useCallback, useEffect, useRef, useState } from "react";

import {
  AuthApiError,
  getCurrentSession,
  getSetupStatus,
  loginAccount,
  logoutSession,
  setupAccount,
  type AuthUser,
} from "./api";
import {
  clearCsrfToken,
  setCsrfToken,
  setUnauthorizedHandler,
} from "./session";

export type AuthPhase = "loading" | "setup" | "login" | "authenticated" | "error";

export interface AuthController {
  phase: AuthPhase;
  user: AuthUser | null;
  pending: boolean;
  loggingOut: boolean;
  error: string | null;
  notice: string | null;
  login: (email: string, password: string) => Promise<boolean>;
  setup: (email: string, password: string, bootstrapToken: string) => Promise<boolean>;
  logout: () => Promise<void>;
  retry: () => void;
}

function authErrorMessage(error: unknown, mode: "setup" | "login"): string {
  if (error instanceof AuthApiError) {
    if (error.code === "network_error" || error.status === 0) {
      return "Could not reach the JARVIS backend. Ensure it is running and try again.";
    }
    if (error.code === "invalid_bootstrap_token") {
      return "Invalid setup code. Check JARVIS_BOOTSTRAP_TOKEN on the server and try again.";
    }
    if (error.code === "bootstrap_not_configured") {
      return "Initial-owner bootstrap is not configured on the server. Set JARVIS_BOOTSTRAP_TOKEN and reload.";
    }
    if (error.code === "csrf_failed") {
      return "The request was blocked by security checks. Reload the page and try again.";
    }
    if (error.code === "rate_limited" || error.status === 429) {
      return "Too many attempts. Wait a moment and try again.";
    }
    if (error.status === 422) {
      return mode === "setup"
        ? "Enter a valid email, a password of at least 12 characters, and the setup code."
        : "Enter your email and password.";
    }
    if (mode === "login" && error.status === 401) {
      return "Incorrect email or password.";
    }
    if (error.status >= 500) {
      return "JARVIS is temporarily unavailable. Try again shortly.";
    }
    if (mode === "setup" && error.status === 409) {
      return "An account already exists. Sign in instead.";
    }
    return mode === "setup"
      ? "Could not create the account. Try again."
      : "Could not sign in. Try again.";
  }
  return mode === "setup"
    ? "Could not create the account. Try again."
    : "Could not sign in. Try again.";
}

export function useAuth(): AuthController {
  const [phase, setPhase] = useState<AuthPhase>("loading");
  const [user, setUser] = useState<AuthUser | null>(null);
  const [pending, setPending] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const submittingRef = useRef(false);
  const loggingOutRef = useRef(false);

  useEffect(() => {
    let cancelled = false;
    const controller = new AbortController();

    async function restoreSession() {
      setPhase("loading");
      setError(null);
      try {
        const setupStatus = await getSetupStatus(controller.signal);
        if (cancelled) {
          return;
        }
        if (setupStatus.setup_required) {
          clearCsrfToken();
          setUser(null);
          setPhase("setup");
          return;
        }
        try {
          const session = await getCurrentSession(controller.signal);
          if (cancelled) {
            return;
          }
          setCsrfToken(session.csrf_token);
          setUser(session.user);
          setPhase("authenticated");
        } catch (sessionError) {
          if (cancelled) {
            return;
          }
          if (sessionError instanceof DOMException && sessionError.name === "AbortError") {
            return;
          }
          if (sessionError instanceof AuthApiError && sessionError.status === 401) {
            clearCsrfToken();
            setUser(null);
            setPhase("login");
            return;
          }
          setError(
            "Could not verify your session. Check that the JARVIS backend is running and try again.",
          );
          setPhase("error");
        }
      } catch (statusError) {
        if (cancelled) {
          return;
        }
        if (statusError instanceof DOMException && statusError.name === "AbortError") {
          return;
        }
        setError(
          "Could not reach the JARVIS backend. Ensure it is running and try again.",
        );
        setPhase("error");
      }
    }

    void restoreSession();
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [attempt]);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      clearCsrfToken();
      setUser(null);
      setNotice("Your session expired or was revoked. Sign in again.");
      setPhase((current) => (current === "authenticated" ? "login" : current));
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  const submit = useCallback(
    async (
      mode: "setup" | "login",
      email: string,
      password: string,
      bootstrapToken = "",
    ): Promise<boolean> => {
      if (submittingRef.current) {
        return false;
      }
      submittingRef.current = true;
      setPending(true);
      setError(null);
      setNotice(null);
      try {
        const session =
          mode === "setup"
            ? await setupAccount(email, password, bootstrapToken)
            : await loginAccount(email, password);
        setCsrfToken(session.csrf_token);
        setUser(session.user);
        setPhase("authenticated");
        return true;
      } catch (submitError) {
        if (
          mode === "setup" &&
          submitError instanceof AuthApiError &&
          submitError.status === 409
        ) {
          setNotice("An account already exists. Sign in instead.");
          setPhase("login");
          return false;
        }
        setError(authErrorMessage(submitError, mode));
        return false;
      } finally {
        submittingRef.current = false;
        setPending(false);
      }
    },
    [],
  );

  const login = useCallback(
    (email: string, password: string) => submit("login", email, password),
    [submit],
  );

  const setup = useCallback(
    (email: string, password: string, bootstrapToken: string) =>
      submit("setup", email, password, bootstrapToken),
    [submit],
  );

  const logout = useCallback(async () => {
    if (loggingOutRef.current) {
      return;
    }
    loggingOutRef.current = true;
    setLoggingOut(true);
    setError(null);
    try {
      await logoutSession();
      clearCsrfToken();
      setUser(null);
      setNotice(null);
      setPhase("login");
    } catch (logoutError) {
      if (logoutError instanceof AuthApiError && logoutError.status === 401) {
        clearCsrfToken();
        setUser(null);
        setNotice("Your session has ended. Sign in again.");
        setPhase("login");
        return;
      }
      setError("Could not sign out. Check the JARVIS backend and try again.");
    } finally {
      loggingOutRef.current = false;
      setLoggingOut(false);
    }
  }, []);

  const retry = useCallback(() => {
    setAttempt((value) => value + 1);
  }, []);

  return {
    phase,
    user,
    pending,
    loggingOut,
    error,
    notice,
    login,
    setup,
    logout,
    retry,
  };
}
