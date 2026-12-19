import { useCallback, useState } from "react";

import { Composer } from "./features/chat/components/Composer";
import { MessageList } from "./features/chat/components/MessageList";
import { ProviderBadge } from "./features/chat/components/ProviderBadge";
import { Sidebar } from "./features/chat/components/Sidebar";
import { ToolActivityPanel } from "./features/chat/components/ToolActivityPanel";
import { useChat } from "./features/chat/useChat";

function App() {
  const chat = useChat();
  const [inputKey, setInputKey] = useState(0);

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
      />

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

export default App;
