import AttendancePage from "../hr/AttendancePage.jsx";
import BonusesPage from "../hr/BonusesPage.jsx";
import EmployeesPage from "../hr/EmployeesPage.jsx";
import LeavesPage from "../hr/LeavesPage.jsx";
import SanctionsPage from "../hr/SanctionsPage.jsx";
import { api, confirmWith, dialog, lastCall, rowOf, screen, setup, today, userEvent, waitFor, within } from "./helpers.jsx";

vi.mock("../../api/client.js", async () => (await import("./mockApi.js")).clientMock);
vi.mock("../auth/AuthContext.jsx", async () => (await import("./mockApi.js")).authMock);

afterEach(() => vi.restoreAllMocks());

describe("Employés", () => {
  it("liste les employés avec leur statut ; un employé renvoyé n'est plus modifiable", async () => {
    setup(<EmployeesPage />);
    const alice = await rowOf("Alice Durand");
    expect(within(alice).getByText("Actif")).toBeInTheDocument();
    expect(within(alice).getByText("Modifier")).toBeInTheDocument();

    const fred = await rowOf("Fred Renvoyé");
    expect(within(fred).getByText("Renvoyé")).toBeInTheDocument();
    expect(within(fred).queryByText("Modifier")).not.toBeInTheDocument();
    expect(within(fred).getByText(/Départ le/)).toBeInTheDocument();
  });

  it("crée un employé rattaché à un compte disponible", async () => {
    setup(<EmployeesPage />);
    await screen.findByText("Alice Durand");

    await userEvent.click(screen.getByText("Nouvel employé"));
    await userEvent.type(dialog().getByLabelText("Prénom"), "Paul");
    await userEvent.type(dialog().getByLabelText("Nom"), "Martin");
    await userEvent.type(dialog().getByLabelText("Date d'embauche"), "2026-02-01");
    await userEvent.type(dialog().getByLabelText("Salaire de base"), "150000");
    await waitFor(() => expect(within(dialog().getByLabelText(/Compte de connexion/)).getByRole("option", { name: "lea (Vendeur)" })).toBeInTheDocument());
    await userEvent.selectOptions(dialog().getByLabelText(/Compte de connexion/), "lea (Vendeur)");
    await userEvent.click(dialog().getByText("Enregistrer"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(lastCall("post")).toEqual([
      "/hr/employees/",
      { first_name: "Paul", last_name: "Martin", hire_date: "2026-02-01", base_salary: "150000", phone: "", matricule: "", user: 5, address: "" },
    ]);
  });

  it("modifie un employé sans pouvoir changer le matricule", async () => {
    setup(<EmployeesPage />);
    await userEvent.click(within(await rowOf("Alice Durand")).getByText("Modifier"));

    expect(dialog().getByLabelText(/Matricule/)).toBeDisabled();
    await userEvent.clear(dialog().getByLabelText("Téléphone"));
    await userEvent.type(dialog().getByLabelText("Téléphone"), "611111111");
    await userEvent.click(dialog().getByText("Enregistrer"));

    await waitFor(() => expect(api.patch).toHaveBeenCalled());
    const [url, body] = lastCall("patch");
    expect(url).toBe("/hr/employees/1/");
    expect(body).toMatchObject({ phone: "611111111", first_name: "Alice" });
    expect(body).not.toHaveProperty("matricule");
  });
});

describe("Présences", () => {
  it("saisit une présence : statut automatique, heures vides envoyées à null", async () => {
    setup(<AttendancePage />);
    const row = await rowOf("Alice Durand");
    expect(within(row).getByText("Non saisi")).toBeInTheDocument();

    await userEvent.click(within(row).getByText("Saisir"));
    await userEvent.type(dialog().getByLabelText("Arrivée"), "08:30");
    await userEvent.click(dialog().getByText("Enregistrer"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    const [url, body] = lastCall("post");
    expect(url).toBe("/hr/attendance/");
    expect(body).toEqual({ employee: 1, date: today(), check_in: "08:30", check_out: null, note: "", status: undefined });
  });

  it("modifie et supprime une présence existante ; congés et mises à pied sont automatiques", async () => {
    confirmWith(true);
    setup(<AttendancePage />, {
      "/hr/attendance/": {
        count: 1,
        results: [{ id: 9, employee: 1, employee_name: "Alice Durand", date: today(), check_in: "08:30:00", check_out: null, status: "late", late_minutes: 30, note: "Bus" }],
      },
      "/hr/employees/": { count: 2, results: [
        { id: 1, matricule: "EMP-00001", full_name: "Alice Durand" },
        { id: 2, matricule: "EMP-00002", full_name: "Bob Leroy" },
      ] },
    });
    const row = await rowOf("Alice Durand");
    expect(within(row).getByText("En retard")).toBeInTheDocument();
    expect(within(row).getByText("30 min")).toBeInTheDocument();

    await userEvent.click(within(row).getByText("Modifier"));
    expect(dialog().getByLabelText("Arrivée")).toHaveValue("08:30");
    await userEvent.click(dialog().getByText("Supprimer"));
    await waitFor(() => expect(api.delete).toHaveBeenCalledWith("/hr/attendance/9/"));
  });

  it("ne propose pas de saisie manuelle pour un congé", async () => {
    setup(<AttendancePage />, {
      "/hr/attendance/": { count: 1, results: [{ id: 3, employee: 1, date: today(), check_in: null, check_out: null, status: "leave", late_minutes: 0, note: "Congé payé" }] },
    });
    const row = await rowOf("Alice Durand");
    expect(within(row).getByText("En congé")).toBeInTheDocument();
    expect(within(row).queryByText("Modifier")).not.toBeInTheDocument();
    expect(within(row).queryByText("Saisir")).not.toBeInTheDocument();
  });

  it("la synthèse désigne le plus et le moins assidu", async () => {
    setup(<AttendancePage />);
    await screen.findByText("Alice Durand");
    await userEvent.click(screen.getByText("Synthèse"));

    const best = await rowOf("Alice Durand");
    expect(within(best).getByText("Le plus assidu")).toBeInTheDocument();
    const worst = await rowOf("Ivan Irrégulier");
    expect(within(worst).getByText("Le moins assidu")).toBeInTheDocument();
    expect(api.get).toHaveBeenCalledWith("/hr/attendance/summary/", { params: expect.objectContaining({ month: expect.any(String) }) });
  });
});

describe("Sanctions", () => {
  async function openForm() {
    setup(<SanctionsPage />);
    await userEvent.click(await screen.findByText("Nouvelle sanction"));
    await waitFor(() => expect(within(dialog().getByLabelText("Employé")).getByRole("option", { name: /Alice Durand/ })).toBeInTheDocument());
    await userEvent.selectOptions(dialog().getByLabelText("Employé"), "Alice Durand (EMP-00001)");
    await userEvent.type(dialog().getByLabelText("Motif"), "Retards répétés");
  }

  it("enregistre un avertissement sans date de fin", async () => {
    await openForm();
    expect(dialog().queryByLabelText(/Fin de la mise à pied/)).not.toBeInTheDocument();
    await userEvent.click(dialog().getByText("Enregistrer la sanction"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(lastCall("post")).toEqual(["/hr/sanctions/", { employee: 1, sanction_type: "warning", start_date: today(), reason: "Retards répétés" }]);
  });

  it("une mise à pied demande une date de fin", async () => {
    await openForm();
    await userEvent.selectOptions(dialog().getByLabelText("Type de sanction"), "Mise à pied");

    expect(dialog().getByLabelText(/Fin de la mise à pied/)).toBeInTheDocument();
    expect(dialog().getByText(/ne peut pas poser de congé/)).toBeInTheDocument();
  });

  it("un renvoi exige une confirmation et prévient de ses conséquences", async () => {
    const confirm = confirmWith(false);
    await openForm();
    await userEvent.selectOptions(dialog().getByLabelText("Type de sanction"), "Renvoi");

    expect(dialog().getByLabelText(/Date d'effet/)).toBeInTheDocument();
    expect(dialog().getByText(/Le renvoi est définitif/)).toBeInTheDocument();
    expect(dialog().getByText("Enregistrer la sanction")).toHaveClass("btn--danger");

    await userEvent.click(dialog().getByText("Enregistrer la sanction"));
    expect(confirm).toHaveBeenCalledWith("Renvoyer Alice Durand ? Cette décision est définitive.");
    expect(api.post).not.toHaveBeenCalled();

    confirm.mockReturnValue(true);
    await userEvent.click(dialog().getByText("Enregistrer la sanction"));
    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(lastCall("post")[1]).toMatchObject({ sanction_type: "dismissal" });
    expect(lastCall("post")[1]).not.toHaveProperty("end_date");
  });
});

describe("Congés", () => {
  it("approuve, refuse et annule depuis la liste des demandes", async () => {
    confirmWith(true);
    setup(<LeavesPage />);
    const row = await rowOf("Alice Durand");
    expect(within(row).getByText("En attente")).toBeInTheDocument();

    await userEvent.click(within(row).getByText("Approuver"));
    await waitFor(() => expect(lastCall("post")[0]).toBe("/hr/leave-requests/1/approve/"));
    await userEvent.click(within(await rowOf("Alice Durand")).getByText("Refuser"));
    await waitFor(() => expect(lastCall("post")[0]).toBe("/hr/leave-requests/1/reject/"));
    await userEvent.click(within(await rowOf("Alice Durand")).getByText("Annuler"));
    await waitFor(() => expect(lastCall("post")[0]).toBe("/hr/leave-requests/1/cancel/"));
  });

  it("crée une demande en affichant le droit annuel du type choisi", async () => {
    setup(<LeavesPage />);
    await userEvent.click(await screen.findByText("Nouvelle demande"));
    await waitFor(() => expect(within(dialog().getByLabelText("Employé")).getByRole("option", { name: /Alice Durand/ })).toBeInTheDocument());
    await userEvent.selectOptions(dialog().getByLabelText("Employé"), "Alice Durand (EMP-00001)");
    await waitFor(() => expect(within(dialog().getByLabelText(/Type de congé/)).getByRole("option", { name: "Congé payé" })).toBeInTheDocument());
    await userEvent.selectOptions(dialog().getByLabelText(/Type de congé/), "Congé payé");

    expect(dialog().getByText("18 jours par an, payés.")).toBeInTheDocument();
    await userEvent.click(dialog().getByText("Envoyer la demande"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(lastCall("post")).toEqual(["/hr/leave-requests/", { employee: 1, leave_type: 1, start_date: today(), end_date: today(), reason: "" }]);
  });

  it("affiche les soldes de congés", async () => {
    setup(<LeavesPage />);
    await screen.findByText("Alice Durand");
    await userEvent.click(screen.getByText("Soldes"));

    expect(await screen.findByText("13")).toBeInTheDocument(); // jours restants
    expect(api.get).toHaveBeenCalledWith("/hr/leave-balances/", { params: expect.objectContaining({ year: new Date().getFullYear(), page: 1 }) });
  });

  it("un rôle en lecture seule ne voit aucun bouton de décision", async () => {
    setup(<LeavesPage />, {}, { write: false });
    await rowOf("Alice Durand");
    expect(screen.queryByText("Approuver")).not.toBeInTheDocument();
    expect(screen.queryByText("Nouvelle demande")).not.toBeInTheDocument();
  });
});

describe("Primes", () => {
  it("calcule les primes de l'année affichée puis valide et paie", async () => {
    confirmWith(true);
    setup(<BonusesPage />);
    const year = new Date().getFullYear();
    await screen.findByText("Alice Durand");

    await userEvent.click(screen.getByText(`Calculer les primes ${year}`));
    await waitFor(() => expect(api.post).toHaveBeenLastCalledWith("/hr/bonuses/compute/", { year }));

    await userEvent.click(within(await rowOf("Alice Durand")).getByText("Valider"));
    await waitFor(() => expect(lastCall("post")[0]).toBe("/hr/bonuses/1/validate/"));
    expect(screen.getByText(/Total de cette page/)).toBeInTheDocument();
  });

  it("propose le paiement d'une prime validée", async () => {
    confirmWith(true);
    setup(<BonusesPage />, {
      "/hr/bonuses/": { count: 1, results: [{ id: 4, employee: 1, employee_name: "Alice Durand", matricule: "EMP-00001", year: 2025, rule_name: "Prime", amount: "50000.00", computed_details: { attendance_rate: 100, seniority_months: 12 }, status: "validated", paid_at: null }] },
    });
    await userEvent.click(within(await rowOf("Alice Durand")).getByText("Marquer payée"));
    await waitFor(() => expect(lastCall("post")[0]).toBe("/hr/bonuses/4/pay/"));
  });

  it("le changement d'année recharge la liste", async () => {
    setup(<BonusesPage />);
    await screen.findByText("Alice Durand");
    await userEvent.clear(screen.getByLabelText("Année"));
    await userEvent.type(screen.getByLabelText("Année"), "2025");
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith("/hr/bonuses/", { params: expect.objectContaining({ year: "2025", ordering: "-amount" }) }));
  });
});
