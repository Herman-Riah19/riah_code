# apps/modules/tokenizer/services/tokenizerService.py
"""Tokenizer service - job lifecycle for BPE training and corpus encoding."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from apps.modules.corpus.repositories.corpusRepository import CorpusRepository
from apps.modules.corpus.tools.malagasyCorpus import MalagasyCorpusSource
from apps.modules.shared.kernel.exceptions import (
    ResourceNotFoundError,
    TokenizerNotFoundError,
    ValidationError,
)
from apps.modules.shared.kernel.workerPool import WorkerPool
from apps.modules.shared.models.jobModel import Job, JobStatus, JobType
from apps.modules.shared.repositories.jobRepository import JobRepository
from apps.modules.shared.services.jobService import JobService

from ..models.tokenizerModel import BPETokenizer, TokenizerConfig, VocabInfo
from ..pipelines.corpusEncoderPipeline import CorpusEncoder
from ..pipelines.tokenizerTrainerPipeline import TokenizerTrainer
from ..repositories.tokenizerRepository import TokenizerRepository

CorpusSource = Literal["corpus", "malagasy"]


class TokenizerService:
    """Expose tokenizer use cases to the HTTP layer."""

    def __init__(
        self,
        tokenizerRepo: TokenizerRepository,
        corpusRepo: CorpusRepository,
        jobRepo: JobRepository,
        workerPool: WorkerPool,
        malagasyCorpusPath: Path | None = None,
    ) -> None:
        self._tokenizerRepo = tokenizerRepo
        self._corpusRepo = corpusRepo
        self._jobService = JobService(jobRepo)
        self._workerPool = workerPool
        self._malagasyCorpusPath = malagasyCorpusPath or (corpusRepo.baseDir / "data.jsonl")

    def trainTokenizer(
        self,
        config: TokenizerConfig,
        corpusSampleSize: int,
        languages: list[str],
        userId: str,
        source: CorpusSource = "corpus",
    ) -> Job:
        """Create a pending training job, queue it and return it."""
        self._validateSource(source)
        job = self._jobService.createJob(
            jobType=JobType.TOKENIZER_TRAINING,
            config={
                **self._serializeConfig(config),
                "corpusSampleSize": corpusSampleSize,
                "languages": list(languages),
                "source": source,
            },
            userId=userId,
        )
        self._workerPool.submit(
            self._runTokenizerTraining,
            job.id,
            config,
            corpusSampleSize,
            languages,
            source,
        )
        return job

    def encodeFullCorpus(
        self,
        tokenizerPath: str | None,
        shardSizeTokens: int,
        languages: list[str] | None,
        userId: str,
        source: CorpusSource = "corpus",
    ) -> Job:
        """Create a pending encoding job, queue it and return it."""
        self._validateSource(source)
        resolvedPath = self.resolveTokenizerPath(tokenizerPath)
        if not resolvedPath.is_file():
            raise TokenizerNotFoundError(
                "Tokenizer introuvable",
                details={"path": str(resolvedPath)},
            )

        job = self._jobService.createJob(
            jobType=JobType.CORPUS_ENCODING,
            config={
                "tokenizerPath": str(resolvedPath),
                "shardSizeTokens": shardSizeTokens,
                "languages": list(languages) if languages else None,
                "source": source,
            },
            userId=userId,
        )
        self._workerPool.submit(
            self._runCorpusEncoding,
            job.id,
            resolvedPath,
            shardSizeTokens,
            languages,
            source,
        )
        return job

    def getJob(self, jobId: str, userId: str) -> Job:
        """Return one job owned by the user, or raise when unknown."""
        job = self._jobService.findById(jobId)
        if (
            job is None
            or job.userId != userId
            or job.jobType not in (JobType.TOKENIZER_TRAINING, JobType.CORPUS_ENCODING)
        ):
            raise ResourceNotFoundError("Job introuvable", details={"jobId": jobId})
        return job

    def getInfo(self) -> VocabInfo:
        """Return metadata of the currently stored tokenizer."""
        _, vocabInfo = self._tokenizerRepo.load()
        return vocabInfo

    def previewText(self, text: str) -> dict[str, Any]:
        """Tokenize a sample text for the dashboard playground."""
        tokenizer, _ = self._tokenizerRepo.load()
        tokenIds = tokenizer.encode(text, addSpecialTokens=False)
        tokenCount = len(tokenIds)
        characterCount = len(text)
        return {
            "text": text,
            "tokenCount": tokenCount,
            "characterCount": characterCount,
            "compressionRatio": characterCount / tokenCount if tokenCount else 0.0,
            "tokens": [tokenizer.idToToken(tokenId) or "" for tokenId in tokenIds],
            "tokenIds": tokenIds,
            "decoded": tokenizer.decode(tokenIds),
        }

    def getVocab(self) -> list[dict[str, int | str]]:
        """Return every (token, id) pair of the stored vocabulary."""
        tokenizer, _ = self._tokenizerRepo.load()
        return tokenizer.getAllTokens()

    def resolveTokenizerPath(self, tokenizerPath: str | None) -> Path:
        """Resolve a tokenizer path and forbid escaping the tokenizer directory."""
        if tokenizerPath is None:
            return self._tokenizerRepo.tokenizerPath

        candidate = Path(tokenizerPath)
        if not candidate.is_absolute():
            candidate = Path.cwd() / candidate
        resolved = candidate.resolve()
        allowedDir = self._tokenizerRepo.baseDir.resolve()
        if not resolved.is_relative_to(allowedDir):
            raise ValidationError(
                "Chemin tokenizer hors du repertoire autorise",
                details={"path": tokenizerPath},
            )
        return resolved

    def _runTokenizerTraining(
        self,
        jobId: str,
        config: TokenizerConfig,
        corpusSampleSize: int,
        languages: list[str],
        source: CorpusSource,
    ) -> None:
        job = self._startJob(jobId)
        if job is None:
            return
        try:
            trainer = TokenizerTrainer(config)
            if source == "malagasy":
                texts = self._loadMalagasySource().iterTexts(limit=corpusSampleSize)
            else:
                texts = (
                    document.text
                    for document in self._corpusRepo.sampleClean(
                        corpusSampleSize,
                        languages,
                    )
                )
            vocabInfo = trainer.train(texts)
            self._tokenizerRepo.save(trainer.hfTokenizer, vocabInfo)
            job.progress = vocabInfo.toDict()
            job.status = JobStatus.COMPLETED
        except Exception as error:  # noqa: BLE001 - surface any failure to the job
            job.status = JobStatus.FAILED
            job.error = str(error)
        finally:
            job.finishedAt = datetime.now(UTC)
            self._jobService.save(job)

    def _runCorpusEncoding(
        self,
        jobId: str,
        tokenizerPath: Path,
        shardSizeTokens: int,
        languages: list[str] | None,
        source: CorpusSource,
    ) -> None:
        job = self._startJob(jobId)
        if job is None:
            return
        try:
            tokenizer = BPETokenizer(tokenizerPath)
            encoder = CorpusEncoder(
                tokenizer=tokenizer,
                corpusRepo=self._corpusRepo,
                shardSizeTokens=shardSizeTokens,
            )
            if source == "malagasy":
                documents = self._loadMalagasySource().iterDocuments()
            else:
                documents = self._corpusRepo.loadClean(languages)
            stats = encoder.encodeCorpus(documents)
            job.progress = stats.toDict()
            job.status = JobStatus.COMPLETED
        except Exception as error:  # noqa: BLE001 - surface any failure to the job
            job.status = JobStatus.FAILED
            job.error = str(error)
        finally:
            job.finishedAt = datetime.now(UTC)
            self._jobService.save(job)

    @staticmethod
    def _validateSource(source: str) -> None:
        if source not in ("corpus", "malagasy"):
            raise ValidationError(
                "Source de corpus invalide",
                details={"source": source},
            )

    def _loadMalagasySource(self) -> MalagasyCorpusSource:
        try:
            return MalagasyCorpusSource(self._malagasyCorpusPath)
        except FileNotFoundError as error:
            raise ValidationError(
                str(error),
                details={"path": str(self._malagasyCorpusPath)},
            ) from error

    def _startJob(self, jobId: str) -> Job | None:
        job = self._jobService.findById(jobId)
        if job is None:
            return None
        job.status = JobStatus.RUNNING
        job.startedAt = datetime.now(UTC)
        self._jobService.save(job)
        return job

    @staticmethod
    def _serializeConfig(config: TokenizerConfig) -> dict[str, Any]:
        return {
            "vocabSize": config.vocabSize,
            "minFrequency": config.minFrequency,
            "specialTokens": list(config.specialTokens),
            "byteFallback": config.byteFallback,
            "addPrefixSpace": config.addPrefixSpace,
            "trimWhitespace": config.trimWhitespace,
            "showProgress": config.showProgress,
            "numThreads": config.numThreads,
        }
