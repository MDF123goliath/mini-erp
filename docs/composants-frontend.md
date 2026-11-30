# Composants réutilisables du frontend

Le frontend n'écrit plus un tableau, un formulaire et un bouton à chaque page : on **décrit** les
colonnes, les champs et les filtres, et les composants s'adaptent. Une page de gestion complète
tient en 30 à 80 lignes ; seules les pages vraiment spécifiques (emploi du temps, tableau de bord)
restent écrites à la main.

## Les briques (`src/components/`)

| Composant | Rôle |
|---|---|
| `Button` | Bouton unique : `variant` (default, primary, danger, link, link-danger), `size="small"`, `loading` |
| `ModalButton` | Un bouton qui ouvre une fenêtre ; le contenu est monté à l'ouverture (état neuf à chaque fois) |
| `FormButton` | **Un bouton qui ouvre un formulaire** : enregistre, ferme la fenêtre, puis appelle `onSaved` |
| `ActionButton` | Un bouton qui exécute une action (supprimer, approuver…) avec confirmation et gestion d'erreur |
| `Form` | Formulaire piloté par la description des champs (voir plus bas) |
| `DataTable` | Tableau piloté par la description des colonnes, avec actions de ligne et pagination |
| `FilterBar` | Barre de filtres (recherche, listes, dates, cases) au-dessus d'un tableau |
| `CrudPage` | Page complète : filtres + tableau + « Nouveau » + « Modifier » + « Supprimer », selon les droits |
| `LinesField` | Éditeur de lignes (article, quantité, prix) pour les livraisons et les ventes |
| `Badge`, `ActiveBadge` | Pastilles de statut |
| `SegmentedControl` | Sélecteur de vue (ex. Saisie du jour / Synthèse) |

Hooks : `useResourceList` (page, filtres, recherche différée, rechargement), `useItems` (éléments d'une
liste déroulante), `useList` (chargement d'une ressource).

## Une page de gestion en quelques lignes

```jsx
import { customersApi } from "../../api/sales.js";
import CrudPage from "../../components/CrudPage.jsx";

const fields = [
  { name: "name", label: "Nom", required: true, maxLength: 150, full: true },
  { name: "phone", label: "Téléphone", maxLength: 30 },
  { name: "email", label: "E-mail", type: "email" },
];
const columns = [
  { key: "name", header: "Nom" },
  { key: "phone", header: "Téléphone" },
  { key: "email", header: "E-mail" },
];

export default function CustomersPage() {
  return (
    <CrudPage
      api={customersApi}                       // { list, create, update, remove }
      module="sales"                           // droits écriture / suppression du rôle
      columns={columns}
      filters={[{ name: "search", label: "Rechercher" }]}
      params={{ ordering: "name" }}
      createForm={{ label: "Nouveau client", fields }}
      editForm={(customer) => ({ title: "Modifier le client", fields, initialValues: customer })}
      deleteConfirm={(customer) => `Supprimer « ${customer.name} » ?`}
    />
  );
}
```

`CrudPage` s'adapte à ce qu'on lui donne : sans `createForm` il n'y a pas de bouton de création, sans
`editForm` pas de « Modifier », sans `deleteConfirm` pas de « Supprimer », et un rôle sans droit
d'écriture ne voit aucun de ces boutons. Pour aller plus loin :

- `rowActions(row, { reload, setActionError, canWrite })` : boutons supplémentaires sur chaque ligne ;
- `editable(row)` / `deletable(row)` : masquent « Modifier » / « Supprimer » pour certaines lignes ;
- `toolbar` et `children` : contenu libre (ou fonction du contexte) dans la barre de filtres et sous le tableau.

## Décrire les champs d'un formulaire

```jsx
{ name: "category", label: "Catégorie", type: "select", numeric: true, nullable: true,
  emptyLabel: "Aucune", options: toOptions(categories) }
```

| Propriété | Effet |
|---|---|
| `type` | `text` (défaut), `email`, `password`, `number`, `date`, `time`, `datetime-local`, `textarea`, `select`, `checkbox`, `custom` |
| `required`, `maxLength`, `min`, `max`, `step`, `placeholder`, `autoComplete`, `rows` | Attributs HTML du champ |
| `numeric` | Envoie un nombre (la valeur d'une liste est un identifiant) |
| `nullable` | Une saisie vide devient `null` |
| `parse(valeur, valeurs)` | Conversion libre avant l'envoi (retourner `undefined` omet la clé) |
| `showIf(valeurs)` | Champ affiché (et envoyé) seulement si la condition est vraie |
| `label`, `hint`, `min`, `max`, `disabled` | Valeur, ou fonction des valeurs saisies, pour s'adapter à la saisie |
| `full` | Occupe toute la largeur (sinon deux champs par ligne) |
| `omit` | Affiché mais jamais envoyé (ex. matricule non modifiable) |
| `defaultValue` | Valeur de départ quand la ressource n'en fournit pas |
| `type: "custom"` + `render({ value, onChange, values, disabled })` | Éditeur spécifique (lignes, matrice de droits…) |

Le `Form` accepte aussi : `intro` / `children` / `footer` (contenu libre, fonctions des valeurs),
`submitLabel`, `submitVariant`, `readOnly`, `canSubmit(valeurs)` et `confirmBeforeSubmit(valeurs)`.
Les erreurs de l'API (champ invalide, doublon, droit refusé) s'affichent dans le formulaire.

## Décrire les colonnes d'un tableau

```jsx
{ key: "price", header: "Prix", align: "end", format: formatMoney }
{ key: "name", header: "Nom", sub: (row) => row.sku }                 // seconde ligne en gris
{ key: "status", header: "Statut", render: (row) => <Badge map={STATUS} value={row.status} /> }
```

`accessor(row)` lit une valeur autre que `row[key]` ; une valeur vide s'affiche « — ».

## Tests

```bash
cd frontend
npm test          # 106 tests : composants, puis chaque page avec une API simulée
```

- `src/components/__tests__/` : chaque brique isolément (types de champs, conversions, erreurs, droits…) ;
- `src/features/__tests__/` : chaque page migrée, avec les requêtes réellement envoyées à l'API
  (`mockApi.js` simule le client HTTP, `fixtures.js` les réponses).
