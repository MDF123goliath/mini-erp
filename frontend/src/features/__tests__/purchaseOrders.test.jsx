import PurchaseOrdersPage from "../inventory/PurchaseOrdersPage.jsx";
import { api, confirmWith, dialog, lastCall, rowOf, screen, setup, today, userEvent, waitFor, within } from "./helpers.jsx";
import { purchaseOrder } from "./fixtures.js";
import { setLanguage } from "../../i18n/index.js";

vi.mock("../../api/client.js", async () => (await import("./mockApi.js")).clientMock);
vi.mock("../auth/AuthContext.jsx", async () => (await import("./mockApi.js")).authMock);

afterEach(() => {
  setLanguage("fr");
  vi.restoreAllMocks();
});

const URL = "/inventory/purchase-orders/";
const list = (...orders) => ({ [URL]: { count: orders.length, results: orders } });
const withStatus = (status, lineOverrides = {}) => ({
  ...purchaseOrder,
  status,
  lines: [{ ...purchaseOrder.lines[0], ...lineOverrides }],
});
const partial = withStatus("partial", { received_quantity: 40, remaining_quantity: 60 });

async function openOrder(reference = "CMD-2026-000001") {
  await userEvent.click(within(await rowOf(reference)).getByText("Ouvrir"));
}

describe("Bons de commande : liste", () => {
  it("affiche la référence, le fournisseur, le total et le statut", async () => {
    setup(<PurchaseOrdersPage />);
    const row = await rowOf("CMD-2026-000001");

    expect(within(row).getByText("Distri Plus")).toBeInTheDocument();
    expect(within(row).getByText("Commandée")).toBeInTheDocument();
    expect(within(row).getByText(/150/)).toBeInTheDocument();
  });

  it("filtre par statut, y compris « Clôturée »", async () => {
    setup(<PurchaseOrdersPage />);
    await screen.findByText("CMD-2026-000001");

    expect(within(screen.getByLabelText("Statut")).getByRole("option", { name: "Clôturée" })).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Statut"), "Clôturée");

    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith(URL, { params: expect.objectContaining({ status: "closed" }) }));
  });

  it("crée un bon de commande avec ses lignes", async () => {
    setup(<PurchaseOrdersPage />);
    await screen.findByText("CMD-2026-000001");

    await userEvent.click(screen.getByText("Nouvelle commande"));
    await waitFor(() => expect(within(dialog().getByLabelText("Fournisseur")).getByRole("option", { name: "Distri Plus" })).toBeInTheDocument());
    await userEvent.selectOptions(dialog().getByLabelText("Fournisseur"), "Distri Plus");
    await userEvent.selectOptions(dialog().getByLabelText("Article"), "STY-1 · Stylo");
    await userEvent.clear(dialog().getByLabelText("Quantité"));
    await userEvent.type(dialog().getByLabelText("Quantité"), "25");
    await userEvent.click(dialog().getByText("Créer le bon de commande"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    const [url, body] = lastCall("post");
    expect(url).toBe(URL);
    expect(body).toMatchObject({ supplier: 1, order_date: today(), lines: [{ article: 1, quantity: 25 }] });
  });
});

describe("Bons de commande : actions selon le statut", () => {
  it("une commande « Commandée » peut être modifiée, réceptionnée ou annulée, pas clôturée", async () => {
    setup(<PurchaseOrdersPage />);
    await openOrder();

    const modal = dialog();
    expect(modal.getByText("Réceptionner")).toBeInTheDocument();
    expect(modal.getByText("Modifier")).toBeInTheDocument();
    expect(modal.getByText("Annuler la commande")).toBeInTheDocument();
    expect(modal.queryByText("Clôturer la commande")).not.toBeInTheDocument();
  });

  it("annule une commande après confirmation", async () => {
    confirmWith(true);
    setup(<PurchaseOrdersPage />);
    await openOrder();

    await userEvent.click(dialog().getByText("Annuler la commande"));

    await waitFor(() => expect(api.post).toHaveBeenCalledWith(`${URL}1/cancel/`));
  });

  it("n'annule rien si l'utilisateur refuse la confirmation", async () => {
    confirmWith(false);
    setup(<PurchaseOrdersPage />);
    await openOrder();

    await userEvent.click(dialog().getByText("Annuler la commande"));

    expect(api.post).not.toHaveBeenCalled();
  });

  it("réceptionne tout le reste par défaut", async () => {
    setup(<PurchaseOrdersPage />);
    await openOrder();

    await userEvent.click(dialog().getByText("Réceptionner"));
    await userEvent.click(dialog().getByText("Valider la réception"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    const [url, body] = lastCall("post");
    expect(url).toBe(`${URL}1/receive/`);
    expect(body).toMatchObject({ delivery_date: today(), lines: [{ article: 1, quantity: 100 }] });
  });

  it("une commande partiellement reçue se réceptionne ou se clôture, mais ne s'annule plus", async () => {
    setup(<PurchaseOrdersPage />, list(partial));
    await openOrder();

    const modal = dialog();
    expect(modal.getByText("Réceptionner")).toBeInTheDocument();
    expect(modal.getByText("Clôturer la commande")).toBeInTheDocument();
    expect(modal.queryByText("Modifier")).not.toBeInTheDocument();
    expect(modal.queryByText("Annuler la commande")).not.toBeInTheDocument();
  });

  it("clôture une commande partielle après confirmation", async () => {
    const confirm = confirmWith(true);
    setup(<PurchaseOrdersPage />, list(partial));
    await openOrder();

    await userEvent.click(dialog().getByText("Clôturer la commande"));

    expect(confirm).toHaveBeenCalledWith(expect.stringContaining("Clôturer"));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith(`${URL}1/close/`));
  });

  it("ne clôture rien si l'utilisateur refuse", async () => {
    confirmWith(false);
    setup(<PurchaseOrdersPage />, list(partial));
    await openOrder();

    await userEvent.click(dialog().getByText("Clôturer la commande"));

    expect(api.post).not.toHaveBeenCalled();
  });

  it.each([
    ["received", "Reçue"],
    ["closed", "Clôturée"],
    ["cancelled", "Annulée"],
  ])("une commande %s s'ouvre en lecture seule", async (status, label) => {
    setup(<PurchaseOrdersPage />, list(withStatus(status, { received_quantity: 100, remaining_quantity: 0 })));
    await openOrder();

    const modal = dialog();
    expect(modal.getByText(label)).toBeInTheDocument();
    for (const action of ["Réceptionner", "Modifier", "Annuler la commande", "Clôturer la commande"]) {
      expect(modal.queryByText(action)).not.toBeInTheDocument();
    }
    expect(modal.getByText("Télécharger le bon (PDF)")).toBeInTheDocument();
  });

  it("sans droit d'écriture, aucune action n'est proposée", async () => {
    setup(<PurchaseOrdersPage />, list(partial), { write: false, delete: false });
    await openOrder();

    const modal = dialog();
    expect(screen.queryByText("Nouvelle commande")).not.toBeInTheDocument();
    for (const action of ["Réceptionner", "Modifier", "Clôturer la commande", "Annuler la commande"]) {
      expect(modal.queryByText(action)).not.toBeInTheDocument();
    }
  });

  it("affiche ce qui est commandé, reçu et restant", async () => {
    setup(<PurchaseOrdersPage />, list(partial));
    await openOrder();

    const line = dialog().getByText("Stylo").closest("tr");
    expect(within(line).getByText("100")).toBeInTheDocument();
    expect(within(line).getByText("40")).toBeInTheDocument();
    expect(within(line).getByText("60")).toBeInTheDocument();
  });

  it("se traduit en anglais", async () => {
    setLanguage("en");
    setup(<PurchaseOrdersPage />, list(partial));
    await userEvent.click(within(await rowOf("CMD-2026-000001")).getByText("Open"));

    expect(dialog().getByText("Close the order")).toBeInTheDocument();
    expect(dialog().getByText("Partially received")).toBeInTheDocument();
  });
});
