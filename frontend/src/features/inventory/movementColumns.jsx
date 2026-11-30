import { formatDateTime } from "../../utils/format.js";
import { t } from "../../i18n/index.js";

const signed = (quantity) => (quantity > 0 ? `+${quantity}` : String(quantity));

/** Colonnes communes à l'historique d'un article et au journal global des mouvements. */
export const dateColumn = { key: "created_at", header: "Date", format: formatDateTime, nowrap: true };

export const detailColumns = [
  { key: "type", header: "Type", accessor: (m) => t(m.movement_type_label) },
  {
    key: "quantity",
    header: "Quantité",
    align: "end",
    render: (m) => <span className={m.quantity > 0 ? "positive" : "negative"}>{signed(m.quantity)}</span>,
  },
  { key: "stock_after", header: "Stock après", align: "end" },
  { key: "created_by_name", header: "Par" },
  { key: "note", header: "Note" },
];
