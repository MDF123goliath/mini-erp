import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import Button from "../Button.jsx";

describe("Button", () => {
  it("applique la variante et la taille", () => {
    render(
      <>
        <Button>Neutre</Button>
        <Button variant="primary" size="small">Principal</Button>
        <Button variant="link-danger">Supprimer</Button>
      </>,
    );
    expect(screen.getByText("Neutre")).toHaveClass("btn");
    expect(screen.getByText("Principal")).toHaveClass("btn", "btn--primary", "btn--small");
    expect(screen.getByText("Supprimer")).toHaveClass("link-button", "link-button--danger");
  });

  it("n'est jamais un bouton d'envoi par accident", () => {
    render(<Button>OK</Button>);
    expect(screen.getByText("OK")).toHaveAttribute("type", "button");
  });

  it("se désactive et change de libellé pendant le chargement", async () => {
    const onClick = vi.fn();
    render(<Button loading loadingLabel="Envoi…" onClick={onClick}>Envoyer</Button>);
    const button = screen.getByText("Envoi…");
    expect(button).toBeDisabled();
    await userEvent.click(button);
    expect(onClick).not.toHaveBeenCalled();
  });
});
