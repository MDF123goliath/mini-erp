# Mini-ERP

Mini-ERP de gestion d'une petite entreprise : articles et livraisons, ventes et
factures, personnel, configuration et tableau de bord.

**Stack** : PostgreSQL · Django + Django REST Framework · React (Vite).

## État d'avancement

- [x] Squelette du projet (backend, frontend, Docker, CI)
- [x] **Authentification** : connexion JWT (12 h), rafraîchissement, déconnexion,
      profil, changement de mot de passe, rôles et droits par module
- [x] **Articles** (`inventory`) : catalogue, fournisseurs, livraisons, mouvements de stock
- [x] **Ventes** (`sales`) : ventes, réservations, factures PDF, paiements, clients
- [x] **Personnel** (`hr`) : employés, présences, sanctions, congés payés, primes annuelles
- [x] **Configuration** (`settings_app`) : comptes, rôles et droits, emploi du temps, jours fériés, règles de prime, profil entreprise
- [x] **Tableau de bord** (`dashboard`) : totaux, ventes et livraisons par mois, article le plus vendu, assiduité du personnel

## Structure

```
mini-erp/
├── backend/
│   ├── config/            # settings (base, dev, prod, test), urls, wsgi/asgi
│   ├── core/              # BaseModel (created_at, updated_at)
│   ├── authentication/    # connexion JWT, utilisateurs, rôles, permissions
│   ├── inventory/         # articles, fournisseurs, livraisons, stock
│   ├── sales/             # ventes, réservations, factures, paiements
│   ├── hr/                # employés, présences, sanctions, congés, primes
│   ├── settings_app/      # rôles et droits, horaires, jours fériés, règles de prime, entreprise
│   ├── dashboard/         # agrégations en lecture seule
│   ├── conftest.py        # fixtures pytest
│   └── manage.py
├── frontend/
│   └── src/
│       ├── api/           # client Axios, gestion des jetons, une API par module
│       ├── components/    # briques réutilisables : CrudPage, DataTable, Form, FormButton...
│       ├── hooks/         # useResourceList, useItems, useList
│       ├── features/      # une page par écran, décrite à l'aide des briques
│       ├── config/        # correspondance module -> route
│       └── pages/
├── docs/schema_base_de_donnees.txt
├── docker-compose.yml
├── .env.example
└── .github/workflows/ci.yml
```

Chaque application Django suit la même organisation : `models.py`,
`serializers.py`, `views.py`, `urls.py`, plus `services.py` pour la logique
métier (transactions, règles de gestion).

## Démarrage avec Docker

```bash
cp .env.example .env
docker compose up --build
```

- Application : http://localhost:5173
- API : http://localhost:8000/api/ — documentation Swagger : http://localhost:8000/api/docs/
- Au démarrage, `seed_demo` crée les rôles et quatre comptes de démonstration.

## Démarrage manuel

Prérequis : Python 3.12, Node 20, PostgreSQL.

```bash
cp .env.example .env            # adapter POSTGRES_* à votre base

# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver

# Frontend (autre terminal)
cd frontend
npm install
npm run dev
```

## Comptes de démonstration

Mot de passe commun : valeur de `DEMO_PASSWORD` dans `.env` (par défaut `ChangeMe123!`).

| Identifiant  | Rôle       | Modules accessibles                                      |
|--------------|------------|----------------------------------------------------------|
| `admin`      | Admin      | tous                                                     |
| `magasinier` | Magasinier | Articles (écriture), Tableau de bord (lecture)           |
| `vendeur`    | Vendeur    | Ventes (écriture), Articles et Tableau de bord (lecture) |
| `rh`         | RH         | Personnel (complet), Tableau de bord (lecture)           |

## Données de démonstration

Pour voir l'application avec un historique réaliste (tableau de bord, factures, présences, primes…) :

Operations to perform:
  Apply all migrations: admin, auth, authentication, contenttypes, hr, inventory, sales, sessions, settings_app, token_blacklist
Running migrations:
  Applying contenttypes.0001_initial... OK
  Applying contenttypes.0002_remove_content_type_name... OK
  Applying auth.0001_initial... OK
  Applying auth.0002_alter_permission_name_max_length... OK
  Applying auth.0003_alter_user_email_max_length... OK
  Applying auth.0004_alter_user_username_opts... OK
  Applying auth.0005_alter_user_last_login_null... OK
  Applying auth.0006_require_contenttypes_0002... OK
  Applying auth.0007_alter_validators_add_error_messages... OK
  Applying auth.0008_alter_user_username_max_length... OK
  Applying auth.0009_alter_user_last_name_max_length... OK
  Applying auth.0010_alter_group_name_max_length... OK
  Applying auth.0011_update_proxy_permissions... OK
  Applying auth.0012_alter_user_first_name_max_length... OK
  Applying authentication.0001_initial... OK
  Applying admin.0001_initial... OK
  Applying admin.0002_logentry_remove_auto_add... OK
  Applying admin.0003_logentry_add_action_flag_choices... OK
  Applying authentication.0002_role_is_system... OK
  Applying settings_app.0001_initial... OK
  Applying settings_app.0002_default_schedule... OK
  Applying hr.0001_initial... OK
  Applying hr.0002_default_leave_types... OK
  Applying inventory.0001_initial... OK
  Applying sales.0001_initial... OK
  Applying sales.0002_default_payment_methods... OK
  Applying sessions.0001_initial... OK
  Applying settings_app.0003_company_profile... OK
  Applying token_blacklist.0001_initial... OK
  Applying token_blacklist.0002_outstandingtoken_jti_hex... OK
  Applying token_blacklist.0003_auto_20171017_2007... OK
  Applying token_blacklist.0004_auto_20171017_2013... OK
  Applying token_blacklist.0005_remove_outstandingtoken_jti... OK
  Applying token_blacklist.0006_auto_20171017_2113... OK
  Applying token_blacklist.0007_auto_20171017_2214... OK
  Applying token_blacklist.0008_migrate_to_bigautofield... OK
  Applying token_blacklist.0010_fix_migrate_to_bigautofield... OK
  Applying token_blacklist.0011_linearizes_history... OK
  Applying token_blacklist.0012_alter_outstandingtoken_user... OK
  Applying token_blacklist.0013_alter_blacklistedtoken_options_and_more... OK

Le jeu de données couvre **deux années** (l'année précédente et l'année en cours) et passe par les vraies
règles de gestion, donc stock, factures, soldes de congés et primes restent cohérents :

- **Catalogue** : 7 catégories, 5 fournisseurs, 29 articles (dont un abandonné), 12 clients ;
- **Stock** : livraisons réceptionnées dès qu'un article passe sous son niveau de réapprovisionnement,
  livraisons en attente et annulée, quelques articles en stock bas ;
- **Ventes** : environ 340 ventes avec saisonnalité (rentrée, fin d'année), remises, réservations
  confirmées, annulées, expirées ou encore ouvertes, factures soldées, partiellement payées ou à encaisser ;
- **Personnel** : 12 employés rattachés aux 4 comptes de démonstration pour les uns, profils d'assiduité
  différents (assidu, moyen, irrégulier), congés approuvés, demandes en attente, refusée et annulée,
  avertissements, une mise à pied, un renvoi, environ 5 000 présences ;
- **Configuration** : profil de l'entreprise, jours fériés, trois règles de prime ; les primes de l'année
  précédente sont calculées, validées ou payées (celles de l'année en cours sont à calculer depuis l'écran).

Le tirage est reproductible (). La commande est réservée au développement (elle refuse de
s'exécuter si  est désactivé) et  conserve les comptes et les rôles. Les montants n'ont pas
d'unité monétaire : lisez-les dans la devise de votre choix.

## Authentification

| Méthode | Route                        | Rôle                                                  |
|---------|------------------------------|-------------------------------------------------------|
| POST    | `/api/auth/login/`           | `username` + `password` → `access`, `refresh`, `user` |
| POST    | `/api/auth/refresh/`         | nouveau `access` (le `refresh` est renouvelé)         |
| POST    | `/api/auth/logout/`          | invalide le `refresh` fourni                          |
| GET     | `/api/auth/me/`              | profil et modules de l'utilisateur connecté           |
| POST    | `/api/auth/change-password/` | change le mot de passe, révoque toutes les sessions   |
| CRUD    | `/api/auth/users/`           | gestion des comptes (droits sur Configuration requis) |

Principes :

- Jeton d'accès valable **12 h** (`JWT_ACCESS_HOURS`), jeton de rafraîchissement
  7 jours, renouvelé à chaque usage puis mis sur liste noire.
- La réponse de connexion contient les **modules autorisés** du rôle ; le menu du
  frontend est construit à partir de cette liste.
- Un compte désactivé, ou dont le rôle est désactivé, ne peut pas se connecter.
- Connexion limitée à 10 tentatives par minute (`LOGIN_THROTTLE_RATE`).
- Le masquage côté React n'est qu'un confort : chaque route de l'API doit être
  protégée avec `HasModulePermission`.

```bash
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username": "vendeur", "password": "ChangeMe123!"}'
```

### Protéger une vue d'un futur module

```python
from rest_framework.permissions import IsAuthenticated
from authentication.permissions import HasModulePermission

class ArticleViewSet(ModelViewSet):
    module_name = "inventory"
    permission_classes = [IsAuthenticated, HasModulePermission]
```

GET → lecture, POST/PUT/PATCH → écriture, DELETE → suppression.

## Module Articles (`/api/inventory/`)

| Ressource                         | Opérations                                                        |
|-----------------------------------|-------------------------------------------------------------------|
| `categories/`, `suppliers/`       | CRUD (suppression refusée avec 409 si l'élément est utilisé)      |
| `articles/`                       | CRUD, filtres `category`, `is_active`, `low_stock`, recherche     |
| `articles/{id}/adjust-stock/`     | POST `{quantity, note}` : ajustement signé, jamais sous zéro      |
| `articles/{id}/movements/`        | GET : historique de l'article                                     |
| `deliveries/`                     | création/modification tant qu'elle est en attente, pas de suppression |
| `deliveries/{id}/receive/`        | POST : entre les quantités en stock (transaction atomique)        |
| `deliveries/{id}/cancel/`         | POST : annule une livraison en attente                            |
| `stock-movements/`                | GET : journal global (filtres `article`, `movement_type`)         |
| `article-suppliers/`              | CRUD : fournisseurs d'un article (prix, délai)                    |

Règles de gestion :

- Le stock d'un article (`current_stock`) est en lecture seule dans l'API : il ne
  varie que par **réception de livraison** ou **ajustement**, toujours avec un
  mouvement dans `stock_movement` (quantité signée, stock après).
- Une réception verrouille les articles (`select_for_update`) et s'exécute dans
  une transaction : tout ou rien. Une livraison ne peut être réceptionnée qu'une fois.
- Une contrainte en base interdit un stock négatif.
- Droits : lecture, écriture (créer, modifier, ajuster, réceptionner) et
  suppression sont des droits distincts du rôle sur le module.

## Module Ventes (`/api/sales/`)

| Ressource                  | Opérations                                                         |
|----------------------------|--------------------------------------------------------------------|
| `customers/`               | CRUD (la suppression d'un client conserve ses ventes)              |
| `sales/`                   | création, lecture, filtres `status`, `sale_type`, `customer`, dates |
| `sales/{id}/confirm/`      | POST : réservation → vente confirmée et facturée                   |
| `sales/{id}/cancel/`       | POST : annule et remet le stock                                    |
| `invoices/`                | lecture, filtres, recherche                                        |
| `invoices/{id}/pdf/`       | GET : facture au format PDF                                        |
| `payments/`                | POST : enregistre un paiement (total ou partiel)                   |
| `payment-methods/`         | CRUD (Espèces, Mobile money, Carte bancaire, Virement créés par défaut) |

Règles de gestion :

- **Achat** : confirmé immédiatement, le stock sort (`out_sale`) et la facture est émise.
- **Réservation** : le stock est mis de côté (`reservation`) sans facture, jusqu'à la
  confirmation, l'annulation ou la date limite. `python manage.py expire_reservations`
  libère les réservations échues (à planifier, ex. toutes les heures) ; une nouvelle
  vente le fait aussi automatiquement avant de contrôler le stock.
- Le prix unitaire est celui de l'article **au moment de la vente** (figé) ; il ne
  peut pas être choisi par le client de l'API. La remise s'applique au total.
- Toute la vente est **atomique** : si une ligne manque de stock, rien n'est enregistré.
- Un paiement ne peut pas dépasser le reste à payer ; quand la facture est soldée, la
  vente passe à « payée ». Une vente déjà payée en partie ne peut plus être annulée.
- Les ventes et les paiements ne se modifient pas et ne se suppriment pas.
- Le taux de taxe et l'en-tête des factures PDF (nom, adresse, contact) se règlent dans
  Configuration > Entreprise.

## Module Personnel (`/api/hr/`)

| Ressource                       | Opérations                                                              |
|---------------------------------|-------------------------------------------------------------------------|
| `employees/`                    | création, lecture, modification (pas de suppression) ; `available-users/` |
| `attendance/`                   | CRUD ; `summary/?year=&month=` : synthèse et classement par assiduité   |
| `sanctions/`                    | création et lecture seulement (historique)                              |
| `leave-types/`                  | CRUD (Congé payé 18 j/an, Congé maladie, Congé sans solde par défaut)   |
| `leave-requests/`               | création ; `approve/`, `reject/`, `cancel/`                             |
| `leave-balances/`               | lecture (créés à la première demande)                                   |
| `bonuses/`                      | lecture ; `compute/` (POST `{year}`), `{id}/validate/`, `{id}/pay/`     |

Règles de gestion :

- **Présences** : une ligne par employé et par jour. Sans statut explicite, il est déduit de
  l'heure d'arrivée et de l'emploi du temps (retard au-delà de la tolérance). Pas de présence avant
  l'embauche ni après le renvoi ; un jour de mise à pied n'accepte que le statut « mis à pied ».
- **Sanctions** : avertissement, mise à pied (avec période, sans chevauchement) ou renvoi. « Mis à
  pied » se déduit des sanctions en cours, il n'est jamais stocké. Un **renvoi** clôture
  l'employé, désactive son compte de connexion (jetons révoqués) et annule ses congés à venir.
- **Congés** : les jours sont comptés en jours ouvrés (emploi du temps moins jours fériés), sur une
  seule année civile. Le solde tient compte des demandes en attente. L'approbation débite le solde,
  marque les présences « en congé » et ne peut pas être faite par l'employé lui-même ; un congé
  déjà commencé ne s'annule plus.
- **Primes annuelles** : `compute` évalue chaque règle active (ancienneté au 31/12, assiduité minimale,
  rôle) pour chaque employé actif et garde la plus avantageuse. Types de règle : montant fixe,
  pourcentage du salaire, proportionnelle à l'assiduité. Brouillon → validée → payée ; seules
  les primes en brouillon sont recalculées.
- **Assiduité** : jours ouvrés sans présence saisie = absences ; congés approuvés retirés du calcul.

## Configuration (`/api/settings/`)

| Ressource                  | Opérations                                                            |
|----------------------------|-----------------------------------------------------------------------|
| `roles/`                   | CRUD avec matrice de droits par module ; le rôle Admin est protégé    |
| `schedule/`                | lecture et modification des 7 jours (horaires, tolérance de retard)   |
| `holidays/`                | CRUD des jours fériés (filtre `year`)                                 |
| `bonus-rules/`             | CRUD des règles de prime                                              |
| `company/`                 | GET / PATCH du profil de l'entreprise (nom, contact, taux de taxe)    |

Les comptes se gèrent via `/api/auth/users/`. Règles de gestion :

- **Droits** : lecture, écriture et suppression par module. Écrire ou supprimer suppose lire.
  Les droits s'appliquent immédiatement côté serveur ; le menu d'un utilisateur se met à jour à
  sa prochaine connexion.
- **Anti-verrouillage** : le rôle **Admin** est un rôle système (ni modifiable ni supprimable) ;
  on ne peut pas désactiver son propre compte ni changer son propre rôle, et il doit toujours rester
  au moins un administrateur actif. Un rôle encore attribué ne se supprime pas (409).
- **Comptes** : jamais supprimés, seulement désactivés. Changer un mot de passe révoque les sessions.

## Tableau de bord (`/api/dashboard/overview/?year=2026`)

Une seule route renvoie tout ce qu'affiche le tableau de bord :

- `totals` : employés actifs, articles actifs, fournisseurs actifs, articles en stock bas ;
- `sales` : total de l'année et ventes mois par mois (12 valeurs) ;
- `deliveries` : livraisons réceptionnées, quantités et coût mois par mois ;
- `top_articles` : les cinq articles les plus vendus (le premier est « l'article le plus vendu ») ;
- `attendance` : personnel le plus et le moins présent sur l'année ;
- `years` (années disponibles) et `access` (blocs visibles pour l'utilisateur).

Règles de gestion :

- **Confidentialité** : le droit « Tableau de bord » ne suffit pas. Chaque bloc exige aussi la
  lecture du module d'où viennent les données (Articles, Ventes, Personnel). Un bloc non autorisé
  vaut `null` et n'est pas affiché : un vendeur ne voit jamais les chiffres du personnel.
- **Chiffre d'affaires** : ventes confirmées ou payées (les réservations en attente, les ventes
  annulées et expirées sont exclues), montant net de remise, par mois de vente.
- **Livraisons** : seules les livraisons réceptionnées comptent.
- **Assiduité** : même calcul que la synthèse du module Personnel (jours ouvrés sans présence = absences,
  congés approuvés exclus). Avec un seul employé classé, il n'y a pas de « moins présent ».
- Les graphiques sont de simples SVG (aucune bibliothèque) avec un tableau de valeurs en secours.

## Tests

```bash
cd backend && pytest        #  tests : authentification, inventory, sales, hr, settings_app, dashboard, données de démonstration
cd backend && pytest --cov   #  idem, avec la couverture du code (échoue sous 92 %, voir backend/.coveragerc)
cd frontend && npm run lint && npm test && npm run build
```

## Frontend : composants réutilisables

Les écrans de gestion ne réécrivent pas un tableau et un formulaire à chaque page : on décrit les
colonnes, les champs et les filtres, et `CrudPage`, `DataTable`, `Form` et `FormButton` (un bouton qui
ouvre un formulaire) s'adaptent. Voir [docs/composants-frontend.md](docs/composants-frontend.md) pour le
guide et un exemple de page complète en 30 lignes. `npm test` lance 180 tests (briques et pages) et `npm run lint` vérifie le code avec ESLint (React, hooks, imports inutilisés).

## Notes de sécurité

- Les jetons sont conservés dans `localStorage` (simple, mais exposé en cas de
  faille XSS). Pour durcir : refresh token en cookie `HttpOnly`.
- Changer `DJANGO_SECRET_KEY` en production (`config.settings.prod` refuse de
  démarrer avec la clé de développement).
- `seed_demo` est réservé au développement : il refuse de s'exécuter si `DEBUG`
  est désactivé.
