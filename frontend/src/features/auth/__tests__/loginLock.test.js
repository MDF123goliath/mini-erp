import { beforeEach, describe, expect, it } from "vitest";

import {
  formatCountdown,
  getLoginLock,
  LOCK_DURATION_MS,
  lockLogin,
  recordLoginFailure,
  resetLoginLock,
} from "../loginLock.js";

const T0 = 1_700_000_000_000;

beforeEach(() => localStorage.clear());

describe("blocage de la connexion", () => {
  it("compte les essais restants sans bloquer avant le troisième échec", () => {
    expect(getLoginLock(T0)).toEqual({ locked: false, remainingMs: 0, attemptsLeft: 3 });
    expect(recordLoginFailure(T0).attemptsLeft).toBe(2);
    expect(recordLoginFailure(T0).attemptsLeft).toBe(1);
    expect(getLoginLock(T0).locked).toBe(false);
  });

  it("bloque au troisième échec, pour la durée prévue", () => {
    recordLoginFailure(T0);
    recordLoginFailure(T0);
    const state = recordLoginFailure(T0);
    expect(state.locked).toBe(true);
    expect(state.remainingMs).toBe(LOCK_DURATION_MS);
    expect(getLoginLock(T0 + 60_000).remainingMs).toBe(LOCK_DURATION_MS - 60_000);
  });

  it("reste bloqué après un rechargement (l'état est dans localStorage)", () => {
    lockLogin(undefined, T0);
    expect(getLoginLock(T0 + 1000).locked).toBe(true);
  });

  it("ne prolonge pas le blocage par de nouveaux échecs", () => {
    lockLogin(undefined, T0);
    recordLoginFailure(T0 + 1000);
    expect(getLoginLock(T0 + 1000).remainingMs).toBe(LOCK_DURATION_MS - 1000);
  });

  it("se débloque à la fin du délai et redonne trois essais", () => {
    lockLogin(undefined, T0);
    const state = getLoginLock(T0 + LOCK_DURATION_MS);
    expect(state).toEqual({ locked: false, remainingMs: 0, attemptsLeft: 3 });
  });

  it("respecte la durée imposée par le serveur", () => {
    expect(lockLogin(120_000, T0).remainingMs).toBe(120_000);
  });

  it("repart de zéro après une connexion réussie", () => {
    recordLoginFailure(T0);
    resetLoginLock();
    expect(getLoginLock(T0).attemptsLeft).toBe(3);
  });

  it("résiste à un stockage corrompu", () => {
    localStorage.setItem("miniErp.loginLock", "pas du json");
    expect(getLoginLock(T0).locked).toBe(false);
  });

  it("formate le compte à rebours", () => {
    expect(formatCountdown(14 * 60_000 + 5_000)).toBe("14:05");
    expect(formatCountdown(900)).toBe("0:01");
  });
});
