"""Tests for bounded, source-scoped website crawling."""

from __future__ import annotations

import socket
import threading
from email.message import Message
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import MagicMock

import pytest

from apps.modules.corpus.models.corpusModel import WebsiteSourceConfig
from apps.modules.corpus.repositories.corpusRepository import CorpusRepository
from apps.modules.corpus.tools.webScraper import WebScraper, _FetchResponse
from apps.modules.shared.kernel.exceptions import RiahAppError


def _response(url: str, contentType: str, body: str, status: int = 200) -> _FetchResponse:
    headers = Message()
    headers["Content-Type"] = contentType
    return _FetchResponse(status, headers, body.encode("utf-8"), url)


def test_crawl_stays_on_seed_host_and_obeys_robots_rules(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = WebsiteSourceConfig(
        name="Documentation",
        urls=["https://docs.example.org/guide/"],
        maxPages=10,
        maxDepth=2,
        requestsPerSecond=2,
    )
    scraper = WebScraper(config)
    repo = MagicMock(spec=CorpusRepository)
    repo.saveRaw.side_effect = lambda documents: len(documents)
    pages = {
        "https://docs.example.org/robots.txt": _response(
            "https://docs.example.org/robots.txt",
            "text/plain",
            "User-agent: *\nDisallow: /private",
        ),
        "https://docs.example.org/guide/": _response(
            "https://docs.example.org/guide/",
            "text/html",
            (
                '<html lang="fr"><title>Guide</title><body>Texte principal'
                '<a href="/about">About</a><a href="/private">Private</a>'
                '<a href="https://outside.example.org/page">Outside</a></body></html>'
            ),
        ),
        "https://docs.example.org/about": _response(
            "https://docs.example.org/about",
            "text/html",
            "<html lang='fr'><title>About</title><body>About page</body></html>",
        ),
    }

    def fakeFetch(url: str, allowedHosts: set[str]) -> _FetchResponse:
        assert allowedHosts == {"docs.example.org"}
        return pages[url]

    monkeypatch.setattr(scraper, "_fetchUrl", fakeFetch)
    monkeypatch.setattr(scraper, "_waitForHost", lambda host: None)

    result = scraper.scrape(repo)

    savedDocuments = [document for call in repo.saveRaw.call_args_list for document in call.args[0]]
    assert result.documentsScraped == 2
    assert result.documentsSaved == 2
    assert result.documentsSkipped == 1
    assert result.errors == []
    assert {document.sourceUrl for document in savedDocuments} == {
        "https://docs.example.org/guide/",
        "https://docs.example.org/about",
    }
    assert all(document.sourceId.startswith("web-") for document in savedDocuments)
    assert savedDocuments[0].metadata["sourceName"] == "Documentation"


def test_crawl_rejects_redirects_outside_the_configured_host() -> None:
    scraper = WebScraper(WebsiteSourceConfig(urls=["https://docs.example.org/"]))

    with pytest.raises(RiahAppError, match="perimetre"):
        scraper._validateTarget(
            "https://outside.example.org/page",
            {"docs.example.org"},
        )


def test_public_destination_check_rejects_private_ip_addresses() -> None:
    with pytest.raises(RiahAppError, match="locales ou privees"):
        WebScraper._validatePublicDestination(
            "http://127.0.0.1/",
            "127.0.0.1",
        )


def test_fetch_pins_the_validated_ip_and_revalidates_redirects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class RedirectHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == "/start":
                self.send_response(302)
                self.send_header("Location", "/final")
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<html>local test response</html>")

        def log_message(self, format: str, *args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), RedirectHandler)
    serverThread = threading.Thread(target=server.serve_forever, daemon=True)
    serverThread.start()
    realCreateConnection = socket.create_connection
    scraper = WebScraper(WebsiteSourceConfig(urls=["http://docs.example.org/"]))
    monkeypatch.setattr(
        scraper,
        "_validatePublicDestination",
        lambda url, host: ["127.0.0.1"],
    )
    monkeypatch.setattr(scraper, "_waitForHost", lambda host: None)
    monkeypatch.setattr(
        socket,
        "create_connection",
        lambda address, timeout=None, source_address=None: realCreateConnection(
            ("127.0.0.1", server.server_port),
            timeout,
            source_address,
        ),
    )

    try:
        response = scraper._fetchUrl(
            "http://docs.example.org/start",
            {"docs.example.org"},
        )
    finally:
        server.shutdown()
        server.server_close()
        serverThread.join(timeout=2)

    assert response.status == 200
    assert response.url == "http://docs.example.org/final"
    assert b"local test response" in response.body
