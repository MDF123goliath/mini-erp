import ArticlesPage from "../inventory/ArticlesPage.jsx";
import CategoriesPage from "../inventory/CategoriesPage.jsx";
import DeliveriesPage from "../inventory/DeliveriesPage.jsx";
import MovementsPage from "../inventory/MovementsPage.jsx";
import SuppliersPage from "../inventory/SuppliersPage.jsx";
import { api, confirmWith, dialog, lastCall, rowOf, screen, setup, today, userEvent, waitFor, within } from "./helpers.jsx";
import { delivery } from "./fixtures.js";

vi.mock("../../api/client.js", async () => (await import("./mockApi.js")).clientMock);
vi.mock("../auth/AuthContext.jsx", async () => (await import("./mockApi.js")).authMock);

afterEach(() => vi.restoreAllMocks());

describe("Articles", () => {
  it("affiche la liste et envoie la recherche à l'API", async () => {
    setup(<ArticlesPage />);
    expect(await screen.findByText("Stylo")).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText("Rechercher"), "sty");

    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith("/inventory/articles/", { params: expect.objectContaining({ search: "sty", ordering: "name", page: 1 }) }));
  });

  it("crée un article avec les bons types (nombre, null)", async () => {
    setup(<ArticlesPage />);
    await screen.findByText("Stylo");

    await userEvent.click(screen.getByText("Nouvel article"));
    await userEvent.type(dialog().getByLabelText("Référence"), "reg-1");
    await userEvent.type(dialog().getByLabelText("Nom"), "Règle");
    await userEvent.click(dialog().getByText("Enregistrer"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(lastCall("post")).toEqual([
      "/inventory/articles/",
      { sku: "reg-1", name: "Règle", category: null, unit: "pièce", purchase_price: "0", sale_price: "0", alert_threshold: 0, description: "", is_active: true },
    ]);
  });

  it("modifie un article avec le formulaire prérempli", async () => {
    setup(<ArticlesPage />);
    await userEvent.click(within(await rowOf("Stylo")).getByText("Modifier"));

    expect(dialog().getByLabelText("Référence")).toHaveValue("STY-1");
    await userEvent.clear(dialog().getByLabelText("Nom"));
    await userEvent.type(dialog().getByLabelText("Nom"), "Stylo bleu");
    await userEvent.click(dialog().getByText("Enregistrer"));

    await waitFor(() => expect(api.patch).toHaveBeenCalled());
    expect(lastCall("patch")).toEqual([
      "/inventory/articles/1/",
      { sku: "STY-1", name: "Stylo bleu", category: null, unit: "pièce", purchase_price: "1.50", sale_price: "2.50", alert_threshold: 5, description: "", is_active: true },
    ]);
  });

  it("ajuste le stock en montrant le résultat et refuse un stock négatif", async () => {
    setup(<ArticlesPage />);
    await userEvent.click(within(await rowOf("Stylo")).getByText("Ajuster le stock"));

    await userEvent.type(dialog().getByLabelText(/Variation/), "-50");
    expect(dialog().getByText("Enregistrer l'ajustement")).toBeDisabled(); // 10 - 50 < 0

    await userEvent.clear(dialog().getByLabelText(/Variation/));
    await userEvent.type(dialog().getByLabelText(/Variation/), "-3");
    expect(dialog().getByText("7")).toBeInTheDocument(); // stock après ajustement
    await userEvent.type(dialog().getByLabelText("Motif"), "Casse");
    await userEvent.click(dialog().getByText("Enregistrer l'ajustement"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(lastCall("post")).toEqual(["/inventory/articles/1/adjust-stock/", { quantity: -3, note: "Casse" }]);
  });

  it("affiche l'historique d'un article", async () => {
    setup(<ArticlesPage />);
    await userEvent.click(within(await rowOf("Stylo")).getByText("Historique"));

    expect(await dialog().findByText("Livraison reçue")).toBeInTheDocument();
    expect(dialog().getByText("+100")).toBeInTheDocument();
    expect(api.get).toHaveBeenCalledWith("/inventory/articles/1/movements/", { params: { page: 1 } });
  });

  it("ne propose pas de suppression : on désactive un article", async () => {
    setup(<ArticlesPage />);
    expect(await screen.findByText("Stylo")).toBeInTheDocument();
    expect(screen.queryByText("Supprimer")).not.toBeInTheDocument();
  });
});

describe("Fournisseurs, catégories et mouvements", () => {
  it("supprime un fournisseur après confirmation et affiche le refus de l'API", async () => {
    const confirm = confirmWith(true);
    setup(<SuppliersPage />);
    api.delete.mockRejectedValueOnce({ response: { status: 409, data: { detail: "Fournisseur utilisé dans des livraisons." } } });

    await userEvent.click(within(await rowOf("Distri Plus")).getByText("Supprimer"));
    expect(confirm).toHaveBeenCalledWith("Supprimer le fournisseur « Distri Plus » ?");
    expect(await screen.findByRole("alert")).toHaveTextContent("Fournisseur utilisé dans des livraisons.");

    await userEvent.click(within(await rowOf("Distri Plus")).getByText("Supprimer"));
    await waitFor(() => expect(api.delete).toHaveBeenLastCalledWith("/inventory/suppliers/1/"));
  });

  it("crée un fournisseur", async () => {
    setup(<SuppliersPage />);
    await screen.findByText("Distri Plus");

    await userEvent.click(screen.getByText("Nouveau fournisseur"));
    await userEvent.type(dialog().getByLabelText("Nom"), "Papeterie Express");
    await userEvent.click(dialog().getByText("Enregistrer"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(lastCall("post")).toEqual(["/inventory/suppliers/", { name: "Papeterie Express", contact_name: "", phone: "", email: "", address: "", is_active: true }]);
  });

  it("une catégorie ne peut pas être son propre parent", async () => {
    setup(<CategoriesPage />);
    await userEvent.click(within(await rowOf("Papeterie")).getByText("Modifier"));

    const parent = dialog().getByLabelText("Catégorie parente");
    expect(within(parent).queryByRole("option", { name: "Papeterie" })).not.toBeInTheDocument();
  });

  it("affiche le journal des mouvements", async () => {
    setup(<MovementsPage />);
    expect(await screen.findByText("Ajustement")).toBeInTheDocument();
    expect(screen.getByText("+5")).toBeInTheDocument();
    expect(screen.queryByText("Nouveau")).not.toBeInTheDocument(); // lecture seule : aucun bouton de création
  });
});

describe("Livraisons", () => {
  it("crée une livraison avec ses lignes", async () => {
    setup(<DeliveriesPage />);
    await screen.findByText("LIV-2026-000001");

    await userEvent.click(screen.getByText("Nouvelle livraison"));
    await waitFor(() => expect(within(dialog().getByLabelText("Fournisseur")).getByRole("option", { name: "Distri Plus" })).toBeInTheDocument());
    await userEvent.selectOptions(dialog().getByLabelText("Fournisseur"), "Distri Plus");
    await userEvent.selectOptions(dialog().getByLabelText("Article"), "STY-1 · Stylo");
    await userEvent.clear(dialog().getByLabelText("Quantité"));
    await userEvent.type(dialog().getByLabelText("Quantité"), "20");
    await userEvent.click(dialog().getByText("Créer la livraison"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(lastCall("post")).toEqual(["/inventory/deliveries/", { supplier: 1, delivery_date: today(), note: "", lines: [{ article: 1, quantity: 20 }] }]);
  });

  it("ouvre une livraison en attente, la modifie puis la réceptionne", async () => {
    confirmWith(true);
    setup(<DeliveriesPage />);
    await userEvent.click(within(await rowOf("LIV-2026-000001")).getByText("Ouvrir"));

    await waitFor(() => expect(dialog().getByLabelText("Fournisseur")).toHaveValue("1"));
    await userEvent.type(dialog().getByLabelText("Note"), "Urgent");
    await userEvent.click(dialog().getByText("Enregistrer"));
    await waitFor(() => expect(api.patch).toHaveBeenCalled());
    expect(lastCall("patch")).toEqual([
      "/inventory/deliveries/1/",
      { supplier: 1, delivery_date: "2026-03-02", note: "Urgent", lines: [{ article: 1, quantity: 100, unit_cost: "1.50" }] },
    ]);

    await userEvent.click(within(await rowOf("LIV-2026-000001")).getByText("Ouvrir"));
    await userEvent.click(dialog().getByText("Réceptionner"));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith("/inventory/deliveries/1/receive/"));
  });

  it("annule une livraison en attente", async () => {
    confirmWith(true);
    setup(<DeliveriesPage />);
    await userEvent.click(within(await rowOf("LIV-2026-000001")).getByText("Ouvrir"));
    await userEvent.click(dialog().getByText("Annuler la livraison"));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith("/inventory/deliveries/1/cancel/"));
  });

  it("une livraison reçue s'ouvre en lecture seule", async () => {
    setup(<DeliveriesPage />, {
      "/inventory/deliveries/": { count: 1, results: [{ ...delivery, status: "received", received_by_name: "Marc Stock" }] },
    });
    await userEvent.click(within(await rowOf("LIV-2026-000001")).getByText("Détails"));

    expect(dialog().getByLabelText("Note")).toBeDisabled();
    expect(dialog().getByText("Marc Stock")).toBeInTheDocument();
    expect(dialog().queryByText("Enregistrer")).not.toBeInTheDocument();
    expect(dialog().queryByText("Réceptionner")).not.toBeInTheDocument();
  });
});
