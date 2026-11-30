import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { api, override, permissions, resetApi } from "./mockApi.js";

export { api, userEvent, screen, waitFor, within };

/** Prépare l'API simulée (réponses spécifiques, droits { write, delete }) puis affiche la page. */
export function setup(ui, overrides = {}, rights = {}) {
  resetApi();
  Object.assign(permissions, { write: true, delete: true }, rights);
  for (const [url, data] of Object.entries(overrides)) override(url, data);
  return render(ui);
}

/** Boîte de dialogue la plus récente (la plus haute quand elles sont imbriquées). */
export const dialog = () => {
  const all = screen.getAllByRole("dialog", { hidden: true });
  return within(all[all.length - 1]);
};

/** Ligne de tableau contenant ce texte. */
export const rowOf = async (text) => (await screen.findByText(text)).closest("tr");

/** Dernier appel d'écriture : calls("post") -> [url, corps] */
export const lastCall = (method) => api[method].mock.calls.at(-1);

/** Répond « oui » ou « non » aux fenêtres de confirmation du navigateur. */
export const confirmWith = (answer) => vi.spyOn(window, "confirm").mockReturnValue(answer);

export const today = () => new Date().toISOString().slice(0, 10);
