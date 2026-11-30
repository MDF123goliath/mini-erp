// Réponses simulées de l'API pour les tests de pages.
const list = (results) => ({ count: results.length, results });
const modules = ["inventory", "sales", "hr", "settings", "dashboard"];
const perms = (grants = {}) =>
  modules.map((m) => ({
    module: m,
    label: { inventory: "Articles", sales: "Ventes", hr: "Personnel", settings: "Configuration", dashboard: "Tableau de bord" }[m],
    can_read: Boolean(grants[m]),
    can_write: grants[m] === "rw" || grants[m] === "rwd",
    can_delete: grants[m] === "rwd",
  }));

export const article = {
  id: 1, sku: "STY-1", name: "Stylo", category: null, category_name: null, unit: "pièce",
  purchase_price: "1.50", sale_price: "2.50", current_stock: 10, alert_threshold: 5, is_low_stock: false, is_active: true,
  description: "",
};
export const category = { id: 1, name: "Papeterie", parent: null, parent_name: null };
export const supplier = { id: 1, name: "Distri Plus", contact_name: "", phone: "", email: "", address: "", is_active: true };
export const delivery = {
  id: 1, reference: "LIV-2026-000001", supplier: 1, supplier_name: "Distri Plus", delivery_date: "2026-03-02",
  status: "pending", received_by_name: null, note: "", total_cost: "150.00",
  lines: [{ id: 1, article: 1, article_name: "Stylo", article_sku: "STY-1", quantity: 100, unit_cost: "1.50", line_total: "150.00" }],
};
export const purchaseOrder = {
  id: 1, reference: "CMD-2026-000001", supplier: 1, supplier_name: "Distri Plus", order_date: "2026-03-02",
  expected_date: "2026-03-09", status: "ordered", status_label: "Commandée", note: "", total_cost: "150.00", deliveries: [],
  lines: [{ id: 1, article: 1, article_name: "Stylo", article_sku: "STY-1", quantity: 100, received_quantity: 0, remaining_quantity: 100, unit_cost: "1.50", line_total: "150.00" }],
};
export const report = {
  period: { from: "2026-01-01", to: "2026-03-31" },
  access: { sales: true, inventory: true },
  summary: {
    revenue: "48000.00", cost_of_goods: "17000.00", gross_margin: "31000.00", margin_rate: 64.6, sales_count: 12,
    average_basket: "4000.00", collected: "30000.00", receivable: "18000.00", cost_is_estimated: false,
  },
  by_month: [
    { month: "2026-01", revenue: "20000.00", margin: "12000.00", count: 5 },
    { month: "2026-02", revenue: "0.00", margin: "0.00", count: 0 },
    { month: "2026-03", revenue: "28000.00", margin: "19000.00", count: 7 },
  ],
  top_customers: [
    { id: 1, name: "Awa Traoré", sales_count: 4, revenue: "30000.00", balance_due: "10000.00" },
    { id: null, name: null, sales_count: 3, revenue: "8000.00", balance_due: "0.00" },
  ],
  top_articles: [{ id: 1, sku: "STY-1", name: "Stylo", quantity: 90, revenue: "22500.00", margin: "9000.00" }],
  receivables: {
    as_of: "2026-03-31", total: "18000.00", count: 2,
    buckets: [
      { key: "0-30", count: 1, amount: "8000.00" }, { key: "31-60", count: 0, amount: "0.00" },
      { key: "61-90", count: 0, amount: "0.00" }, { key: "90+", count: 1, amount: "10000.00" },
    ],
    oldest: [{ number: "FAC-2025-000007", customer_name: "Awa Traoré", issue_date: "2025-10-01", age_days: 181, total: "10000.00", balance: "10000.00" }],
  },
  stock: {
    units: 330, cost_value: "89000.00", sale_value: "124000.00", low_stock_count: 1,
    by_category: [{ name: "Papeterie", articles: 2, units: 300, cost_value: "80000.00", sale_value: "110000.00" }, { name: null, articles: 1, units: 30, cost_value: "9000.00", sale_value: "14000.00" }],
    low_stock: [{ sku: "CAH-1", name: "Cahier", stock: 2, threshold: 10 }],
  },
  purchases: { received_count: 3, received_cost: "42000.00", open_orders_count: 2, open_orders_remaining: "15000.00" },
};
const invoice = {
  id: 1, number: "FAC-2026-000001", status: "issued", total_amount: "25.00", amount_paid: "0.00", balance: "25.00", payments: [],
};
export const sale = {
  id: 1, reference: "VTE-2026-000001", customer: null, customer_name: null, seller_name: "Vanessa Vente",
  sale_type: "purchase", status: "confirmed", sale_date: "2026-03-02T10:00:00Z", reservation_expiry: null,
  discount_amount: "0.00", total_amount: "25.00",
  lines: [{ id: 1, article: 1, article_name: "Stylo", article_sku: "STY-1", quantity: 10, unit_price: "2.50", line_total: "25.00" }],
  invoice,
};
export const employee = {
  id: 1, matricule: "EMP-00001", first_name: "Alice", last_name: "Durand", full_name: "Alice Durand", user: null, username: null,
  phone: "600000000", address: "", hire_date: "2025-01-01", base_salary: "100000.00", status: "active",
  current_status: "active", dismissal_date: null,
};
export const dismissed = { ...employee, id: 2, matricule: "EMP-00002", first_name: "Fred", full_name: "Fred Renvoyé", status: "dismissed", current_status: "dismissed", dismissal_date: "2026-01-05" };
const adminUser = { id: 1, username: "admin", email: "admin@x.io", first_name: "Awa", last_name: "Admin", full_name: "Awa Admin", role: { id: 1, name: "Admin" }, is_active: true, last_login: null };
const sellerUser = { id: 2, username: "vanessa", email: "v@x.io", first_name: "Vanessa", last_name: "Vente", full_name: "Vanessa Vente", role: { id: 2, name: "Vendeur" }, is_active: true, last_login: null };
const roleAdmin = { id: 1, name: "Admin", description: "Accès complet", is_active: true, is_system: true, users_count: 1, permissions: perms({ inventory: "rwd", sales: "rwd", hr: "rwd", settings: "rwd", dashboard: "rwd" }) };
const roleSeller = { id: 2, name: "Vendeur", description: "", is_active: true, is_system: false, users_count: 1, permissions: perms({ sales: "rw", inventory: "r" }) };

export const fixtures = {
  "/inventory/articles/": list([article]),
  "/inventory/categories/": list([category]),
  "/inventory/suppliers/": list([supplier]),
  "/inventory/deliveries/": list([delivery]),
  "/dashboard/report/": report,
  "/dashboard/report/pdf/": "%PDF",
  "/dashboard/report/xlsx/": "PK",
  "/inventory/purchase-orders/": list([purchaseOrder]),
  "/inventory/stock-movements/": list([
    { id: 1, article: 1, article_name: "Stylo", article_sku: "STY-1", movement_type: "adjustment", movement_type_label: "Ajustement", quantity: 5, stock_after: 15, created_by_name: "Marc", note: "Inventaire", created_at: "2026-03-02T10:00:00Z" },
  ]),
  "/inventory/articles/1/movements/": list([
    { id: 7, article: 1, article_name: "Stylo", article_sku: "STY-1", movement_type: "in_delivery", movement_type_label: "Livraison reçue", quantity: 100, stock_after: 110, created_by_name: "Marc", note: "Livraison LIV-1", created_at: "2026-03-02T10:00:00Z" },
  ]),
  "/sales/sales/": list([sale]),
  "/sales/invoices/": list([{ ...invoice, sale: 1, sale_reference: "VTE-2026-000001", customer_name: null, issue_date: "2026-03-02", subtotal: "25.00", tax_amount: "0.00" }]),
  "/sales/customers/": list([{ id: 1, name: "Boutique Soleil", phone: "", email: "", address: "" }]),
  "/sales/payment-methods/": list([{ id: 1, name: "Espèces", is_active: true }, { id: 2, name: "Mobile money", is_active: true }]),
  "/hr/employees/": list([employee, dismissed]),
  "/hr/employees/available-users/": [{ id: 5, username: "lea", full_name: "Léa", role_name: "Vendeur" }],
  "/hr/attendance/": list([]),
  "/hr/attendance/summary/": {
    start: "2026-03-01", end: "2026-03-31",
    results: [
      { employee: 1, employee_name: "Alice Durand", matricule: "EMP-00001", expected_days: 22, present_days: 22, late_days: 1, leave_days: 0, suspended_days: 0, absent_days: 0, attendance_rate: 100 },
      { employee: 3, employee_name: "Ivan Irrégulier", matricule: "EMP-00003", expected_days: 22, present_days: 11, late_days: 0, leave_days: 0, suspended_days: 0, absent_days: 11, attendance_rate: 50 },
    ],
  },
  "/hr/sanctions/": list([]),
  "/hr/leave-types/": list([{ id: 1, name: "Congé payé", is_paid: true, days_per_year: 18 }, { id: 2, name: "Congé maladie", is_paid: true, days_per_year: 0 }]),
  "/hr/leave-requests/": list([
    { id: 1, employee: 1, employee_name: "Alice Durand", matricule: "EMP-00001", leave_type: 1, leave_type_name: "Congé payé", start_date: "2026-03-02", end_date: "2026-03-06", days_count: 5, status: "pending", reason: "", decided_by_name: null, decided_at: null },
  ]),
  "/hr/leave-balances/": list([{ id: 1, employee: 1, employee_name: "Alice Durand", leave_type: 1, leave_type_name: "Congé payé", year: 2026, entitled_days: "18.0", used_days: "5.0", remaining_days: "13.0" }]),
  "/hr/bonuses/": list([
    { id: 1, employee: 1, employee_name: "Alice Durand", matricule: "EMP-00001", year: 2026, bonus_rule: 1, rule_name: "Prime assiduité", amount: "50000.00", computed_details: { attendance_rate: 100, seniority_months: 14, rule: "Prime assiduité" }, status: "draft", paid_at: null },
  ]),
  "/auth/users/": list([adminUser, sellerUser]),
  "/settings/roles/": list([roleAdmin, roleSeller]),
  "/settings/schedule/": list(
    ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"].map((label, i) => ({
      id: i + 1, weekday: i, weekday_label: label, is_working_day: i < 5,
      start_time: i < 5 ? "08:00:00" : null, end_time: i < 5 ? "17:00:00" : null, late_tolerance_min: 10,
    })),
  ),
  "/settings/holidays/": list([{ id: 1, date: "2026-05-01", label: "Fête du travail" }]),
  "/settings/bonus-rules/": list([
    { id: 1, name: "Prime assiduité", rule_type: "fixed", rule_type_label: "Montant fixe", value: "50000.00", min_attendance_pct: "90.00", min_seniority_months: 0, role: null, role_name: null, is_active: true },
  ]),
  "/audit/logs/": list([
    {
      id: 2, timestamp: "2026-11-24T14:30:00Z", actor: 1, actor_name: "Awa Admin", action: "update", action_label: "Modification",
      model_label: "inventory.article", object_id: "1", object_repr: "STY-1 — Stylo", ip_address: "10.0.0.7",
      changes: { sale_price: { old: "2.50", new: "3.00" }, is_active: { old: true, new: false } },
    },
    {
      id: 1, timestamp: "2026-11-24T09:00:00Z", actor: null, actor_name: "Système", action: "create", action_label: "Création",
      model_label: "sales.customer", object_id: "4", object_repr: "Client Test", ip_address: null,
      changes: {},
    },
  ]),
  "/settings/company/": { name: "Ma Société", address: "12 rue du Marché", phone: "", email: "", tax_rate: "0.00" },
};
