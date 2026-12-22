"""Tests for the local Malagasy JSONL/JSON corpus reader."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from apps.modules.corpus.tools.malagasyCorpus import MalagasyCorpusSource


def _writeJsonl(path: Path, records: list[dict[str, object]]) -> Path:
    path.write_text(
        "\n".join(json.dumps(record, ensure_ascii=False) for record in records) + "\n",
        encoding="utf-8",
    )
    return path


def test_iter_texts_prepends_title_to_content(tmp_path: Path) -> None:
    path = _writeJsonl(
        tmp_path / "data.jsonl",
        [
            {"title": "Lohateny", "content": "Votoatiny malagasy."},
            {"title": "Faharoa", "author": "Mpanoratra", "content": "Lahatsoratra faharoa."},
        ],
    )
    source = MalagasyCorpusSource(path)

    texts = list(source.iterTexts())

    assert texts == [
        "Lohateny\n\nVotoatiny malagasy.",
        "Faharoa\n\nLahatsoratra faharoa.",
    ]


def test_iter_texts_honors_limit_and_skips_empty_content(tmp_path: Path) -> None:
    path = _writeJsonl(
        tmp_path / "data.jsonl",
        [
            {"title": "Vide", "content": "   "},
            {"title": "Un", "content": "Texte un."},
            {"title": "Deux", "content": "Texte deux."},
        ],
    )
    source = MalagasyCorpusSource(path)

    assert list(source.iterTexts(limit=2)) == ["Un\n\nTexte un.", "Deux\n\nTexte deux."]


def test_iter_texts_accepts_json_array_and_text_fields(tmp_path: Path) -> None:
    path = tmp_path / "data.json"
    path.write_text(
        json.dumps(
            [
                {"text": "Premier"},
                {"data": "Deuxieme"},
                {"messages": [{"role": "user", "content": "Bonjour"}]},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    assert list(MalagasyCorpusSource(path).iterTexts()) == ["Premier", "Deuxieme", "Bonjour"]


def test_iter_documents_uses_malagasy_language_and_metadata(tmp_path: Path) -> None:
    path = _writeJsonl(
        tmp_path / "data.jsonl",
        [
            {
                "url": "https://example.mg/article",
                "title": "Lohateny",
                "author": "Mpanoratra",
                "date": "2026-01-01",
                "content": "Votoatiny.",
            }
        ],
    )

    documents = list(MalagasyCorpusSource(path).iterDocuments())

    assert len(documents) == 1
    document = documents[0]
    assert document.language == "mg"
    assert document.source == "malagasy"
    assert document.sourceUrl == "https://example.mg/article"
    assert document.text == "Lohateny\n\nVotoatiny."
    assert document.metadata["title"] == "Lohateny"
    assert document.metadata["author"] == "Mpanoratra"
    assert document.tokenCount == len(document.text.split())


def test_invalid_jsonl_line_raises(tmp_path: Path) -> None:
    path = tmp_path / "data.jsonl"
    path.write_text('{"title": "ok", "content": "x"}\nnot-json\n', encoding="utf-8")

    with pytest.raises(ValueError, match="ligne 2"):
        list(MalagasyCorpusSource(path).iterTexts())


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        MalagasyCorpusSource(tmp_path / "missing.jsonl")
