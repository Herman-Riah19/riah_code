"""Tests for chat/Alpaca SFT conversion, summaries and service output."""

from __future__ import annotations

from pathlib import Path

import pytest
from fakes import FakeTokenizerRepository

from apps.modules.model.repositories.sftDatasetRepository import SftDatasetRepository
from apps.modules.model.services.sftDatasetService import SftDatasetService
from apps.modules.model.tools.sftConverters import (
    convertAlpacaRecord,
    detectRecordFormat,
    loadNormalizedSftExamples,
    normalizeSftRecord,
    normalizeSftRecords,
)
from apps.modules.shared.kernel.exceptions import ValidationError


ALPACA_RECORDS: list[dict[str, object]] = [
    {
        "instruction": "Traduis en francais",
        "input": "hello",
        "output": "bonjour",
    },
    {
        "instruction": "Dis bonjour",
        "output": "Bonjour !",
    },
]


def _writeJsonl(path: Path, records: list[dict[str, object]]) -> Path:
    import json

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(record, ensure_ascii=False) for record in records) + "\n",
        encoding="utf-8",
    )
    return path


class TestSftConverters:
    """Detect and normalize chat/Alpaca records."""

    def test_detect_record_format(self) -> None:
        assert detectRecordFormat({"messages": []}) == "chat"
        assert detectRecordFormat({"instruction": "x", "output": "y"}) == "alpaca"
        assert detectRecordFormat({"prompt": "x"}) == "unknown"
        assert detectRecordFormat(["not", "a", "dict"]) == "unknown"

    def test_convert_alpaca_with_input_and_system_prompt(self) -> None:
        converted = convertAlpacaRecord(ALPACA_RECORDS[0], systemPrompt="Sois concis.")

        assert converted == {
            "messages": [
                {"role": "system", "content": "Sois concis."},
                {"role": "user", "content": "Traduis en francais\n\nhello"},
                {"role": "assistant", "content": "bonjour"},
            ]
        }

    def test_convert_alpaca_uses_record_system_when_no_override(self) -> None:
        record = {
            "system": "Reponds en malagasy.",
            "instruction": "Dis bonjour",
            "output": "Manao ahoana",
        }

        converted = convertAlpacaRecord(record)

        assert converted["messages"][0] == {
            "role": "system",
            "content": "Reponds en malagasy.",
        }
        assert converted["messages"][1] == {"role": "user", "content": "Dis bonjour"}

    @pytest.mark.parametrize(
        "record",
        [
            {"instruction": " ", "output": "ok"},
            {"instruction": "ok", "output": ""},
            {"instruction": "ok", "input": 3, "output": "ok"},
        ],
    )
    def test_convert_alpaca_rejects_invalid_records(self, record: dict[str, object]) -> None:
        with pytest.raises(ValueError):
            convertAlpacaRecord(record)

    def test_normalize_record_accepts_chat_and_rejects_unknown(self) -> None:
        chat = {
            "messages": [
                {"role": "user", "content": "Salut"},
                {"role": "assistant", "content": "Bonjour"},
            ]
        }

        assert normalizeSftRecord(chat) == chat["messages"]
        with pytest.raises(ValueError, match="format inconnu"):
            normalizeSftRecord({"prompt": "x", "completion": "y"})

    def test_normalize_records_detects_mixed_sources(self) -> None:
        records: list[dict[str, object]] = [
            ALPACA_RECORDS[0],
            {
                "messages": [
                    {"role": "user", "content": "Salut"},
                    {"role": "assistant", "content": "Bonjour"},
                ]
            },
        ]

        formatName, examples = normalizeSftRecords(records)

        assert formatName == "mixed"
        assert len(examples) == 2
        assert examples[0][-1]["content"] == "bonjour"
        assert examples[1][-1]["content"] == "Bonjour"

    def test_load_normalized_examples_reads_alpaca_file(self, tmp_path: Path) -> None:
        path = _writeJsonl(tmp_path / "alpaca.jsonl", ALPACA_RECORDS)

        formatName, examples = loadNormalizedSftExamples(path)

        assert formatName == "alpaca"
        assert len(examples) == 2
        assert examples[1][0] == {"role": "user", "content": "Dis bonjour"}
        assert examples[1][1] == {"role": "assistant", "content": "Bonjour !"}


class TestSftDatasetServiceConversion:
    """Conversion endpoint writes normalized files without touching sources."""

    def test_convert_alpaca_writes_converted_file_and_preserves_source(
        self, tmp_path: Path
    ) -> None:
        source = _writeJsonl(tmp_path / "Alpaca-Data.jsonl", ALPACA_RECORDS)
        sourceContent = source.read_text(encoding="utf-8")
        service = SftDatasetService(SftDatasetRepository(tmp_path))

        converted = service.convertDataset("Alpaca-Data", previewLimit=1)

        assert converted.format == "alpaca"
        assert converted.exampleCount == 2
        assert converted.wroteFile is True
        assert converted.convertedPath is not None
        assert converted.convertedPath.name == "alpaca-data.converted.jsonl"
        assert converted.convertedPath.is_file()
        assert converted.convertedPath != source.resolve()
        assert len(converted.preview) == 1
        assert converted.preview[0]["messages"][0]["role"] == "user"
        assert source.read_text(encoding="utf-8") == sourceContent

    def test_convert_chat_does_not_rewrite_source(self, tmp_path: Path) -> None:
        source = _writeJsonl(
            tmp_path / "chat.jsonl",
            [
                {
                    "messages": [
                        {"role": "user", "content": "Salut"},
                        {"role": "assistant", "content": "Bonjour"},
                    ]
                }
            ],
        )
        before = source.read_text(encoding="utf-8")
        service = SftDatasetService(SftDatasetRepository(tmp_path))

        converted = service.convertDataset("chat")

        assert converted.format == "chat"
        assert converted.wroteFile is False
        assert converted.convertedName == "chat.jsonl"
        assert source.read_text(encoding="utf-8") == before

    def test_list_datasets_enriches_summaries_with_tokenizer_stats(self, tmp_path: Path) -> None:
        _writeJsonl(tmp_path / "alpaca.jsonl", ALPACA_RECORDS)
        service = SftDatasetService(
            SftDatasetRepository(tmp_path),
            tokenizerRepo=FakeTokenizerRepository(),  # type: ignore[arg-type]
        )

        summaries = service.listDatasets()

        assert len(summaries) == 1
        summary = summaries[0]
        assert summary.format == "alpaca"
        assert summary.tokenizerCompatible is True
        assert summary.trainableTokenEstimate is not None
        assert summary.trainableTokenEstimate > 0

    def test_convert_rejects_missing_dataset(self, tmp_path: Path) -> None:
        service = SftDatasetService(SftDatasetRepository(tmp_path))

        with pytest.raises(Exception) as error:
            service.convertDataset("missing")

        assert "introuvable" in str(error.value).lower() or isinstance(error.value, ValidationError)
