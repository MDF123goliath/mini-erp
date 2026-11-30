import { useEffect, useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { authApi } from "../../api/auth.js";
import LanguageSwitch from "../../components/LanguageSwitch.jsx";
import { t } from "../../i18n/index.js";
import { useAuth } from "./AuthContext.jsx";

const SHELVES = [
  ["Articles", "livraisons, stock, fournisseurs"],
  ["Ventes", "réservations, factures, paiements"],
  ["Personnel", "présences, congés, primes"],
  ["Configuration", "rôles, horaires, règles de primes"],
];

function formatCountdown(totalSeconds) {
  const s = Math.max(0, Math.ceil(totalSeconds));
  const min = Math.floor(s / 60);
  const sec = String(s % 60).padStart(2, "0");
  return `${min}:${sec}`;
}

function errorMessage(error, attemptsLeft) {
  const status = error.response?.status;
  if (status === 429) return t("Trop de tentatives. Réessayez dans une minute.");
  if (status === 401) {
    const base = t("Identifiant ou mot de passe incorrect, ou compte désactivé.");
    return attemptsLeft > 0
      ? `${base} ${t(attemptsLeft > 1 ? "Il reste {n} tentatives avant le blocage." : "Il reste {n} tentative avant le blocage.", { n: attemptsLeft })}`
      : base;
  }
  if (!error.response) return t("Le serveur ne répond pas. Vérifiez qu'il est démarré.");
  return t("La connexion a échoué. Réessayez.");
}

export default function LoginPage() {
  const { isAuthenticated, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [remainingSeconds, setRemainingSeconds] = useState(0);

  const locked = remainingSeconds > 0;

  // Vérifie auprès du serveur si cette IP est déjà bloquée (insensible au vidage du cache).
  useEffect(() => {
    let cancelled = false;
    authApi
      .loginStatus()
      .then((data) => {
        if (!cancelled && data?.locked) {
          setRemainingSeconds(data.remaining_seconds ?? 0);
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  // Compte à rebours local synchronisé sur le temps renvoyé par le serveur.
  useEffect(() => {
    if (!locked) return undefined;
    const timer = setInterval(() => {
      setRemainingSeconds((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);
    return () => clearInterval(timer);
  }, [locked]);

  const destination = location.state?.from?.pathname || "/";
  if (isAuthenticated) return <Navigate to={destination} replace />;

  async function handleSubmit(event) {
    event.preventDefault();
    if (locked) return;
    setError("");
    setSubmitting(true);
    try {
      await login(username.trim(), password);
      setRemainingSeconds(0);
      navigate(destination, { replace: true });
    } catch (err) {
      const status = err.response?.status;
      const data = err.response?.data ?? {};
      setPassword("");

      if (status === 429) {
        const retryHeader = Number(err.response?.headers?.["retry-after"]);
        const seconds = Number(data.retry_after) || (retryHeader > 0 ? retryHeader : 15 * 60);
        setRemainingSeconds(seconds);
        setError("");
      } else {
        setError(errorMessage(err, data.attempts_left));
      }
      setSubmitting(false);
    }
  }

  return (
    <main className="login">
      <LanguageSwitch className="lang-switch--floating" />
      <section className="login__intro">
        <h1 className="login__brand">Mini&#8209;ERP</h1>
        <p className="login__lead">
          {t("Le stock, les ventes et le personnel de l'entreprise au même endroit.")}
        </p>
        <ul className="shelves" aria-label={t("Modules disponibles")}>
          {SHELVES.map(([name, detail]) => (
            <li key={name}>
              <strong>{t(name)}</strong>
              <span>{t(detail)}</span>
            </li>
          ))}
        </ul>
      </section>

      {locked ? (
        <section className="slip slip--locked" role="alert">
          <h2 className="slip__title">{t("Connexion bloquée")}</h2>
          <p>{t("Trop de tentatives de connexion ont échoué. Par sécurité, la connexion est bloquée sur cet ordinateur.")}</p>
          <p className="lock__timer">
            {t("Réessayez dans {time}.", { time: formatCountdown(remainingSeconds) })}
          </p>
        </section>
      ) : (
        <form className="slip" onSubmit={handleSubmit} noValidate>
          <h2 className="slip__title">{t("Connexion")}</h2>

          <label className="field">
            <span>{t("Identifiant")}</span>
            <input
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoComplete="username"
              autoFocus
              required
            />
          </label>

          <label className="field">
            <span>{t("Mot de passe")}</span>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              required
            />
          </label>

          {error && (
            <p className="alert" role="alert">
              {error}
            </p>
          )}

          <button
            className="button"
            type="submit"
            disabled={submitting || !username || !password}
          >
            {submitting ? t("Connexion en cours…") : t("Se connecter")}
          </button>
        </form>
      )}
    </main>
  );
}