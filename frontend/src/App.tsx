import { useCallback, useState } from "react";

import { AuthScreen } from "./features/auth/AuthScreen";
import type { AuthUser } from "./features/auth/api";
import { useAuth } from "./features/auth/useAuth";
import { Composer } from "./features/chat/components/Composer";
import { MessageList } from "./features/chat/components/MessageList";
import { ProviderBadge } from "./features/chat/components/ProviderBadge";
import { Sidebar } from "./features/chat/components/Sidebar";
import { ToolActivityPanel } from "./features/chat/components/ToolActivityPanel";
import { useChat } from "./features/chat/useChat";
import { DaymarkDataPanel } from "./features/integrations/DaymarkDataPanel";

interface AuthenticatedAppProps {
  user: AuthUser;
  onLogout: () => Promise<void>;
  loggingOut: boolean;
  authError: string | null;
}

function AuthenticatedApp({
  user,
  onLogout,
  loggingOut,
  authError,
}: AuthenticatedAppProps) {
  const chat = useChat();
  const [inputKey, setInputKey] = useState(0);
  const [daymarkDataOpen, setDaymarkDataOpen] = useState(false);

  const refreshHealth = useCallback(() => {
    void chat.refreshHealth();
  }, [chat]);

  const handleNewConversation = useCallback(() => {
    setInputKey((value) => value + 1);
    void chat.newConversation();
  }, [chat]);

  const handleClearConversation = useCallback(() => {
    setInputKey((value) => value + 1);
    void chat.clearConversation();
  }, [chat]);

  const activeConversation = chat.conversations.find(
    (conversation) => conversation.id === chat.activeConversationId,
  );
  const providerAvailable = Boolean(chat.provider?.available);

  return (
    <div className="app-shell">
      <div className="ambient-glow" aria-hidden="true" />
      <Sidebar
        conversations={chat.conversations}
        activeConversationId={chat.activeConversationId}
        onSelect={(id) => {
          setInputKey((value) => value + 1);
          void chat.selectConversation(id);
        }}
        onNewConversation={handleNewConversation}
        disabled={chat.isGenerating}
        userEmail={user.email}
        onLogout={() => {
          void onLogout();
        }}
        loggingOut={loggingOut}
        onBrowseDaymarkData={() => setDaymarkDataOpen(true)}
      />
      {daymarkDataOpen ? (
        <DaymarkDataPanel onClose={() => setDaymarkDataOpen(false)} />
      ) : null}

      <main className="chat-panel">
        <header className="chat-header">
          <div className="chat-heading">
            <p className="eyebrow">Assistant workspace</p>
            <h2 className="chat-title">{activeConversation?.title ?? "New conversation"}</h2>
          </div>
          <div className="header-actions">
            <span className="mode-pill">
              <span className="mode-dot" aria-hidden="true" />
              Chat mode
            </span>
            <ProviderBadge
              provider={chat.provider}
              loading={chat.healthLoading}
              onRefresh={refreshHealth}
            />
            <button
              type="button"
              className="ghost-button"
              onClick={handleClearConversation}
              disabled={chat.isGenerating || chat.messages.length === 0}
            >
              Clear conversation
            </button>
          </div>
        </header>

        {authError ? (
          <div className="error-banner" role="alert">
            <span className="notice-icon" aria-hidden="true">!</span>
            <p>{authError}</p>
          </div>
        ) : null}

        {!chat.healthLoading && chat.provider && !providerAvailable ? (
          <div className="provider-notice" role="status">
            <span className="notice-icon" aria-hidden="true">!</span>
            <div>
              <strong>Local model unavailable.</strong>{" "}
              {chat.provider.message}
            </div>
            <button
              type="button"
              className="notice-action"
              onClick={refreshHealth}
            >
              Retry
            </button>
          </div>
        ) : null}

        {chat.error ? (
          <div className="error-banner" role="alert">
            <span className="notice-icon" aria-hidden="true">!</span>
            <p>{chat.error}</p>
            <div className="error-actions">
              <button type="button" className="notice-action" onClick={refreshHealth}>
                Retry connection
              </button>
              <button
                type="button"
                className="notice-dismiss"
                onClick={chat.dismissError}
                aria-label="Dismiss error"
              >
                ×
              </button>
            </div>
          </div>
        ) : null}

        <ToolActivityPanel activities={chat.activities} />

        <MessageList
          messages={chat.messages}
          loading={chat.loadingConversation}
          isGenerating={chat.isGenerating}
        />

        <Composer
          key={inputKey}
          onSend={chat.sendMessage}
          onStop={chat.stopGenerating}
          isGenerating={chat.isGenerating}
        />
      </main>
    </div>
  );
}

function App() {
  const auth = useAuth();

  if (auth.phase === "loading") {
    return (
      <div className="auth-shell">
        <div className="auth-ambient" aria-hidden="true" />
        <main className="auth-card auth-status-card" aria-live="polite">
          <p className="auth-checking">Checking secure session…</p>
        </main>
      </div>
    );
  }

  if (auth.phase === "error") {
    return (
      <div className="auth-shell">
        <div className="auth-ambient" aria-hidden="true" />
        <main className="auth-card auth-status-card" aria-labelledby="auth-error-title">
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
            <h1 id="auth-error-title">JARVIS is unavailable</h1>
            <p>{auth.error ?? "Could not reach the JARVIS backend."}</p>
          </div>
          <button type="button" className="auth-submit" onClick={auth.retry}>
            Retry
          </button>
        </main>
      </div>
    );
  }

  if (auth.phase === "setup") {
    return (
      <AuthScreen
        mode="setup"
        pending={auth.pending}
        error={auth.error}
        notice={auth.notice}
        onSubmit={(email, password, code) => auth.setup(email, password, code ?? "")}
      />
    );
  }

  if (auth.phase === "login" || !auth.user) {
    return (
      <AuthScreen
        mode="login"
        pending={auth.pending}
        error={auth.error}
        notice={auth.notice}
        onSubmit={auth.login}
      />
    );
  }

  return (
    <AuthenticatedApp
      key={auth.user.id}
      user={auth.user}
      onLogout={auth.logout}
      loggingOut={auth.loggingOut}
      authError={auth.error}
    />
  );
}

export default App;
