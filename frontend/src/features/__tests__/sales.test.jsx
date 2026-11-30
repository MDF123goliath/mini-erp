import CustomersPage from "../sales/CustomersPage.jsx";
import InvoicesPage from "../sales/InvoicesPage.jsx";
import SalesPage from "../sales/SalesPage.jsx";
import { api, confirmWith, dialog, lastCall, rowOf, screen, setup, userEvent, waitFor, within } from "./helpers.jsx";
import { sale } from "./fixtures.js";

vi.mock("../../api/client.js", async () => (await import("./mockApi.js")).clientMock);
vi.mock("../auth/AuthContext.jsx", async () => (await import("./mockApi.js")).authMock);

afterEach(() => vi.restoreAllMocks());

async function addArticleLine(quantity) {
  await waitFor(() => expect(within(dialog().getByLabelText("Article")).getAllByRole("option").length).toBeGreaterThan(1));
  await userEvent.selectOptions(dialog().getByLabelText("Article"), "STY-1 · Stylo (stock 10)");
  await userEvent.clear(dialog().getByLabelText("Quantité"));
  await userEvent.type(dialog().getByLabelText("Quantité"), String(quantity));
}

describe("Ventes", () => {
  it("affiche les ventes avec leur facture et filtre par statut", async () => {
    setup(<SalesPage />);
    const row = await rowOf("VTE-2026-000001");
    expect(within(row).getByText("FAC-2026-000001")).toBeInTheDocument();
    expect(within(row).getByText("Confirmée")).toBeInTheDocument();
    expect(within(row).getByText("Client de passage")).toBeInTheDocument();

    await userEvent.selectOptions(screen.getByLabelText("Statut"), "Payée");
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith("/sales/sales/", { params: expect.objectContaining({ status: "paid" }) }));
  });

  it("enregistre un achat sans date limite et avec le total calculé", async () => {
    setup(<SalesPage />);
    await screen.findByText("VTE-2026-000001");

    await userEvent.click(screen.getByText("Nouvelle vente"));
    await addArticleLine(3);
    expect(dialog().getByText(/Total net/)).toHaveTextContent("7,50"); // 3 x 2,50
    expect(dialog().queryByLabelText(/Date limite/)).not.toBeInTheDocument();
    await userEvent.click(dialog().getByText("Enregistrer la vente"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(lastCall("post")).toEqual([
      "/sales/sales/",
      { sale_type: "purchase", customer: null, lines: [{ article: 1, quantity: 3 }], discount_amount: "0" },
    ]);
  });

  it("enregistre une réservation avec sa date limite en ISO", async () => {
    setup(<SalesPage />);
    await screen.findByText("VTE-2026-000001");

    await userEvent.click(screen.getByText("Nouvelle vente"));
    await userEvent.selectOptions(dialog().getByLabelText(/^Type/), "Réservation");
    expect(dialog().getByLabelText(/Date limite/)).toBeInTheDocument();
    await addArticleLine(2);
    await userEvent.clear(dialog().getByLabelText("Remise"));
    await userEvent.type(dialog().getByLabelText("Remise"), "1");
    await userEvent.click(dialog().getByText("Enregistrer la vente"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    const [url, body] = lastCall("post");
    expect(url).toBe("/sales/sales/");
    expect(body).toMatchObject({ sale_type: "reservation", lines: [{ article: 1, quantity: 2 }], discount_amount: "1" });
    expect(body.reservation_expiry).toMatch(/^\d{4}-\d{2}-\d{2}T.*Z$/);
  });

  it("limite la quantité au stock disponible", async () => {
    setup(<SalesPage />);
    await screen.findByText("VTE-2026-000001");
    await userEvent.click(screen.getByText("Nouvelle vente"));
    await addArticleLine(1);
    expect(dialog().getByLabelText("Quantité")).toHaveAttribute("max", "10");
  });

  it("ouvre le détail, encaisse un paiement (fenêtre dans la fenêtre) puis se referme", async () => {
    setup(<SalesPage />);
    await userEvent.click(within(await rowOf("VTE-2026-000001")).getByText("Ouvrir"));

    expect(dialog().getByText(/Facture FAC-2026-000001/)).toBeInTheDocument();
    expect(dialog().getByText("Télécharger la facture (PDF)")).toBeInTheDocument();

    await userEvent.click(dialog().getByText("Enregistrer un paiement"));
    await waitFor(() => expect(within(dialog().getByLabelText("Moyen de paiement")).getByRole("option", { name: "Espèces" })).toBeInTheDocument());
    expect(dialog().getByLabelText(/Montant reçu/)).toHaveValue(25);
    await userEvent.selectOptions(dialog().getByLabelText("Moyen de paiement"), "Espèces");
    await userEvent.type(dialog().getByLabelText("Référence du paiement"), "RECU-1");
    await userEvent.click(dialog().getByText("Enregistrer le paiement"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(lastCall("post")).toEqual(["/sales/payments/", { invoice: 1, payment_method: 1, amount: "25.00", transaction_ref: "RECU-1" }]);
    await waitFor(() => expect(screen.queryAllByRole("dialog", { hidden: true })).toHaveLength(0));
  });

  it("annule une vente après confirmation", async () => {
    confirmWith(true);
    setup(<SalesPage />);
    await userEvent.click(within(await rowOf("VTE-2026-000001")).getByText("Ouvrir"));
    await userEvent.click(dialog().getByText("Annuler la vente"));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith("/sales/sales/1/cancel/"));
  });

  it("confirme une réservation en attente", async () => {
    confirmWith(true);
    setup(<SalesPage />, {
      "/sales/sales/": { count: 1, results: [{ ...sale, sale_type: "reservation", status: "pending", invoice: null, reservation_expiry: "2026-12-01T10:00:00Z" }] },
    });
    await userEvent.click(within(await rowOf("VTE-2026-000001")).getByText("Ouvrir"));

    expect(dialog().queryByText("Télécharger la facture (PDF)")).not.toBeInTheDocument();
    await userEvent.click(dialog().getByText("Confirmer la réservation"));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith("/sales/sales/1/confirm/"));
  });

  it("n'affiche aucune action d'écriture à un rôle en lecture seule", async () => {
    setup(<SalesPage />, {}, { write: false });
    await userEvent.click(within(await rowOf("VTE-2026-000001")).getByText("Ouvrir"));

    expect(screen.queryByText("Nouvelle vente")).not.toBeInTheDocument();
    expect(dialog().queryByText("Enregistrer un paiement")).not.toBeInTheDocument();
    expect(dialog().queryByText("Annuler la vente")).not.toBeInTheDocument();
    expect(dialog().getByText("Télécharger la facture (PDF)")).toBeInTheDocument(); // la lecture reste possible
  });
});

describe("Factures et clients", () => {
  it("encaisse depuis la liste des factures", async () => {
    setup(<InvoicesPage />);
    const row = await rowOf("FAC-2026-000001");
    expect(within(row).getByText("PDF")).toBeInTheDocument();

    await userEvent.click(within(row).getByText("Encaisser"));
    await waitFor(() => expect(within(dialog().getByLabelText("Moyen de paiement")).getByRole("option", { name: "Mobile money" })).toBeInTheDocument());
    await userEvent.selectOptions(dialog().getByLabelText("Moyen de paiement"), "Mobile money");
    await userEvent.click(dialog().getByText("Enregistrer le paiement"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(lastCall("post")).toEqual(["/sales/payments/", { invoice: 1, payment_method: 2, amount: "25.00", transaction_ref: "" }]);
  });

  it("une facture soldée ne propose plus d'encaissement", async () => {
    setup(<InvoicesPage />, {
      "/sales/invoices/": { count: 1, results: [{ id: 1, number: "FAC-2026-000001", sale: 1, sale_reference: "VTE-1", customer_name: "Boutique Soleil", issue_date: "2026-03-02", total_amount: "25.00", amount_paid: "25.00", balance: "0.00", status: "paid", payments: [] }] },
    });
    const row = await rowOf("FAC-2026-000001");
    expect(within(row).queryByText("Encaisser")).not.toBeInTheDocument();
    expect(within(row).getByText("Boutique Soleil")).toBeInTheDocument();
  });

  it("gère les clients : création, modification, suppression", async () => {
    confirmWith(true);
    setup(<CustomersPage />);
    await screen.findByText("Boutique Soleil");

    await userEvent.click(screen.getByText("Nouveau client"));
    await userEvent.type(dialog().getByLabelText("Nom"), "Chez Paul");
    await userEvent.click(dialog().getByText("Enregistrer"));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith("/sales/customers/", { name: "Chez Paul", phone: "", email: "", address: "" }));

    await userEvent.click(within(await rowOf("Boutique Soleil")).getByText("Modifier"));
    await userEvent.type(dialog().getByLabelText("Téléphone"), "600");
    await userEvent.click(dialog().getByText("Enregistrer"));
    await waitFor(() => expect(api.patch).toHaveBeenCalledWith("/sales/customers/1/", expect.objectContaining({ phone: "600" })));

    await userEvent.click(within(await rowOf("Boutique Soleil")).getByText("Supprimer"));
    await waitFor(() => expect(api.delete).toHaveBeenCalledWith("/sales/customers/1/"));
  });
});
