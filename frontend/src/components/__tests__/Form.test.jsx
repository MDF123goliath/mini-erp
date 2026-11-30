import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import Form from "../Form.jsx";

const fields = [
  { name: "name", label: "Nom", required: true },
  { name: "price", label: "Prix", type: "number", step: "0.01" },
  { name: "stock", label: "Seuil", type: "number", numeric: true },
  { name: "category", label: "Catégorie", type: "select", numeric: true, nullable: true, emptyLabel: "Aucune",
    options: [{ value: 3, label: "Papeterie" }, { value: 4, label: "Bureau" }] },
  { name: "note", label: "Note", type: "textarea" },
  { name: "active", label: "Actif", type: "checkbox" },
];

describe("Form", () => {
  it("affiche chaque champ selon son type avec les valeurs initiales", () => {
    render(
      <Form
        fields={fields}
        initialValues={{ name: "Stylo", price: "1.50", category: 4, active: true, note: null }}
        onSubmit={vi.fn()}
      />,
    );
    expect(screen.getByLabelText("Nom")).toHaveValue("Stylo");
    expect(screen.getByLabelText("Prix")).toHaveValue(1.5);
    expect(screen.getByLabelText("Catégorie")).toHaveValue("4");
    expect(screen.getByLabelText("Note")).toHaveValue("");
    expect(screen.getByLabelText("Actif")).toBeChecked();
    expect(screen.getByRole("option", { name: "Aucune" })).toBeInTheDocument();
  });

  it("convertit les valeurs : nombre, vide -> null, case à cocher", async () => {
    const onSubmit = vi.fn().mockResolvedValue();
    render(<Form fields={fields} initialValues={{ name: "Stylo", price: "1.5" }} onSubmit={onSubmit} />);

    await userEvent.type(screen.getByLabelText("Seuil"), "7");
    await userEvent.click(screen.getByText("Enregistrer"));

    expect(onSubmit).toHaveBeenCalledTimes(1);
    expect(onSubmit.mock.calls[0][0]).toEqual({
      name: "Stylo", price: "1.5", stock: 7, category: null, note: "", active: false,
    });
  });

  it("envoie l'identifiant choisi comme nombre", async () => {
    const onSubmit = vi.fn().mockResolvedValue();
    render(<Form fields={fields} initialValues={{ name: "X" }} onSubmit={onSubmit} />);

    await userEvent.selectOptions(screen.getByLabelText("Catégorie"), "Bureau");
    await userEvent.click(screen.getByText("Enregistrer"));

    expect(onSubmit.mock.calls[0][0].category).toBe(4);
  });

  it("n'affiche et n'envoie que les champs visibles (showIf)", async () => {
    const onSubmit = vi.fn().mockResolvedValue();
    const conditional = [
      { name: "type", label: "Type", type: "select", options: [{ value: "a", label: "A" }, { value: "b", label: "B" }] },
      { name: "end", label: "Fin", type: "date", showIf: (v) => v.type === "b" },
    ];
    render(<Form fields={conditional} initialValues={{ type: "a" }} onSubmit={onSubmit} />);

    expect(screen.queryByLabelText("Fin")).not.toBeInTheDocument();
    await userEvent.click(screen.getByText("Enregistrer"));
    expect(onSubmit.mock.calls[0][0]).toEqual({ type: "a" });

    await userEvent.selectOptions(screen.getByLabelText("Type"), "B");
    expect(screen.getByLabelText("Fin")).toBeInTheDocument();
  });

  it("affiche les erreurs de l'API sans fermer le formulaire", async () => {
    const error = { response: { status: 400, data: { name: ["Cette valeur existe déjà."] } } };
    render(<Form fields={[{ name: "name", label: "Nom" }]} onSubmit={vi.fn().mockRejectedValue(error)} />);

    await userEvent.click(screen.getByText("Enregistrer"));

    expect(await screen.findByRole("alert")).toHaveTextContent("Nom : Cette valeur existe déjà.");
    expect(screen.getByText("Enregistrer")).toBeEnabled(); // on peut corriger et renvoyer
  });

  it("désactive le bouton pendant l'enregistrement", async () => {
    let finish;
    const onSubmit = vi.fn(() => new Promise((resolve) => { finish = resolve; }));
    render(<Form fields={[{ name: "name", label: "Nom" }]} onSubmit={onSubmit} />);

    await userEvent.click(screen.getByText("Enregistrer"));
    expect(screen.getByText("Enregistrement…")).toBeDisabled();
    finish();
    expect(await screen.findByText("Enregistrer")).toBeEnabled();
  });

  it("demande confirmation avant d'envoyer quand confirmBeforeSubmit répond", async () => {
    const onSubmit = vi.fn().mockResolvedValue();
    const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    render(
      <Form
        fields={[{ name: "name", label: "Nom" }]}
        initialValues={{ name: "Paul" }}
        confirmBeforeSubmit={(v) => `Renvoyer ${v.name} ?`}
        onSubmit={onSubmit}
      />,
    );

    await userEvent.click(screen.getByText("Enregistrer"));
    expect(confirm).toHaveBeenCalledWith("Renvoyer Paul ?");
    expect(onSubmit).not.toHaveBeenCalled();

    await userEvent.click(screen.getByText("Enregistrer"));
    expect(onSubmit).toHaveBeenCalledTimes(1);
    confirm.mockRestore();
  });

  it("passe en lecture seule : champs bloqués, pas d'envoi, bouton Fermer", () => {
    const onCancel = vi.fn();
    render(<Form fields={fields} initialValues={{ name: "Stylo" }} readOnly onSubmit={vi.fn()} onCancel={onCancel} />);

    expect(screen.getByLabelText("Nom")).toBeDisabled();
    expect(screen.getByLabelText("Actif")).toBeDisabled();
    expect(screen.queryByText("Enregistrer")).not.toBeInTheDocument();
    expect(screen.getByText("Fermer")).toBeInTheDocument();
  });

  it("accepte un champ personnalisé, du contenu libre et un pied de formulaire", async () => {
    const onSubmit = vi.fn().mockResolvedValue();
    const custom = [
      {
        name: "tags", type: "custom", emptyValue: [],
        render: ({ value, onChange }) => (
          <button type="button" onClick={() => onChange([...value, "x"])}>Ajouter un tag</button>
        ),
      },
    ];
    render(
      <Form
        fields={custom}
        onSubmit={onSubmit}
        onCancel={vi.fn()}
        submitLabel="Valider"
        footer={({ values }) => <span>{values.tags.length} tag(s)</span>}
      >
        {(values) => <p>Résumé : {values.tags.length}</p>}
      </Form>,
    );

    await userEvent.click(screen.getByText("Ajouter un tag"));
    expect(screen.getByText("Résumé : 1")).toBeInTheDocument();
    expect(screen.getByText("1 tag(s)")).toBeInTheDocument();
    await userEvent.click(screen.getByText("Valider"));
    expect(onSubmit.mock.calls[0][0]).toEqual({ tags: ["x"] });
  });

  it("peut bloquer l'envoi (canSubmit)", () => {
    render(
      <Form fields={[{ name: "q", label: "Qté" }]} initialValues={{ q: "" }} canSubmit={(v) => v.q !== ""} onSubmit={vi.fn()} />,
    );
    expect(screen.getByText("Enregistrer")).toBeDisabled();
  });
});

describe("Form : libellés et styles dynamiques", () => {
  it("adapte libellé, aide, champs et bouton aux valeurs saisies", async () => {
    const dynamic = [
      { name: "type", label: "Type", type: "select", emptyLabel: false,
        options: [{ value: "warning", label: "Avertissement" }, { value: "dismissal", label: "Renvoi" }] },
      { name: "start", label: (v) => (v.type === "dismissal" ? "Date d'effet" : "Début"), type: "date",
        hint: (v) => (v.type === "dismissal" ? "Définitif." : undefined) },
    ];
    render(
      <Form
        fields={dynamic}
        initialValues={{ type: "warning" }}
        submitVariant={(v) => (v.type === "dismissal" ? "danger" : "primary")}
        intro={(v) => <p>Type choisi : {v.type}</p>}
        onSubmit={vi.fn()}
      />,
    );

    expect(screen.getByLabelText("Début")).toBeInTheDocument();
    expect(screen.getByText("Enregistrer")).toHaveClass("btn--primary");

    await userEvent.selectOptions(screen.getByLabelText("Type"), "Renvoi");

    expect(screen.getByLabelText(/Date d'effet/)).toBeInTheDocument();
    expect(screen.getByText("Définitif.")).toBeInTheDocument();
    expect(screen.getByText("Enregistrer")).toHaveClass("btn--danger");
    expect(screen.getByText("Type choisi : dismissal")).toBeInTheDocument();
  });
});
