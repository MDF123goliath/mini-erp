import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import ActionButton from "../ActionButton.jsx";

describe("ActionButton", () => {
  afterEach(() => vi.restoreAllMocks());

  it("exécute l'action puis appelle onDone", async () => {
    const onAction = vi.fn().mockResolvedValue("ok");
    const onDone = vi.fn();
    render(<ActionButton onAction={onAction} onDone={onDone}>Approuver</ActionButton>);

    await userEvent.click(screen.getByText("Approuver"));

    expect(onAction).toHaveBeenCalledTimes(1);
    expect(onDone).toHaveBeenCalledWith("ok");
  });

  it("n'exécute rien si la confirmation est refusée", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(false);
    const onAction = vi.fn();
    render(<ActionButton confirm="Supprimer ?" onAction={onAction}>Supprimer</ActionButton>);

    await userEvent.click(screen.getByText("Supprimer"));

    expect(window.confirm).toHaveBeenCalledWith("Supprimer ?");
    expect(onAction).not.toHaveBeenCalled();
  });

  it("exécute l'action si la confirmation est acceptée", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const onAction = vi.fn().mockResolvedValue();
    render(<ActionButton confirm="Supprimer ?" onAction={onAction}>Supprimer</ActionButton>);

    await userEvent.click(screen.getByText("Supprimer"));

    expect(onAction).toHaveBeenCalledTimes(1);
  });

  it("transmet le message d'erreur de l'API à onError", async () => {
    const error = { response: { status: 409, data: { detail: "Suppression impossible." } } };
    const onError = vi.fn();
    render(<ActionButton onAction={vi.fn().mockRejectedValue(error)} onError={onError} onDone={vi.fn()}>Supprimer</ActionButton>);

    await userEvent.click(screen.getByText("Supprimer"));

    expect(onError).toHaveBeenLastCalledWith("Suppression impossible.");
  });

  it("est désactivé pendant l'action", async () => {
    let finish;
    const onAction = vi.fn(() => new Promise((resolve) => { finish = resolve; }));
    render(<ActionButton onAction={onAction}>Réceptionner</ActionButton>);

    await userEvent.click(screen.getByText("Réceptionner"));
    expect(screen.getByText("Réceptionner")).toBeDisabled();
    finish();
    expect(await screen.findByText("Réceptionner")).toBeEnabled();
  });
});
