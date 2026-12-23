import { useLanguage } from "../context/LanguageContext";

export default function Sidebar({
  sessions,
  activeSessionId,
  onSelectSession,
  onNewChat,
  onDeleteSession,
  user,
  onLogout,
  isOpen,
  onClose,
}) {
  const { t } = useLanguage();

  return (
    <>
      {isOpen && <div className="sidebar-backdrop" onClick={onClose} />}
      <aside className={`sidebar ${isOpen ? "open" : ""}`}>
        <div className="sidebar-header">
          <h1 className="sidebar-brand">{t.brand}</h1>
          <button
            type="button"
            className="btn btn-outline sidebar-new-btn"
            onClick={() => {
              onNewChat();
              onClose();
            }}
          >
            {t.newChat}
          </button>
        </div>

        <nav className="sidebar-list" aria-label={t.recentChats}>
          <div className="sidebar-section-label">{t.recentChats}</div>
          {sessions.length === 0 ? (
            <div className="sidebar-empty">{t.noConversations}</div>
          ) : (
            sessions.map((session) => {
              const isActive = Number(activeSessionId) === session.id;
              return (
                <div
                  key={session.id}
                  className={`session-item ${isActive ? "active" : ""}`}
                  role="button"
                  tabIndex={0}
                  onClick={() => {
                    onSelectSession(session.id);
                    onClose();
                  }}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      onSelectSession(session.id);
                      onClose();
                    }
                  }}
                >
                  <span className="session-title" title={session.title}>
                    {session.title}
                  </span>
                  <button
                    type="button"
                    className="session-delete"
                    aria-label={`${t.deleteTitle}: ${session.title}`}
                    title={t.deleteTitle}
                    onClick={(e) => {
                      e.stopPropagation();
                      onDeleteSession(session.id);
                    }}
                  >
                    {t.deleteLabel}
                  </button>
                </div>
              );
            })
          )}
        </nav>

        <div className="sidebar-footer">
          <div className="sidebar-user">
            <div className="sidebar-user-name" title={user?.name}>
              {user?.name}
              {user?.is_superuser ? ` ${t.superuserTag}` : ""}
            </div>
            <div className="sidebar-user-email" title={user?.email}>
              {user?.email}
            </div>
          </div>
          <button
            type="button"
            className="btn btn-outline logout-btn"
            onClick={onLogout}
          >
            {t.logout}
          </button>
        </div>
      </aside>
    </>
  );
}
