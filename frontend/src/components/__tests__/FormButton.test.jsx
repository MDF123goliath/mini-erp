import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import FormButton from "../FormButton.jsx";

const fields = [{ name: "name", label: "Nom", required: true }];

describe("FormButton", () => {
  it("n'affiche le formulaire qu'après un clic sur le bouton", async () => {
    render(<FormButton label="Nouveau client" fields={fields} onSubmit={vi.fn()} />);

    expect(screen.queryByLabelText("Nom")).not.toBeInTheDocument();
    await userEvent.click(screen.getByText("Nouveau client"));

    expect(screen.getByRole("dialog", { hidden: true })).toHaveAttribute("aria-label", "Nouveau client");
    expect(screen.getByLabelText("Nom")).toBeInTheDocument();
  });

  it("enregistre, ferme la fenêtre puis appelle onSaved avec le résultat", async () => {
    const onSubmit = vi.fn().mockResolvedValue({ id: 9 });
    const onSaved = vi.fn();
    render(<FormButton label="Ajouter" fields={fields} onSubmit={onSubmit} onSaved={onSaved} />);

    await userEvent.click(screen.getByText("Ajouter"));
    await userEvent.type(screen.getByLabelText("Nom"), "Paul");
    await userEvent.click(screen.getByText("Enregistrer"));

    expect(onSubmit).toHaveBeenCalledWith({ name: "Paul" }, { name: "Paul" });
    expect(onSaved).toHaveBeenCalledWith({ id: 9 });
    expect(screen.queryByLabelText("Nom")).not.toBeInTheDocument();
  });

  it("reste ouverte et affiche l'erreur quand l'API refuse", async () => {
    const error = { response: { status: 400, data: { detail: "Doublon." } } };
    const onSaved = vi.fn();
    render(<FormButton label="Ajouter" fields={fields} onSubmit={vi.fn().mockRejectedValue(error)} onSaved={onSaved} />);

    await userEvent.click(screen.getByText("Ajouter"));
    await userEvent.type(screen.getByLabelText("Nom"), "Paul");
    await userEvent.click(screen.getByText("Enregistrer"));

    expect(await screen.findByRole("alert")).toHaveTextContent("Doublon.");
    expect(screen.getByLabelText("Nom")).toBeInTheDocument();
    expect(onSaved).not.toHaveBeenCalled();
  });

  it("repart d'un formulaire neuf à chaque ouverture", async () => {
    render(<FormButton label="Ouvrir" fields={fields} initialValues={{ name: "Initial" }} onSubmit={vi.fn()} />);

    await userEvent.click(screen.getByText("Ouvrir"));
    await userEvent.clear(screen.getByLabelText("Nom"));
    await userEvent.type(screen.getByLabelText("Nom"), "Modifié");
    await userEvent.click(screen.getByText("Annuler"));
    expect(screen.queryByLabelText("Nom")).not.toBeInTheDocument();

    await userEvent.click(screen.getByText("Ouvrir"));
    expect(screen.getByLabelText("Nom")).toHaveValue("Initial");
  });

  it("sert aussi de bouton « Modifier » dans une ligne (variante lien)", async () => {
    render(
      <FormButton variant="link" label="Modifier" title="Modifier Paul" fields={fields} initialValues={{ name: "Paul" }} onSubmit={vi.fn()} />,
    );
    expect(screen.getByText("Modifier")).toHaveClass("link-button");
    await userEvent.click(screen.getByText("Modifier"));
    expect(screen.getByRole("dialog", { hidden: true })).toHaveAttribute("aria-label", "Modifier Paul");
  });

  it("le pied de formulaire peut fermer la fenêtre", async () => {
    render(
      <FormButton label="Ouvrir" fields={fields} onSubmit={vi.fn()} footer={({ close }) => <button onClick={close}>Fermer ici</button>} />,
    );
    await userEvent.click(screen.getByText("Ouvrir"));
    await userEvent.click(screen.getByText("Fermer ici"));
    expect(screen.queryByLabelText("Nom")).not.toBeInTheDocument();
  });
});
