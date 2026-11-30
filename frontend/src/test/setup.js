import "@testing-library/jest-dom/vitest";

// jsdom n'implémente pas <dialog> : on simule l'ouverture et la fermeture.
if (typeof HTMLDialogElement !== "undefined") {
  HTMLDialogElement.prototype.showModal = function showModal() {
    this.setAttribute("open", "");
  };
  HTMLDialogElement.prototype.close = function close() {
    this.removeAttribute("open");
  };
}
