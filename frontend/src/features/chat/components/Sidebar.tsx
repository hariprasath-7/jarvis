import type { ConversationSummary } from "../types";
import { DaymarkStatusCard } from "../../integrations/DaymarkStatusCard";

interface SidebarProps {
  conversations: ConversationSummary[];
  activeConversationId: string | null;
  onSelect: (id: string) => void;
  onNewConversation: () => void;
  disabled?: boolean;
  userEmail?: string;
  onLogout?: () => void;
  loggingOut?: boolean;
  onBrowseDaymarkData?: () => void;
}

export function Sidebar({
  conversations,
  activeConversationId,
  onSelect,
  onNewConversation,
  disabled = false,
  userEmail,
  onLogout,
  loggingOut = false,
  onBrowseDaymarkData,
}: SidebarProps) {
  return (
    <aside className="sidebar" aria-label="Conversations">
      <div className="brand">
        <span className="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 24 24" role="presentation" focusable="false">
            <path d="M12 2.5 4.5 6.7v10.6L12 21.5l7.5-4.2V6.7L12 2.5Zm0 2.3 5.3 3v2.4L12 7.2 6.7 10.2V7.8L12 4.8Zm-4.6 8.1L12 15.8l4.6-2.9v2.6L12 18.5l-4.6-3v-2.6Z" />
          </svg>
        </span>
        <div>
          <h1 className="brand-name">JARVIS</h1>
          <p className="brand-tagline">Local-first assistant</p>
        </div>
      </div>

      <button
        type="button"
        className="new-chat-button"
        onClick={onNewConversation}
        disabled={disabled}
      >
        <span aria-hidden="true" className="new-chat-icon">+</span>
        New conversation
      </button>

      <nav className="conversation-nav" aria-label="Conversation history">
        <p className="section-label">Conversations</p>
        {conversations.length === 0 ? (
          <p className="sidebar-empty">No conversations yet.</p>
        ) : (
          <ul className="conversation-list">
            {conversations.map((conversation) => {
              const active = conversation.id === activeConversationId;
              return (
                <li key={conversation.id}>
                  <button
                    type="button"
                    className={`conversation-item${active ? " is-active" : ""}`}
                    aria-current={active ? "true" : undefined}
                    onClick={() => onSelect(conversation.id)}
                    disabled={disabled}
                  >
                    <span className="conversation-dot" aria-hidden="true" />
                    <span className="conversation-label">{conversation.title}</span>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </nav>

      <DaymarkStatusCard onBrowseData={onBrowseDaymarkData} />

      {userEmail && onLogout ? (
        <div className="account-box">
          <span className="account-email" title={userEmail}>
            {userEmail}
          </span>
          <button
            type="button"
            className="logout-button"
            onClick={onLogout}
            disabled={loggingOut}
          >
            {loggingOut ? "Signing out…" : "Log out"}
          </button>
        </div>
      ) : null}

      <p className="sidebar-footnote">Private to your account · Ollama local mode</p>
    </aside>
  );
}
