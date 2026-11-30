import { t } from "../i18n/index.js";

// Transforme une erreur Axios (réponse DRF) en messages lisibles.
const FIELD_LABELS = {
  sku: "Référence",
  name: "Nom",
  description: "Description",
  category: "Catégorie",
  unit: "Unité",
  purchase_price: "Prix d'achat",
  sale_price: "Prix de vente",
  alert_threshold: "Seuil d'alerte",
  quantity: "Quantité",
  unit_cost: "Coût unitaire",
  supplier: "Fournisseur",
  delivery_date: "Date",
  lines: "Articles",
  article: "Article",
  contact_name: "Contact",
  email: "E-mail",
  phone: "Téléphone",
  address: "Adresse",
  parent: "Catégorie parente",
  note: "Note",
  discount_amount: "Remise",
  reservation_expiry: "Date limite",
  sale_type: "Type",
  customer: "Client",
  amount: "Montant",
  payment_method: "Moyen de paiement",
  transaction_ref: "Référence du paiement",
  invoice: "Facture",
  first_name: "Prénom",
  last_name: "Nom",
  matricule: "Matricule",
  hire_date: "Date d'embauche",
  base_salary: "Salaire de base",
  user: "Compte",
  employee: "Employé",
  date: "Date",
  check_in: "Heure d'arrivée",
  check_out: "Heure de départ",
  status: "Statut",
  reason: "Motif",
  start_date: "Début",
  end_date: "Fin",
  sanction_type: "Type de sanction",
  leave_type: "Type de congé",
  year: "Année",
  username: "Identifiant",
  password: "Mot de passe",
  role: "Rôle",
  is_active: "Actif",
  permissions: "Droits",
  tax_rate: "Taux de taxe",
  label: "Libellé",
  value: "Valeur",
  rule_type: "Type de règle",
  min_attendance_pct: "Assiduité minimale",
  min_seniority_months: "Ancienneté minimale",
  late_tolerance_min: "Tolérance de retard",
  start_time: "Heure de début",
  end_time: "Heure de fin",
};

function collect(value, label, out) {
  if (Array.isArray(value)) {
    value.forEach((item) => collect(item, label, out));
  } else if (value && typeof value === "object") {
    Object.entries(value).forEach(([key, item]) => {
      const next = key === "non_field_errors" ? label : t(FIELD_LABELS[key] ?? key);
      collect(item, next, out);
    });
  } else if (typeof value === "string") {
    out.push(label ? `${label} : ${t(value)}` : t(value));
  }
}

export function apiErrors(error) {
  if (!error.response) return [t("Le serveur ne répond pas. Vérifiez qu'il est démarré.")];
  const { status, data } = error.response;
  if (status === 403) return [t("Votre rôle ne permet pas cette action.")];
  if (data?.detail) return [t(data.detail)];
  const out = [];
  collect(data, "", out);
  return out.length ? [...new Set(out)] : [t("Une erreur est survenue. Réessayez.")];
}

export const apiError = (error) => apiErrors(error).join(" ");
