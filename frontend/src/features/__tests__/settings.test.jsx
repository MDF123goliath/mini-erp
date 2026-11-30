import BonusRulesPage from "../settings/BonusRulesPage.jsx";
import CompanyPage from "../settings/CompanyPage.jsx";
import RolesPage from "../settings/RolesPage.jsx";
import SchedulePage from "../settings/SchedulePage.jsx";
import UsersPage from "../settings/UsersPage.jsx";
import { api, confirmWith, dialog, lastCall, rowOf, screen, setup, userEvent, waitFor, within } from "./helpers.jsx";

vi.mock("../../api/client.js", async () => (await import("./mockApi.js")).clientMock);
vi.mock("../auth/AuthContext.jsx", async () => (await import("./mockApi.js")).authMock);

afterEach(() => vi.restoreAllMocks());

const waitForOption = (select, name) => waitFor(() => expect(within(select).getByRole("option", { name })).toBeInTheDocument());

describe("Utilisateurs", () => {
  it("repère son propre compte et le protège : ni rôle ni activation modifiables", async () => {
    setup(<UsersPage />);
    const mine = await rowOf("Awa Admin");
    expect(within(mine).getByText("Vous")).toBeInTheDocument();

    await userEvent.click(within(mine).getByText("Modifier"));
    expect(dialog().getByLabelText(/^Rôle/)).toBeDisabled();
    expect(dialog().getByLabelText(/Compte actif/)).toBeDisabled();
    expect(dialog().getByText("Vous ne pouvez pas changer votre propre rôle.")).toBeInTheDocument();

    await userEvent.click(dialog().getByText("Enregistrer"));
    await waitFor(() => expect(api.patch).toHaveBeenCalled());
    const [url, body] = lastCall("patch");
    expect(url).toBe("/auth/users/1/");
    expect(body).toMatchObject({ role: 1, is_active: true });
    expect(body.password).toBeUndefined(); // mot de passe vide : inchangé
  });

  it("change le rôle et le mot de passe d'un autre compte", async () => {
    setup(<UsersPage />);
    await userEvent.click(within(await rowOf("Vanessa Vente")).getByText("Modifier"));
    await waitForOption(dialog().getByLabelText(/^Rôle/), "Admin");

    await userEvent.selectOptions(dialog().getByLabelText(/^Rôle/), "Admin");
    await userEvent.type(dialog().getByLabelText(/Nouveau mot de passe/), "N0uveau-Mot-de-passe!");
    await userEvent.click(dialog().getByText("Enregistrer"));

    await waitFor(() => expect(api.patch).toHaveBeenCalled());
    expect(lastCall("patch")[1]).toMatchObject({ username: "vanessa", role: 1, password: "N0uveau-Mot-de-passe!" });
  });

  it("crée un compte : le mot de passe est obligatoire", async () => {
    setup(<UsersPage />);
    await screen.findByText("Awa Admin");

    await userEvent.click(screen.getByText("Nouvel utilisateur"));
    expect(dialog().getByLabelText("Mot de passe")).toBeRequired();
    await userEvent.type(dialog().getByLabelText("Identifiant"), "marc");
    await userEvent.type(dialog().getByLabelText("E-mail"), "marc@example.com");
    await waitForOption(dialog().getByLabelText(/^Rôle/), "Vendeur");
    await userEvent.selectOptions(dialog().getByLabelText(/^Rôle/), "Vendeur");
    await userEvent.type(dialog().getByLabelText("Mot de passe"), "S3cret-Passw0rd!");
    await userEvent.click(dialog().getByText("Enregistrer"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(lastCall("post")).toEqual([
      "/auth/users/",
      { first_name: "", last_name: "", username: "marc", email: "marc@example.com", role: 2, password: "S3cret-Passw0rd!", is_active: true },
    ]);
  });

  it("filtre les comptes désactivés et ne propose jamais de suppression", async () => {
    setup(<UsersPage />);
    await screen.findByText("Awa Admin");
    await userEvent.selectOptions(screen.getByLabelText("Statut"), "Désactivés");

    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith("/auth/users/", { params: expect.objectContaining({ is_active: "false" }) }));
    expect(screen.queryByText("Supprimer")).not.toBeInTheDocument();
  });
});

describe("Rôles et droits", () => {
  it("protège le rôle Admin (système) mais pas les autres", async () => {
    setup(<RolesPage />);
    const admin = await rowOf("Accès complet");
    expect(within(admin).getByText("Système")).toBeInTheDocument();
    expect(within(admin).queryByText("Modifier")).not.toBeInTheDocument();
    expect(within(admin).queryByText("Supprimer")).not.toBeInTheDocument();

    const seller = await rowOf("Vendeur");
    expect(within(seller).getByText("Ventes · écriture")).toBeInTheDocument();
    expect(within(seller).getByText("Articles · lecture")).toBeInTheDocument();
    expect(within(seller).getByText("Modifier")).toBeInTheDocument();
  });

  it("garde la matrice cohérente : écrire coche lire, décocher lire retire tout", async () => {
    setup(<RolesPage />);
    await userEvent.click(within(await rowOf("Vendeur")).getByText("Modifier"));

    const read = dialog().getByLabelText("Personnel : lecture");
    const write = dialog().getByLabelText("Personnel : écriture");
    expect(read).not.toBeChecked();

    await userEvent.click(write);
    expect(read).toBeChecked();
    expect(write).toBeChecked();

    await userEvent.click(read);
    expect(write).not.toBeChecked();
    expect(dialog().getByLabelText("Personnel : suppression")).not.toBeChecked();

    await userEvent.click(write);
    await userEvent.click(dialog().getByText("Enregistrer"));
    await waitFor(() => expect(api.patch).toHaveBeenCalled());
    const [url, body] = lastCall("patch");
    expect(url).toBe("/settings/roles/2/");
    expect(body.permissions).toHaveLength(5);
    expect(body.permissions.find((p) => p.module === "hr")).toEqual({ module: "hr", can_read: true, can_write: true, can_delete: false });
    expect(body.permissions.find((p) => p.module === "sales")).toEqual({ module: "sales", can_read: true, can_write: true, can_delete: false });
  });

  it("crée un rôle depuis une matrice vide", async () => {
    setup(<RolesPage />);
    await screen.findByText("Accès complet");

    await userEvent.click(screen.getByText("Nouveau rôle"));
    await userEvent.type(dialog().getByLabelText("Nom"), "Comptable");
    await userEvent.click(dialog().getByLabelText("Ventes : lecture"));
    await userEvent.click(dialog().getByText("Enregistrer"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    const [url, body] = lastCall("post");
    expect(url).toBe("/settings/roles/");
    expect(body).toMatchObject({ name: "Comptable", description: "", is_active: true });
    expect(body.permissions.filter((p) => p.can_read).map((p) => p.module)).toEqual(["sales"]);
  });

  it("supprime un rôle après confirmation", async () => {
    confirmWith(true);
    setup(<RolesPage />);
    await userEvent.click(within(await rowOf("Vendeur")).getByText("Supprimer"));
    await waitFor(() => expect(api.delete).toHaveBeenCalledWith("/settings/roles/2/"));
  });
});

describe("Emploi du temps et jours fériés", () => {
  it("modifie les horaires d'un jour et enregistre la semaine", async () => {
    setup(<SchedulePage />);
    await screen.findByText("Samedi");
    const saturdayStart = screen.getByLabelText("Samedi : début");
    expect(saturdayStart).toBeDisabled(); // jour non ouvré

    await userEvent.click(screen.getByLabelText("Samedi : jour ouvré"));
    expect(saturdayStart).toBeEnabled();
    await userEvent.type(saturdayStart, "09:00");
    await userEvent.type(screen.getByLabelText("Samedi : fin"), "13:00");
    await userEvent.click(screen.getByText("Enregistrer les horaires"));

    await waitFor(() => expect(api.patch).toHaveBeenCalledTimes(7));
    const calls = Object.fromEntries(api.patch.mock.calls.map(([url, body]) => [url, body]));
    expect(calls["/settings/schedule/6/"]).toEqual({ is_working_day: true, start_time: "09:00", end_time: "13:00", late_tolerance_min: 10 });
    expect(calls["/settings/schedule/7/"]).toEqual({ is_working_day: false, start_time: null, end_time: null, late_tolerance_min: 10 }); // dimanche
    expect(calls["/settings/schedule/1/"]).toMatchObject({ start_time: "08:00", end_time: "17:00" });
    expect(await screen.findByText("Horaires enregistrés.")).toBeInTheDocument();
  });

  it("ajoute et supprime un jour férié", async () => {
    confirmWith(true);
    setup(<SchedulePage />);
    await screen.findByText("Fête du travail");

    await userEvent.click(screen.getByText("Ajouter un jour férié"));
    await userEvent.type(dialog().getByLabelText("Date"), "2026-12-25");
    await userEvent.type(dialog().getByLabelText("Libellé"), "Noël");
    await userEvent.click(dialog().getByText("Enregistrer"));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith("/settings/holidays/", { date: "2026-12-25", label: "Noël" }));

    await userEvent.click(within(await rowOf("Fête du travail")).getByText("Supprimer"));
    await waitFor(() => expect(api.delete).toHaveBeenCalledWith("/settings/holidays/1/"));
  });

  it("un rôle en lecture seule ne peut rien modifier", async () => {
    setup(<SchedulePage />, {}, { write: false, delete: false });
    await screen.findByText("Samedi");
    expect(screen.queryByText("Enregistrer les horaires")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Lundi : jour ouvré")).toBeDisabled();
    expect(screen.queryByText("Ajouter un jour férié")).not.toBeInTheDocument();
  });
});

describe("Règles de prime", () => {
  it("affiche la règle et ses conditions", async () => {
    setup(<BonusRulesPage />);
    const row = await rowOf("Prime assiduité");
    expect(within(row).getByText("assiduité ≥ 90 %")).toBeInTheDocument();
    expect(within(row).getByText("Tous")).toBeInTheDocument();
  });

  it("adapte le formulaire au type de calcul choisi", async () => {
    setup(<BonusRulesPage />);
    await screen.findByText("Prime assiduité");

    await userEvent.click(screen.getByText("Nouvelle règle"));
    expect(dialog().getByLabelText("Montant")).toBeInTheDocument();
    expect(dialog().getByText("Le même montant pour chaque employé éligible.")).toBeInTheDocument();

    await userEvent.selectOptions(dialog().getByLabelText(/Type de calcul/), "Pourcentage du salaire");
    expect(dialog().getByLabelText("Pourcentage du salaire de base (%)")).toBeInTheDocument();
    expect(dialog().getByText("100 % = un mois de salaire (treizième mois).")).toBeInTheDocument();

    await userEvent.type(dialog().getByLabelText("Nom"), "Treizième mois");
    await userEvent.type(dialog().getByLabelText("Pourcentage du salaire de base (%)"), "100");
    await userEvent.click(dialog().getByText("Enregistrer"));

    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(lastCall("post")).toEqual([
      "/settings/bonus-rules/",
      { name: "Treizième mois", rule_type: "percent_salary", value: "100", min_attendance_pct: null, min_seniority_months: 0, role: null, is_active: true },
    ]);
  });
});

describe("Entreprise", () => {
  it("charge, modifie et enregistre le profil", async () => {
    setup(<CompanyPage />);
    const name = await screen.findByLabelText("Nom de l'entreprise");
    expect(name).toHaveValue("Ma Société");

    await userEvent.clear(screen.getByLabelText(/Taux de taxe/));
    await userEvent.type(screen.getByLabelText(/Taux de taxe/), "19.25");
    await userEvent.click(screen.getByText("Enregistrer"));

    await waitFor(() => expect(api.patch).toHaveBeenCalled());
    expect(lastCall("patch")).toEqual(["/settings/company/", { name: "Ma Société", address: "12 rue du Marché", phone: "", email: "", tax_rate: "19.25" }]);
    expect(await screen.findByText("Informations enregistrées.")).toBeInTheDocument();
  });

  it("est en lecture seule sans droit d'écriture", async () => {
    setup(<CompanyPage />, {}, { write: false });
    expect(await screen.findByLabelText("Nom de l'entreprise")).toBeDisabled();
    expect(screen.queryByText("Enregistrer")).not.toBeInTheDocument();
  });
});
