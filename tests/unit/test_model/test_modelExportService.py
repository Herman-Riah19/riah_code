"""Tests for Hugging Face export, listing and GPT-2 import service."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import torch
from pydantic import ValidationError as PydanticValidationError
from tinyModel import tinyModelConfig

from apps.modules.model.ml.modelRunner import ModelRunner
from apps.modules.model.models.evaluationModel import (
    ModelExportRequest,
    ModelImportRequest,
)
from apps.modules.model.models.modelConfig import ModelConfig
from apps.modules.model.models.trainingModel import Checkpoint
from apps.modules.model.repositories.checkpointRepository import CheckpointRepository
from apps.modules.model.services.modelExportService import (
    EXPORT_METADATA_FILE_NAME,
    ModelExportService,
    slugify,
)
from apps.modules.model.tools.hfCheckpointConverter import (
    buildHfConfig,
    convertRiahStateToHf,
)
from apps.modules.shared.kernel.exceptions import ValidationError


class FakeTokenizerPathRepository:
    """Expose only the tokenizer path used by the export service."""

    def __init__(self, tokenizerPath: Path) -> None:
        self.tokenizerPath = tokenizerPath


def gpt2Config(**overrides: object) -> ModelConfig:
    """Return a tiny GPT-2 compatible Riah config."""
    defaults: dict[str, object] = {
        "useRoPE": False,
        "normType": "layernorm",
        "activation": "gelu",
        "useBias": True,
        "tieEmbeddings": True,
    }
    defaults.update(overrides)
    return tinyModelConfig(**defaults)


def buildRunner(config: ModelConfig) -> ModelRunner:
    """Build a deterministic CPU runner with non-trivial weights."""
    runner = ModelRunner(config, device=torch.device("cpu"))
    generator = torch.Generator().manual_seed(7)
    with torch.no_grad():
        for parameter in runner.model.parameters():
            parameter.copy_(torch.randn(parameter.shape, generator=generator) * 0.05)
    return runner


def writeTokenizer(tmp_path: Path) -> Path:
    """Write a minimal tokenizer fixture."""
    path = tmp_path / "tokenizer.json"
    path.write_text('{"version": "1.0"}\n', encoding="utf-8")
    return path


def saveCheckpoint(
    tmp_path: Path,
    repository: CheckpointRepository,
    checkpointId: str,
    *,
    config: ModelConfig | None = None,
) -> Checkpoint:
    """Create and persist a checkpoint with compatible weights."""
    resolvedConfig = config or gpt2Config()
    runner = buildRunner(resolvedConfig)
    path = tmp_path / "runs" / f"{slugify(checkpointId)}.pt"
    runner.saveCheckpoint(path, step=3, epoch=1)
    checkpoint = Checkpoint(
        id=checkpointId,
        path=path,
        step=3,
        epoch=1,
        loss=2.5,
        valLoss=2.25,
        modelConfig=resolvedConfig,
        createdAt=datetime.now(UTC),
        isBest=True,
        modelName="tiny-gpt2",
    )
    return repository.save(checkpoint)


@pytest.fixture
def exportEnv(tmp_path: Path) -> tuple[CheckpointRepository, ModelExportService, Path]:
    """Repository, service and tokenizer fixture."""
    repository = CheckpointRepository(tmp_path / "checkpoints")
    tokenizerPath = writeTokenizer(tmp_path)
    service = ModelExportService(
        checkpointRepo=repository,
        tokenizerRepo=FakeTokenizerPathRepository(tokenizerPath),  # type: ignore[arg-type]
        exportsDir=tmp_path / "exports",
    )
    return repository, service, tokenizerPath


class TestModelExportService:
    """Export, listing and path safety."""

    def test_export_creates_complete_folder_with_metadata(
        self,
        exportEnv: tuple[CheckpointRepository, ModelExportService, Path],
        tmp_path: Path,
    ) -> None:
        repository, service, _ = exportEnv
        saveCheckpoint(tmp_path, repository, "run:step-3")

        record = service.exportCheckpoint(
            ModelExportRequest(checkpointId="run:step-3", outputName="my-export")
        )

        assert record.checkpointId == "run:step-3"
        assert record.modelName == "tiny-gpt2"
        assert record.exportId.startswith("export-")
        assert record.path == (tmp_path / "exports" / "my-export").resolve()
        assert len(record.files) == len(set(record.files))
        assert "config.json" in record.files
        assert "tokenizer_config.json" in record.files
        assert "generation_config.json" in record.files
        assert "README.md" in record.files
        assert EXPORT_METADATA_FILE_NAME in record.files
        for name in record.files:
            assert (record.path / name).is_file()

        metadata = json.loads((record.path / EXPORT_METADATA_FILE_NAME).read_text(encoding="utf-8"))
        assert metadata["checkpointId"] == "run:step-3"
        assert metadata["modelName"] == "tiny-gpt2"
        assert metadata["path"] == str(record.path)

    def test_default_export_name_is_slugged_for_windows(
        self,
        exportEnv: tuple[CheckpointRepository, ModelExportService, Path],
        tmp_path: Path,
    ) -> None:
        repository, service, _ = exportEnv
        saveCheckpoint(tmp_path, repository, "run:step-3")

        record = service.exportCheckpoint(ModelExportRequest(checkpointId="run:step-3"))

        assert record.path.name == "run-step-3-hf"

    def test_list_exports_returns_saved_records_newest_first(
        self,
        exportEnv: tuple[CheckpointRepository, ModelExportService, Path],
        tmp_path: Path,
    ) -> None:
        repository, service, _ = exportEnv
        saveCheckpoint(tmp_path, repository, "ckpt-1")
        first = service.exportCheckpoint(
            ModelExportRequest(checkpointId="ckpt-1", outputName="first")
        )
        second = service.exportCheckpoint(
            ModelExportRequest(checkpointId="ckpt-1", outputName="second")
        )
        stray = tmp_path / "exports" / "not-an-export"
        stray.mkdir()
        (stray / "notes.txt").write_text("ignore", encoding="utf-8")

        records = service.listExports()

        assert {record.exportId for record in records} == {first.exportId, second.exportId}
        assert all(record.path.name != "not-an-export" for record in records)

    def test_list_exports_infers_record_when_metadata_missing(
        self,
        exportEnv: tuple[CheckpointRepository, ModelExportService, Path],
        tmp_path: Path,
    ) -> None:
        repository, service, _ = exportEnv
        saveCheckpoint(tmp_path, repository, "ckpt-1")
        record = service.exportCheckpoint(
            ModelExportRequest(checkpointId="ckpt-1", outputName="manual")
        )
        (record.path / EXPORT_METADATA_FILE_NAME).unlink()

        records = service.listExports()

        assert len(records) == 1
        assert records[0].path == record.path
        assert records[0].modelName is None
        assert "config.json" in records[0].files

    def test_export_overwrites_existing_folder(
        self,
        exportEnv: tuple[CheckpointRepository, ModelExportService, Path],
        tmp_path: Path,
    ) -> None:
        repository, service, _ = exportEnv
        saveCheckpoint(tmp_path, repository, "ckpt-1")
        existing = tmp_path / "exports" / "same"
        existing.mkdir(parents=True)
        (existing / "stale.txt").write_text("old", encoding="utf-8")

        record = service.exportCheckpoint(
            ModelExportRequest(checkpointId="ckpt-1", outputName="same")
        )

        assert record.path == existing.resolve()
        assert not (existing / "stale.txt").exists()

    @pytest.mark.parametrize("outputName", ["..", ".", "sub/../escape"])
    def test_export_rejects_traversal_names(
        self,
        exportEnv: tuple[CheckpointRepository, ModelExportService, Path],
        tmp_path: Path,
        outputName: str,
    ) -> None:
        repository, service, _ = exportEnv
        saveCheckpoint(tmp_path, repository, "ckpt-1")
        request = ModelExportRequest.model_construct(
            checkpointId="ckpt-1",
            outputName=outputName,
            maxTokens=256,
            temperature=0.7,
            topK=50,
            topP=0.9,
            repetitionPenalty=1.1,
        )

        with pytest.raises(ValidationError) as error:
            service.exportCheckpoint(request)

        assert "export invalide" in error.value.message.lower()
        assert not (tmp_path / "escape").exists()

    @pytest.mark.parametrize("outputName", ["../escape", "a/b", "C:evil", "bad*name"])
    def test_export_request_rejects_forbidden_characters(self, outputName: str) -> None:
        with pytest.raises(PydanticValidationError):
            ModelExportRequest(checkpointId="ckpt-1", outputName=outputName)

    def test_export_rejects_directory_at_target_path(
        self,
        exportEnv: tuple[CheckpointRepository, ModelExportService, Path],
        tmp_path: Path,
    ) -> None:
        repository, service, _ = exportEnv
        saveCheckpoint(tmp_path, repository, "ckpt-1")
        (tmp_path / "exports" / "file-target").write_text("not a dir", encoding="utf-8")

        with pytest.raises(ValidationError) as error:
            service.exportCheckpoint(
                ModelExportRequest(checkpointId="ckpt-1", outputName="file-target")
            )

        assert "dossier" in error.value.message.lower()

    def test_export_rejects_unsupported_architecture(
        self,
        exportEnv: tuple[CheckpointRepository, ModelExportService, Path],
        tmp_path: Path,
    ) -> None:
        repository, service, _ = exportEnv
        saveCheckpoint(tmp_path, repository, "ragged", config=tinyModelConfig())

        with pytest.raises(ValidationError) as error:
            service.exportCheckpoint(
                ModelExportRequest(checkpointId="ragged", outputName="ragged-hf")
            )

        assert "non supportee" in error.value.message.lower()
        assert not (tmp_path / "exports" / "ragged-hf").exists()

    def test_export_requires_existing_tokenizer(
        self,
        tmp_path: Path,
    ) -> None:
        repository = CheckpointRepository(tmp_path / "checkpoints")
        service = ModelExportService(
            checkpointRepo=repository,
            tokenizerRepo=FakeTokenizerPathRepository(tmp_path / "missing.json"),  # type: ignore[arg-type]
            exportsDir=tmp_path / "exports",
        )
        saveCheckpoint(tmp_path, repository, "ckpt-1")

        with pytest.raises(ValidationError, match="Tokenizer"):
            service.exportCheckpoint(ModelExportRequest(checkpointId="ckpt-1", outputName="target"))

        assert not (tmp_path / "exports" / "target").exists()

    def test_export_rejects_missing_checkpoint(
        self,
        exportEnv: tuple[CheckpointRepository, ModelExportService, Path],
    ) -> None:
        _, service, _ = exportEnv

        with pytest.raises(Exception) as error:
            service.exportCheckpoint(ModelExportRequest(checkpointId="missing"))

        assert "introuvable" in str(error.value).lower()

    def test_export_rejects_corrupt_checkpoint_file(
        self,
        exportEnv: tuple[CheckpointRepository, ModelExportService, Path],
        tmp_path: Path,
    ) -> None:
        repository, service, _ = exportEnv
        checkpoint = saveCheckpoint(tmp_path, repository, "ckpt-1")
        checkpoint.path.write_bytes(b"not a torch checkpoint")

        with pytest.raises(ValidationError) as error:
            service.exportCheckpoint(
                ModelExportRequest(checkpointId="ckpt-1", outputName="corrupt")
            )

        assert "checkpoint" in error.value.message.lower()
        assert not (tmp_path / "exports" / "corrupt").exists()


class TestModelImportService:
    """GPT-2 import with an injected loader (no network)."""

    def _hfPayload(self, config: ModelConfig) -> tuple[dict[str, Any], dict[str, torch.Tensor]]:
        runner = buildRunner(config)
        state = {key: value.detach().clone() for key, value in runner.model.state_dict().items()}
        hfState = convertRiahStateToHf(state, config)
        return buildHfConfig(config), hfState

    def test_import_maps_weights_and_creates_hf_source_checkpoint(
        self,
        exportEnv: tuple[CheckpointRepository, ModelExportService, Path],
        tmp_path: Path,
    ) -> None:
        repository, _, _ = exportEnv
        hfConfig, hfState = self._hfPayload(gpt2Config())
        calls: list[str] = []

        def loader(modelName: str) -> tuple[dict[str, Any], dict[str, torch.Tensor]]:
            calls.append(modelName)
            return hfConfig, hfState

        service = ModelExportService(
            checkpointRepo=repository,
            tokenizerRepo=FakeTokenizerPathRepository(tmp_path / "unused.json"),  # type: ignore[arg-type]
            exportsDir=tmp_path / "exports",
            hfLoader=loader,
        )

        checkpoint = service.importPretrainedWeights(
            ModelImportRequest(modelName="tiny/gpt2", checkpointId="imported")
        )

        assert calls == ["tiny/gpt2"]
        assert checkpoint.id == "imported"
        assert checkpoint.modelName == "tiny/gpt2"
        assert checkpoint.metadata["source"] == "hf-import"
        assert checkpoint.metadata["hfModelName"] == "tiny/gpt2"
        assert checkpoint.metadata["hfModelType"] == "gpt2"
        assert checkpoint.modelConfig.useRoPE is False
        assert checkpoint.modelConfig.normType == "layernorm"
        assert checkpoint.modelConfig.activation == "gelu"
        assert checkpoint.path.is_file()
        assert checkpoint.path.resolve().is_relative_to(repository.baseDir.resolve())
        assert checkpoint.path.parent.name == "hf-imports"
        assert repository.findById("imported") is not None
        saved = torch.load(checkpoint.path, map_location="cpu", weights_only=True)
        assert "model" in saved
        assert "embedding.embedding.weight" in saved["model"]

    def test_import_derives_windows_safe_id_and_path(
        self,
        exportEnv: tuple[CheckpointRepository, ModelExportService, Path],
        tmp_path: Path,
    ) -> None:
        repository, _, _ = exportEnv
        hfConfig, hfState = self._hfPayload(gpt2Config())
        service = ModelExportService(
            checkpointRepo=repository,
            tokenizerRepo=FakeTokenizerPathRepository(tmp_path / "unused.json"),  # type: ignore[arg-type]
            exportsDir=tmp_path / "exports",
            hfLoader=lambda _modelName: (hfConfig, hfState),
        )

        checkpoint = service.importPretrainedWeights(ModelImportRequest(modelName="tiny-gpt2"))

        assert checkpoint.id == "tiny-gpt2:hf-import"
        assert checkpoint.path.name == "tiny-gpt2-hf-import.pt"

    @pytest.mark.parametrize(
        "modelName",
        ["../escape", "..", "/absolute", "C:gpt2", "a\\b"],
    )
    def test_import_rejects_dangerous_model_names(
        self,
        exportEnv: tuple[CheckpointRepository, ModelExportService, Path],
        tmp_path: Path,
        modelName: str,
    ) -> None:
        repository, _, _ = exportEnv
        calls: list[str] = []
        service = ModelExportService(
            checkpointRepo=repository,
            tokenizerRepo=FakeTokenizerPathRepository(tmp_path / "unused.json"),  # type: ignore[arg-type]
            exportsDir=tmp_path / "exports",
            hfLoader=lambda name: calls.append(name) or ({}, {}),
        )
        request = ModelImportRequest.model_construct(modelName=modelName, checkpointId=None)

        with pytest.raises(ValidationError) as error:
            service.importPretrainedWeights(request)

        assert "invalide" in error.value.message.lower()
        assert calls == []

    def test_import_request_rejects_traversal_model_name(self) -> None:
        for modelName in ["../escape", "a\\b"]:
            with pytest.raises(PydanticValidationError):
                ModelImportRequest(modelName=modelName)

    def test_import_rejects_duplicate_checkpoint_id(
        self,
        exportEnv: tuple[CheckpointRepository, ModelExportService, Path],
        tmp_path: Path,
    ) -> None:
        repository, _, _ = exportEnv
        hfConfig, hfState = self._hfPayload(gpt2Config())
        service = ModelExportService(
            checkpointRepo=repository,
            tokenizerRepo=FakeTokenizerPathRepository(tmp_path / "unused.json"),  # type: ignore[arg-type]
            exportsDir=tmp_path / "exports",
            hfLoader=lambda _modelName: (hfConfig, hfState),
        )
        service.importPretrainedWeights(
            ModelImportRequest(modelName="tiny-gpt2", checkpointId="duplicate")
        )

        with pytest.raises(ValidationError) as error:
            service.importPretrainedWeights(
                ModelImportRequest(modelName="tiny-gpt2", checkpointId="duplicate")
            )

        assert "existe deja" in error.value.message.lower()

    def test_import_wraps_loader_errors(
        self,
        exportEnv: tuple[CheckpointRepository, ModelExportService, Path],
        tmp_path: Path,
    ) -> None:
        repository, _, _ = exportEnv

        def brokenLoader(_modelName: str) -> tuple[dict[str, Any], dict[str, torch.Tensor]]:
            raise RuntimeError("offline")

        service = ModelExportService(
            checkpointRepo=repository,
            tokenizerRepo=FakeTokenizerPathRepository(tmp_path / "unused.json"),  # type: ignore[arg-type]
            exportsDir=tmp_path / "exports",
            hfLoader=brokenLoader,
        )

        with pytest.raises(ValidationError) as error:
            service.importPretrainedWeights(ModelImportRequest(modelName="gpt2"))

        assert "impossible de charger" in error.value.message.lower()
        assert error.value.details["reason"] == "offline"

    def test_import_rejects_non_gpt2_config(
        self,
        exportEnv: tuple[CheckpointRepository, ModelExportService, Path],
        tmp_path: Path,
    ) -> None:
        repository, _, _ = exportEnv
        service = ModelExportService(
            checkpointRepo=repository,
            tokenizerRepo=FakeTokenizerPathRepository(tmp_path / "unused.json"),  # type: ignore[arg-type]
            exportsDir=tmp_path / "exports",
            hfLoader=lambda _modelName: ({"model_type": "llama"}, {}),
        )

        with pytest.raises(ValidationError) as error:
            service.importPretrainedWeights(ModelImportRequest(modelName="llama"))

        assert "GPT-2" in error.value.message
        assert repository.count() == 0

    def test_import_rejects_incompatible_weights(
        self,
        exportEnv: tuple[CheckpointRepository, ModelExportService, Path],
        tmp_path: Path,
    ) -> None:
        repository, _, _ = exportEnv
        hfConfig, hfState = self._hfPayload(gpt2Config())
        hfState["transformer.wte.weight"] = torch.zeros(3, 3)
        service = ModelExportService(
            checkpointRepo=repository,
            tokenizerRepo=FakeTokenizerPathRepository(tmp_path / "unused.json"),  # type: ignore[arg-type]
            exportsDir=tmp_path / "exports",
            hfLoader=lambda _modelName: (hfConfig, hfState),
        )

        with pytest.raises(ValidationError) as error:
            service.importPretrainedWeights(ModelImportRequest(modelName="broken"))

        assert "incompatibles" in error.value.message.lower()
        assert repository.count() == 0


class TestSlugify:
    """Slug helper keeps Windows-safe names."""

    def test_slugifies_identifiers(self) -> None:
        assert slugify("Run:Step 3") == "run-step-3"
        assert slugify("tiny/gpt2") == "tiny-gpt2"
        assert slugify("...") == "item"
