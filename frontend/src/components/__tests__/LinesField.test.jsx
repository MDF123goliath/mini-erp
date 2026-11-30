import { useState } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import LinesField from "../LinesField.jsx";
import { makeLine } from "../makeLine.js";

const articles = [{ value: 1, label: "Stylo" }, { value: 2, label: "Cahier" }];
const columns = [
  { name: "article", label: "Article", type: "select", options: articles, required: true },
  { name: "quantity", label: "Quantité", type: "number", min: 1 },
  { name: "total", label: "Total", type: "static", render: (line) => String((Number(line.quantity) || 0) * 10) },
];

function Harness({ onChange }) {
  const [lines, setLines] = useState([makeLine({ article: "", quantity: "1" })]);
  return <LinesField value={lines} onChange={(next) => { setLines(next); onChange(next); }} columns={columns} defaults={{ quantity: "1" }} />;
}

describe("LinesField", () => {
  it("ajoute et retire des lignes, mais garde toujours la dernière", async () => {
    render(<Harness onChange={vi.fn()} />);
    expect(screen.getAllByLabelText("Article")).toHaveLength(1);
    expect(screen.getByText("Retirer")).toBeDisabled();

    await userEvent.click(screen.getByText("Ajouter une ligne"));
    expect(screen.getAllByLabelText("Article")).toHaveLength(2);

    await userEvent.click(screen.getAllByText("Retirer")[0]);
    expect(screen.getAllByLabelText("Article")).toHaveLength(1);
  });

  it("remonte les valeurs saisies et recalcule les colonnes calculées", async () => {
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);

    await userEvent.selectOptions(screen.getByLabelText("Article"), "Cahier");
    await userEvent.clear(screen.getByLabelText("Quantité"));
    await userEvent.type(screen.getByLabelText("Quantité"), "4");

    const last = onChange.mock.calls.at(-1)[0][0];
    expect(last).toMatchObject({ article: "2", quantity: "4" });
    expect(screen.getByDisplayValue("40")).toBeInTheDocument(); // colonne calculée
  });

  it("n'affiche aucun bouton d'édition en lecture seule", () => {
    render(<LinesField value={[makeLine({ article: 1, quantity: 2 })]} onChange={vi.fn()} columns={columns} disabled />);
    expect(screen.queryByText("Ajouter une ligne")).not.toBeInTheDocument();
    expect(screen.queryByText("Retirer")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Article")).toBeDisabled();
  });
});
