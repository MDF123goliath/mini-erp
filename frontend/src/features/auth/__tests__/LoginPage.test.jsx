import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { setLanguage } from "../../../i18n/index.js";
import LoginPage from "../LoginPage.jsx";

const login = vi.fn();
const loginStatus = vi.fn();

vi.mock("../AuthContext.jsx", () => ({ useAuth: () => ({ isAuthenticated: false, login }) }));
vi.mock("../../../api/auth.js", () => ({
  authApi: { loginStatus: (...args) => loginStatus(...args) },
}));

const wrong = (attemptsLeft = 2) =>
  Promise.reject({ response: { status: 401, data: { attempts_left: attemptsLeft } } });

async function attempt(password = "mauvais") {
  await userEvent.type(screen.getByLabelText("Identifiant"), "awa");
  await userEvent.type(screen.getByLabelText("Mot de passe"), password);
  await userEvent.click(screen.getByRole("button", { name: "Se connecter" }));
}

function mountLogin() {
  return render(
    <MemoryRouter>
      <LoginPage />
    </MemoryRouter>,
  );
}

beforeEach(() => {
  localStorage.clear();
  setLanguage("fr");
  login.mockReset();
  loginStatus.mockReset();
  loginStatus.mockResolvedValue({ locked: false, remaining_seconds: 0, attempts_left: 3 });
  mountLogin();
});

describe("page de connexion", () => {
  it("indique les essais restants après un échec", async () => {
    login.mockImplementation(() => wrong(2));
    await attempt();
    expect(await screen.findByRole("alert")).toHaveTextContent("Il reste 2 tentatives avant le blocage.");
  });

  it("bloque la page au troisième échec et ne contacte plus le serveur", async () => {
    login
      .mockImplementationOnce(() => wrong(2))
      .mockImplementationOnce(() => wrong(1))
      .mockRejectedValueOnce({ response: { status: 429, data: { retry_after: 900 } } });

    for (let i = 0; i < 3; i += 1) {
      if (i > 0) await userEvent.clear(screen.getByLabelText("Identifiant"));
      await attempt();
      await waitFor(() => expect(login).toHaveBeenCalledTimes(i + 1));
    }

    expect(await screen.findByText("Connexion bloquée")).toBeInTheDocument();
    expect(screen.getByText(/Réessayez dans 15:00|Réessayez dans 14:59/)).toBeInTheDocument();
    expect(screen.queryByLabelText("Mot de passe")).not.toBeInTheDocument();
    expect(login).toHaveBeenCalledTimes(3);
  });

  it("reste bloquée quand on recharge la page (même après vidage du cache)", async () => {
    loginStatus.mockResolvedValue({ locked: true, remaining_seconds: 60, attempts_left: 0 });
    document.body.innerHTML = "";
    mountLogin();

    expect(await screen.findByText("Connexion bloquée")).toBeInTheDocument();
    expect(screen.getByText(/Réessayez dans (1:00|0:59)/)).toBeInTheDocument();
  });

  it("bloque aussi quand le serveur répond 429", async () => {
    login.mockRejectedValue({ response: { status: 429, headers: { "retry-after": "120" } } });
    await attempt();
    expect(await screen.findByText("Connexion bloquée")).toBeInTheDocument();
    expect(screen.getByText(/Réessayez dans (2:00|1:59)/)).toBeInTheDocument();
  });

  it("ne compte pas une panne du serveur comme un essai", async () => {
    login.mockRejectedValue({});
    await attempt();
    expect(await screen.findByRole("alert")).toHaveTextContent("Le serveur ne répond pas");
    expect(screen.queryByText("Connexion bloquée")).not.toBeInTheDocument();
  });

  it("repart de zéro après une connexion réussie", async () => {
    login.mockImplementationOnce(() => wrong(2)).mockResolvedValueOnce({});
    await attempt();
    await screen.findByRole("alert");
    await userEvent.type(screen.getByLabelText("Mot de passe"), "bon");
    await userEvent.click(screen.getByRole("button", { name: "Se connecter" }));
    await waitFor(() => expect(login).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(screen.queryByRole("alert")).not.toBeInTheDocument());
  });
});