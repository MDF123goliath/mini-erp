// Statuts du module Personnel : { valeur: [libellé, classe] }, à afficher avec <Badge />.
export const EMPLOYEE_STATUS = {
  active: ["Actif", "badge badge--ok"],
  suspended: ["Mis à pied", "badge badge--warn"],
  dismissed: ["Renvoyé", "badge badge--danger"],
};
export const ATTENDANCE_STATUS = {
  present: ["Présent", "badge badge--ok"],
  late: ["En retard", "badge badge--warn"],
  absent: ["Absent", "badge badge--danger"],
  leave: ["En congé", "badge"],
  suspended: ["Mis à pied", "badge badge--muted"],
};
export const SANCTION_TYPE = {
  warning: ["Avertissement", "badge badge--warn"],
  suspension: ["Mise à pied", "badge badge--danger"],
  dismissal: ["Renvoi", "badge badge--danger"],
};
export const LEAVE_STATUS = {
  pending: ["En attente", "badge badge--warn"],
  approved: ["Approuvé", "badge badge--ok"],
  rejected: ["Refusé", "badge badge--muted"],
  cancelled: ["Annulé", "badge badge--muted"],
};
export const BONUS_STATUS = {
  draft: ["Brouillon", "badge badge--warn"],
  validated: ["Validée", "badge"],
  paid: ["Payée", "badge badge--ok"],
};
