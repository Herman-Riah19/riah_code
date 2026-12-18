# apps/modules/corpus/controllers/corpusController.py
"""Corpus HTTP controller and lazy composition root."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from flask import Blueprint, jsonify

from ...shared.config import settings
from ...shared.decorators.auth import requireAuth
from ...shared.decorators.validation import validateInput
from ...shared.kernel.exceptions import ResourceNotFoundError
from ...shared.kernel.workerPool import WorkerPool
from ...shared.models.jobModel import JobType
from ...shared.repositories.jobRepository import JobRepository
from ...shared.services.jobService import JobService
from ..models.corpusModel import (
    BibleScraperConfig,
    PipelineConfig,
    PipelineStartRequest,
    QualityFilterConfig,
    ScrapeSourceDescription,
    WikiScraperConfig,
)
from ..pipelines.orchestratorPipeline import PipelineOrchestrator
from ..tools.baseScraper import BaseScraper
from ..tools.bibleScraper import BibleScraper
from ..tools.deduplicator import Deduplicator
from ..tools.htmlCleaner import HtmlCleaner
from ..tools.markdownExporter import MarkdownExporter
from ..tools.qualityFilter import QualityFilter
from ..tools.shardWriter import ShardWriter
from ..tools.textNormalizer import TextNormalizer
from ..tools.valtortaScraper import ValtortaScraper
from ..tools.webScraper import WebScraper
from ..tools.wikiScraper import WikiScraper
from ..repositories.corpusRepository import CorpusRepository
from ..services.corpusService import CorpusService

DEFAULT_WORKER_COUNT = 4
WIKIPEDIA_SOURCE = "wikipedia"
BIBLE_SOURCE = "bible"
VALTORTA_SOURCE = "valtorta"
WIKIPEDIA_LANGUAGES = ("fr", "en", "es", "de")
BIBLE_TRANSLATIONS = {"fr": "crampon", "en": "kjv"}

SCRAPE_SOURCES = (
    ScrapeSourceDescription(
        id=WIKIPEDIA_SOURCE,
        label="Wikipedia",
        description="Articles encyclopediques via l'API publique de Wikipedia.",
        languages=list(WIKIPEDIA_LANGUAGES),
    ),
    ScrapeSourceDescription(
        id=BIBLE_SOURCE,
        label="Bible (Crampon 1923 / King James)",
        description="Bible domaine public, un chapitre par document.",
        languages=list(BIBLE_TRANSLATIONS),
    ),
    ScrapeSourceDescription(
        id=VALTORTA_SOURCE,
        label="Maria Valtorta",
        description="Revelations de Maria Valtorta depuis maria-valtorta.org.",
        languages=["fr"],
    ),
)

corpusBlueprint = Blueprint("corpus", __name__, url_prefix="/api/corpus")


class CorpusContainer:
    """Lazily build and reuse the corpus module dependencies."""

    _corpusRepository: CorpusRepository | None = None
    _jobRepository: JobRepository | None = None
    _workerPool: WorkerPool | None = None
    _service: CorpusService | None = None

    @classmethod
    def getCorpusRepository(cls) -> CorpusRepository:
        if cls._corpusRepository is None:
            cls._corpusRepository = CorpusRepository(settings.corpusDir)
        return cls._corpusRepository

    @classmethod
    def getJobRepository(cls) -> JobRepository:
        if cls._jobRepository is None:
            repository = JobRepository(settings.dataDir / "jobs.sqlite")
            JobService(repository).recoverInterruptedJobs()
            cls._jobRepository = repository
        return cls._jobRepository

    @classmethod
    def buildScrapers(cls, config: PipelineConfig) -> list[BaseScraper]:
        """Instantiate only the scrapers requested by a pipeline configuration."""
        scrapers: list[BaseScraper] = []
        if WIKIPEDIA_SOURCE in config.sources:
            scrapers.append(
                WikiScraper(
                    WikiScraperConfig(
                        languages=list(config.languages),
                        maxArticlesPerLang=config.maxArticlesPerLang,
                        useDump=False,
                    )
                )
            )
        if BIBLE_SOURCE in config.sources:
            languages = [
                language for language in config.languages if language in BIBLE_TRANSLATIONS
            ]
            scrapers.append(
                BibleScraper(
                    BibleScraperConfig(
                        languages=languages or ["fr"],
                        translationsPerLang={
                            language: BIBLE_TRANSLATIONS[language]
                            for language in BIBLE_TRANSLATIONS
                        },
                        minArticleLength=100,
                    )
                )
            )
        if VALTORTA_SOURCE in config.sources:
            scrapers.append(
                ValtortaScraper(
                    BibleScraperConfig(
                        source=VALTORTA_SOURCE,
                        languages=["fr"],
                        minArticleLength=100,
                    )
                )
            )
        scrapers.extend(WebScraper(source) for source in config.websiteSources)
        return scrapers

    @classmethod
    def buildOrchestrator(cls, config: PipelineConfig) -> PipelineOrchestrator:
        """Build a pipeline orchestrator preconfigured for one corpus run."""
        corpusRepo = cls.getCorpusRepository()
        targetLanguages = set(config.languages)
        for websiteSource in config.websiteSources:
            targetLanguages.update(websiteSource.languages)
        return PipelineOrchestrator(
            scrapers=cls.buildScrapers(config),
            cleaner=HtmlCleaner(),
            normalizer=TextNormalizer(),
            qualityFilter=QualityFilter(
                QualityFilterConfig(targetLanguages=sorted(targetLanguages))
            ),
            deduplicator=Deduplicator(),
            shardWriter=ShardWriter(),
            corpusRepo=corpusRepo,
            checkpointDir=settings.corpusDir / "checkpoints",
            markdownExporter=MarkdownExporter(),
            markdownDir=corpusRepo.getMarkdownDir(),
            markdownDirs={
                BIBLE_SOURCE: settings.bibleDir,
                VALTORTA_SOURCE: settings.bibleDir,
            },
        )

    @classmethod
    def getService(cls) -> CorpusService:
        if cls._service is None:
            defaultConfig = PipelineConfig(
                outputDir=settings.corpusDir,
                tokenizerPath=settings.tokenizerDir / "tokenizer.json",
            )
            cls._workerPool = WorkerPool(maxWorkers=DEFAULT_WORKER_COUNT)
            cls._service = CorpusService(
                orchestrator=cls.buildOrchestrator(defaultConfig),
                corpusRepo=cls.getCorpusRepository(),
                jobRepo=cls.getJobRepository(),
                workerPool=cls._workerPool,
                orchestratorFactory=cls.buildOrchestrator,
                corpusDir=settings.corpusDir,
                tokenizerDir=settings.tokenizerDir,
            )
        return cls._service


@corpusBlueprint.route("/pipeline/start", methods=["POST"])
@requireAuth
@validateInput(PipelineStartRequest)
def startPipeline(validated: PipelineStartRequest, user: Any) -> Any:
    """Start a corpus pipeline and return the created job."""
    jobId = CorpusContainer.getService().startPipeline(
        validated.toPipelineConfig(),
        userId=user.id,
    )
    job = CorpusContainer.getJobRepository().findById(jobId)
    return jsonify(job.toDict() if job else {"id": jobId}), 202


@corpusBlueprint.route("/pipeline/<jobId>/status", methods=["GET"])
@requireAuth
def getPipelineStatus(user: Any, jobId: str) -> Any:
    """Return the current state of one pipeline job."""
    job = CorpusContainer.getJobRepository().findById(jobId)
    if job is None or job.userId != user.id or job.jobType is not JobType.DATA_PIPELINE:
        raise ResourceNotFoundError("Job introuvable", details={"jobId": jobId})
    return jsonify(job.toDict())


@corpusBlueprint.route("/pipeline/<jobId>/resume", methods=["POST"])
@requireAuth
def resumePipeline(user: Any, jobId: str) -> Any:
    """Requeue a pipeline job from its last checkpoint."""
    job = CorpusContainer.getService().resumePipeline(jobId)
    return jsonify(job.toDict())


@corpusBlueprint.route("/stats", methods=["GET"])
@requireAuth
def getCorpusStats(user: Any) -> Any:
    """Return aggregated corpus statistics."""
    stats = CorpusContainer.getService().getStats()
    return jsonify(asdict(stats))


@corpusBlueprint.route("/datasets", methods=["GET"])
@requireAuth
def listCorpusDatasets(user: Any) -> Any:
    """List exported `.md` corpora grouped by source."""
    datasets = CorpusContainer.getCorpusRepository().listMarkdownCorpora([settings.bibleDir])
    return jsonify({"datasets": [dataset.toDict() for dataset in datasets]})


@corpusBlueprint.route("/sources", methods=["GET"])
@requireAuth
def listScrapeSources(user: Any) -> Any:
    """List the scraping sources and languages available to the dashboard."""
    return jsonify({"sources": [asdict(source) for source in SCRAPE_SOURCES]})
