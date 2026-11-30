import { getLocale, t } from "../../i18n/index.js";
import { monthNames, monthsLong } from "../../utils/months.js";

const W = 720;
const H = 270;
const M = { left: 58, right: 8, top: 12, bottom: 30 };

// Graduations rondes : un pas de 1, 2, 5 ou 10 × une puissance de dix (environ quatre intervalles).
function niceScale(max) {
  if (max <= 0) return { top: 1, ticks: [0, 1] };
  const raw = max / 4;
  const exponent = 10 ** Math.floor(Math.log10(raw));
  const fraction = raw / exponent;
  const step = (fraction <= 1 ? 1 : fraction <= 2 ? 2 : fraction <= 5 ? 5 : 10) * exponent;
  const count = Math.ceil(max / step);
  return { top: step * count, ticks: Array.from({ length: count + 1 }, (_, i) => i * step) };
}

/**
 * Histogramme des douze mois, en SVG (sans bibliothèque).
 * values : 12 nombres ; formatValue : libellé complet d'une valeur ; columns/rows : tableau de secours.
 */
export default function MonthlyChart({ title, values, formatValue, columns, rows, labels, longLabels }) {
  const compact = new Intl.NumberFormat(getLocale(), { notation: "compact", maximumFractionDigits: 1 });
  const MONTHS = labels ?? monthNames("short");
  const MONTHS_LONG = longLabels ?? labels ?? monthsLong();
  // Sur une longue période, on n'écrit qu'un libellé sur n pour rester lisible.
  const labelStep = Math.ceil(values.length / 12);
  const plotW = W - M.left - M.right;
  const plotH = H - M.top - M.bottom;
  const max = Math.max(...values, 0);
  const { top, ticks } = niceScale(max);
  const band = plotW / values.length;
  const barW = band * 0.6;
  const y = (value) => M.top + plotH - (value / top) * plotH;
  const peak = max > 0 ? values.indexOf(max) : -1;

  return (
    <>
      <div className="chart-scroll">
        <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={title}>
          {ticks.map((tick) => (
            <g key={tick}>
              <line className="grid" x1={M.left} x2={W - M.right} y1={y(tick)} y2={y(tick)} />
              <text x={M.left - 8} y={y(tick) + 4} textAnchor="end">
                {compact.format(tick)}
              </text>
            </g>
          ))}
          {values.map((value, index) => {
            const height = (value / top) * plotH;
            const x = M.left + index * band + (band - barW) / 2;
            return (
              <g key={`${MONTHS_LONG[index]}-${index}`}>
                <title>{`${MONTHS_LONG[index]} : ${formatValue(value)}`}</title>
                <rect
                  className={index === peak ? "bar bar--max" : "bar"}
                  x={x}
                  y={M.top + plotH - height}
                  width={barW}
                  height={height}
                />
                {index % labelStep === 0 && (
                  <text x={x + barW / 2} y={H - 10} textAnchor="middle">
                    {MONTHS[index]}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      </div>
      <details className="chart-details">
        <summary>{t("Voir les valeurs mois par mois")}</summary>
        <table className="table">
          <thead>
            <tr>
              {columns.map((c, i) => (
                <th key={c} className={i > 0 ? "num" : undefined}>
                  {t(c)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, r) => (
              <tr key={`${MONTHS_LONG[r]}-${r}`}>
                {row.map((cell, i) => (
                  <td key={columns[i]} className={i > 0 ? "num" : undefined}>
                    {cell}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </>
  );
}

