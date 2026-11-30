import AuditPage from "../settings/AuditPage.jsx";
import { api, dialog, rowOf, screen, setup, userEvent, waitFor, within } from "./helpers.jsx";
import { setLanguage } from "../../i18n/index.js";

vi.mock("../../api/client.js", async () => (await import("./mockApi.js")).clientMock);
vi.mock("../auth/AuthContext.jsx", async () => (await import("./mockApi.js")).authMock);

afterEach(() => {
  setLanguage("fr");
  vi.restoreAllMocks();
});

describe("Journal d'audit", () => {
  it("affiche qui a fait quoi, sur quel élément, avec une pastille d'action", async () => {
    setup(<AuditPage />);
    const row = await rowOf("STY-1 — Stylo");

    expect(within(row).getByText("Awa Admin")).toBeInTheDocument();
    expect(within(row).getByText("Modification")).toBeInTheDocument();
    expect(within(row).getByText("Article")).toBeInTheDocument();
    expect(within(row).getByText("10.0.0.7")).toBeInTheDocument();

    const system = await rowOf("Client Test");
    expect(within(system).getByText("Système")).toBeInTheDocument();
    expect(within(system).getByText("Création")).toBeInTheDocument();
  });

  it("demande les entrées les plus récentes en premier", async () => {
    setup(<AuditPage />);
    await screen.findByText("STY-1 — Stylo");
    expect(api.get).toHaveBeenCalledWith("/audit/logs/", { params: expect.objectContaining({ ordering: "-timestamp", page: 1 }) });
  });

  it("montre l'ancienne et la nouvelle valeur de chaque champ modifié", async () => {
    setup(<AuditPage />);
    await userEvent.click(within(await rowOf("STY-1 — Stylo")).getByText("Détails"));

    const modal = dialog();
    expect(modal.getByText("Prix de vente")).toBeInTheDocument();
    expect(modal.getByText("2.50")).toBeInTheDocument();
    expect(modal.getByText("3.00")).toBeInTheDocument();
    // un booléen s'affiche en toutes lettres
    expect(modal.getByText("Oui")).toBeInTheDocument();
    expect(modal.getByText("Non")).toBeInTheDocument();
  });

  it("dit quand une entrée n'a pas de détail", async () => {
    setup(<AuditPage />);
    await userEvent.click(within(await rowOf("Client Test")).getByText("Détails"));
    expect(dialog().getByText("Aucun détail enregistré.")).toBeInTheDocument();
  });

  it("filtre par type d'élément, par action et par période", async () => {
    setup(<AuditPage />);
    await screen.findByText("STY-1 — Stylo");

    await userEvent.selectOptions(screen.getByLabelText("Type d'élément"), "Article");
    await waitFor(() =>
      expect(api.get).toHaveBeenLastCalledWith("/audit/logs/", { params: expect.objectContaining({ model_label: "inventory.article" }) }),
    );

    await userEvent.selectOptions(screen.getByLabelText("Action"), "Suppression");
    await waitFor(() =>
      expect(api.get).toHaveBeenLastCalledWith("/audit/logs/", { params: expect.objectContaining({ action: "delete" }) }),
    );

    await userEvent.type(screen.getByLabelText("Du"), "2026-11-01");
    await waitFor(() =>
      expect(api.get).toHaveBeenLastCalledWith("/audit/logs/", { params: expect.objectContaining({ date_from: "2026-11-01" }) }),
    );
  });

  it("reste en lecture seule, même pour un rôle qui peut tout écrire", async () => {
    setup(<AuditPage />, {}, { write: true, delete: true });
    await screen.findByText("STY-1 — Stylo");
    expect(screen.queryByText("Nouveau")).not.toBeInTheDocument();
    expect(screen.queryByText("Modifier")).not.toBeInTheDocument();
    expect(screen.queryByText("Supprimer")).not.toBeInTheDocument();
  });

  it("se traduit en anglais", async () => {
    setLanguage("en");
    setup(<AuditPage />);
    const row = await rowOf("STY-1 — Stylo");
    expect(within(row).getByText("Change")).toBeInTheDocument();
    expect(screen.getByLabelText("Item type")).toBeInTheDocument();
  });
});
