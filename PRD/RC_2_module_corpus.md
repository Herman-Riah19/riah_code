# RC_2 — Module Corpus : Scraping, Nettoyage & Préparation

## 1. Objectifs

Module **`corpus`** : Construire un corpus d'entraînement de haute qualité à partir de plusieurs sources configurables : URL de sites web publics, Wikipedia, Bible et autres connecteurs dédiés. Chaque collecte est reproductible, traçable et soumise aux règles d'accès de sa source.

**Sorties** :
- `RawDocument` → JSONL brut, conservé sans modification et attribué à sa source
- `CleanDocument` → Parquet nettoyé, partitionné par langue et source
- `ShardInfo` → shards `.bin/.idx` + index SQLite, prêts pour l'entraînement

---

## 2. Sources et périmètre de collecte

Une exécution peut combiner plusieurs sources prédéfinies et sites web. Les sources prédéfinies restent sélectionnées par leur identifiant dans `sources` ; les sites ajoutés par URL sont transmis dans `websiteSources`. Le tableau de bord permet d'ajouter et de retirer des URL avant le lancement.

Types de sources pris en charge :
- `website` : pages HTML publiques découvertes à partir d'une ou plusieurs URL de départ ; le scraper générique suit les liens autorisés selon les limites configurées.
- `wikipedia` : connecteur spécialisé, avec dump ou API.
- `bible` : connecteur spécialisé, selon les sources et licences configurées.

Pour une source web, la collecte reste limitée aux hôtes des URL de départ ou aux domaines explicitement autorisés. Les URL de départ, domaines autorisés, règles d'inclusion/exclusion et limites de crawl sont configurables par source. Par défaut, le crawl est limité aux hôtes des URL de départ. Le scraper ne contourne ni authentification, ni paywall, ni mécanisme anti-bot. Les sites nécessitant du rendu JavaScript ou une intégration spécifique requièrent un connecteur dédié et ne sont pas garantis par le scraper HTML générique.

Avant toute collecte, le système vérifie le schéma `http`/`https`, la validité des URL, les règles `robots.txt` et les limites de débit. Les redirections sont revalidées et ne peuvent pas élargir le périmètre autorisé. Les destinations réseau locales ou privées sont refusées afin d'empêcher l'accès à des ressources internes. Les erreurs d'une URL sont consignées sans interrompre les autres sources.

L'utilisateur doit disposer des droits nécessaires pour collecter et réutiliser les contenus. La licence ou les conditions d'utilisation déclarées pour chaque source sont conservées dans les métadonnées et doivent être vérifiées avant l'utilisation du corpus pour l'entraînement.

### Exemple de configuration API

```json
{
  "sources": ["wikipedia"],
  "websiteSources": [
    {
      "name": "Documentation française",
      "urls": ["https://docs.example.org/guide/"],
      "allowedDomains": ["docs.example.org"],
      "languages": ["fr"],
      "maxPages": 5000,
      "maxDepth": 4,
      "includePatterns": ["/guide/"],
      "excludePatterns": ["/guide/search", "/guide/tags/"],
      "requestsPerSecond": 1,
      "license": "À vérifier"
    }
  ]
}
```

Les limites sont de 20 groupes de sites, 20 URL de départ par groupe, 5 000 pages par groupe et 10 niveaux de profondeur au maximum. La fréquence configurée ne peut pas dépasser 2 requêtes par seconde. Ces bornes empêchent une configuration de lancer une collecte illimitée.

---

## 3. Structure Module `corpus`

```
apps/modules/corpus/
├── __init__.py
├── models/
│   ├── __init__.py
│   └── corpusModel.py           # RawDocument, CleanDocument, ShardInfo, PipelineConfig
├── repositories/
│   ├── __init__.py
│   └── corpusRepository.py      # saveRaw, loadRaw, saveClean, loadClean, saveShardInfo, getShardsForTraining
├── services/
│   ├── __init__.py
│   └── corpusService.py         # startPipeline, getStats, resumePipeline
├── tools/
│   ├── baseScraper.py           # Contrat commun des scrapers
│   ├── webScraper.py            # Scraper générique de sites HTML publics
│   ├── wikiScraper.py           # WikiScraper
│   ├── bibleScraper.py          # BibleScraper
│   ├── htmlCleaner.py           # HtmlCleaner
│   ├── textNormalizer.py        # TextNormalizer
│   ├── qualityFilter.py         # QualityFilter
│   ├── deduplicator.py          # Deduplicator (exact + MinHash)
│   ├── shardWriter.py           # ShardWriter
│   └── markdownExporter.py      # Export des documents nettoyés
├── pipelines/
│   ├── __init__.py
│   └── orchestratorPipeline.py  # PipelineOrchestrator
└── controllers/
    ├── __init__.py
    └── corpusController.py      # Blueprint /api/corpus
```

---

## 4. Modèles de Domaine (`corpusModel.py`)

```python
# apps/modules/corpus/models/corpusModel.py
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Literal
import hashlib
import uuid
from pydantic import BaseModel, Field

@dataclass(frozen=True)
class RawDocument:
    id: str
    sourceId: str                  # Identifiant stable de la configuration de source
    source: str                    # "website", "wikipedia", "bible"
    sourceUrl: str                 # URL canonique de la page collectée
    language: str                  # ISO 639-1
    text: str
    metadata: dict
    scrapedAt: datetime
    contentHash: str = ""          # SHA256(text), calculé si absent
    
    @classmethod
    def create(
        cls, source: str, url: str, language: str, text: str,
        metadata: dict, sourceId: str = ""
    ) -> "RawDocument":
        return cls(
            id=str(uuid.uuid4()),
            source=source,
            sourceUrl=url,
            language=language,
            text=text,
            metadata=metadata,
            scrapedAt=datetime.utcnow(),
            sourceId=sourceId
        )

@dataclass(frozen=True)
class CleanDocument:
    id: str
    sourceId: str
    source: str
    sourceUrl: str
    language: str
    text: str
    qualityScore: float            # 0.0 - 1.0
    tokenCount: int
    cleanedAt: datetime
    metadata: dict                 # Métadonnées de provenance, dont la licence déclarée

@dataclass(frozen=True)
class ShardInfo:
    shardId: int
    filePath: Path
    indexPath: Path
    documentCount: int
    tokenCount: int
    languages: list[str]

class WebsiteSourceConfig(BaseModel):
    name: str = "Site web"
    urls: list[str]
    allowedDomains: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=lambda: ["fr"])
    maxPages: int = 500
    maxDepth: int = 3
    includePatterns: list[str] = Field(default_factory=list)
    excludePatterns: list[str] = Field(default_factory=list)
    requestsPerSecond: float = 1.0
    license: str | None = None

@dataclass(frozen=True)
class PipelineConfig:
    outputDir: Path
    tokenizerPath: Path
    shardSizeTokens: int = 100_000_000
    numWorkers: int = 4
    batchSize: int = 1000
    resumeFromStep: str | None = None
    sources: list[str] = field(default_factory=list)  # Identifiants des scrapers prédéfinis
    websiteSources: list[WebsiteSourceConfig] = field(default_factory=list)
    cleaner: HtmlCleanerConfig = field(default_factory=HtmlCleanerConfig)
    normalizer: TextNormalizerConfig = field(default_factory=TextNormalizerConfig)
    quality: QualityFilterConfig = field(default_factory=QualityFilterConfig)
    dedup: DeduplicatorConfig = field(default_factory=DeduplicatorConfig)

@dataclass(frozen=True)
class ScrapeResult:
    documentsScraped: int = 0
    documentsSaved: int = 0
    errors: list[str] = field(default_factory=list)
    durationSeconds: float = 0.0
    urlsVisited: int = 0
    documentsSkipped: int = 0
```

---

## 5. Repository (`corpusRepository.py`)

```python
# apps/modules/corpus/repositories/corpusRepository.py
class CorpusRepository:
    def __init__(self, baseDir: Path):
        self._baseDir = baseDir
        self._rawDir = baseDir / "raw"
        self._cleanDir = baseDir / "clean"
        self._shardDir = baseDir / "shards"
        self._indexDb = baseDir / "corpus_index.sqlite"
        self._initDirs()
    
    def saveRaw(self, docs: list[RawDocument]) -> int:
        # Append JSONL gzippé par source/date
        ...
    
    def loadRaw(self, source: str | None = None, limit: int | None = None) -> Iterator[RawDocument]:
        # Streaming load
        ...
    
    def sampleClean(self, sampleSize: int, languages: list[str] | None = None) -> Iterator[CleanDocument]:
        # Reservoir sampling pour entraînement tokenizer
        ...
    
    def saveClean(self, docs: list[CleanDocument]) -> int:
        # Parquet partitionné par langue/source
        ...
    
    def loadClean(self, languages: list[str] | None = None) -> Iterator[CleanDocument]:
        ...
    
    def saveShardInfo(self, shards: list[ShardInfo]) -> None:
        # SQLite table shards + index global
        ...
    
    def getShardsForTraining(self, split: str = "train") -> list[ShardInfo]:
        ...
    
    def getGlobalStats(self) -> CorpusStats:
        ...
```

---

## 6. Pipelines

### `baseScraper.py`
```python
# apps/modules/corpus/tools/baseScraper.py
from abc import ABC, abstractmethod

class BaseScraper(ABC):
    @abstractmethod
    def scrape(self, corpusRepo: CorpusRepository) -> ScrapeResult:
        pass
```

### `webScraper.py`
```python
# apps/modules/corpus/tools/webScraper.py
class WebScraper(BaseScraper):
    def __init__(self, config: WebsiteSourceConfig):
        ...

    def scrape(self, corpusRepo: CorpusRepository) -> ScrapeResult:
        # Pour chaque URL de départ :
        # - vérifie robots.txt, le domaine autorisé, le type de contenu et les limites de crawl ;
        # - télécharge les pages HTML avec un délai et un timeout configurés ;
        # - conserve le contenu HTML brut pour HtmlCleaner et extrait les métadonnées de page ;
        # - ne suit que les URL HTTP(S) du périmètre autorisé et applique les règles d'inclusion/exclusion ;
        # - enregistre un RawDocument avec sourceId, URL canonique et métadonnées de provenance.
        # Les erreurs sont rapportées dans ScrapeResult et n'interrompent pas les autres URL.
        ...
```

### `wikiScraper.py`
```python
# apps/modules/corpus/tools/wikiScraper.py
class WikiScraper(BaseScraper):
    def scrape(self, corpusRepo: CorpusRepository) -> ScrapeResult:
        config = self._config
        if config.useDump:
            return self._scrapeFromDump(corpusRepo)
        return self._scrapeFromApi(corpusRepo)

    def _scrapeFromDump(self, corpusRepo: CorpusRepository) -> ScrapeResult:
        # Streaming XML parsing (lxml.iterparse)
        # Filtre namespaces, longueur, redirections
        # Extrait texte (mwparserfromhell)
        # Émet RawDocument via corpusRepo.saveRaw()
        ...

    def _scrapeFromApi(self, corpusRepo: CorpusRepository) -> ScrapeResult:
        # Pagination API REST, rate limiting
        ...
```

### `bibleScraper.py`
```python
# apps/modules/corpus/tools/bibleScraper.py
class BibleScraper(BaseScraper):
    def scrape(self, corpusRepo: CorpusRepository) -> ScrapeResult:
        config = self._config
        # Selon source: bible_gateway, bible_com, local_dump
        # Émet RawDocument avec metadata: {book, chapter, verse, translation}
        ...
```

### `htmlCleaner.py`, `textNormalizer.py`, `qualityFilter.py`, `deduplicator.py`, `shardWriter.py`
(voir versions détaillées dans RC_2 original — même logique, adaptée aux modèles DDD)

### `pipelineOrchestrator.py`
```python
# apps/modules/corpus/pipelines/pipelineOrchestrator.py
class PipelineOrchestrator:
    def __init__(
        self,
        scrapers: list[BaseScraper],
        cleaner: HtmlCleaner,
        normalizer: TextNormalizer,
        qualityFilter: QualityFilter,
        deduplicator: Deduplicator,
        shardWriter: ShardWriter,
        corpusRepo: CorpusRepository,
        checkpointDir: Path,
    ):
        ...
    
    def runFullPipeline(self, config: PipelineConfig) -> PipelineResult:
        """
        Étapes avec checkpoints:
        1. SCRAPE → RawDocument
        2. CLEAN → CleanDocument (HtmlCleaner + TextNormalizer)
        3. FILTER → QualityFilter
        4. DEDUP → Deduplicator (exact + MinHash)
        5. SHARD → ShardWriter (.bin/.idx)
        6. INDEX → Mise à jour index global
        """
        ...
```

---

## 7. Service (`corpusService.py`)

```python
# apps/modules/corpus/services/corpusService.py
class CorpusService:
    def __init__(
        self,
        orchestrator: PipelineOrchestrator,
        corpusRepo: CorpusRepository,
        jobRepo: JobRepository,
        workerPool: WorkerPool,
    ):
        ...
    
    def startPipeline(self, config: PipelineConfig, userId: str) -> Job:
        job = Job.create(type=JobType.DATA_PIPELINE, config=config, userId=userId)
        self._jobRepo.save(job)
        self._workerPool.submit(self._runPipeline, job.id)
        return job
    
    def resumePipeline(self, jobId: str) -> Job:
        job = self._jobRepo.findById(jobId)
        job.status = JobStatus.PENDING
        self._jobRepo.save(job)
        self._workerPool.submit(self._runPipeline, job.id)
        return job
    
    def getCorpusStats(self) -> CorpusStatsResponse:
        return self._corpusRepo.getGlobalStats()
```

---

## 8. API (`corpusController.py`)

```python
# apps/modules/corpus/controllers/corpusController.py
from flask import Blueprint, jsonify
from apps.shared.decorators.auth import requireAuth
from apps.shared.decorators.validation import validateInput

corpusBlueprint = Blueprint("corpus", __name__, url_prefix="/api/corpus")

@corpusBlueprint.route("/pipeline/start", methods=["POST"])
@requireAuth
@validateInput(PipelineStartRequest)
def startPipeline(validated: PipelineStartRequest, user: User):
    # Valide chaque source et ses URL avant de créer le job.
    config = PipelineConfig(**validated.model_dump())
    job = corpusService.startPipeline(config, user.id)
    return jsonify(JobResponse.fromJob(job)), 202

@corpusBlueprint.route("/pipeline/<jobId>/status", methods=["GET"])
@requireAuth
def getPipelineStatus(jobId: str, user: User):
    job = jobRepo.findById(jobId)
    if not job or job.userId != user.id:
        raise ResourceNotFoundError("Job")
    return jsonify(JobStatusResponse.fromJob(job))

@corpusBlueprint.route("/pipeline/<jobId>/resume", methods=["POST"])
@requireAuth
def resumePipeline(jobId: str, user: User):
    job = corpusService.resumePipeline(jobId)
    return jsonify(JobResponse.fromJob(job))

@corpusBlueprint.route("/stats", methods=["GET"])
@requireAuth
def getCorpusStats(user: User):
    return jsonify(corpusService.getCorpusStats())
```

---

### Contrat de démarrage

`POST /api/corpus/pipeline/start` accepte les identifiants historiques dans `sources` ainsi que zéro ou plusieurs groupes `websiteSources`. Chaque groupe contient ses URL et ses limites de crawl. La validation rejette les URL non HTTP(S), les identifiants intégrés, les destinations locales/privées, les ports non standards, les langues non conformes à ISO 639-1, les domaines incohérents et les limites hors bornes. Au moins une source prédéfinie ou une URL de site est requise.

Exemple de réponse de validation :
- `202 Accepted` avec l'identifiant du job si la configuration est valide ;
- `400 Bad Request` avec le champ et la raison si une configuration est invalide ;
- les erreurs rencontrées pendant le crawl sont disponibles dans le résultat et les journaux du job ; elles n'annulent pas les autres sources.

---

## 9. Configuration (Pydantic Settings)

```python
# apps/modules/corpus/models/corpusModel.py
from pydantic import BaseModel, Field

class WebsiteSourceConfig(BaseModel):
    name: str = "Site web"
    urls: list[str]                 # 1 à 20 URL HTTP(S)
    allowedDomains: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=lambda: ["fr"])
    maxPages: int = 500             # maximum autorisé : 5 000 par groupe
    maxDepth: int = 3                # maximum autorisé : 10
    requestsPerSecond: float = 1.0   # maximum autorisé : 2
    includePatterns: list[str] = Field(default_factory=list)
    excludePatterns: list[str] = Field(default_factory=list)
    license: str | None = None

# WikiScraperConfig, BibleScraperConfig, HtmlCleanerConfig, TextNormalizerConfig,
# QualityFilterConfig et DeduplicatorConfig sont des dataclasses immuables.
```

`WebsiteSourceConfig` porte les limites propres à chaque collecte. Le scraper applique côté serveur un timeout de 15 secondes, une taille maximale de réponse de 10 MB, un user-agent identifié et une limite de débit partagée par hôte. Il respecte toujours `robots.txt`, vérifie toutes les adresses DNS puis se connecte à une adresse publique déjà validée. Les URL de redirection sont validées à nouveau avant toute requête.

---

## 10. Critères d'Acceptation

| Critère | Seuil |
|---------|-------|
| Sources par pipeline | Plusieurs sources de types différents dans une même exécution |
| Ajout de source web | Une source est configurable par URL sans changement de code si le site sert du HTML public compatible |
| Respect du périmètre | Aucune page hors des domaines et règles autorisés n'est collectée |
| Provenance | Chaque document brut et nettoyé conserve l'identifiant de source et l'URL de la page d'origine |
| Isolation des erreurs | Une URL ou une source en erreur n'empêche pas la collecte des autres sources |
| Respect des règles de site | `robots.txt`, limites de débit et types de contenu autorisés sont appliqués |
| Volume corpus final | Cible ≥ 10 GB de texte nettoyé, selon les quotas et droits des sources |
| Taux déduplication | > 95% uniques (exact + near) |
| Qualité langue | > 98% docs langues cibles |
| Vitesse scraping | Mesurée et rapportée par source ; les limites du site sont respectées |
| Vitesse nettoyage | > 10 MB/s |
| Compatibilité tokenizer | Les documents nettoyés de toutes les sources sont disponibles via `loadClean()` et consommables par le module tokenizer (RC_3) |
| Reprise pipeline | Reprend exact à l'étape interrompue |
| Mémoire max | < 4 GB RAM (streaming) |