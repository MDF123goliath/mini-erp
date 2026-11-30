import Alert from "./Alert.jsx";
import Pagination from "./Pagination.jsx";
import { tx } from "../i18n/index.js";

const cellValue = (column, row) => {
  if (column.render) return column.render(row);
  const raw = column.accessor ? column.accessor(row) : row[column.key];
  const value = column.format ? column.format(raw, row) : raw;
  return value === null || value === undefined || value === "" ? "—" : value;
};

/**
 * Tableau piloté par la description des colonnes.
 *
 * columns : [{ key, header, accessor?(row), format?(valeur, row), render?(row), sub?(row),
 *              align: "end", nowrap, className }]
 *   - sub(row) : seconde ligne en gris sous la valeur
 * actions(row) : contenu de la dernière colonne (boutons de la ligne)
 * page / count / onPageChange : active la pagination (count = nombre total de résultats)
 */
export default function DataTable({
  columns,
  rows,
  rowKey = "id",
  loading = false,
  error,
  empty = "Aucune donnée.",
  actions,
  page,
  count,
  pageSize = 20,
  onPageChange,
}) {
  const cellClass = (column) =>
    [column.align === "end" ? "num" : "", column.nowrap ? "nowrap" : "", column.className ?? ""]
      .filter(Boolean)
      .join(" ") || undefined;

  return (
    <>
      <Alert messages={error} />
      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              {columns.map((column) => (
                <th key={column.key} className={column.align === "end" ? "num" : undefined}>
                  {tx(column.header)}
                </th>
              ))}
              {actions && <th />}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={typeof rowKey === "function" ? rowKey(row) : row[rowKey]}>
                {columns.map((column) => (
                  <td key={column.key} className={cellClass(column)}>
                    {cellValue(column, row)}
                    {column.sub && column.sub(row) ? <span className="sub">{column.sub(row)}</span> : null}
                  </td>
                ))}
                {actions && <td className="actions">{actions(row)}</td>}
              </tr>
            ))}
          </tbody>
        </table>
        {!loading && rows.length === 0 && <p className="empty">{tx(empty)}</p>}
      </div>
      {count !== undefined && onPageChange && (
        <Pagination page={page} count={count} pageSize={pageSize} onChange={onPageChange} />
      )}
    </>
  );
}
