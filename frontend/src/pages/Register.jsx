import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getApiErrorMessage } from "../api/axios";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";
import LanguageSwitcher from "../components/LanguageSwitcher";

export default function Register() {
  const { register } = useAuth();
  const { t } = useLanguage();
  const navigate = useNavigate();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");

    if (name.trim().length < 2) {
      setError(t.fullNamePlaceholder);
      return;
    }

    if (password.length < 8) {
      setError(t.passwordMinError);
      return;
    }

    if (password !== confirmPassword) {
      setError(t.passwordMismatchError);
      return;
    }

    setSubmitting(true);
    try {
      await register(name.trim(), email.trim(), password);
      navigate("/", { replace: true });
    } catch (err) {
      setError(getApiErrorMessage(err, t.errRegister));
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
        <p className="auth-subtitle">{t.registerSubtitle}</p>

        <form className="auth-form" onSubmit={handleSubmit}>
          {error && <div className="alert-error">{error}</div>}

          <div className="field">
            <label htmlFor="register-name">{t.fullName}</label>
            <input
              id="register-name"
              type="text"
              required
              minLength={2}
              autoComplete="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={t.fullNamePlaceholder}
            />
          </div>

          <div className="field">
            <label htmlFor="register-email">{t.email}</label>
            <input
              id="register-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder={t.emailPlaceholder}
            />
          </div>

          <div className="field">
            <label htmlFor="register-password">{t.password}</label>
            <input
              id="register-password"
              type="password"
              required
              minLength={8}
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={t.passwordMinPlaceholder}
            />
          </div>

          <div className="field">
            <label htmlFor="register-confirm-password">
              {t.confirmPassword}
            </label>
            <input
              id="register-confirm-password"
              type="password"
              required
              minLength={8}
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder={t.confirmPasswordPlaceholder}
            />
          </div>

          <button
            type="submit"
            className="btn btn-primary auth-submit"
            disabled={submitting}
          >
            {submitting ? t.creatingAccount : t.createAccount}
          </button>
        </form>

        <p className="auth-footer">
          {t.haveAccount} <Link to="/login">{t.signIn}</Link>
        </p>
      </div>
    </div>
  );
}
