let counter = 0;

/** Nouvelle ligne avec une clé stable (utile pour React lors des ajouts et suppressions). */
export const makeLine = (values = {}) => ({ key: ++counter, ...values });
