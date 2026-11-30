// Correspondance entre les modules renvoyés par l'API (clé) et l'interface.
export const MODULES = {
  inventory: {
    path: "/inventory",
    sections: [["articles", "Articles"], ["suppliers", "Fournisseurs"], ["deliveries", "Livraisons"], ["movements", "Mouvements de stock"], ["categories", "Catégories"], ["purchase-orders", "Commandes"]],
    icon: "inventory",
    summary: "Stock, livraisons et fournisseurs.",
    planned: ["Articles", "Fournisseurs", "Livraisons", "Mouvements de stock"],
  },
  sales: {
    path: "/sales",
    sections: [["sales", "Ventes"], ["invoices", "Factures"], ["customers", "Clients"]],
    icon: "sales",
    summary: "Ventes, réservations, factures et paiements.",
    planned: ["Ventes et réservations", "Factures", "Types de paiement", "Clients"],
  },
  hr: {
    path: "/hr",
    sections: [["employees", "Employés"], ["attendance", "Présences"], ["sanctions", "Sanctions"], ["leaves", "Congés"], ["bonuses", "Primes"]],
    icon: "hr",
    summary: "Présences, sanctions, congés payés et primes.",
    planned: ["Employés", "Présences", "Avertissements et mises à pied", "Congés", "Primes annuelles"],
  },
  settings: {
    path: "/settings",
    sections: [["users", "Utilisateurs"], ["roles", "Rôles et droits"], ["schedule", "Emploi du temps"], ["bonus-rules", "Règles de prime"], ["company", "Entreprise"], ["audit", "Journal d'audit"]],
    icon: "settings",
    summary: "Rôles, emploi du temps et règles de primes.",
    planned: ["Comptes utilisateurs", "Rôles et droits", "Emploi du temps", "Règles de primes", "Journal d'audit"],
  },
  dashboard: {
    path: "/dashboard",
    sections: [["overview", "Vue d'ensemble"], ["report", "Rapport de gestion"]],
    icon: "dashboard",
    summary: "Totaux, courbes annuelles et indicateurs.",
    planned: ["Totaux employés, articles, fournisseurs", "Ventes de l'année", "Livraisons de l'année", "Article le plus vendu", "Présence du personnel", "Rapport de gestion"],
  },
};

export function permissionLabel(module) {
  if (module.can_delete) return "Lecture, écriture et suppression";
  if (module.can_write) return "Lecture et écriture";
  return "Lecture seule";
}
