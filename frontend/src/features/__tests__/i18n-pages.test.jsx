import { act } from "@testing-library/react";
import { afterEach } from "vitest";
import { setLanguage } from "../../i18n/index.js";
import ArticlesPage from "../inventory/ArticlesPage.jsx";
import CategoriesPage from "../inventory/CategoriesPage.jsx";
import DeliveriesPage from "../inventory/DeliveriesPage.jsx";
import MovementsPage from "../inventory/MovementsPage.jsx";
import SuppliersPage from "../inventory/SuppliersPage.jsx";
import SalesPage from "../sales/SalesPage.jsx";
import InvoicesPage from "../sales/InvoicesPage.jsx";
import CustomersPage from "../sales/CustomersPage.jsx";
import EmployeesPage from "../hr/EmployeesPage.jsx";
import AttendancePage from "../hr/AttendancePage.jsx";
import SanctionsPage from "../hr/SanctionsPage.jsx";
import LeavesPage from "../hr/LeavesPage.jsx";
import BonusesPage from "../hr/BonusesPage.jsx";
import UsersPage from "../settings/UsersPage.jsx";
import RolesPage from "../settings/RolesPage.jsx";
import SchedulePage from "../settings/SchedulePage.jsx";
import BonusRulesPage from "../settings/BonusRulesPage.jsx";
import CompanyPage from "../settings/CompanyPage.jsx";
import DashboardPage from "../dashboard/DashboardPage.jsx";
import { screen, setup, userEvent } from "./helpers.jsx";

vi.mock("../../api/client.js", async () => (await import("./mockApi.js")).clientMock);
vi.mock("../auth/AuthContext.jsx", async () => (await import("./mockApi.js")).authMock);

const pages = { ArticlesPage, CategoriesPage, DeliveriesPage, MovementsPage, SuppliersPage, SalesPage, InvoicesPage, CustomersPage, EmployeesPage, AttendancePage, SanctionsPage, LeavesPage, BonusesPage, UsersPage, RolesPage, SchedulePage, BonusRulesPage, CompanyPage, DashboardPage };

// Mots d'interface français : les données de test (noms, adresses...) peuvent contenir des accents, pas ces mots.
const FR = /\b(Aucun|Aucune|Nouveau|Nouvelle|Nouvel|Enregistrer|Rechercher|Supprimer|Modifier|Statut|Annuler|Fermer|Choisir|Tous|Toutes|Chargement|moment|Ajouter|Valider|Détails|Retirer|écriture|couvre|droits|Libellé|Employé)\b/;

afterEach(() => act(() => setLanguage("fr")));

it("aucune page n'affiche de texte d'interface en français quand la langue est l'anglais", async () => {
  act(() => setLanguage("en"));
  const report = [];
  for (const [name, Page] of Object.entries(pages)) {
    const { unmount } = setup(<Page />);
    await new Promise((r) => setTimeout(r, 120));
    // ouvre le premier bouton de création / d'action pour inspecter le dialogue
    for (const label of [/^New /, /^Add /, /Open|Details/]) {
      const b = screen.queryAllByRole("button", { name: label })[0];
      if (b) { await userEvent.click(b); await new Promise((r) => setTimeout(r, 60)); break; }
    }
    const nodes = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) { const v = walker.currentNode.nodeValue.trim(); if (v && FR.test(v)) nodes.push(v); }
    document.body.querySelectorAll("[aria-label],[title],[placeholder]").forEach((el) => {
      for (const a of ["aria-label","title","placeholder"]) { const v = el.getAttribute(a); if (v && FR.test(v)) nodes.push(`@${a}=${v}`); }
    });
    if (nodes.length) report.push(`${name}: ${[...new Set(nodes)].join(" | ")}`);
    unmount();
  }
  expect(report).toEqual([]);
}, 60000);
