# Règles Backend — Python, Flask & Machine Learning

Version canonique et **strictement appliquée** pour `apps/`, `tests/`, `run.py`.
En cas de conflit avec `CODING_RULES.md`, ce document fait foi.

---

## 1. Nommage

| Élément | Convention | Exemple |
|---------|------------|---------|
| Variables, attributs | `camelCase` | `batchSize`, `currentEpoch` |
| Fonctions, méthodes, paramètres | `camelCase` | `trainStep`, `loadCheckpoint` |
| Constantes | `UPPER_SNAKE_CASE` | `DEFAULT_LEARNING_RATE` |
| Classes, exceptions, DTOs | `PascalCase` | `TrainingLoop`, `CheckpointNotFoundError` |
| Modules, fichiers, packages | `camelCase` | `trainingService.py`, `checkpointRepository.py` |
| Membres privés | `_leadingUnderscore` | `self._cache` |

- Interdit : `snake_case` pour les fonctions, variables, modules et fichiers.
- Un nom doit décrire le rôle réel. Interdit : `utils.py`, `helpers.py`, `misc.py`, `temp.py`, `test2.py`.

---

## 2. Organisation des dossiers et pipelines vs tools

### 2.1. Structure d'un module métier

```
apps/modules/<module>/
├── controllers/     # Blueprints Flask uniquement
├── models/          # Dataclasses, schémas, DTOs
├── repositories/    # Accès stockage (fichiers, SQLite, JSONL)
├── services/        # Orchestration métier
├── pipelines/       # UNIQUEMENT les pipelines exécutables de bout en bout
├── tools/           # Briques réutilisables appelées par les pipelines
└── ml/              # Briques PyTorch pures (quand applicable)
```

### 2.2. Règle `pipelines/` vs `tools/` — BLOQUANTE

- Un **pipeline** orchestre plusieurs étapes et produit un résultat métier complet
  (ex. `orchestratorPipeline`, `trainingPipeline`, `corpusEncoderPipeline`).
- Un **tool** est une brique appelée par un pipeline, sans orchestration propre :
  scraper, nettoyeur, déduplicateur, filtre, writer, exporter, dataset, setup, etc.
- **Tout fichier de `pipelines/` qui n'est pas un pipeline doit être déplacé dans
  `tools/` du même module.** Aucune exception.
- Il est interdit de laisser un helper, un scraper ou un dataset dans `pipelines/`.

### 2.3. Nommage des fichiers de pipeline — BLOQUANTE

Dans un dossier `pipelines/`, le nom de fichier **doit** se terminer par `Pipeline` :

```
✅ orchestratorPipeline.py      ❌ pipelineOrchestrator.py
✅ trainingPipeline.py          ❌ trainingLoop.py
✅ corpusEncoderPipeline.py
✅ tokenizerTrainerPipeline.py
```

- Le préfixe `pipeline` en tête de nom est interdit (`pipelineXxx.py`).
- Les **tools** ne doivent pas finir par `Pipeline` (`shardWriter.py`, `htmlCleaner.py`).

### 2.4. Interdictions de structure

- Pas de fichier de code à la racine d'un module ; tout appartient à une couche.
- Pas de logique métier dans `__init__.py` (exports uniquement).
- Pas de dépendance circulaire entre modules ou couches.
- Pas de dossier `misc/`, `common/` fourre-tout.

---

## 3. Architecture et sens des dépendances

```
Controller → Service → Pipeline → Tool / ML → Repository
```

- `Repository` ne dépend jamais de `Service`, `Pipeline` ou `Controller`.
- `Tool` ne dépend jamais de Flask, d'un Controller ou d'un Service.
- Les dépendances sont injectées, jamais instanciées globalement.
- Un contrôleur ne fait que : valider → appeler le service → sérialiser.
- Interdit d'accéder aux attributs privés (`_x`) d'une autre couche.

### SOLID — critères de conception et de revue

- **S — Responsabilité unique** : une classe ou un module a un seul motif principal
  de changement. Une route valide et délègue; un service applique les règles métier;
  un pipeline orchestre des étapes; un tool effectue une transformation; un repository
  persiste/relit. Si une modification fonctionnelle impose de modifier plusieurs de ces
  responsabilités dans le même fichier, revoir la frontière.
- **O — Ouvert/fermé** : une nouvelle variante de comportement doit s'ajouter par un
  contrat/une stratégie ou une composition existante plutôt que par une chaîne de
  conditions qui modifie un orchestrateur central. Ne pas créer d'abstraction tant
  qu'il n'y a pas de variation réelle à encapsuler.
- **L — Substitution de Liskov** : toute implémentation injectable ou sous-classe
  respecte les préconditions, postconditions, exceptions et invariants annoncés par
  son contrat. Les tests du contrat doivent pouvoir être exécutés contre chaque
  implémentation sans branche spéciale ni affaiblissement des attentes.
- **I — Ségrégation des interfaces** : les dépendances exposent uniquement les
  opérations utiles à leur appelant. Ne pas ajouter des méthodes ou paramètres
  optionnels inutilisés pour satisfaire une interface trop large; scinder le contrat
  lorsqu'il sert des rôles différents.
- **D — Inversion des dépendances** : les couches métier dépendent de contrats
  stables, et les implémentations concrètes sont fournies à la frontière de création
  (factory, application ou service). Les services ne construisent pas directement
  repositories, workers, clients ou coordination GPU dans leurs méthodes métier.
- **Vérification obligatoire** : pour chaque nouvelle abstraction, identifier son
  consommateur, son contrat et la responsabilité isolée. Couvrir les invariants et
  erreurs du contrat par des tests; une hiérarchie de classes, une injection de
  dépendances ou un nom d'interface seuls ne prouvent pas le respect de SOLID.

Exemple attendu : un service de scraping reçoit un contrat de pipeline par
constructeur; les implémentations de scraping restent des tools; le service ne
connaît ni les détails HTTP du tool ni les formats internes du repository.

---

## 4. Typage strict

- **Toute** signature publique est annotée (paramètres + retour).
- Utiliser `T | None`, jamais `Optional` non importé ni `Any` gratuit.
- Les données métier utilisent `dataclass(frozen=True)` ou un modèle typé ;
  `dict[str, Any]` est réservé aux payloads externes.
- Les chemins sont des `Path`, jamais des `str` non validés.
- `mypy apps/` doit retourner **0 erreur**.

---

## 5. Taille et cohésion des fichiers

- **Maximum 500 lignes physiques** par fichier de code ou de test.
- Un fichier = un domaine cohérent. Ne pas mélanger contrôleur, service, pipeline et modèle.
- Une famille de classes de la même couche peut partager un module.

---

## 6. Aucun code mort

- Aucun import, variable, paramètre, fonction privée ou classe inutilisé.
- `ruff check --select F` doit retourner **0 erreur**.
- Interdit : wrapper qui ne valide, ne transforme, ne coordonne ni ne protège rien.

---

## 7. Contrôleurs HTTP

- Routes dans un Blueprint dédié, préfixe `/api/<domaine>`.
- Décorateurs obligatoires : `requireAuth` et `validateInput`.
- Aucun accès disque, aucun entraînement, aucune inférence lourde dans le contrôleur.
- Les erreurs sont des exceptions métier (`RiahAppError`).
- SSE : utiliser `stream_with_context`, fermer le flux sur état terminal.

---

## 8. Services, jobs et concurrence

- Toute tâche longue passe par le `WorkerPool`, jamais dans le thread HTTP.
- États de job : `PENDING`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`.
- Annulation coopérative (`CancellationToken` vérifié à chaque step/epoch).
- Writes d'état et de métriques atomiques (JSONL append ou transaction SQLite).
- Accès GPU partagé via `GPUExecutionCoordinator`.

---

## 9. Repositories et sécurité des chemins

- Seule couche autorisée à toucher le stockage.
- Tout chemin venant d'une requête est validé :
  `resolved.is_relative_to(baseDir)` après `Path.resolve()`.
- Interdit : concaténer un chemin utilisateur sans validation.
- Les noms de fichiers écrits sont dérivés d'identifiants serveur.

---

## 10. Machine Learning / PyTorch

1. Seeds explicites et reproductibles.
2. Device résolu automatiquement, jamais codé en dur.
3. Inférence : `model.eval()` + `torch.inferenceMode()`.
4. Pas de `torch.cuda.empty_cache()` à chaque batch.
5. Paramètres de charge validés (`microBatchSize`, `seqLen`, dtype, accumulation).
6. Erreurs CUDA/OOM traitées explicitement.
7. Toute métrique exposée doit être **réelle** : pas de valeur synthétique.
8. Les métriques dérivées (perplexité, débit, ETA) sont calculées dans le pipeline et testées.

---

## 11. Erreurs et journalisation

- Hiérarchie unique d'exceptions (`RiahAppError` et sous-classes) avec `statusCode` et `errorCode`.
- Interdit : `except Exception: pass`. Toujours logger puis propager ou convertir.
- Interdit : `print()`. Utiliser `logger` avec contexte (`jobId`, `runId`, `step`).

---

## 12. Tests

- `pytest`, dossiers miroirs de `apps/`.
- Un test par contrat public : cas nominal, cas limite, cas d'erreur.
- Un bug corrigé doit être couvert par un test de régression.
- Suite complète verte.

---

## 13. Checklist de revue backend — BLOQUANTE

- [ ] Tous les noms sont en `camelCase` (sauf classes/constantes).
- [ ] Aucun fichier non-pipeline dans `pipelines/` ; tout tool est dans `tools/`.
- [ ] Chaque fichier de `pipelines/` finit par `Pipeline`.
- [ ] Aucun import/variable/paramètre inutilisé.
- [ ] Signatures entièrement typées, `mypy` à 0.
- [ ] Aucune logique lourde dans un contrôleur.
- [ ] Chemins validés contre le répertoire de base.
- [ ] Erreurs via la hiérarchie métier.
- [ ] Tests ajoutés/mis à jour, suite verte.
- [ ] `ruff check --select F`, `ruff format --check`, `mypy`, `pytest` verts.
