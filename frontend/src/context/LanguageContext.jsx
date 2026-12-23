import { createContext, useCallback, useContext, useState } from "react";
import { getTranslations } from "../i18n/translations";

const STORAGE_KEY = "shetkari_ui_lang";
const SUPPORTED_UI_LANGS = ["en", "hi", "mr"];

const LanguageContext = createContext(null);

function readInitialLang() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved && SUPPORTED_UI_LANGS.includes(saved)) {
      return saved;
    }
  } catch {
    // Ignore storage errors.
  }
  return "en";
}

export function LanguageProvider({ children }) {
  const [uiLang, setUiLangState] = useState(readInitialLang);

  const setUiLang = useCallback((lang) => {
    const next = SUPPORTED_UI_LANGS.includes(lang) ? lang : "en";
    setUiLangState(next);
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // Ignore storage errors.
    }
  }, []);

  return (
    <LanguageContext.Provider
      value={{
        uiLang,
        setUiLang,
        t: getTranslations(uiLang),
      }}
    >
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage() {
  const ctx = useContext(LanguageContext);
  if (!ctx) {
    throw new Error("useLanguage must be used within LanguageProvider");
  }
  return ctx;
}
