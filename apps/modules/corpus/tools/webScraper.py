"""Bounded crawler for public, static HTML websites."""

from __future__ import annotations

import fnmatch
import hashlib
import ipaddress
import socket
import ssl
import threading
import time
import urllib.parse
from collections import deque
from dataclasses import dataclass
from email.message import Message
from html.parser import HTMLParser
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from urllib.robotparser import RobotFileParser

from ...shared.kernel.exceptions import RiahAppError
from ..models.corpusModel import RawDocument, ScrapeResult, WebsiteSourceConfig
from ..repositories.corpusRepository import CorpusRepository
from .baseScraper import BaseScraper

USER_AGENT = "RiahCodeCorpusBot/1.0"
REQUEST_TIMEOUT_SECONDS = 15
MAX_RESPONSE_BYTES = 10_000_000
MAX_REDIRECTS = 5
SAVE_BATCH_SIZE = 50
REDIRECT_STATUS_CODES = {301, 302, 303, 307, 308}
HTML_CONTENT_TYPES = {"text/html", "application/xhtml+xml"}
DENY_ALL_ROBOTS = ["User-agent: *", "Disallow: /"]
HOST_NEXT_REQUEST_AT: dict[str, float] = {}
HOST_RATE_LOCK = threading.Lock()


class _PinnedHTTPConnection(HTTPConnection):
    """Connect to a previously validated IP while retaining the HTTP host."""

    def __init__(self, host: str, port: int, address: str) -> None:
        super().__init__(host=host, port=port, timeout=REQUEST_TIMEOUT_SECONDS)
        self._address = address

    def connect(self) -> None:
        self.sock = socket.create_connection(
            (self._address, self.port),
            self.timeout,
        )


class _PinnedHTTPSConnection(HTTPSConnection):
    """Connect to a validated IP and keep certificate checks bound to the host."""

    def __init__(self, host: str, port: int, address: str) -> None:
        self._sslContext = ssl.create_default_context()
        super().__init__(
            host=host,
            port=port,
            timeout=REQUEST_TIMEOUT_SECONDS,
            context=self._sslContext,
        )
        self._address = address

    def connect(self) -> None:
        self.sock = socket.create_connection(
            (self._address, self.port),
            self.timeout,
        )
        self.sock = self._sslContext.wrap_socket(self.sock, server_hostname=self.host)


class _PageMetadataParser(HTMLParser):
    """Extract page title, declared language and crawlable links."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.titleParts: list[str] = []
        self.links: list[str] = []
        self.language: str | None = None
        self._insideTitle = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "title":
            self._insideTitle = True
        elif tag == "html":
            self.language = attributes.get("lang")
        elif tag == "a":
            href = attributes.get("href")
            if href:
                self.links.append(href)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._insideTitle = False

    def handle_data(self, data: str) -> None:
        if self._insideTitle:
            self.titleParts.append(data)


@dataclass(frozen=True)
class _FetchResponse:
    status: int
    headers: Message
    body: bytes
    url: str


class WebScraper(BaseScraper):
    """Crawl a bounded set of public HTML pages without crossing seed hosts."""

    def __init__(self, config: WebsiteSourceConfig) -> None:
        self._config = config
        self._robots: dict[str, RobotFileParser] = {}

    def scrape(self, corpusRepo: CorpusRepository) -> ScrapeResult:
        startedAt = time.monotonic()
        errors: list[str] = []
        saved = 0
        scraped = 0
        skipped = 0
        urlsVisited = 0
        seedUrls = [self._normalizeUrl(url) for url in self._config.urls]
        seedHosts = {self._hostForUrl(url) for url in seedUrls}
        allowedHosts = set(self._config.allowedDomains) or seedHosts
        queued: deque[tuple[str, int]] = deque((url, 0) for url in seedUrls)
        queuedUrls = set(seedUrls)
        visitedUrls: set[str] = set()
        batch: list[RawDocument] = []

        while queued and urlsVisited < self._config.maxPages:
            currentUrl, depth = queued.popleft()
            if currentUrl in visitedUrls:
                continue
            visitedUrls.add(currentUrl)
            urlsVisited += 1

            if not self._matchesPatterns(currentUrl):
                skipped += 1
                continue
            if not self._allowedByRobots(currentUrl, allowedHosts, errors):
                skipped += 1
                continue

            try:
                response = self._fetchUrl(currentUrl, allowedHosts)
            except RiahAppError as error:
                errors.append(str(error))
                skipped += 1
                continue

            if response.url != currentUrl and not self._allowedByRobots(
                response.url,
                allowedHosts,
                errors,
            ):
                skipped += 1
                continue

            if response.status < 200 or response.status >= 300:
                errors.append(f"HTTP {response.status} pour {currentUrl}")
                skipped += 1
                continue

            contentType = response.headers.get("Content-Type", "").split(";", maxsplit=1)[0].strip()
            if contentType.lower() not in HTML_CONTENT_TYPES:
                skipped += 1
                continue

            charset = response.headers.get_content_charset() or "utf-8"
            try:
                html = response.body.decode(charset, errors="replace")
            except LookupError:
                html = response.body.decode("utf-8", errors="replace")

            parser = _PageMetadataParser()
            parser.feed(html)
            parser.close()
            pageHost = self._hostForUrl(response.url)
            language = self._pageLanguage(parser.language)
            batch.append(
                RawDocument.create(
                    source="website",
                    sourceId=self._sourceIdForHost(pageHost),
                    url=response.url,
                    language=language,
                    text=html,
                    metadata={
                        "title": "".join(parser.titleParts).strip(),
                        "sourceName": self._config.name,
                        "contentType": contentType,
                        "license": self._config.license,
                    },
                )
            )
            scraped += 1

            if len(batch) >= SAVE_BATCH_SIZE:
                saved += corpusRepo.saveRaw(batch)
                batch = []

            if depth < self._config.maxDepth:
                for href in parser.links:
                    try:
                        nextUrl = self._normalizeUrl(urllib.parse.urljoin(response.url, href))
                    except RiahAppError:
                        continue
                    if nextUrl in queuedUrls or nextUrl in visitedUrls:
                        continue
                    try:
                        nextHost = self._hostForUrl(nextUrl)
                    except RiahAppError:
                        continue
                    if not self._isHostAllowed(nextHost, allowedHosts):
                        continue
                    if self._matchesPatterns(nextUrl):
                        queued.append((nextUrl, depth + 1))
                        queuedUrls.add(nextUrl)

        if batch:
            saved += corpusRepo.saveRaw(batch)

        return ScrapeResult(
            documentsScraped=scraped,
            documentsSaved=saved,
            errors=errors,
            durationSeconds=time.monotonic() - startedAt,
            urlsVisited=urlsVisited,
            documentsSkipped=skipped,
        )

    def _allowedByRobots(
        self,
        url: str,
        allowedHosts: set[str],
        errors: list[str],
    ) -> bool:
        parsed = urllib.parse.urlsplit(url)
        origin = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))
        parser = self._robots.get(origin)
        if parser is None:
            robotsUrl = urllib.parse.urljoin(f"{origin}/", "robots.txt")
            try:
                response = self._fetchUrl(robotsUrl, allowedHosts)
            except RiahAppError as error:
                errors.append(f"robots.txt indisponible pour {origin}: {error}")
                parser = RobotFileParser(robotsUrl)
                parser.parse(DENY_ALL_ROBOTS.copy())
            else:
                parser = RobotFileParser(robotsUrl)
                if response.status == 404:
                    parser.parse(("User-agent: *", "Allow: /"))
                elif 200 <= response.status < 300:
                    parser.parse(response.body.decode("utf-8", errors="replace").splitlines())
                else:
                    errors.append(f"robots.txt HTTP {response.status} pour {origin}")
                    parser.parse(DENY_ALL_ROBOTS.copy())
            self._robots[origin] = parser
        return parser.can_fetch(USER_AGENT, url)

    def _fetchUrl(self, url: str, allowedHosts: set[str]) -> _FetchResponse:
        currentUrl = url
        for redirectCount in range(MAX_REDIRECTS + 1):
            host = self._validateTarget(currentUrl, allowedHosts)
            addresses = self._validatePublicDestination(currentUrl, host)
            self._waitForHost(host)
            parsed = urllib.parse.urlsplit(currentUrl)
            port = parsed.port or (80 if parsed.scheme == "http" else 443)
            connectionType = (
                _PinnedHTTPSConnection if parsed.scheme == "https" else _PinnedHTTPConnection
            )
            connection = connectionType(host, port, addresses[0])
            try:
                path = urllib.parse.urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
                connection.putrequest("GET", path, skip_host=True, skip_accept_encoding=True)
                connection.putheader("Host", parsed.netloc)
                connection.putheader("User-Agent", USER_AGENT)
                connection.putheader("Accept", "text/html, application/xhtml+xml, text/plain;q=0.8")
                connection.putheader("Connection", "close")
                connection.endheaders()
                response = connection.getresponse()
                status = response.status
                headers = response.headers
                body = response.read(MAX_RESPONSE_BYTES + 1)
            except (HTTPException, TimeoutError, OSError) as error:
                raise RiahAppError(
                    f"Requete HTTP echouee pour {currentUrl}",
                    details={"reason": str(error)},
                ) from error
            finally:
                connection.close()

            if len(body) > MAX_RESPONSE_BYTES:
                raise RiahAppError(
                    f"Reponse trop volumineuse pour {currentUrl}",
                    details={"maxResponseBytes": MAX_RESPONSE_BYTES},
                )
            if status not in REDIRECT_STATUS_CODES:
                return _FetchResponse(status, headers, body, currentUrl)
            location = headers.get("Location")
            if not location:
                raise RiahAppError(f"Redirection sans destination pour {currentUrl}")
            if redirectCount == MAX_REDIRECTS:
                raise RiahAppError(f"Trop de redirections pour {url}")
            currentUrl = self._normalizeUrl(urllib.parse.urljoin(currentUrl, location))

        raise RiahAppError(f"Trop de redirections pour {url}")

    def _validateTarget(self, url: str, allowedHosts: set[str]) -> str:
        try:
            parsed = urllib.parse.urlsplit(url)
            host = parsed.hostname
            port = parsed.port
        except ValueError as error:
            raise RiahAppError("URL invalide", details={"url": url}) from error
        if (
            parsed.scheme not in {"http", "https"}
            or not host
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise RiahAppError("Seules les URL HTTP(S) publiques sont autorisees")
        expectedPort = 80 if parsed.scheme == "http" else 443
        if port not in {None, expectedPort}:
            raise RiahAppError("Seuls les ports HTTP et HTTPS standards sont autorises")
        normalizedHost = self._normalizeHost(host)
        if not self._isHostAllowed(normalizedHost, allowedHosts):
            raise RiahAppError(
                "La redirection ou le lien sort du perimetre des domaines autorises",
                details={"host": normalizedHost},
            )
        return normalizedHost

    @staticmethod
    def _validatePublicDestination(url: str, host: str) -> list[str]:
        parsed = urllib.parse.urlsplit(url)
        port = parsed.port or (80 if parsed.scheme == "http" else 443)
        try:
            address = ipaddress.ip_address(host)
            addresses = [address]
        except ValueError:
            try:
                addresses = [
                    ipaddress.ip_address(result[4][0])
                    for result in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
                ]
            except (OSError, ValueError) as error:
                raise RiahAppError(
                    f"Impossible de resoudre la destination {host}",
                    details={"reason": str(error)},
                ) from error
        if not addresses or any(not address.is_global for address in addresses):
            raise RiahAppError("Les destinations locales ou privees ne sont pas autorisees")
        return [address.compressed for address in addresses]

    def _waitForHost(self, host: str) -> None:
        interval = 1 / self._config.requestsPerSecond
        now = time.monotonic()
        with HOST_RATE_LOCK:
            if len(HOST_NEXT_REQUEST_AT) > 1000:
                expiredHosts = [
                    knownHost
                    for knownHost, nextRequestAt in HOST_NEXT_REQUEST_AT.items()
                    if nextRequestAt <= now
                ]
                for knownHost in expiredHosts:
                    del HOST_NEXT_REQUEST_AT[knownHost]
            requestAt = max(now, HOST_NEXT_REQUEST_AT.get(host, now))
            HOST_NEXT_REQUEST_AT[host] = requestAt + interval
        waitSeconds = requestAt - now
        if waitSeconds > 0:
            time.sleep(waitSeconds)

    def _matchesPatterns(self, url: str) -> bool:
        path = urllib.parse.urlsplit(url).path
        if any(fnmatch.fnmatchcase(path, pattern) for pattern in self._config.excludePatterns):
            return False
        return not self._config.includePatterns or any(
            fnmatch.fnmatchcase(path, pattern) for pattern in self._config.includePatterns
        )

    def _pageLanguage(self, declaredLanguage: str | None) -> str:
        if declaredLanguage:
            language = declaredLanguage.split("-", maxsplit=1)[0].lower()
            if len(language) == 2 and language.isalpha():
                return language
        return self._config.languages[0]

    def _isHostAllowed(self, host: str, allowedHosts: set[str]) -> bool:
        if not self._config.allowedDomains:
            return host in allowedHosts
        return any(host == domain or host.endswith(f".{domain}") for domain in allowedHosts)

    @staticmethod
    def _sourceIdForHost(host: str) -> str:
        return f"web-{hashlib.sha256(host.encode('utf-8')).hexdigest()[:12]}"

    @staticmethod
    def _normalizeHost(host: str) -> str:
        try:
            return str(ipaddress.ip_address(host))
        except ValueError:
            try:
                return host.encode("idna").decode("ascii").rstrip(".").lower()
            except UnicodeError as error:
                raise RiahAppError("Nom d'hote invalide") from error

    @classmethod
    def _hostForUrl(cls, url: str) -> str:
        try:
            host = urllib.parse.urlsplit(url).hostname
        except ValueError as error:
            raise RiahAppError("URL invalide", details={"url": url}) from error
        if not host:
            raise RiahAppError("URL sans nom d'hote", details={"url": url})
        normalizedHost = cls._normalizeHost(host)
        if normalizedHost == "localhost" or normalizedHost.endswith(
            (".localhost", ".local", ".internal", ".test")
        ):
            raise RiahAppError("Les destinations locales ou privees ne sont pas autorisees")
        return normalizedHost

    @classmethod
    def _normalizeUrl(cls, url: str) -> str:
        try:
            parsed = urllib.parse.urlsplit(url.strip())
            host = parsed.hostname
            port = parsed.port
        except ValueError as error:
            raise RiahAppError("URL invalide", details={"url": url}) from error
        if (
            parsed.scheme.lower() not in {"http", "https"}
            or not host
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise RiahAppError("Seules les URL HTTP(S) publiques sont autorisees")
        expectedPort = 80 if parsed.scheme.lower() == "http" else 443
        if port not in {None, expectedPort}:
            raise RiahAppError("Seuls les ports HTTP et HTTPS standards sont autorises")
        normalizedHost = cls._normalizeHost(host)
        netloc = f"[{normalizedHost}]" if ":" in normalizedHost else normalizedHost
        if port is not None:
            netloc = f"{netloc}:{port}"
        return urllib.parse.urlunsplit(
            (parsed.scheme.lower(), netloc, parsed.path or "/", parsed.query, "")
        )
