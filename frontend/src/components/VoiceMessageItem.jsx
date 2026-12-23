import { useLanguage } from "../context/LanguageContext";

function formatDuration(seconds) {
  if (!Number.isFinite(seconds) || seconds < 0) return "0:00";
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins}:${String(secs).padStart(2, "0")}`;
}

function formatCurrency(value, currency) {
  try {
    if (currency) {
      return new Intl.NumberFormat(undefined, {
        style: "currency",
        currency,
        maximumFractionDigits: 2,
      }).format(value);
    }
    return new Intl.NumberFormat(undefined, {
      maximumFractionDigits: 2,
    }).format(value);
  } catch {
    return `${currency ? `${currency} ` : ""}${value}`;
  }
}

function formatPriceRange(metadata) {
  const { price_min: min, price_max: max, modal_price: modal, currency } = metadata;
  if (min == null && max == null) {
    return modal != null ? formatCurrency(modal, currency) : null;
  }
  if (min != null && max != null && min !== max) {
    return `${formatCurrency(min, currency)} – ${formatCurrency(max, currency)}`;
  }
  return formatCurrency(min ?? max, currency);
}

function isSafeUrl(url) {
  return typeof url === "string" && /^https?:\/\//i.test(url.trim());
}

function VoiceAudioPlayer({ messageId, label, player }) {
  const { t } = useLanguage();
  const isCurrent = player.activeMessageId === messageId;
  const isLoading = player.loadingMessageId === messageId;
  const isPlaying = isCurrent && player.isPlaying;
  const hasError = player.errorMessageId === messageId;
  const currentTime = isCurrent ? player.currentTime : 0;
  const duration = isCurrent ? player.duration : 0;
  const pct = duration > 0 ? Math.min(100, (currentTime / duration) * 100) : 0;

  return (
    <div className="voice-player">
      <button
        type="button"
        className="voice-play-btn"
        onClick={() => player.onToggle(messageId)}
        disabled={isLoading}
        aria-label={isPlaying ? `${t.pause} ${label}` : `${t.play} ${label}`}
      >
        {isLoading ? "..." : isPlaying ? t.pause : t.play}
      </button>

      <div className="voice-player-body">
        <div className="voice-player-meta">
          <span className="voice-player-label">{label}</span>
          <span className="voice-player-time">
            {formatDuration(currentTime)}
            {duration > 0 ? ` / ${formatDuration(duration)}` : ""}
          </span>
        </div>
        <div className="voice-progress-track">
          <div className="voice-progress-fill" style={{ width: `${pct}%` }} />
        </div>
        {hasError && (
          <div className="voice-player-error">{t.audioUnavailable}</div>
        )}
      </div>
    </div>
  );
}

export default function VoiceMessageItem({ message, player }) {
  const { t } = useLanguage();
  const meta = message.metadata_json || {};
  const languageLabel = meta.language_name || "";

  if (message.role === "user") {
    return (
      <div className="message-row user">
        <div className="user-voice-card">
          {message.has_audio ? (
            <VoiceAudioPlayer
              messageId={message.id}
              label={`${t.yourVoice}${languageLabel ? ` · ${languageLabel}` : ""}`}
              player={player}
            />
          ) : (
            <span className="voice-player-label">{t.voiceQuery}</span>
          )}
        </div>
      </div>
    );
  }

  const hasPriceCard = Boolean(meta.data_found);
  const formattedPrice = hasPriceCard ? formatPriceRange(meta) : null;
  const sources = Array.isArray(meta.sources)
    ? meta.sources.filter((src) => isSafeUrl(src?.url))
    : [];

  return (
    <div className="message-row assistant">
      <div className="assistant-block">
        <div className="assistant-voice-card">
          {message.has_audio ? (
            <VoiceAudioPlayer
              messageId={message.id}
              label={`${t.voiceAnswer}${languageLabel ? ` · ${languageLabel}` : ""}`}
              player={player}
            />
          ) : (
            <span className="voice-player-label">{t.voiceAnswerUnavailable}</span>
          )}
        </div>

        {hasPriceCard && (formattedPrice || sources.length > 0) && (
          <div className="price-card">
            <div className="price-card-header">
              <span className="price-crop">{meta.crop || t.cropPrice}</span>
              {meta.region && (
                <span className="price-region">
                  {meta.market_scope === "nearby" ? `${t.nearby}: ` : ""}
                  {meta.region}
                </span>
              )}
            </div>

            {formattedPrice && (
              <div className="price-value">
                {formattedPrice}
                {meta.unit ? (
                  <span className="price-unit"> / {meta.unit}</span>
                ) : null}
              </div>
            )}

            {meta.modal_price != null &&
              (meta.price_min !== meta.price_max || meta.price_min == null) && (
                <div className="price-date">
                  {t.modal}: {formatCurrency(meta.modal_price, meta.currency)}
                  {meta.unit ? ` / ${meta.unit}` : ""}
                </div>
              )}

            {meta.as_of_date && (
              <div className="price-date">
                {t.asOf} {meta.as_of_date}
              </div>
            )}

            {sources.length > 0 && (
              <div className="price-sources">
                <div className="price-sources-label">{t.sources}</div>
                <ul className="source-list">
                  {sources.map((src) => (
                    <li key={src.url}>
                      <a
                        href={src.url}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        {src.title || src.url}
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
