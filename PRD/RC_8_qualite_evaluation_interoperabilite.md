# RC_8 — Qualité, Évaluation, SFT avancé & Interopérabilité

> PRD inspirée de *Build a Large Language Model (From Scratch)* (S. Raschka) et adaptée
> à l'architecture existante de Riah Code (modules `corpus`, `tokenizer`, `model`, `chat`).

## 1. Objectifs

Compléter la chaîne d'entraînement et de mise en production avec les briques présentes dans
le parcours « from scratch » et encore manquantes ou partielles dans Riah Code :

1. **Fenêtres glissantes (`stride`)** pour le pré-entraînement et l'évaluation, afin de
   multiplier les exemples et de contrôler le recouvrement entre fenêtres.
2. **Évaluation quantitative** : perte et perplexité sur split de validation, suite de prompts
   de référence, comparaison de checkpoints.
3. **SFT avancé** : support des formats `messages` (chat) et `instruction/input/output`
   (Alpaca), conversion automatique, statistiques de tokens, mode LoRA (phase 2).
4. **Stratégies de génération complètes** : greedy, température, top-k, top-p, pénalité de
   répétition (déjà présents), arrêt sur séquences et seed déterministe ; export des options
   de génération.
5. **Interopérabilité Hugging Face** : export d'un checkpoint au format `transformers`
   (`config.json`, `model.safetensors`, tokenizer, `generation_config.json`) et import de poids
   pré-entraînés GPT-2 dans notre Transformer.
6. **Démonstration & évaluation qualitative** : démo Gradio optionnelle et rapport
   d'évaluation exportable (JSON/Markdown).

**Hors périmètre v1** : RLHF/DPO, entraînement distribué multi-nœuds, quantification d'inférence.

---

## 2. État actuel et écarts

| Sujet du livre | État Riah Code | Écart à combler |
|---|---|---|
| Tokenizer BPE byte-level | `RC_3` / `tokenizerTrainerPipeline.py` | RAS (export `tokenizer.json` déjà compatible HF) |
| Dataset fenêtre glissante (stride) | `ShardedTokenDataset` sans recouvrement | Ajouter `stride` et tests associés |
| Split train/val | `shardSplitter.py` | RAS |
| Boucle d'entraînement (grad clip, accumulation, cosine, mixed precision) | `TrainingLoop` | RAS |
| Perplexité | `perplexity()` et progression du job | Ajouter évaluation dédiée sur split + rapport |
| SFT (masquage prompt, chat template) | `SftChatDataset`, `chatTemplate.py` | Ajouter format Alpaca, conversion et statistiques |
| Génération (température, top-k/top-p, stop, seed) | `Sampler`, `ModelRunner` | Ajouter rapport d'évaluation et export des options |
| Chargement de poids pré-entraînés | Absent | Import GPT-2 → Transformer Riah |
| Export HF / `safetensors` | Absent | Service d'export + carte de modèle |
| Push Hub / démo Gradio | Absent | Dérivé de l'export (opt-in, hors chemin critique) |
| LoRA | Absent | Phase 2 (option `adapter` sur l'entraînement) |

---

## 3. Architecture cible

```
apps/modules/model/
├── tools/
│   ├── shardedDataset.py         # + stride (fenêtres glissantes)
│   ├── sftChatDataset.py         # split visuel inchangé ; accepte les exemples normalisés
│   ├── sftConverters.py          # Nouveau : normalisation messages / Alpaca
│   ├── modelEvaluator.py         # Nouveau : loss/perplexity + suite de prompts
│   └── hfCheckpointConverter.py  # Nouveau : export/import Hugging Face
├── services/
│   ├── evaluationService.py      # Nouveau : orchestration évaluations
│   └── modelExportService.py     # Nouveau : export, import, carte modèle
├── models/
│   ├── trainingModel.py          # + stride, format SFT, adapter
│   └── evaluationModel.py        # Nouveau : EvaluationRequest/Report
├── controllers/
│   ├── evaluationController.py   # Nouveau : /api/training/evaluations
│   └── exportController.py       # Nouveau : /api/models/export|import
└── services/sftDatasetService.py # + import/convert de datasets

web/src/
├── components/organisms/ModelExportPanel/       # Nouveau (atomes uniquement + story)
├── components/organisms/TrainingEvaluationPanel/ # enrichi (perplexité, prompt suite)
├── hooks/useModelExport.ts                      # Nouveau
├── services/modelExportApi.ts                   # Nouveau
└── types/evaluation.ts                          # Nouveau
```

Principe : aucune logique ML dans les contrôleurs ; les services orchestrent, les tools
restent purs et testables sans Flask.

---

## 4. Spécifications détaillées

### 4.1. Fenêtres glissantes (`ShardedTokenDataset`)

Nouveau paramètre `stride: int | None = None` (défaut `seqLen`, donc comportement actuel
inchangé). Contrainte : `1 <= stride <= seqLen`. Une fenêtre commence à `offset + k * stride`
tant que `offset + k*stride + seqLen <= offset + length`.

```python
ShardedTokenDataset(
    shardPaths=[...],
    seqLen=512,
    stride=256,   # 50 % de recouvrement
)
```

- `__len__` calcule `max(0, (length - seqLen) // stride + 1)` par document.
- Les labels restent décalés d'un token, jamais de franchissement de frontière document.
- `TrainingConfig.stride: int | None = None` propagé au dataset train/val.
- L'évaluation sur split val utilise `stride=seqLen` par défaut pour ne pas pondérer deux
  fois les mêmes tokens.

### 4.2. Formats SFT (`sftConverters.py`, `sftModel.py`)

Formats acceptés en entrée JSONL :

1. **Chat** (existant) : `{"messages": [{"role": "system|user|assistant", "content": "..."}]}`
2. **Alpaca** : `{"instruction": "...", "input": "...", "output": "..."}`
   converti en `messages` avec `system` optionnel (champ `system` ou défaut partagé),
   `user` = `instruction + "\n\n" + input` si `input` non vide, `assistant` = `output`.
3. **Complétion simple** (phase 2) : `{"prompt": "...", "completion": "..."}` — hors v1.

`SftDatasetService` expose une conversion explicite vers un fichier normalisé
`data/sft/<name>.jsonl` (jamais de mutation du fichier source) et enrichit
`SftDatasetSummary` avec `format`, `trainableTokenEstimate` et `tokenizerCompatible`.

```python
# Pseudo-code
def convertAlpacaRecord(record: dict, systemPrompt: str | None = None) -> dict:
    instruction = str(record.get("instruction", "")).strip()
    inputText = str(record.get("input", "")).strip()
    output = str(record.get("output", "")).strip()
    userContent = f"{instruction}\n\n{inputText}" if inputText else instruction
    messages: list[dict[str, str]] = []
    if systemPrompt:
        messages.append({"role": "system", "content": systemPrompt})
    messages.append({"role": "user", "content": userContent})
    messages.append({"role": "assistant", "content": output})
    return {"messages": messages}
```

Validation : mêmes règles que `validateSftMessages` (alternance user/assistant, dernier
message assistant, contenus non vides).

### 4.3. Évaluation (`modelEvaluator.py`, `evaluationService.py`)

- `calcLoss(model, datasetLoader, maxBatches=...)` moyenne la cross-entropy en eval mode
  (`torch.no_grad`) ; retourne `evalLoss`, `perplexity`, `tokensEvaluated`, `durationSeconds`.
- `runPromptSuite(model, tokenizer, prompts, options)` génère une réponse par prompt et
  retourne `prompt`, `completion`, `finishReason` (`eos|maxTokens|stop`), `generatedTokens`.
- `compareCheckpoints(checkpointIds, datasetPath?)` classe par `valLoss` puis `perplexity`.
- Pour un modèle SFT, les prompts sont formatés via `formatEvaluationPrompt` (déjà partagé
  avec chat et entraînement) afin d'éviter toute dérive de template.

### 4.4. Export / import Hugging Face (`hfCheckpointConverter.py`, `modelExportService.py`)

Export d'un checkpoint Riah vers un dossier `exports/<checkpointId>-hf/` :

```
config.json               # architecture (vocabSize, nPositions, nEmbd, nLayer, nHead, ...)
model.safetensors         # poids (ou pytorch_model.bin si safetensors absent)
tokenizer.json            # copie du tokenizer Riah (déjà format HF)
tokenizer_config.json     # chat_template généré depuis chatTemplate.py
generation_config.json    # temperature, topK, topP, eos_token_id, max_length
README.md                 # carte de modèle (données d'entraînement, métriques, licence)
```

- Conversion des clés de tenseurs explicite (`wte`, `wpe` si RoPE désactivé, blocs,
  `ln_f`, `lm_head`) et testée par aller-retour (`export` → `from_pretrained` ou relecture
  safetensors) ; les architectures non supportées (ex. GQA + variantes custom) échouent avec
  `ValidationError` explicite plutôt qu'un export silencieusement faux.
- `importPretrainedWeights(modelName="gpt2", checkpointId=...)` télécharge/mappe les poids
  GPT-2 vers une `ModelConfig` compatible (vocab 50 257, contexte 1 024, 12 couches, dim 768)
  et crée un checkpoint `source="hf-import"`.
- **Aucun réseau dans les tests** : les tests utilisent un petit checkpoint local ou un mock
  du loader HF.
- Push Hub : commande/endpoint opt-in derrière `HF_TOKEN`, désactivé par défaut.

### 4.5. API REST

Conventions RC_5 : `@requireAuth`, validation Pydantic, réponses camelCase, erreurs
structurées.

| Méthode | Route | Description |
|---|---|---|
| `POST` | `/api/training/jobs/<jobId>/evaluate` | Évalue loss/perplexité du meilleur checkpoint (ou `checkpointId`) |
| `POST` | `/api/training/evaluations/prompts` | Suite de prompts sur un checkpoint |
| `GET` | `/api/training/jobs/<jobId>/evaluations` | Historique des évaluations du job |
| `GET` | `/api/training/evaluations/<evaluationId>` | Détail + rapport |
| `POST` | `/api/models/export` | Exporte un checkpoint vers un dossier HF |
| `GET` | `/api/models/exports` | Liste les exports existants |
| `POST` | `/api/models/import` | Importe des poids pré-entraînés (ex. `gpt2`) |
| `GET` | `/api/training/sft/datasets/<name>/converted` | Aperçu normalisé d'un dataset non-chat |

Payload d'évaluation :

```json
{ "checkpointId": "ckpt-best", "evalSteps": 50, "batchSize": 8, "stride": null }
```

Réponse 202 (job) ou 200 (synchrone court) avec :

```json
{
  "checkpointId": "ckpt-best",
  "evalLoss": 3.21,
  "perplexity": 24.78,
  "tokensEvaluated": 524288,
  "durationSeconds": 4.6,
  "promptResults": []
}
```

### 4.6. Frontend

- **TrainingEvaluationPanel** : afficher `valLoss`/`perplexity` du checkpoint, bouton
  « Évaluer sur la validation », liste des prompts de test et réponses, comparaison de
  checkpoints.
- **ModelExportPanel** (`organisms/`) : sélection du checkpoint, bouton « Exporter au format
  Hugging Face », affichage du chemin/statut, bouton « Importer GPT-2 » (désactivé hors
  ligne par défaut).
- Règles frontend : atomes uniquement (`Box`, `Flex`, `Stack`, `Text`, `Heading`, `Button`,
  `Badge`, `Alert`, `TextField`, `Select`), composants génériques, story CDD avec états
  `Default`, `Loading`, `Success`, `Error`, `Disabled`.

---

## 5. Sécurité & robustesse

- Validation des chemins d'export/import avec `Path.resolve().is_relative_to(baseDir)`.
- Taille et nombre de fichiers contrôlés à l'import ; pas d'exécution de code (`safe_globals`
  / `weights_only=True` au chargement des poids).
- Téléchargements Hub : timeout, hash facultatif, désactivation par défaut en mode test.
- Les datasets convertis sont écrits avec un nom slugifié et ne peuvent écraser un fichier
  source hors du répertoire SFT.

---

## 6. Tests & critères d'acceptation

| Critère | Seuil |
|---|---|
| `ShardedTokenDataset(stride=...)` | Nombre de fenêtres exact, aucun franchissement de document, tests unitaires |
| Conversion Alpaca | Chaque ligne Alpaca valide produit des messages valides et un exemple SFT encodable |
| Évaluation | `evalLoss` fini, `perplexity == exp(evalLoss)`, nombre de tokens exact sur dataset jouet |
| Export HF | Dossier complet (`config.json`, `model.safetensors`, `tokenizer.json`, `generation_config.json`, `README.md`), relecture possible sans perte de tenseurs |
| Import GPT-2 | Mapping testé avec un faux loader local ; aucune requête réseau dans les tests |
| Sécurité chemins | Tentative `../` refusée sur export et import |
| Backend | `mypy apps/` 0 erreur, `ruff check --select F` 0 erreur, `ruff format --check` 0 écart |
| Frontend | `npm --prefix web run lint` et `npm --prefix web run build` OK, aucune balise HTML primitive |
| Documentation | Chaque nouvel atome/molécule/organisme possède sa story Storybook |

---

## 7. Plan de livraison

1. **Phase 1 (v1)** : stride dataset + config ; convertisseurs SFT ; évaluation loss/perplexité
   et suite de prompts ; export HF complet ; UI évaluation/export ; tests.
2. **Phase 2** : import GPT-2 (loader HF optionnel) ; LoRA/PEFT sur modules linéaires ;
   quantification int8 pour l'inférence.
3. **Phase 3** : push Hub opt-in, démo Gradio, évaluation d'alignement (DPO).

Chaque phase respecte la baseline qualité (`AGENTS.md` §5) et ne casse aucun test existant.
