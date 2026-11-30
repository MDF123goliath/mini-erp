// Statuts des ventes et des factures : { valeur: [libellé, classe] }, à afficher avec <Badge />.
export const SALE_STATUS = {
  pending: ["En attente", "badge badge--warn"],
  confirmed: ["Confirmée", "badge"],
  paid: ["Payée", "badge badge--ok"],
  cancelled: ["Annulée", "badge badge--muted"],
  expired: ["Expirée", "badge badge--muted"],
};

export const INVOICE_STATUS = {
  issued: ["Émise", "badge"],
  paid: ["Payée", "badge badge--ok"],
  cancelled: ["Annulée", "badge badge--muted"],
};
