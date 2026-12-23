import { UI_LANGUAGE_OPTIONS } from "../i18n/translations";
import { useLanguage } from "../context/LanguageContext";

export default function LanguageSwitcher() {
  const { uiLang, setUiLang } = useLanguage();

  return (
    <div className="lang-switch" role="group" aria-label="UI language">
      {UI_LANGUAGE_OPTIONS.map((opt) => (
        <button
          key={opt.code}
          type="button"
          className={`lang-switch-btn ${uiLang === opt.code ? "active" : ""}`}
          onClick={() => setUiLang(opt.code)}
        >
          {opt.label}
        </button>
      ))}
    </div>
  );
}
