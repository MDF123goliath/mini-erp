import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import DataTable from "../DataTable.jsx";

const columns = [
  { key: "name", header: "Nom", sub: (r) => r.sku },
  { key: "price", header: "Prix", align: "end", format: (v) => `${v} €` },
  { key: "category", header: "Catégorie" },
  { key: "flag", header: "État", render: (r) => <strong>{r.active ? "Actif" : "Inactif"}</strong> },
];
const rows = [
  { id: 1, name: "Stylo", sku: "STY-1", price: 2, category: null, active: true },
  { id: 2, name: "Cahier", sku: "CAH-1", price: 5, category: "Papeterie", active: false },
];

describe("DataTable", () => {
  it("affiche les colonnes décrites : valeur, format, rendu libre et seconde ligne", () => {
    render(<DataTable columns={columns} rows={rows} />);
    const cells = within(screen.getAllByRole("row")[1]).getAllByRole("cell");
    expect(cells[0]).toHaveTextContent("StyloSTY-1");
    expect(cells[1]).toHaveTextContent("2 €");
    expect(cells[1]).toHaveClass("num");
    expect(cells[2]).toHaveTextContent("—"); // valeur absente
    expect(cells[3]).toHaveTextContent("Actif");
    expect(screen.getByText("Inactif").tagName).toBe("STRONG");
  });

  it("ajoute une colonne d'actions quand on en décrit", () => {
    render(<DataTable columns={columns} rows={rows} actions={(row) => <button>Ouvrir {row.name}</button>} />);
    expect(screen.getByText("Ouvrir Stylo")).toBeInTheDocument();
    expect(screen.getByText("Ouvrir Cahier")).toBeInTheDocument();
    expect(screen.getAllByRole("columnheader")).toHaveLength(columns.length + 1);
  });

  it("affiche le message vide, sauf pendant le chargement", () => {
    const { rerender } = render(<DataTable columns={columns} rows={[]} empty="Rien ici." />);
    expect(screen.getByText("Rien ici.")).toBeInTheDocument();
    rerender(<DataTable columns={columns} rows={[]} empty="Rien ici." loading />);
    expect(screen.queryByText("Rien ici.")).not.toBeInTheDocument();
  });

  it("affiche l'erreur et la pagination", async () => {
    const onPageChange = vi.fn();
    render(
      <DataTable columns={columns} rows={rows} error="Panne" page={1} count={45} onPageChange={onPageChange} />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Panne");
    expect(screen.getByText(/Page 1 sur 3/)).toBeInTheDocument();
    await userEvent.click(screen.getByText("Suivant"));
    expect(onPageChange).toHaveBeenCalledWith(2);
  });

  it("n'affiche pas de pagination sans onPageChange", () => {
    render(<DataTable columns={columns} rows={rows} count={45} />);
    expect(screen.queryByText("Suivant")).not.toBeInTheDocument();
  });
});
