import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import LanguageSwitch from "../../components/LanguageSwitch.jsx";
import Pagination from "../../components/Pagination.jsx";
import DataTable from "../../components/DataTable.jsx";
import { formatDate, formatMoney } from "../../utils/format.js";
import { apiErrors } from "../../api/errors.js";
import en from "../en.js";
import { getLanguage, setLanguage, t, tx } from "../index.js";
import { LanguageBoundary, LanguageProvider } from "../LanguageContext.jsx";

beforeEach(() => {
  localStorage.clear();
  setLanguage("fr");
});
afterEach(() => setLanguage("fr"));

describe("traduction", () => {
  it("laisse le français inchangé et remplace les paramètres", () => {
    expect(t("Enregistrer")).toBe("Enregistrer");
    expect(t("Bonjour {name}", { name: "Awa" })).toBe("Bonjour Awa");
  });

  it("traduit en anglais, avec paramètres", () => {
    setLanguage("en");
    expect(t("Enregistrer")).toBe("Save");
    expect(t("Bonjour {name}", { name: "Awa" })).toBe("Hello Awa");
    expect(t("Page {page} sur {pages}", { page: 2, pages: 5 })).toBe("Page 2 of 5");
  });

  it("garde le texte français s'il n'est pas dans le dictionnaire", () => {
    setLanguage("en");
    expect(t("Texte inconnu")).toBe("Texte inconnu");
  });

  it("ne touche pas à ce qui n'est pas du texte", () => {
    setLanguage("en");
    const node = <b>Enregistrer</b>;
    expect(tx(node)).toBe(node);
    expect(tx(42)).toBe(42);
  });

  it("mémorise le choix et ignore une langue inconnue", () => {
    setLanguage("en");
    expect(localStorage.getItem("miniErp.lang")).toBe("en");
    setLanguage("de");
    expect(getLanguage()).toBe("en");
  });

  it("garde les mêmes paramètres dans chaque traduction", () => {
    const params = (text) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort().join(",");
    for (const [fr, english] of Object.entries(en)) {
      expect(params(english), fr).toBe(params(fr));
    }
  });
});

describe("formats", () => {
  it("suivent la langue", () => {
    expect(formatMoney(1234.5)).toMatch(/1\s234,50\s*XAF/);
    expect(formatDate("2026-11-23")).toBe("23/11/2026");
    setLanguage("en");
    expect(formatMoney(1234.5)).toBe("1,234.50 XAF");
    expect(formatDate("2026-11-23")).toBe("23/11/2026");
  });
});

describe("composants partagés", () => {
  it("traduisent leurs libellés", () => {
    setLanguage("en");
    render(
      <>
        <Pagination page={1} count={45} onChange={() => {}} />
        <DataTable columns={[{ key: "n", header: "Référence" }]} rows={[]} empty="Aucune livraison pour le moment." />
      </>,
    );
    expect(screen.getByText("Page 1 of 3 (45 results)")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Next" })).toBeInTheDocument();
    expect(screen.getByText("Reference")).toBeInTheDocument();
    expect(screen.getByText("No deliveries yet.")).toBeInTheDocument();
  });

  it("traduisent les erreurs de l'API, libellé de champ compris", () => {
    setLanguage("en");
    expect(apiErrors({ response: { status: 403, data: {} } })).toEqual(["Your role does not allow this action."]);
    expect(apiErrors({ response: { status: 400, data: { sale_price: ["Required."] } } })).toEqual(["Selling price : Required."]);
  });
});

describe("bouton drapeau", () => {
  // Comme dans l'application, le texte est calculé pendant le rendu du composant.
  const Label = () => <p>{t("Se déconnecter")}</p>;
  const setup = () =>
    render(
      <LanguageProvider>
        <LanguageBoundary>
          <LanguageSwitch />
          <Label />
        </LanguageBoundary>
      </LanguageProvider>,
    );

  it("montre le drapeau français puis le drapeau britannique, et traduit la page", async () => {
    setup();
    const button = screen.getByRole("button", { name: /Langue : français/ });
    expect(button).toHaveAttribute("data-language", "fr");
    expect(screen.getByText("Se déconnecter")).toBeInTheDocument();

    await userEvent.click(button);
    expect(screen.getByRole("button", { name: /Language: English/ })).toHaveAttribute("data-language", "en");
    expect(screen.getByText("Sign out")).toBeInTheDocument();
    expect(document.documentElement.lang).toBe("en");

    await userEvent.click(screen.getByRole("button", { name: /Language: English/ }));
    expect(screen.getByText("Se déconnecter")).toBeInTheDocument();
  });
});
