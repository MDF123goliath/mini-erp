import { fireEvent } from "@testing-library/react";

import ReportPage from "../dashboard/ReportPage.jsx";
import { api, screen, setup, userEvent, waitFor, within } from "./helpers.jsx";
import { report } from "./fixtures.js";
import { setLanguage } from "../../i18n/index.js";

vi.mock("../../api/client.js", async () => (await import("./mockApi.js")).clientMock);
vi.mock("../auth/AuthContext.jsx", async () => (await import("./mockApi.js")).authMock);

afterEach(() => {
  setLanguage("fr");
  vi.restoreAllMocks();
});

const URL = "/dashboard/report/";
const year = new Date().getFullYear();
const reportCalls = () => api.get.mock.calls.filter(([url]) => url === URL);
const lastReportParams = () => reportCalls().at(-1)[1].params;

describe("Rapport de gestion", () => {
  it("demande par défaut la période du 1er janvier à aujourd'hui", async () => {
    setup(<ReportPage />);
    await screen.findByText("Résultats de la période");

    const { date_from: from, date_to: to } = lastReportParams();
    expect(from).toBe(`${year}-01-01`);
    expect(to).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });

  it("affiche les indicateurs : chiffre d'affaires, marge et taux, créances à encaisser", async () => {
    setup(<ReportPage />);
    await screen.findByText("Résultats de la période");

    expect(screen.getByText(/48[\s\u202f\u00a0]?000/)).toBeInTheDocument();
    expect(screen.getByText(/Marge brute · 64,6/)).toBeInTheDocument();
    expect(screen.getByText("Reste à encaisser")).toBeInTheDocument();
    expect(screen.getByText("Panier moyen")).toBeInTheDocument();
    expect(screen.queryByText(/avant l'enregistrement du coût/)).not.toBeInTheDocument();
  });

  it("signale quand la marge repose sur le prix d'achat actuel", async () => {
    setup(<ReportPage />, { [URL]: { ...report, summary: { ...report.summary, cost_is_estimated: true } } });
    expect(await screen.findByText(/avant l'enregistrement du coût/)).toBeInTheDocument();
  });

  it("liste les meilleurs clients, avec « Client de passage » quand il n'y a pas de client", async () => {
    setup(<ReportPage />);
    const row = (await screen.findByText("Awa Traoré", { selector: "td" })).closest("tr");

    expect(within(row).getByText("4")).toBeInTheDocument();
    expect(screen.getAllByText("Client de passage").length).toBeGreaterThan(0);
  });

  it("montre la balance âgée des factures impayées et les plus anciennes", async () => {
    setup(<ReportPage />);
    await screen.findByText("Créances clients");

    expect(screen.getByText("0 à 30 jours")).toBeInTheDocument();
    expect(screen.getByText("Plus de 90 jours")).toBeInTheDocument();
    expect(screen.getByText("FAC-2025-000007")).toBeInTheDocument();
    expect(screen.getByText("181")).toBeInTheDocument();
  });

  it("valorise le stock par catégorie et liste les articles à réapprovisionner", async () => {
    setup(<ReportPage />);
    await screen.findByText("Stock valorisé");

    expect(screen.getByText("Papeterie")).toBeInTheDocument();
    expect(screen.getByText("Sans catégorie")).toBeInTheDocument();
    expect(screen.getByText("Articles à réapprovisionner")).toBeInTheDocument();
    expect(screen.getByText("Cahier")).toBeInTheDocument();
  });

  it("résume les achats", async () => {
    setup(<ReportPage />);
    expect(await screen.findByText("Livraisons reçues sur la période (3)")).toBeInTheDocument();
    expect(screen.getByText("Reste à recevoir sur 2 commandes en cours")).toBeInTheDocument();
  });

  it("change de période avec les raccourcis, puis passe en « Personnalisée » quand on modifie une date", async () => {
    setup(<ReportPage />);
    await screen.findByText("Résultats de la période");

    await userEvent.selectOptions(screen.getByLabelText("Période"), "Le mois dernier");
    await waitFor(() => expect(lastReportParams().date_from).not.toBe(`${year}-01-01`));
    const lastMonth = lastReportParams();
    expect(lastMonth.date_from.slice(8)).toBe("01");
    expect(new Date(lastMonth.date_to).getTime()).toBeGreaterThan(new Date(lastMonth.date_from).getTime());

    fireEvent.change(screen.getByLabelText("Du"), { target: { value: "2025-05-01" } });
    await waitFor(() => expect(lastReportParams().date_from).toBe("2025-05-01"));
    expect(screen.getByLabelText("Période")).toHaveValue("custom");
  });

  it("ne montre pas les blocs que le rôle n'a pas le droit de lire", async () => {
    const stockOnly = {
      ...report,
      access: { sales: false, inventory: true },
      summary: null, by_month: null, top_customers: null, top_articles: null, receivables: null,
    };
    setup(<ReportPage />, { [URL]: stockOnly });
    await screen.findByText("Stock valorisé");

    for (const hidden of ["Résultats de la période", "Meilleurs clients", "Créances clients", "Chiffre d'affaires par mois"]) {
      expect(screen.queryByText(hidden)).not.toBeInTheDocument();
    }
    expect(screen.getByText("Achats")).toBeInTheDocument();
  });

  it("explique quand le rôle n'a accès à aucune donnée du rapport", async () => {
    const empty = {
      ...report, access: { sales: false, inventory: false },
      summary: null, by_month: null, top_customers: null, top_articles: null, receivables: null, stock: null, purchases: null,
    };
    setup(<ReportPage />, { [URL]: empty });
    expect(await screen.findByText(/aucune des données du rapport/)).toBeInTheDocument();
  });

  it("télécharge le PDF de la période affichée", async () => {
    window.URL.createObjectURL = vi.fn(() => "blob:rapport");
    window.URL.revokeObjectURL = vi.fn();
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    setup(<ReportPage />);
    await screen.findByText("Résultats de la période");

    await userEvent.click(screen.getByText("Télécharger en PDF"));

    await waitFor(() => expect(click).toHaveBeenCalled());
    const [, options] = api.get.mock.calls.find(([url]) => url === `${URL}pdf/`);
    expect(options).toEqual({ params: lastReportParams(), responseType: "blob" });
  });

  it("télécharge le classeur Excel de la période affichée", async () => {
    window.URL.createObjectURL = vi.fn(() => "blob:rapport");
    window.URL.revokeObjectURL = vi.fn();
    let filename = "";
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function () {
      filename = this.download;
    });
    setup(<ReportPage />);
    await screen.findByText("Résultats de la période");

    await userEvent.click(screen.getByText("Télécharger en Excel"));

    await waitFor(() => expect(click).toHaveBeenCalled());
    const [, options] = api.get.mock.calls.find(([url]) => url === `${URL}xlsx/`);
    expect(options).toEqual({ params: lastReportParams(), responseType: "blob" });
    expect(filename).toBe(`rapport-${lastReportParams().date_from}_${lastReportParams().date_to}.xlsx`);
  });

  it("affiche l'erreur si le téléchargement échoue", async () => {
    setup(<ReportPage />);
    await screen.findByText("Résultats de la période");
    api.get.mockRejectedValueOnce({ response: { status: 500, data: {} } });

    await userEvent.click(screen.getByText("Télécharger en Excel"));

    expect(await screen.findByRole("alert")).toBeInTheDocument();
  });

  it("se traduit en anglais", async () => {
    setLanguage("en");
    setup(<ReportPage />);
    expect(await screen.findByText("Management report")).toBeInTheDocument();
    expect(screen.getByText("Customer receivables")).toBeInTheDocument();
    expect(screen.getByText("Over 90 days")).toBeInTheDocument();
    expect(screen.getByText("Download as Excel")).toBeInTheDocument();
  });
});
