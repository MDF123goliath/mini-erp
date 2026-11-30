import { Navigate, Route, Routes } from "react-router-dom";

import Layout from "./components/Layout.jsx";
import { MODULES } from "./config/modules.js";
import LoginPage from "./features/auth/LoginPage.jsx";
import { RequireAuth, RequireModule } from "./features/auth/ProtectedRoute.jsx";
import AttendancePage from "./features/hr/AttendancePage.jsx";
import BonusesPage from "./features/hr/BonusesPage.jsx";
import EmployeesPage from "./features/hr/EmployeesPage.jsx";
import HrLayout from "./features/hr/HrLayout.jsx";
import LeavesPage from "./features/hr/LeavesPage.jsx";
import SanctionsPage from "./features/hr/SanctionsPage.jsx";
import ArticlesPage from "./features/inventory/ArticlesPage.jsx";
import CategoriesPage from "./features/inventory/CategoriesPage.jsx";
import DeliveriesPage from "./features/inventory/DeliveriesPage.jsx";
import InventoryLayout from "./features/inventory/InventoryLayout.jsx";
import MovementsPage from "./features/inventory/MovementsPage.jsx";
import CustomersPage from "./features/sales/CustomersPage.jsx";
import InvoicesPage from "./features/sales/InvoicesPage.jsx";
import SalesLayout from "./features/sales/SalesLayout.jsx";
import SalesPage from "./features/sales/SalesPage.jsx";
import SuppliersPage from "./features/inventory/SuppliersPage.jsx";
import AuditPage from "./features/settings/AuditPage.jsx";
import BonusRulesPage from "./features/settings/BonusRulesPage.jsx";
import CompanyPage from "./features/settings/CompanyPage.jsx";
import RolesPage from "./features/settings/RolesPage.jsx";
import SchedulePage from "./features/settings/SchedulePage.jsx";
import SettingsLayout from "./features/settings/SettingsLayout.jsx";
import UsersPage from "./features/settings/UsersPage.jsx";
import DashboardPage from "./features/dashboard/DashboardPage.jsx";
import ReportPage from "./features/dashboard/ReportPage.jsx";
import HomePage from "./pages/HomePage.jsx";
import ModulePlaceholder from "./pages/ModulePlaceholder.jsx";
import StatusPage from "./pages/StatusPage.jsx";
import PurchaseOrdersPage from "./features/inventory/PurchaseOrdersPage.jsx";

// Modules déjà développés : ils ont leurs propres routes (le reste affiche un espace réservé).
const IMPLEMENTED = new Set(["inventory", "sales", "hr", "settings", "dashboard"]);

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />

      <Route element={<RequireAuth />}>
        <Route element={<Layout />}>
          <Route index element={<HomePage />} />

          {/* Articles : routes imbriquées, protégées par les droits du rôle */}
          <Route element={<RequireModule module="inventory" />}>
            <Route path={MODULES.inventory.path} element={<InventoryLayout />}>
              <Route index element={<Navigate to="articles" replace />} />
              <Route path="articles" element={<ArticlesPage />} />
              <Route path="suppliers" element={<SuppliersPage />} />
              <Route path="deliveries" element={<DeliveriesPage />} />
              <Route path="movements" element={<MovementsPage />} />
              <Route path="categories" element={<CategoriesPage />} />
              <Route path="purchase-orders" element={<PurchaseOrdersPage />} />
            </Route>
          </Route>

          {/* Ventes : ventes et réservations, factures, clients */}
          <Route element={<RequireModule module="sales" />}>
            <Route path={MODULES.sales.path} element={<SalesLayout />}>
              <Route index element={<Navigate to="sales" replace />} />
              <Route path="sales" element={<SalesPage />} />
              <Route path="invoices" element={<InvoicesPage />} />
              <Route path="customers" element={<CustomersPage />} />
            </Route>
          </Route>

          {/* Personnel : employés, présences, sanctions, congés, primes */}
          <Route element={<RequireModule module="hr" />}>
            <Route path={MODULES.hr.path} element={<HrLayout />}>
              <Route index element={<Navigate to="employees" replace />} />
              <Route path="employees" element={<EmployeesPage />} />
              <Route path="attendance" element={<AttendancePage />} />
              <Route path="sanctions" element={<SanctionsPage />} />
              <Route path="leaves" element={<LeavesPage />} />
              <Route path="bonuses" element={<BonusesPage />} />
            </Route>
          </Route>

          {/* Configuration : comptes, rôles, horaires, règles de prime, entreprise */}
          <Route element={<RequireModule module="settings" />}>
            <Route path={MODULES.settings.path} element={<SettingsLayout />}>
              <Route index element={<Navigate to="users" replace />} />
              <Route path="users" element={<UsersPage />} />
              <Route path="roles" element={<RolesPage />} />
              <Route path="schedule" element={<SchedulePage />} />
              <Route path="bonus-rules" element={<BonusRulesPage />} />
              <Route path="company" element={<CompanyPage />} />
              <Route path="audit" element={<AuditPage />} />
            </Route>
          </Route>

          {/* Tableau de bord : lecture seule, chaque bloc dépend des droits sur son module */}
          <Route element={<RequireModule module="dashboard" />}>
            <Route path={MODULES.dashboard.path} element={<Navigate to="overview" replace />} />
            <Route path={`${MODULES.dashboard.path}/overview`} element={<DashboardPage />} />
            <Route path={`${MODULES.dashboard.path}/report`} element={<ReportPage />} />
          </Route>

          {/* Modules à venir */}
          {Object.entries(MODULES)
            .filter(([key]) => !IMPLEMENTED.has(key))
            .map(([key, module]) => (
              <Route key={key} element={<RequireModule module={key} />}>
                <Route path={module.path} element={<ModulePlaceholder moduleKey={key} />} />
              </Route>
            ))}

          <Route
            path="/forbidden"
            element={
              <StatusPage title="Accès refusé" message="Votre rôle ne donne pas accès à cette page." />
            }
          />
          <Route
            path="*"
            element={<StatusPage title="Page introuvable" message="Cette adresse n'existe pas." />}
          />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  );
}
