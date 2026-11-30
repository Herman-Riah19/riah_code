from datetime import UTC, datetime
from pathlib import Path

from apps.modules.corpus.models.corpusModel import CleanDocument
from apps.modules.corpus.tools.markdownExporter import MarkdownExporter


def test_export_preserves_source_metadata(tmp_path: Path) -> None:
    document = CleanDocument(
        id="website-doc",
        source="website",
        language="fr",
        text="Contenu nettoye",
        qualityScore=0.9,
        tokenCount=2,
        cleanedAt=datetime.now(UTC),
        sourceId="web-123",
        sourceUrl="https://docs.example.org/guide/",
        metadata={"license": "CC-BY-4.0", "title": "Documentation"},
    )

    markdownPath = MarkdownExporter().exportDocument(document, tmp_path)
    exportedMarkdown = markdownPath.read_text(encoding="utf-8")

    assert 'metadata: {"license": "CC-BY-4.0", "title": "Documentation"}' in exportedMarkdown
