import { useEffect, useRef } from "react";
import { useLanguage } from "../context/LanguageContext";
import VoiceMessageItem from "./VoiceMessageItem";

export default function ChatWindow({
  messages,
  loadingMessages,
  sending,
  player,
}) {
  const { t } = useLanguage();
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  if (loadingMessages) {
    return (
      <div className="chat-scroll">
        <div className="chat-thread">
          <div className="typing-row">{t.loadingSession}</div>
        </div>
      </div>
    );
  }

  return (
    <div className="chat-scroll">
      <div className="chat-thread">
        {messages.length === 0 ? (
          <div className="empty-state">
            <h2>{t.emptyTitle}</h2>
            <p>{t.emptyDesc}</p>
            <div className="voice-empty-hint">{t.emptyHint}</div>
          </div>
        ) : (
          messages.map((msg) => (
            <VoiceMessageItem key={msg.id} message={msg} player={player} />
          ))
        )}

        {sending && (
          <div className="message-row assistant" role="status" aria-live="polite">
            <div className="loading-reply-card">
              <div className="loading-reply-row">
                <span className="loading-spinner" aria-hidden="true" />
                <span className="loading-reply-text">{t.processingVoice}</span>
              </div>
              <div className="loading-bar" aria-hidden="true">
                <div className="loading-bar-fill" />
              </div>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
