# apps/modules/corpus/models/corpusModel.py
"""Corpus Module - Domain Models"""

from __future__ import annotations

import hashlib
import ipaddress
import re
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, ValidationInfo, field_validator, model_validator

LANGUAGE_CODE_PATTERN = re.compile(r"[a-z]{2}")


@dataclass(frozen=True)
class RawDocument:
    """Immutable document exactly as scraped from a source."""

    id: str
    source: str
    sourceUrl: str
    language: str
    text: str
    metadata: dict[str, Any]
    scrapedAt: datetime
    contentHash: str = ""
    sourceId: str = ""

    def __post_init__(self) -> None:
        if not self.text or not self.text.strip():
            raise ValueError("RawDocument.text ne peut pas etre vide")
        if not self.contentHash:
            contentHash = hashlib.sha256(self.text.encode("utf-8")).hexdigest()
            object.__setattr__(self, "contentHash", contentHash)

    @classmethod
    def create(
        cls,
        source: str,
        url: str,
        language: str,
        text: str,
        metadata: dict[str, Any],
        sourceId: str = "",
    ) -> RawDocument:
        """Build a new document with a generated id, timestamp and content hash."""
        return cls(
            id=str(uuid.uuid4()),
            source=source,
            sourceUrl=url,
            language=language,
            text=text,
            metadata=metadata,
            scrapedAt=datetime.now(UTC),
            sourceId=sourceId,
        )

    def toDict(self) -> dict[str, Any]:
        """Serialize to a JSON-friendly dictionary."""
        return {
            "id": self.id,
            "source": self.source,
            "sourceId": self.sourceId,
            "sourceUrl": self.sourceUrl,
            "language": self.language,
            "text": self.text,
            "metadata": self.metadata,
            "scrapedAt": self.scrapedAt.isoformat(),
            "contentHash": self.contentHash,
        }

    @classmethod
    def fromDict(cls, data: dict[str, Any]) -> RawDocument:
        """Rebuild a document from its serialized form."""
        return cls(
            id=data["id"],
            source=data["source"],
            sourceUrl=data["sourceUrl"],
            language=data["language"],
            text=data["text"],
            metadata=data.get("metadata", {}),
            scrapedAt=datetime.fromisoformat(data["scrapedAt"]),
            contentHash=data.get("contentHash", ""),
            sourceId=data.get("sourceId", ""),
        )


@dataclass(frozen=True)
class CleanDocument:
    """Document after cleaning, normalization and quality scoring."""

    id: str
    source: str
    language: str
    text: str
    qualityScore: float
    tokenCount: int
    cleanedAt: datetime
    sourceId: str = ""
    sourceUrl: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def toDict(self) -> dict[str, Any]:
        """Serialize to a JSON-friendly dictionary."""
        return {
            "id": self.id,
            "source": self.source,
            "sourceId": self.sourceId,
            "sourceUrl": self.sourceUrl,
            "metadata": self.metadata,
            "language": self.language,
            "text": self.text,
            "qualityScore": self.qualityScore,
            "tokenCount": self.tokenCount,
            "cleanedAt": self.cleanedAt.isoformat(),
        }

    @classmethod
    def fromDict(cls, data: dict[str, Any]) -> CleanDocument:
        """Rebuild a document from its serialized form."""
        return cls(
            id=data["id"],
            source=data["source"],
            language=data["language"],
            text=data["text"],
            qualityScore=float(data["qualityScore"]),
            tokenCount=int(data["tokenCount"]),
            cleanedAt=datetime.fromisoformat(data["cleanedAt"]),
            sourceId=data.get("sourceId", ""),
            sourceUrl=data.get("sourceUrl", ""),
            metadata=data.get("metadata", {}),
        )


@dataclass(frozen=True)
class ShardInfo:
    """Metadata describing one binary token shard."""

    shardId: int
    filePath: Path
    indexPath: Path
    documentCount: int
    tokenCount: int
    languages: list[str]


@dataclass(frozen=True)
class CorpusStats:
    """Aggregated corpus statistics."""

    totalDocuments: int
    totalTokens: int
    totalSizeBytes: int
    languages: dict[str, int]


@dataclass(frozen=True)
class CorpusDatasetSummary:
    """One exported markdown corpus, grouped by source."""

    source: str
    languages: list[str]
    documentCount: int
    totalSizeBytes: int
    updatedAt: datetime
    path: str

    def toDict(self) -> dict[str, Any]:
        """Serialize for API responses."""
        return {
            "source": self.source,
            "languages": self.languages,
            "documentCount": self.documentCount,
            "totalSizeBytes": self.totalSizeBytes,
            "updatedAt": self.updatedAt.isoformat(),
            "path": self.path,
        }


@dataclass(frozen=True)
class ScrapeSourceDescription:
    """Scraping source exposed to the dashboard."""

    id: str
    label: str
    description: str
    languages: list[str]


@dataclass(frozen=True)
class PipelineConfig:
    """Runtime configuration for a full corpus pipeline run."""

    outputDir: Path
    shardSizeTokens: int = 100_000_000
    tokenizerPath: Path = Path("data/tokenizer/tokenizer.json")
    numWorkers: int = 4
    batchSize: int = 1000
    resumeFromStep: str | None = None
    sources: list[str] = field(default_factory=lambda: ["wikipedia"])
    languages: list[str] = field(default_factory=lambda: ["fr"])
    maxArticlesPerLang: int = 1000
    websiteSources: list[WebsiteSourceConfig] = field(default_factory=list)


class WebsiteSourceConfig(BaseModel):
    """Validated crawl settings for a set of public website URLs."""

    name: str = Field(default="Site web", min_length=1, max_length=100)
    urls: list[str] = Field(min_length=1, max_length=20)
    allowedDomains: list[str] = Field(default_factory=list, max_length=50)
    languages: list[str] = Field(default_factory=lambda: ["fr"], min_length=1)
    maxPages: int = Field(default=500, ge=1, le=5000)
    maxDepth: int = Field(default=3, ge=0, le=10)
    requestsPerSecond: float = Field(default=1.0, gt=0, le=2.0)
    includePatterns: list[str] = Field(default_factory=list, max_length=50)
    excludePatterns: list[str] = Field(default_factory=list, max_length=50)
    license: str | None = Field(default=None, max_length=500)

    @field_validator("urls")
    @classmethod
    def validateUrls(cls, urls: list[str]) -> list[str]:
        """Reject unsafe or malformed seed URLs before accepting a job."""
        normalizedUrls: list[str] = []
        for value in urls:
            url = value.strip()
            parsed = urlsplit(url)
            host = parsed.hostname
            if (
                parsed.scheme not in {"http", "https"}
                or not host
                or parsed.username is not None
                or parsed.password is not None
            ):
                raise ValueError(
                    "Chaque URL doit utiliser HTTP(S) et ne pas contenir d'identifiants"
                )
            try:
                port = parsed.port
            except ValueError as error:
                raise ValueError("Port d'URL invalide") from error
            expectedPort = 80 if parsed.scheme == "http" else 443
            if port not in {None, expectedPort}:
                raise ValueError("Seuls les ports HTTP et HTTPS standards sont autorises")
            normalizedHost = host.rstrip(".").lower()
            if normalizedHost == "localhost" or normalizedHost.endswith(
                (".localhost", ".local", ".internal", ".test")
            ):
                raise ValueError("Les destinations locales ou privees ne sont pas autorisees")
            try:
                address = ipaddress.ip_address(normalizedHost)
            except ValueError:
                address = None
            if address is not None and not address.is_global:
                raise ValueError("Les destinations locales ou privees ne sont pas autorisees")
            normalizedUrls.append(url)
        if len(set(normalizedUrls)) != len(normalizedUrls):
            raise ValueError("Les URL de depart doivent etre uniques")
        return normalizedUrls

    @field_validator("allowedDomains")
    @classmethod
    def validateAllowedDomains(cls, domains: list[str]) -> list[str]:
        normalizedDomains: list[str] = []
        for value in domains:
            domain = value.strip().rstrip(".").lower()
            if not domain or "/" in domain or ":" in domain or "@" in domain:
                raise ValueError("Chaque domaine autorise doit etre un nom d'hote simple")
            try:
                address = ipaddress.ip_address(domain)
            except ValueError:
                try:
                    domain = domain.encode("idna").decode("ascii")
                except UnicodeError as error:
                    raise ValueError("Nom de domaine invalide") from error
                if domain == "localhost" or domain.endswith(
                    (".localhost", ".local", ".internal", ".test")
                ):
                    raise ValueError("Les domaines locaux ou prives ne sont pas autorises")
            else:
                if not address.is_global:
                    raise ValueError("Les domaines locaux ou prives ne sont pas autorises")
                domain = str(address)
            normalizedDomains.append(domain)
        if len(set(normalizedDomains)) != len(normalizedDomains):
            raise ValueError("Les domaines autorises doivent etre uniques")
        return normalizedDomains

    @field_validator("languages")
    @classmethod
    def validateLanguages(cls, languages: list[str]) -> list[str]:
        if any(not LANGUAGE_CODE_PATTERN.fullmatch(language) for language in languages):
            raise ValueError("Les langues doivent utiliser un code ISO 639-1 en minuscules")
        return languages

    @model_validator(mode="after")
    def validateSeedHosts(self) -> WebsiteSourceConfig:
        if not self.allowedDomains:
            return self
        allowedDomains = set(self.allowedDomains)
        for url in self.urls:
            host = urlsplit(url).hostname
            if not host:
                raise ValueError("URL sans nom d'hote")
            normalizedHost = host.rstrip(".").encode("idna").decode("ascii").lower()
            if not any(
                normalizedHost == domain or normalizedHost.endswith(f".{domain}")
                for domain in allowedDomains
            ):
                raise ValueError("Chaque URL de depart doit appartenir a un domaine autorise")
        return self


@dataclass(frozen=True)
class WikiScraperConfig:
    """Wikipedia scraping options."""

    languages: list[str] = field(default_factory=lambda: ["fr", "en"])
    maxArticlesPerLang: int = 100_000
    useDump: bool = True
    dumpDate: str = "latest"
    dumpPath: Path | None = None
    minArticleLength: int = 500


@dataclass(frozen=True)
class BibleScraperConfig:
    """Bible scraping options."""

    source: str = "bible"
    languages: list[str] = field(default_factory=lambda: ["fr", "en"])
    translationsPerLang: dict[str, str] = field(
        default_factory=lambda: {"fr": "crampon", "en": "kjv"}
    )
    minArticleLength: int = 100


@dataclass(frozen=True)
class HtmlCleanerConfig:
    """HTML cleaning options."""

    removeTags: list[str] = field(
        default_factory=lambda: [
            "script",
            "style",
            "nav",
            "footer",
            "header",
            "aside",
            "form",
            "button",
            "input",
        ]
    )
    keepLinks: bool = False
    preserveCode: bool = True


@dataclass(frozen=True)
class TextNormalizerConfig:
    """Text normalization options."""

    unicodeForm: Literal["NFC", "NFD", "NFKC", "NFKD"] = "NFC"
    fixMojibake: bool = True
    collapseWhitespace: bool = True
    removeControlChars: bool = True
    minLineLength: int = 10


@dataclass(frozen=True)
class QualityFilterConfig:
    """Quality thresholds for corpus filtering."""

    minCharLength: int = 100
    maxCharLength: int = 1_000_000
    minWordCount: int = 20
    maxSymbolRatio: float = 0.3
    maxRepetitionRatio: float = 0.15
    targetLanguages: list[str] = field(default_factory=lambda: ["fr", "en"])


@dataclass(frozen=True)
class DeduplicatorConfig:
    """Exact and near-duplicate detection options."""

    exactDedup: bool = True
    minhashDedup: bool = True
    minhashNumPerm: int = 128
    minhashThreshold: float = 0.7
    ngramSize: int = 5
    batchSize: int = 100_000


@dataclass(frozen=True)
class ScrapeResult:
    """Outcome of one scraper run."""

    documentsScraped: int = 0
    documentsSaved: int = 0
    errors: list[str] = field(default_factory=list)
    durationSeconds: float = 0.0
    urlsVisited: int = 0
    documentsSkipped: int = 0


@dataclass(frozen=True)
class PipelineResult:
    """Outcome of one full pipeline run."""

    documentsScraped: int
    documentsCleaned: int
    documentsFiltered: int
    documentsDeduplicated: int
    shardsWritten: int
    totalTokens: int
    durationSeconds: float
    documentsExported: int = 0
    scrapeErrors: list[str] = field(default_factory=list)


class PipelineStartRequest(BaseModel):
    """HTTP payload used to start a corpus pipeline."""

    outputDir: str = "data/corpus"
    shardSizeTokens: int = Field(default=100_000_000, ge=1_000)
    tokenizerPath: str = "data/tokenizer/tokenizer.json"
    numWorkers: int = Field(default=4, ge=1, le=64)
    batchSize: int = Field(default=1000, ge=1)
    resumeFromStep: str | None = None
    websiteSources: list[WebsiteSourceConfig] = Field(default_factory=list, max_length=20)
    sources: list[str] = Field(default_factory=lambda: ["wikipedia"])
    languages: list[str] = Field(default_factory=lambda: ["fr"], min_length=1)
    maxArticlesPerLang: int = Field(default=1000, ge=1, le=1_000_000)

    @model_validator(mode="before")
    @classmethod
    def defaultSourcesForWebsiteOnly(cls, data: Any) -> Any:
        if isinstance(data, dict) and "websiteSources" in data and "sources" not in data:
            return {**data, "sources": []}
        return data

    @field_validator("sources")
    @classmethod
    def requireAtLeastOneSource(
        cls,
        sources: list[str],
        info: ValidationInfo,
    ) -> list[str]:
        if not sources and not info.data.get("websiteSources"):
            raise ValueError("Selectionnez une source predefinie ou ajoutez une URL de site")
        return sources

    @field_validator("languages")
    @classmethod
    def validateLanguages(cls, languages: list[str]) -> list[str]:
        if any(not LANGUAGE_CODE_PATTERN.fullmatch(language) for language in languages):
            raise ValueError("Les langues doivent utiliser un code ISO 639-1 en minuscules")
        return languages

    def toPipelineConfig(self) -> PipelineConfig:
        """Convert the validated request into a domain configuration."""
        return PipelineConfig(
            outputDir=Path(self.outputDir),
            shardSizeTokens=self.shardSizeTokens,
            tokenizerPath=Path(self.tokenizerPath),
            numWorkers=self.numWorkers,
            batchSize=self.batchSize,
            resumeFromStep=self.resumeFromStep,
            sources=self.sources,
            languages=self.languages,
            maxArticlesPerLang=self.maxArticlesPerLang,
            websiteSources=self.websiteSources,
        )
