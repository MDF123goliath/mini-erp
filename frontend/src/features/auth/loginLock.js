// Blocage de la connexion après des échecs répétés, pour l'ordinateur (le navigateur) concerné.
//
// L'état est gardé dans localStorage : recharger la page, fermer l'onglet ou en ouvrir un
// autre ne débloque pas. Seuls les identifiants refusés (401) comptent ; un serveur éteint
// ou une erreur technique ne consomme pas d'essai. Une réponse 429 du serveur bloque aussi.
//
// Attention : ce blocage protège l'utilisateur honnête et décourage les essais à la main,
// mais quelqu'un qui vide le stockage du navigateur ou appelle l'API directement le contourne.
// La vraie protection est le blocage côté serveur (voir le message de LoginPage pour le 429).

export const MAX_ATTEMPTS = 3;
export const LOCK_DURATION_MS = 15 * 60 * 1000;
const STORAGE_KEY = "miniErp.loginLock";

function read() {
  try {
    const raw = JSON.parse(localStorage.getItem(STORAGE_KEY));
    return {
      failures: Number(raw?.failures) || 0,
      lockedUntil: Number(raw?.lockedUntil) || 0,
    };
  } catch {
    return { failures: 0, lockedUntil: 0 };
  }
}

function write(state) {
  try {
    if (state.failures === 0 && state.lockedUntil === 0) localStorage.removeItem(STORAGE_KEY);
    else localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    // stockage indisponible : le blocage ne vaut alors que pour la page ouverte
  }
}

/** État actuel : { locked, remainingMs, attemptsLeft }. Un blocage terminé remet les essais à zéro. */
export function getLoginLock(now = Date.now()) {
  let state = read();
  if (state.lockedUntil && state.lockedUntil <= now) {
    state = { failures: 0, lockedUntil: 0 };
    write(state);
  }
  const locked = state.lockedUntil > now;
  return {
    locked,
    remainingMs: locked ? state.lockedUntil - now : 0,
    attemptsLeft: Math.max(MAX_ATTEMPTS - state.failures, 0),
  };
}

/** À appeler quand le serveur refuse les identifiants. Renvoie l'état après cet échec. */
export function recordLoginFailure(now = Date.now()) {
  const current = getLoginLock(now);
  if (current.locked) return current;
  const failures = read().failures + 1;
  write({ failures, lockedUntil: failures >= MAX_ATTEMPTS ? now + LOCK_DURATION_MS : 0 });
  return getLoginLock(now);
}

/** Blocage imposé par le serveur (429) : durée en millisecondes, 15 minutes par défaut. */
export function lockLogin(durationMs = LOCK_DURATION_MS, now = Date.now()) {
  write({ failures: MAX_ATTEMPTS, lockedUntil: now + Math.max(durationMs, 1000) });
  return getLoginLock(now);
}

/** Connexion réussie : on repart de zéro. */
export function resetLoginLock() {
  write({ failures: 0, lockedUntil: 0 });
}

export const LOCK_STORAGE_KEY = STORAGE_KEY;

/** 14:05 pour 14 minutes et 5 secondes. */
export function formatCountdown(ms) {
  const total = Math.ceil(ms / 1000);
  const minutes = Math.floor(total / 60);
  const seconds = String(total % 60).padStart(2, "0");
  return `${minutes}:${seconds}`;
}
