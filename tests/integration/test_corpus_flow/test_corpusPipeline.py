# tests/integration/test_corpus_flow/test_corpusPipeline.py
"""Corpus module through the HTTP API: pipeline, stats, datasets, sources."""

from __future__ import annotations

from email.message import Message
from pathlib import Path
from typing import Any

import pytest
from flask.testing import FlaskClient

from apps.modules.corpus.controllers import corpusController
from apps.modules.corpus.models.corpusModel import ScrapeResult
from apps.modules.corpus.tools.baseScraper import BaseScraper
from apps.modules.corpus.tools.webScraper import WebScraper, _FetchResponse
from apps.modules.shared.config import Settings

pytestmark = pytest.mark.integration

AUTH = {"Authorization": "Bearer dev-token"}


class ExplodingScraper(BaseScraper):
    """Scraper failing on purpose to exercise the job error path."""

    def scrape(self, corpusRepo: Any) -> ScrapeResult:
        """Always fail with a readable message."""
        raise RuntimeError("source indisponible")


def test_pipeline_runs_every_stage_and_reports_counts(
    corpusJob: dict[str, Any],
    tempSettings: Settings,
) -> None:
    progress = corpusJob["progress"]

    assert corpusJob["status"] == "completed"
    assert corpusJob["error"] is None
    assert progress["documentsScraped"] == 4
    assert progress["documentsCleaned"] == 4
    assert progress["documentsDeduplicated"] == 1
    assert progress["documentsExported"] == 3
    assert progress["shardsWritten"] == 1
    assert progress["totalTokens"] > 0


def test_pipeline_writes_shards_markdown_and_checkpoints(
    corpusJob: dict[str, Any],
    tempSettings: Settings,
) -> None:
    pipelineDir = tempSettings.corpusDir / "pipeline"
    checkpointDir = tempSettings.corpusDir / "checkpoints"
    markdownDir = tempSettings.corpusDir / "markdown" / "wikipedia" / "fr"

    assert (pipelineDir / "shard_000001.bin").is_file()
    assert (pipelineDir / "shard_000001.idx").is_file()
    assert len(list(markdownDir.glob("*.md"))) == 3
    assert {path.name for path in checkpointDir.glob("*.json")} == {
        "scrape.json",
        "dedup.json",
        "shard.json",
    }


def test_stats_aggregate_the_shard_index(
    client: FlaskClient,
    corpusJob: dict[str, Any],
) -> None:
    response = client.get("/api/corpus/stats", headers=AUTH)

    assert response.status_code == 200
    stats = response.get_json()
    assert stats["totalDocuments"] == 3
    assert stats["totalTokens"] == corpusJob["progress"]["totalTokens"]
    assert stats["totalSizeBytes"] > 0
    assert stats["languages"] == {"fr": 3}


def test_datasets_group_markdown_by_source(client: FlaskClient, corpusJob: dict[str, Any]) -> None:
    response = client.get("/api/corpus/datasets", headers=AUTH)

    assert response.status_code == 200
    datasets = response.get_json()["datasets"]
    assert len(datasets) == 1
    assert datasets[0]["source"] == "wikipedia"
    assert datasets[0]["languages"] == ["fr"]
    assert datasets[0]["documentCount"] == 3
    assert datasets[0]["totalSizeBytes"] > 0


def test_sources_describe_the_three_scrapers(client: FlaskClient) -> None:
    response = client.get("/api/corpus/sources", headers=AUTH)

    assert response.status_code == 200
    sources = {source["id"]: source for source in response.get_json()["sources"]}
    assert set(sources) == {"wikipedia", "bible", "valtorta"}
    assert sources["wikipedia"]["languages"] == ["fr", "en", "es", "de"]
    assert sources["bible"]["languages"] == ["fr", "en"]
    assert sources["valtorta"]["languages"] == ["fr"]


def test_pipeline_status_returns_the_owned_job(
    client: FlaskClient,
    corpusJob: dict[str, Any],
) -> None:
    response = client.get(f"/api/corpus/pipeline/{corpusJob['id']}/status", headers=AUTH)

    assert response.status_code == 200
    assert response.get_json()["id"] == corpusJob["id"]


def test_pipeline_can_be_resumed(client: FlaskClient, corpusJob: dict[str, Any]) -> None:
    response = client.post(
        f"/api/corpus/pipeline/{corpusJob['id']}/resume",
        headers=AUTH,
    )

    assert response.status_code == 200
    job = response.get_json()
    assert job["id"] == corpusJob["id"]
    assert job["status"] == "completed"
    assert job["finishedAt"] is not None


def test_pipeline_failure_is_captured_in_the_job(
    client: FlaskClient,
    monkeypatch: pytest.MonkeyPatch,
    tempSettings: Settings,
) -> None:
    def buildScrapers(cls: type[Any], config: Any) -> list[BaseScraper]:
        return [ExplodingScraper()]

    monkeypatch.setattr(
        corpusController.CorpusContainer,
        "buildScrapers",
        classmethod(buildScrapers),
    )

    response = client.post(
        "/api/corpus/pipeline/start",
        headers=AUTH,
        json={
            "sources": ["wikipedia"],
            "languages": ["fr"],
            "outputDir": str(tempSettings.corpusDir / "failing"),
            "shardSizeTokens": 1000,
        },
    )

    assert response.status_code == 202
    job = response.get_json()
    assert job["status"] == "failed"
    assert "source indisponible" in job["error"]


def test_pipeline_cleans_and_encodes_documents_from_configured_website(
    client: FlaskClient,
    monkeypatch: pytest.MonkeyPatch,
    tempSettings: Settings,
) -> None:
    def fakeFetch(
        scraper: WebScraper,
        url: str,
        allowedHosts: set[str],
    ) -> _FetchResponse:
        headers = Message()
        if url.endswith("/robots.txt"):
            headers["Content-Type"] = "text/plain"
            body = "User-agent: *\nAllow: /"
        else:
            headers["Content-Type"] = "text/html; charset=utf-8"
            body = (
                "<html lang='fr'><head><title>Documentation</title></head><body>"
                + " ".join(["Ceci est un texte public de documentation utile."] * 30)
                + "</body></html>"
            )
        return _FetchResponse(200, headers, body.encode("utf-8"), url)

    monkeypatch.setattr(WebScraper, "_fetchUrl", fakeFetch)
    monkeypatch.setattr(
        WebScraper,
        "_validatePublicDestination",
        staticmethod(lambda url, host: None),
    )
    monkeypatch.setattr(WebScraper, "_waitForHost", lambda scraper, host: None)

    response = client.post(
        "/api/corpus/pipeline/start",
        headers=AUTH,
        json={
            "sources": [],
            "websiteSources": [
                {
                    "name": "Documentation",
                    "urls": ["https://docs.example.org/guide/"],
                    "languages": ["fr"],
                    "license": "CC-BY-4.0",
                    "maxPages": 10,
                    "maxDepth": 1,
                }
            ],
            "languages": ["fr"],
            "outputDir": str(tempSettings.corpusDir / "website-pipeline"),
            "shardSizeTokens": 1000,
        },
    )

    assert response.status_code == 202
    job = response.get_json()
    assert job["status"] == "completed", job
    assert job["progress"]["documentsScraped"] == 1
    assert job["progress"]["documentsCleaned"] == 1
    assert job["progress"]["scrapeErrors"] == []

    cleanDocuments = list(corpusController.CorpusContainer.getCorpusRepository().loadClean())
    assert len(cleanDocuments) == 1
    assert cleanDocuments[0].source == "website"
    assert cleanDocuments[0].sourceId.startswith("web-")
    assert cleanDocuments[0].sourceUrl == "https://docs.example.org/guide/"
    assert cleanDocuments[0].metadata["license"] == "CC-BY-4.0"


@pytest.mark.parametrize(
    ("field", "path"),
    [
        ("outputDir", "../outside"),
        ("tokenizerPath", "../outside/tokenizer.json"),
    ],
)
def test_pipeline_rejects_paths_outside_configured_data_directories(
    client: FlaskClient,
    tempSettings: Settings,
    field: str,
    path: str,
) -> None:
    payload: dict[str, Any] = {
        "sources": ["wikipedia"],
        "outputDir": str(tempSettings.corpusDir / "pipeline"),
        "tokenizerPath": str(tempSettings.tokenizerDir / "tokenizer.json"),
    }
    payload[field] = path

    response = client.post(
        "/api/corpus/pipeline/start",
        headers=AUTH,
        json=payload,
    )

    assert response.status_code == 400
    error = response.get_json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert Path(error["details"]["path"]) == Path(path)


def test_resume_of_an_unknown_job_returns_404(client: FlaskClient) -> None:
    response = client.post("/api/corpus/pipeline/missing/resume", headers=AUTH)

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "RESOURCE_NOT_FOUND"


def test_corpus_artifacts_stay_inside_the_temporary_directory(
    corpusJob: dict[str, Any],
    tempSettings: Settings,
) -> None:
    shardPaths = list((tempSettings.corpusDir / "pipeline").glob("*.bin"))
    assert shardPaths
    assert all(Path(path).is_relative_to(tempSettings.corpusDir) for path in shardPaths)
