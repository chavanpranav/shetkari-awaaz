import { useEffect, useRef, useState } from "react";
import { useLanguage } from "../context/LanguageContext";
import { unlockAudioPlayback } from "../utils/audioPlayer";

const LANGUAGE_OPTIONS = [
  { code: "auto", label: "Auto-detect" },
  { code: "mr", label: "मराठी (Marathi)" },
  { code: "hi", label: "हिन्दी (Hindi)" },
  { code: "en", label: "English" },
  { code: "gu", label: "ગુજરાતી (Gujarati)" },
  { code: "pa", label: "ਪੰਜਾਬੀ (Punjabi)" },
  { code: "bn", label: "বাংলা (Bengali)" },
  { code: "ta", label: "தமிழ் (Tamil)" },
  { code: "te", label: "తెలుగు (Telugu)" },
  { code: "kn", label: "ಕನ್ನಡ (Kannada)" },
  { code: "ml", label: "മലയാളം (Malayalam)" },
  { code: "ur", label: "اردو (Urdu)" },
];

function pickSupportedMimeType() {
  const candidates = [
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/mp4",
    "audio/ogg;codecs=opus",
  ];
  for (const type of candidates) {
    if (window.MediaRecorder?.isTypeSupported?.(type)) {
      return type;
    }
  }
  return "";
}

function extensionForMime(mime) {
  if (mime.includes("mp4")) return "m4a";
  if (mime.includes("ogg")) return "ogg";
  return "webm";
}

function formatTimer(seconds) {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

export default function VoiceControls({
  onSendAudio,
  disabled,
  language,
  onLanguageChange,
  onError,
}) {
  const { t, setUiLang } = useLanguage();
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const recorderRef = useRef(null);
  const streamRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);

  useEffect(() => {
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
      }
    };
  }, []);

  const stopTracks = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
  };

  const startRecording = async () => {
    if (disabled || recording) return;
    if (!navigator.mediaDevices?.getUserMedia) {
      onError(t.errMicUnsupported);
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;

      const mimeType = pickSupportedMimeType();
      const recorder = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream);

      chunksRef.current = [];
      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };

      recorder.onstop = () => {
        if (timerRef.current) {
          clearInterval(timerRef.current);
          timerRef.current = null;
        }
        const finalMime = recorder.mimeType || mimeType || "audio/webm";
        const blob = new Blob(chunksRef.current, { type: finalMime });
        chunksRef.current = [];
        stopTracks();
        setRecording(false);
        setSeconds(0);

        if (blob.size < 400) {
          onError(t.errMicShort);
          return;
        }
        const ext = extensionForMime(finalMime);
        onSendAudio(blob, `query.${ext}`);
      };

      recorderRef.current = recorder;
      recorder.start();
      setSeconds(0);
      setRecording(true);
      timerRef.current = setInterval(() => {
        setSeconds((prev) => prev + 1);
      }, 1000);
    } catch {
      stopTracks();
      setRecording(false);
      onError(t.errMicDenied);
    }
  };

  const stopRecording = () => {
    const recorder = recorderRef.current;
    if (recorder && recorder.state !== "inactive") {
      recorder.stop();
    }
  };

  const handleToggle = () => {
    // Unlock the shared audio element synchronously inside this user click
    // so the async voice response can auto-play without browser blocking.
    unlockAudioPlayback();
    if (recording) {
      stopRecording();
    } else {
      startRecording();
    }
  };

  return (
    <div className="voice-dock">
      <div className="voice-dock-inner">
        <div className="voice-lang-row">
          <label htmlFor="voice-lang" className="voice-lang-label">
            {t.language}
          </label>
          <select
            id="voice-lang"
            className="voice-lang-select"
            value={language}
            onChange={(e) => {
              const next = e.target.value;
              onLanguageChange(next);
              if (next === "mr" || next === "hi" || next === "en") {
                setUiLang(next);
              }
            }}
            disabled={recording || disabled}
          >
            {LANGUAGE_OPTIONS.map((opt) => (
              <option key={opt.code} value={opt.code}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          className={`mic-button ${recording ? "recording" : ""}`}
          onClick={handleToggle}
          disabled={disabled}
          aria-label={recording ? t.ariaStopMic : t.ariaStartMic}
        >
          <svg
            width="24"
            height="24"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            {recording ? (
              <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" />
            ) : (
              <>
                <rect x="9" y="3" width="6" height="12" rx="3" />
                <path d="M5 11a7 7 0 0 0 14 0" />
                <line x1="12" y1="18" x2="12" y2="21" />
                <line x1="8" y1="21" x2="16" y2="21" />
              </>
            )}
          </svg>
        </button>

        <div className="voice-status-text" role="status" aria-live="polite">
          {disabled ? (
            <span className="voice-status-loading">
              <span className="loading-spinner loading-spinner-sm" aria-hidden="true" />
              <span>{t.statusProcessing}</span>
            </span>
          ) : recording ? (
            t.statusListening(formatTimer(seconds))
          ) : (
            t.statusIdle
          )}
        </div>
      </div>
    </div>
  );
}
