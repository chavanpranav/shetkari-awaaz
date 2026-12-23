import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import api, { getApiErrorMessage } from "../api/axios";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";
import { getSharedAudio, unlockAudioPlayback } from "../utils/audioPlayer";
import ChatWindow from "../components/ChatWindow";
import LanguageSwitcher from "../components/LanguageSwitcher";
import Sidebar from "../components/Sidebar";
import VoiceControls from "../components/VoiceControls";

export default function ChatPage() {
  const { sessionId } = useParams();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const { uiLang, t } = useLanguage();

  const [sessions, setSessions] = useState([]);
  const [messages, setMessages] = useState([]);
  const [activeTitle, setActiveTitle] = useState("");
  const [language, setLanguage] = useState(() => uiLang || "auto");
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(false);

  // Single shared audio player state
  const [activeMessageId, setActiveMessageId] = useState(null);
  const [loadingAudioId, setLoadingAudioId] = useState(null);
  const [errorAudioId, setErrorAudioId] = useState(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);

  const blobCacheRef = useRef(new Map());
  const skipLoadForSessionRef = useRef(null);

  // Bind listeners once to the single shared Audio element.
  useEffect(() => {
    const audio = getSharedAudio();
    const onPlay = () => setIsPlaying(true);
    const onPause = () => setIsPlaying(false);
    const onEnded = () => {
      setIsPlaying(false);
      setCurrentTime(0);
    };
    const onTimeUpdate = () => setCurrentTime(audio.currentTime || 0);
    const onLoadedMetadata = () => setDuration(audio.duration || 0);

    audio.addEventListener("play", onPlay);
    audio.addEventListener("pause", onPause);
    audio.addEventListener("ended", onEnded);
    audio.addEventListener("timeupdate", onTimeUpdate);
    audio.addEventListener("loadedmetadata", onLoadedMetadata);

    return () => {
      audio.removeEventListener("play", onPlay);
      audio.removeEventListener("pause", onPause);
      audio.removeEventListener("ended", onEnded);
      audio.removeEventListener("timeupdate", onTimeUpdate);
      audio.removeEventListener("loadedmetadata", onLoadedMetadata);
    };
  }, []);

  // Revoke cached blob URLs only when leaving the page.
  useEffect(() => {
    const cache = blobCacheRef.current;
    return () => {
      const audio = getSharedAudio();
      audio.pause();
      cache.forEach((url) => URL.revokeObjectURL(url));
      cache.clear();
    };
  }, []);

  const stopPlayback = useCallback(() => {
    const audio = getSharedAudio();
    audio.pause();
    setIsPlaying(false);
    setCurrentTime(0);
    setDuration(0);
    setActiveMessageId(null);
  }, []);

  const playMessageAudio = useCallback(async (messageId) => {
    const audio = getSharedAudio();
    setErrorAudioId(null);

    let url = blobCacheRef.current.get(messageId);
    if (!url) {
      setLoadingAudioId(messageId);
      try {
        const response = await api.get(`/api/chat/messages/${messageId}/audio`, {
          responseType: "blob",
        });
        url = URL.createObjectURL(response.data);
        blobCacheRef.current.set(messageId, url);
      } catch {
        setErrorAudioId(messageId);
        return;
      } finally {
        setLoadingAudioId(null);
      }
    }

    audio.pause();
    audio.muted = false;
    audio.src = url;
    audio.currentTime = 0;
    setActiveMessageId(messageId);
    setCurrentTime(0);
    setDuration(0);

    try {
      await audio.play();
    } catch {
      // If autoplay was somehow blocked, leave the card ready so Play works in one click.
      setIsPlaying(false);
    }
  }, []);

  const handleTogglePlay = useCallback(
    async (messageId) => {
      unlockAudioPlayback();
      const audio = getSharedAudio();

      if (activeMessageId === messageId) {
        if (!audio.paused) {
          audio.pause();
        } else {
          try {
            await audio.play();
          } catch {
            setErrorAudioId(messageId);
          }
        }
        return;
      }

      await playMessageAudio(messageId);
    },
    [activeMessageId, playMessageAudio]
  );

  const loadSessions = useCallback(async () => {
    try {
      const { data } = await api.get("/api/chat/sessions");
      setSessions(data);
    } catch {
      // Handled gracefully; individual actions surface errors.
    }
  }, []);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  useEffect(() => {
    let active = true;

    async function loadSessionMessages() {
      setError("");

      if (!sessionId) {
        stopPlayback();
        setMessages([]);
        setActiveTitle("");
        setLoadingMessages(false);
        return;
      }

      if (String(skipLoadForSessionRef.current) === String(sessionId)) {
        skipLoadForSessionRef.current = null;
        return;
      }

      stopPlayback();
      setLoadingMessages(true);
      try {
        const { data } = await api.get(`/api/chat/sessions/${sessionId}`);
        if (active) {
          setMessages(data.messages || []);
          setActiveTitle(data.title || "");
        }
      } catch (err) {
        if (active && err.response?.status === 404) {
          navigate("/", { replace: true });
        } else if (active) {
          setError(t.errLoadSession);
        }
      } finally {
        if (active) setLoadingMessages(false);
      }
    }

    loadSessionMessages();
    return () => {
      active = false;
    };
  }, [sessionId, navigate, t.errLoadSession, stopPlayback]);

  const handleNewChat = () => {
    stopPlayback();
    setError("");
    setMessages([]);
    setActiveTitle("");
    navigate("/");
  };

  const handleSelectSession = (id) => {
    if (String(id) !== String(sessionId)) {
      navigate(`/chat/${id}`);
    }
  };

  const handleDeleteSession = async (id) => {
    setError("");
    try {
      await api.delete(`/api/chat/sessions/${id}`);
      setSessions((prev) => prev.filter((s) => s.id !== id));
      if (String(sessionId) === String(id)) {
        stopPlayback();
        navigate("/", { replace: true });
      }
    } catch {
      setError(t.errDeleteSession);
    }
  };

  const handleSendAudio = async (audioBlob, filename) => {
    stopPlayback();
    setError("");
    setSending(true);

    let targetSessionId = sessionId ? Number(sessionId) : null;
    try {
      if (!targetSessionId) {
        const { data: created } = await api.post("/api/chat/sessions", {});
        targetSessionId = created.id;
        skipLoadForSessionRef.current = created.id;
        setSessions((prev) => [created, ...prev]);
        navigate(`/chat/${targetSessionId}`, { replace: true });
      }

      const formData = new FormData();
      formData.append("audio", audioBlob, filename);
      formData.append("language", language);

      const { data } = await api.post(
        `/api/chat/sessions/${targetSessionId}/voice`,
        formData,
        {
          headers: { "Content-Type": "multipart/form-data" },
          timeout: 90000,
        }
      );

      setMessages((prev) => [...prev, data.user_message, data.assistant_message]);
      setActiveTitle(data.session.title);
      setSessions((prev) => {
        const others = prev.filter((s) => s.id !== data.session.id);
        return [data.session, ...others];
      });

      if (data.assistant_message.has_audio) {
        // Play directly on the unlocked shared Audio element.
        playMessageAudio(data.assistant_message.id);
      }
    } catch (err) {
      setError(getApiErrorMessage(err, t.errProcessVoice));
    } finally {
      setSending(false);
    }
  };

  // Keep voice language synced when switching the header language toggle.
  useEffect(() => {
    if (language === "en" || language === "hi" || language === "mr") {
      setLanguage(uiLang);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [uiLang]);

  const player = {
    activeMessageId,
    loadingMessageId: loadingAudioId,
    errorMessageId: errorAudioId,
    isPlaying,
    currentTime,
    duration,
    onToggle: handleTogglePlay,
  };

  return (
    <div className="chat-layout">
      <Sidebar
        sessions={sessions}
        activeSessionId={sessionId}
        onSelectSession={handleSelectSession}
        onNewChat={handleNewChat}
        onDeleteSession={handleDeleteSession}
        user={user}
        onLogout={logout}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />

      <main className="chat-main">
        <header className="chat-topbar">
          <div className="chat-topbar-left">
            <button
              type="button"
              className="btn btn-outline mobile-menu-btn"
              onClick={() => setSidebarOpen(true)}
              aria-label={t.menu}
            >
              {t.menu}
            </button>
            <h2 className="chat-topbar-title">
              {activeTitle && activeTitle !== "New voice chat"
                ? activeTitle
                : t.newVoiceChat}
            </h2>
          </div>
          <LanguageSwitcher />
        </header>

        {error && (
          <div className="chat-banner">
            <div className="alert-error">{error}</div>
          </div>
        )}

        <ChatWindow
          messages={messages}
          loadingMessages={loadingMessages}
          sending={sending}
          player={player}
        />

        <VoiceControls
          onSendAudio={handleSendAudio}
          disabled={sending || loadingMessages}
          language={language}
          onLanguageChange={setLanguage}
          onError={(msg) => setError(msg)}
        />
      </main>
    </div>
  );
}
