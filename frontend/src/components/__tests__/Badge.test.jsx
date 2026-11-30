import { render, screen } from "@testing-library/react";

import Badge, { ActiveBadge } from "../Badge.jsx";
import SegmentedControl from "../SegmentedControl.jsx";

describe("Badge", () => {
  const map = { pending: ["En attente", "badge badge--warn"] };

  it("affiche le libellé et la classe de la valeur", () => {
    render(<Badge map={map} value="pending" />);
    expect(screen.getByText("En attente")).toHaveClass("badge--warn");
  });

  it("affiche une valeur inconnue telle quelle", () => {
    render(<Badge map={map} value="autre" />);
    expect(screen.getByText("autre")).toHaveClass("badge");
  });

  it("ActiveBadge distingue actif et désactivé", () => {
    render(<><ActiveBadge value /><ActiveBadge value={false} off="Inactive" /></>);
    expect(screen.getByText("Actif")).toHaveClass("badge--ok");
    expect(screen.getByText("Inactive")).toHaveClass("badge--muted");
  });
});

describe("SegmentedControl", () => {
  it("indique la vue active et notifie le changement", async () => {
    const { default: userEvent } = await import("@testing-library/user-event");
    const onChange = vi.fn();
    render(<SegmentedControl options={[{ value: "a", label: "Saisie" }, { value: "b", label: "Synthèse" }]} value="a" onChange={onChange} />);

    expect(screen.getByText("Saisie")).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(screen.getByText("Synthèse"));
    expect(onChange).toHaveBeenCalledWith("b");
  });
});
