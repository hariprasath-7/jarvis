import type { UiMessage } from "../types";

interface MessageListProps {
  messages: UiMessage[];
  loading: boolean;
  isGenerating: boolean;
}

function AssistantMark() {
  return (
    <span className="message-avatar assistant-avatar" aria-hidden="true">
      <svg viewBox="0 0 24 24" role="presentation" focusable="false">
        <path d="M12 3 5 6.9v8.2L12 19l7-3.9V6.9L12 3Zm0 2.2 4.7 2.6v5.4L12 15.8l-4.7-2.6V7.8L12 5.2Z" />
        <circle cx="12" cy="10.5" r="2.2" />
      </svg>
    </span>
  );
}

export function MessageList({ messages, loading, isGenerating }: MessageListProps) {
  return (
    <div className="message-scroll" role="log" aria-live="polite" aria-label="Conversation">
      {loading ? (
        <div className="conversation-loading" role="status">
          <span className="loading-dots" aria-hidden="true">
            <span />
            <span />
            <span />
          </span>
          Loading conversation…
        </div>
      ) : messages.length === 0 ? (
        <div className="empty-state">
          <span className="empty-orb" aria-hidden="true" />
          <h2 className="empty-title">Good to see you.</h2>
          <p className="empty-copy">
            Ask JARVIS a question, think through a problem, or start planning your day.
            Your conversation stays on this device and runs through your configured local model.
          </p>
          <div className="empty-suggestions" aria-label="Example prompts">
            <span>Explain a concept simply</span>
            <span>Help me plan my day</span>
            <span>Draft a clear message</span>
          </div>
        </div>
      ) : (
        <ol className="message-list">
          {messages.map((message) => {
            const isUser = message.role === "user";
            return (
              <li
                key={message.id}
                className={`message-row ${isUser ? "is-user" : "is-assistant"}${
                  message.pending ? " is-pending" : ""
                }${message.failed ? " is-failed" : ""}`}
              >
                {!isUser ? <AssistantMark /> : null}
                <div className="message-body">
                  <div className="message-meta">
                    <span className="message-author">{isUser ? "You" : "JARVIS"}</span>
                    {!isUser && message.model ? (
                      <span className="message-model">{message.model}</span>
                    ) : null}
                  </div>
                  <div className="message-bubble">
                    {message.content ? (
                      <p className="message-text">{message.content}</p>
                    ) : null}
                    {message.pending ? (
                      <span className="typing-indicator" aria-label="JARVIS is generating a response">
                        <span />
                        <span />
                        <span />
                      </span>
                    ) : null}
                  </div>
                </div>
              </li>
            );
          })}
        </ol>
      )}
      {isGenerating ? (
        <p className="generation-status" role="status">
          <span className="status-dot is-pulsing" aria-hidden="true" />
          Generating response…
        </p>
      ) : null}
    </div>
  );
}
