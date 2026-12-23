import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api, { getApiErrorMessage } from "../api/axios";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";
import LanguageSwitcher from "../components/LanguageSwitcher";

export default function Login() {
  const { login, demoLogin } = useAuth();
  const { t } = useLanguage();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [demoInfo, setDemoInfo] = useState({ enabled: false, email: null });

  useEffect(() => {
    let active = true;
    api
      .get("/api/auth/demo-status")
      .then(({ data }) => {
        if (active && data?.enabled) {
          setDemoInfo({ enabled: true, email: data.email || null });
        }
      })
      .catch(() => {
        // Keep demo button hidden if backend is unreachable or disabled.
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      navigate("/", { replace: true });
    } catch (err) {
      setError(getApiErrorMessage(err, t.errSignIn));
    } finally {
      setSubmitting(false);
    }
  };

  const handleDemoLogin = async () => {
    setError("");
    setSubmitting(true);
    try {
      await demoLogin();
      navigate("/", { replace: true });
    } catch (err) {
      setError(getApiErrorMessage(err, t.errDemoLogin));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-shell">
      <div className="auth-card">
        <div className="auth-header-row">
          <h1 className="auth-brand">{t.brand}</h1>
          <LanguageSwitcher />
        </div>
        <p className="auth-subtitle">{t.loginSubtitle}</p>

        <form className="auth-form" onSubmit={handleSubmit}>
          {error && <div className="alert-error">{error}</div>}

          <div className="field">
            <label htmlFor="login-email">{t.email}</label>
            <input
              id="login-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder={t.emailPlaceholder}
            />
          </div>

          <div className="field">
            <label htmlFor="login-password">{t.password}</label>
            <input
              id="login-password"
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={t.passwordPlaceholder}
            />
          </div>

          <button
            type="submit"
            className="btn btn-primary auth-submit"
            disabled={submitting}
          >
            {submitting ? t.signingIn : t.signIn}
          </button>
        </form>

        {demoInfo.enabled && (
          <div className="auth-demo">
            <div className="auth-divider">
              <span>{t.orPreview}</span>
            </div>
            <button
              type="button"
              className="btn btn-outline auth-submit"
              disabled={submitting}
              onClick={handleDemoLogin}
            >
              {t.demoButton}
            </button>
            {demoInfo.email && (
              <p className="auth-demo-note">{t.demoNote(demoInfo.email)}</p>
            )}
          </div>
        )}

        <p className="auth-footer">
          {t.noAccount} <Link to="/register">{t.createOne}</Link>
        </p>
      </div>
    </div>
  );
}
