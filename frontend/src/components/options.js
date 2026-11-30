/** Transforme une liste d'objets de l'API en options { value, label } pour un champ « select ». */
export const toOptions = (items = [], label = (item) => item.name, value = (item) => item.id) =>
  items.map((item) => ({ value: value(item), label: label(item) }));

/** Même chose à partir d'un dictionnaire { clé: [libellé, classe] } (badges de statut). */
export const optionsFromMap = (map) =>
  Object.entries(map).map(([value, [label]]) => ({ value, label }));
