import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import CrudPage from "../CrudPage.jsx";

const auth = vi.hoisted(() => ({ write: true, delete: true }));
vi.mock("../../features/auth/AuthContext.jsx", () => ({
  useAuth: () => ({ hasModule: (_module, action) => (action === "write" ? auth.write : auth.delete) }),
}));

const rows = [
  { id: 1, name: "Stylo", sku: "STY-1" },
  { id: 2, name: "Cahier", sku: "CAH-1" },
];

function makeApi(results = rows) {
  return {
    list: vi.fn().mockResolvedValue({ count: results.length, results }),
    create: vi.fn().mockResolvedValue({ id: 3 }),
    update: vi.fn().mockResolvedValue({}),
    remove: vi.fn().mockResolvedValue({}),
  };
}

const columns = [
  { key: "sku", header: "Référence" },
  { key: "name", header: "Nom" },
];
const fields = [{ name: "name", label: "Nom", required: true }];

function setup(props = {}, api = makeApi()) {
  render(
    <CrudPage
      api={api}
      module="inventory"
      columns={columns}
      filters={[{ name: "search", label: "Rechercher" }]}
      createForm={{ label: "Nouvel article", fields }}
      editForm={(row) => ({ title: `Modifier ${row.name}`, fields, initialValues: row })}
      deleteConfirm={(row) => `Supprimer ${row.name} ?`}
      {...props}
    />,
  );
  return api;
}

describe("CrudPage", () => {
  beforeEach(() => {
    auth.write = true;
    auth.delete = true;
  });
  afterEach(() => vi.restoreAllMocks());

  it("charge et affiche la liste", async () => {
    setup();
    expect(await screen.findByText("Stylo")).toBeInTheDocument();
    expect(screen.getByText("CAH-1")).toBeInTheDocument();
  });

  it("crée via le bouton de la barre d'outils puis recharge la liste", async () => {
    const api = setup();
    await screen.findByText("Stylo");

    await userEvent.click(screen.getByText("Nouvel article"));
    await userEvent.type(screen.getByLabelText("Nom"), "Règle");
    await userEvent.click(screen.getByText("Enregistrer"));

    await waitFor(() => expect(api.create).toHaveBeenCalledWith({ name: "Règle" }));
    await waitFor(() => expect(api.list.mock.calls.length).toBeGreaterThan(1));
  });

  it("modifie une ligne avec le formulaire prérempli", async () => {
    const api = setup();
    const row = (await screen.findByText("Cahier")).closest("tr");

    await userEvent.click(within(row).getByText("Modifier"));
    const input = screen.getByLabelText("Nom");
    expect(input).toHaveValue("Cahier");
    await userEvent.clear(input);
    await userEvent.type(input, "Cahier A5");
    await userEvent.click(screen.getByText("Enregistrer"));

    await waitFor(() => expect(api.update).toHaveBeenCalledWith(2, { name: "Cahier A5" }));
  });

  it("supprime après confirmation, et affiche l'erreur de l'API sinon", async () => {
    const api = makeApi();
    api.remove.mockRejectedValueOnce({ response: { status: 409, data: { detail: "Élément utilisé ailleurs." } } });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    setup({}, api);
    const row = (await screen.findByText("Stylo")).closest("tr");

    await userEvent.click(within(row).getByText("Supprimer"));
    expect(window.confirm).toHaveBeenCalledWith("Supprimer Stylo ?");
    expect(await screen.findByRole("alert")).toHaveTextContent("Élément utilisé ailleurs.");

    await userEvent.click(within(row).getByText("Supprimer"));
    await waitFor(() => expect(api.remove).toHaveBeenCalledTimes(2));
  });

  it("masque les boutons selon les droits du rôle", async () => {
    auth.write = false;
    auth.delete = false;
    setup();
    await screen.findByText("Stylo");
    expect(screen.queryByText("Nouvel article")).not.toBeInTheDocument();
    expect(screen.queryByText("Modifier")).not.toBeInTheDocument();
    expect(screen.queryByText("Supprimer")).not.toBeInTheDocument();
  });

  it("autorise l'écriture sans la suppression", async () => {
    auth.delete = false;
    setup();
    await screen.findByText("Stylo");
    expect(screen.getAllByText("Modifier")).toHaveLength(2);
    expect(screen.queryByText("Supprimer")).not.toBeInTheDocument();
  });

  it("s'adapte : sans formulaire ni suppression, c'est un simple tableau", async () => {
    setup({ createForm: undefined, editForm: undefined, deleteConfirm: undefined });
    await screen.findByText("Stylo");
    expect(screen.queryByText("Nouvel article")).not.toBeInTheDocument();
    expect(screen.queryByText("Modifier")).not.toBeInTheDocument();
    expect(screen.getAllByRole("columnheader")).toHaveLength(2); // pas de colonne d'actions
  });

  it("masque Modifier et Supprimer pour les lignes exclues", async () => {
    setup({ editable: (row) => row.id !== 1, deletable: (row) => row.id !== 1 });
    const row = (await screen.findByText("Stylo")).closest("tr");
    expect(within(row).queryByText("Modifier")).not.toBeInTheDocument();
    expect(within(row).queryByText("Supprimer")).not.toBeInTheDocument();
  });

  it("ajoute des boutons de ligne personnalisés", async () => {
    setup({ rowActions: (row) => <button>Historique {row.sku}</button> });
    expect(await screen.findByText("Historique STY-1")).toBeInTheDocument();
  });

  it("filtre : envoie la recherche (différée) et revient à la page 1", async () => {
    const api = setup();
    await screen.findByText("Stylo");

    await userEvent.type(screen.getByLabelText("Rechercher"), "sty");

    await waitFor(() => expect(api.list).toHaveBeenLastCalledWith(expect.objectContaining({ search: "sty", page: 1 })));
    expect(api.list.mock.calls[0][0]).not.toHaveProperty("search"); // pas de filtre vide envoyé
  });

  it("distingue « aucun élément » de « aucun résultat »", async () => {
    const api = makeApi([]);
    setup({ empty: "Rien du tout.", emptyFiltered: "Aucun résultat." }, api);
    expect(await screen.findByText("Rien du tout.")).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText("Rechercher"), "zzz");
    expect(await screen.findByText("Aucun résultat.")).toBeInTheDocument();
  });

  it("envoie les paramètres fixes et les filtres de type liste et case à cocher", async () => {
    const api = makeApi();
    setup(
      {
        params: { ordering: "name" },
        filters: [
          { name: "status", label: "Statut", type: "select", options: [{ value: "on", label: "Actif" }] },
          { name: "low", label: "Stock bas", type: "checkbox" },
        ],
      },
      api,
    );
    await screen.findByText("Stylo");
    expect(api.list).toHaveBeenLastCalledWith({ ordering: "name", page: 1 });

    await userEvent.selectOptions(screen.getByLabelText("Statut"), "Actif");
    await userEvent.click(screen.getByLabelText("Stock bas"));

    await waitFor(() =>
      expect(api.list).toHaveBeenLastCalledWith({ ordering: "name", status: "on", low: true, page: 1 }),
    );
  });
});
