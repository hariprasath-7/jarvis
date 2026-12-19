import { useRef, useState, type FormEvent, type KeyboardEvent } from "react";

interface ComposerProps {
  onSend: (content: string) => Promise<boolean>;
  onStop: () => void;
  isGenerating: boolean;
}

export function Composer({ onSend, onStop, isGenerating }: ComposerProps) {
  const [value, setValue] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  const submit = async () => {
    const content = value;
    if (!content.trim() || isGenerating) {
      return;
    }
    setValue("");
    const ok = await onSend(content);
    if (!ok) {
      setValue((current) => current || content);
      textareaRef.current?.focus();
    }
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void submit();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      void submit();
    }
  };

  return (
    <form className="composer" onSubmit={handleSubmit}>
      <div className="composer-shell">
        <label className="sr-only" htmlFor="message-input">
          Message JARVIS
        </label>
        <textarea
          id="message-input"
          ref={textareaRef}
          className="composer-input"
          placeholder="Message JARVIS…"
          rows={1}
          value={value}
          onChange={(event) => setValue(event.target.value)}
          onKeyDown={handleKeyDown}
          disabled={isGenerating}
          autoComplete="off"
        />
        {isGenerating ? (
          <button
            type="button"
            className="stop-button"
            onClick={onStop}
            aria-label="Stop generating"
          >
            <span className="stop-square" aria-hidden="true" />
            Stop
          </button>
        ) : (
          <button
            type="submit"
            className="send-button"
            disabled={!value.trim()}
            aria-label="Send message"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
              <path d="M4.2 11.2 19.4 4.6c.7-.3 1.4.4 1.1 1.1l-6.6 15.2c-.3.7-1.4.6-1.6-.1l-1.6-5.3-5.3-1.6c-.7-.2-.8-1.3-.2-1.7Z" />
            </svg>
          </button>
        )}
      </div>
      <p className="composer-hint">
        <kbd>Enter</kbd> to send · <kbd>Shift</kbd> + <kbd>Enter</kbd> for a new line
      </p>
    </form>
  );
}
