# Règles Frontend — React 19, Atomic Design & Storybook

Version canonique et **strictement appliquée** pour `web/`. En cas de conflit avec
`web/CODING_RULES.md`, ce document fait foi.

---

## 1. Interdiction absolue des balises HTML primitives

Dans `pages/`, `templates/`, `organisms/` et `molecules/`, il est **interdit** d'écrire :

`<div>`, `<span>`, `<p>`, `<a>`, `<button>`, `<input>`, `<select>`, `<textarea>`,
`<form>`, `<ul>`, `<ol>`, `<li>`, `<table>`, `<h1>`–`<h6>`, `<section>`, `<article>`,
`<header>`, `<footer>`, `<main>`, `<aside>`, `<nav>`.

- Seuls les **atomes** (`src/components/atoms/`) peuvent rendre du HTML natif.
- Un besoin non couvert ⇒ créer un atome générique **avant** de l'utiliser.
- Aucun `className` ne doit reconstruire un composant qui existe déjà (carte, champ,
  badge, tuile de statistique, alerte…).

```tsx
// ❌ INTERDIT dans une page ou une molécule
<button className="px-4 py-2 rounded-lg bg-primary">Valider</button>

// ✅ OBLIGATOIRE
<Button variant="primary" size="md">Valider</Button>
```

---

## 2. Atomic Design strict

```
web/src/
├── components/
│   ├── atoms/       # HTML natif + variantes typées, zéro métier
│   ├── molecules/   # assemblage d'atomes, zéro appel API, zéro état de page
│   ├── organisms/   # sections complètes, données/handlers par props
│   └── templates/   # structure de page, slots, zéro donnée métier
├── pages/           # template + organismes + hooks + données
├── hooks/           # logique React réutilisable
├── services/        # appels API
├── types/           # types partagés
└── utils/           # fonctions pures
```

Règles par couche :

| Couche | Peut utiliser | Interdit |
|--------|---------------|----------|
| Atom | HTML natif, Tailwind | métier, API, données de page |
| Molecule | atomes | HTML natif, appel API, état global |
| Organism | atomes + molécules | HTML natif, `fetch` direct |
| Template | atomes + molécules + organismes | données en dur, appel API |
| Page | template, organismes, hooks | HTML natif, styles de carte ad hoc |

- Un composant nommé d'après une page est interdit (`TrainingPageHeader`,
  `DashboardStats`). Utiliser `PageHeader`, `StatCard`, `ContentCard`.
- **Règle des deux occurrences** : tout motif visuel répété deux fois devient une
  molécule (ou un atome) réutilisable. Interdit de le recopier.
- Les composants ne dépassent pas **200 lignes** ; au-delà, extraire des sous-composants
  dans la couche inférieure appropriée.

---

## 3. Règle des champs de formulaire — BLOQUANTE

### 3.1. `FormField` est supprimé

Le composant `FormField` (et tout doublon équivalent) est **interdit** : il duplique
`TextField` sans fournir de contrôle. Il ne doit plus exister ni être importé.

### 3.2. `TextField` est le seul motif label + contrôle autorisé

`TextField` (molecule) est **obligatoirement** structuré ainsi :

```
Box (conteneur complet)
├── Text  → label (en haut)
├── Input → contrôle (au milieu)
└── Text  → helperText puis error (en bas)
```

- Il rend **lui-même** l'`Input` : on ne lui passe pas un `<Input>` en enfant.
- `TextField` ne choisit pas dynamiquement un `Select` ou un `Textarea`. Utiliser
  `SelectField` et `TextareaField` pour ces contrôles; leurs choix sont fournis sous
  forme de données `options`, jamais via des balises `<option>` dans une molécule.
- Il expose les props natives de l'input (`type`, `value`, `onChange`, `min`, `max`,
  `step`, `placeholder`, `disabled`, `required`, `name`, `id`).
- `label` est requis ; `helperText` et `error` sont optionnels.
- `error` remplace visuellement `helperText` et passe l'input en variante `error`.
- L'`id` du label et de l'input doit être lié (`htmlFor` / `id`).

```tsx
// ❌ INTERDIT : motif dupliqué en ligne
<Box className="flex-1 min-w-[150px]">
  <Text size="sm" color="muted" className="mb-1 block">Warmup steps</Text>
  <Input
    type="number"
    value={warmupSteps}
    onChange={(e) => setFormField('warmupSteps', parseInt(e.target.value) || 0)}
    min={0}
  />
</Box>

// ✅ OBLIGATOIRE
<TextField
  label="Warmup steps"
  type="number"
  value={warmupSteps}
  onChange={(e) => setFormField('warmupSteps', parseInt(e.target.value) || 0)}
  min={0}
  containerClassName="flex-1 min-w-[150px]"
/>
```

### 3.3. Variantes obligatoires

| Composant | Contrôle rendu | Usage |
|-----------|----------------|-------|
| `TextField` | `Input` | texte, nombre, mot de passe |
| `TextareaField` | `Textarea` | texte long |
| `SelectField` | `Select` | liste de choix |

Les trois suivent exactement la même structure Box + label + contrôle + helper/error.
Interdit de reproduire un label au-dessus d'un `Select` ou d'un `Textarea` à la main.

---

## 4. Règle des cartes — BLOQUANTE

### 4.1. Atomes de carte (famille shadcn)

`src/components/atoms/Card/` exporte **obligatoirement** :

`Card`, `CardHeader`, `CardTitle`, `CardDescription`, `CardAction`, `CardContent`,
`CardFooter`.

- `Card` accepte `size?: 'default' | 'sm'` et pose `data-slot="card"`.
- Chaque sous-composant pose son `data-slot` (`card-header`, `card-title`, …).
- Les espacements utilisent la variable `--card-spacing` (4 par défaut, 3 en `sm`).
- Les atomes de carte sont les **seuls** autorisés à contenir un `div` de carte.

### 4.2. Molécules de carte

- `ContentCard` : carte générique `title`, `description`, `action`, `footer`,
  `children`, `size`, `padded`, `className`. C'est le composant par défaut pour un
  panneau.
- `StatCard` : carte de statistique (titre, valeur, tendance, badge) construite sur
  la famille `Card`.
- `ResourceCard` : carte de ressource cliquable (dataset, fichier, job).
- `FeatureCard` : carte icône + titre + description.
- Toute nouvelle carte métier doit être une **molécule** construite sur la famille
  `Card`, jamais une `Box` stylée dans une page ou un organisme.

### 4.3. Interdictions

```tsx
// ❌ INTERDIT : carte fabriquée à la main dans une page / un organisme
<Box className="rounded-xl border border-border bg-card p-6 shadow-sm">…</Box>

// ✅ OBLIGATOIRE
<ContentCard title="Nouvel entrainement">…</ContentCard>
```

- Interdit de dupliquer `rounded-xl border border-border bg-card` hors des atomes de carte.
- Les organismes (`TrainingDashboard`, `JobMonitor`, `TokenizerInfoPanel`, etc.)
  **composent** `ContentCard` / `StatCard` / `ResourceCard` / `FeatureCard`.
- Les pages ne définissent jamais une carte : elles passent par un organisme ou une
  molécule de carte.

### 4.4. Tuiles de statistique

Le motif `flex flex-col gap-1 p-3 rounded-lg bg-muted/50` répété est interdit.
Utiliser `StatTile` (molécule) ou `StatCard` (carte complète).

---

## 5. Nommage frontend

| Élément | Convention | Exemple |
|---------|------------|---------|
| Dossiers/fichiers de composants | `PascalCase` | `TextField/TextField.tsx` |
| Composants, types, interfaces | `PascalCase` | `TextField`, `CardProps` |
| Hooks | `use` + `PascalCase` | `useTrainingDashboard.ts` |
| Services, utils, types | `camelCase` | `trainingApi.ts`, `format.ts` |
| Variables/fonctions | `camelCase` | `maxSteps`, `loadJobs` |
| Constantes | `UPPER_SNAKE_CASE` | `POLL_INTERVAL_MS` |

- Interdit : `Textfield`, `textField`, `FormField`, `Utils`, `Helpers`, `Temp`.
- Interdit : composant `index.tsx` contenant autre chose que des réexports.

---

## 6. TypeScript et props

- Pas de `any`. Typer les événements (`React.ChangeEvent<HTMLInputElement>`).
- Chaque composant exporte son interface de props (`export interface XProps`).
- Les variantes sont typées par unions littérales (`'sm' | 'md' | 'lg'`).
- Les props natives sont étendues (`React.InputHTMLAttributes<HTMLInputElement>`) au
  lieu d'être recopiées.
- Les callbacks sont nommés `onXxx` ; les booléens `isXxx` / `hasXxx`.

---

## 7. React 19

- Pas de `useEffect` pour dériver un état calculable au rendu.
- Les effets ne dépendent jamais d'un objet recréé à chaque frame.
- Tout `setState` dans un effet est différé ou déclenché par un événement externe.
- Les appels API passent par `src/services/`, jamais `fetch` dans un composant.
- Les listes ont des `key` stables.
- Nettoyer abonnements, intervalles et `AbortController` dans le retour de l'effet.
- Accessibilité : label lié, `aria-*`, focus visible, navigation clavier.

---

## 8. Storybook obligatoire (CDD)

- **Chaque** atome, molécule et organisme possède `*.stories.tsx`.
- La story documente : variantes, tailles, états (default, hover si pertinent,
  disabled, loading, error, empty), et les props via `argTypes`.
- `title` respecte la couche : `Atoms/...`, `Molecules/...`, `Organisms/...`.
- Une story ne contient pas d'appel API : utiliser des mocks/args.
- `npm --prefix web run storybook:build` doit passer sans erreur.

Structure d'un composant :

```
src/components/molecules/TextField/
├── TextField.tsx
├── TextField.stories.tsx
└── index.ts
```

---

## 9. État, services et erreurs

- Les hooks encapsulent la logique (chargement, polling, formulaire).
- Les services exposent des fonctions typées et gèrent les erreurs HTTP (`ApiError`).
- Les messages d'erreur UI sont en français, sans détail technique brut.
- Les montants, dates, tailles et tokens passent par `src/utils/format.ts`.

---

## 10. Checklist de revue frontend — BLOQUANTE

- [ ] Aucune balise HTML primitive hors `atoms/`.
- [ ] Aucun `FormField` ; tous les champs utilisent `TextField` / `SelectField` / `TextareaField`.
- [ ] Aucun motif `Box + Text(label) + Input/Select/Textarea` en ligne.
- [ ] Aucune carte fabriquée avec `rounded-xl border bg-card` hors atomes de carte.
- [ ] Les panneaux utilisent `ContentCard`, les stats `StatCard`/`StatTile`.
- [ ] Aucun composant dédié à une seule page.
- [ ] Chaque atome/molécule/organisme a sa story Storybook.
- [ ] Props typées, pas de `any`, événements typés.
- [ ] Effets sans dépendance instable, nettoyage des abonnements.
- [ ] `npm run build`, `npm run lint`, `npm run storybook:build` verts.
