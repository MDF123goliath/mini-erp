import { tx } from "../i18n/index.js";

const VARIANTS = {
  default: "btn",
  primary: "btn btn--primary",
  danger: "btn btn--danger",
  link: "link-button",
  "link-danger": "link-button link-button--danger",
};

/**
 * Bouton unique de l'application.
 * variant : default | primary | danger | link | link-danger ; size="small" pour les boutons compacts.
 * loading : désactive le bouton et affiche loadingLabel à la place du contenu.
 */
export default function Button({
  variant = "default",
  size,
  loading = false,
  loadingLabel,
  type = "button",
  className = "",
  disabled = false,
  children,
  ...rest
}) {
  const base = VARIANTS[variant] ?? VARIANTS.default;
  const small = size === "small" && base.startsWith("btn") ? " btn--small" : "";
  return (
    <button
      type={type}
      className={`${base}${small}${className ? ` ${className}` : ""}`}
      disabled={disabled || loading}
      {...rest}
    >
      {tx(loading && loadingLabel ? loadingLabel : children)}
    </button>
  );
}
