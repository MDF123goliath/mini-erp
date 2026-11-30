/** Carte d'indicateur : une valeur et son libellé. `alert` la colore en orange, `compact` réduit les montants. */
export default function Figure({ value, label, alert = false, compact = false }) {
  const classes = ["figure", alert && "figure--alert", compact && "figure--compact"].filter(Boolean).join(" ");
  return (
    <div className={classes}>
      <div className="figure__value">{value}</div>
      <div className="figure__label">{label}</div>
    </div>
  );
}
