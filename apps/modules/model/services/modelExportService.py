"""Model export service - Hugging Face export, listing and GPT-2 import."""

from __future__ import annotations

import json
import re
import shutil
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PureWindowsPath
from typing import Any

import torch

from apps.modules.shared.kernel.exceptions import ValidationError
from apps.modules.tokenizer.repositories.tokenizerRepository import TokenizerRepository

from ..ml.modelRunner import ModelRunner
from ..models.evaluationModel import ModelExportRequest, ModelImportRequest
from ..models.trainingModel import Checkpoint
from ..repositories.checkpointRepository import CheckpointRepository
from ..tools.hfCheckpointConverter import (
    CONFIG_FILE_NAME,
    buildRiahConfigFromHf,
    convertHfStateToRiah,
    writeHfExport,
)

HfLoader = Callable[[str], tuple[dict[str, Any], dict[str, torch.Tensor]]]
EXPORT_METADATA_FILE_NAME = "metadata.json"
FORBIDDEN_NAME_CHARACTERS = ("/", "\\", ":", "*", "?", '"', "<", ">", "|")
CHECKPOINT_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")
SLUG_PATTERN = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True)
class ExportRecord:
    """Description of one exported Hugging Face folder."""

    exportId: str
    checkpointId: str
    modelName: str | None
    path: Path
    files: list[str]
    createdAt: datetime

    def toDict(self) -> dict[str, Any]:
        """Serialize to camelCase primitives."""
        return {
            "exportId": self.exportId,
            "checkpointId": self.checkpointId,
            "modelName": self.modelName,
            "path": str(self.path),
            "files": list(self.files),
            "createdAt": self.createdAt.isoformat(),
        }


def slugify(value: str) -> str:
    """Turn an identifier into a Windows-safe folder/file slug."""
    slug = SLUG_PATTERN.sub("-", value.lower()).strip("-")
    return slug or "item"


class ModelExportService:
    """Export Riah checkpoints to HF format and import pretrained GPT-2 weights."""

    def __init__(
        self,
        checkpointRepo: CheckpointRepository,
        tokenizerRepo: TokenizerRepository,
        exportsDir: Path,
        hfLoader: HfLoader | None = None,
    ) -> None:
        self._checkpointRepo = checkpointRepo
        self._tokenizerRepo = tokenizerRepo
        self._exportsDir = exportsDir
        self._exportsDir.mkdir(parents=True, exist_ok=True)
        self._hfLoader = hfLoader or self._defaultHfLoader

    # -------------------------------------------------------------- exports

    def exportCheckpoint(
        self,
        request: ModelExportRequest,
    ) -> ExportRecord:
        """Write a complete Hugging Face export folder for one checkpoint."""
        checkpoint = self._checkpointRepo.requireById(request.checkpointId)
        generationOptions = request.toGenerationOptions()
        outputName = request.outputName or f"{slugify(checkpoint.id)}-hf"
        targetDir = self._resolveExportDir(outputName)

        state = self._loadCheckpointState(checkpoint)
        if targetDir.exists():
            if not targetDir.is_dir():
                raise ValidationError(
                    "Le chemin d'export existe deja et n'est pas un dossier",
                    details={"path": str(targetDir)},
                )
            shutil.rmtree(targetDir)

        metadata = {
            "checkpointId": checkpoint.id,
            "modelName": checkpoint.modelName or "riah-code",
            "step": checkpoint.step,
            "epoch": checkpoint.epoch,
            "loss": checkpoint.loss,
            "valLoss": checkpoint.valLoss,
            "trainingMode": (
                checkpoint.trainingConfig.trainingMode
                if checkpoint.trainingConfig is not None
                else "pretrain"
            ),
            "license": "MIT",
        }
        try:
            files = writeHfExport(
                targetDir,
                checkpoint.modelConfig,
                state,
                self._tokenizerRepo.tokenizerPath,
                generationOptions=generationOptions,
                metadata=metadata,
            )
        except ValidationError:
            if targetDir.exists():
                shutil.rmtree(targetDir, ignore_errors=True)
            raise
        except Exception as error:  # noqa: BLE001 - wrap unexpected export failures
            if targetDir.exists():
                shutil.rmtree(targetDir, ignore_errors=True)
            raise ValidationError(
                "Echec de l'export Hugging Face",
                details={"checkpointId": checkpoint.id, "reason": str(error)},
            ) from error

        record = ExportRecord(
            exportId=f"export-{uuid.uuid4().hex[:16]}",
            checkpointId=checkpoint.id,
            modelName=checkpoint.modelName,
            path=targetDir,
            files=[*files, EXPORT_METADATA_FILE_NAME],
            createdAt=datetime.now(UTC),
        )
        self._writeMetadata(record)
        return record

    def listExports(self) -> list[ExportRecord]:
        """List every complete export folder, newest first."""
        records: list[ExportRecord] = []
        if not self._exportsDir.is_dir():
            return records
        for directory in self._exportsDir.iterdir():
            if not directory.is_dir():
                continue
            configPath = directory / CONFIG_FILE_NAME
            if not configPath.is_file():
                continue
            record = self._readMetadata(directory)
            if record is not None:
                records.append(record)
        records.sort(key=lambda record: record.createdAt, reverse=True)
        return records

    # --------------------------------------------------------------- imports

    def importPretrainedWeights(self, request: ModelImportRequest) -> Checkpoint:
        """Import GPT-2 weights, map them to Riah and store a checkpoint."""
        modelName = self._validateModelName(request.modelName)
        checkpointId = self._resolveImportCheckpointId(request.checkpointId, modelName)
        if self._checkpointRepo.findById(checkpointId) is not None:
            raise ValidationError(
                "Un checkpoint avec cet identifiant existe deja",
                details={"checkpointId": checkpointId},
            )

        try:
            hfConfig, hfState = self._hfLoader(modelName)
        except ValidationError:
            raise
        except Exception as error:  # noqa: BLE001 - report loader failures cleanly
            raise ValidationError(
                "Impossible de charger les poids pre-entraines",
                details={"modelName": modelName, "reason": str(error)},
            ) from error

        try:
            config = buildRiahConfigFromHf(hfConfig)
            _ = config.headDim
        except ValidationError:
            raise
        except (KeyError, TypeError, ValueError) as error:
            raise ValidationError(
                "Configuration Hugging Face invalide",
                details={"modelName": modelName, "reason": str(error)},
            ) from error

        riahState = convertHfStateToRiah(hfState, config)
        runner = ModelRunner(config, device=torch.device("cpu"))
        try:
            runner.model.load_state_dict(riahState, strict=True)
        except RuntimeError as error:
            raise ValidationError(
                "Poids GPT-2 incompatibles avec la configuration Riah",
                details={"modelName": modelName, "reason": str(error)},
            ) from error

        filename = slugify(checkpointId)
        baseDir = self._checkpointRepo.baseDir.resolve()
        path = (baseDir / "hf-imports" / f"{filename}.pt").resolve()
        if not path.is_relative_to(baseDir):
            raise ValidationError(
                "Chemin de checkpoint importe invalide",
                details={"checkpointId": checkpointId},
            )
        runner.saveCheckpoint(
            path,
            step=0,
            epoch=0,
            extra={"modelName": modelName},
        )
        checkpoint = Checkpoint(
            id=checkpointId,
            path=path,
            step=0,
            epoch=0,
            loss=0.0,
            valLoss=None,
            modelConfig=config,
            createdAt=datetime.now(UTC),
            isBest=False,
            modelName=modelName,
            metadata={
                "source": "hf-import",
                "hfModelName": modelName,
                "hfModelType": str(hfConfig.get("model_type", "gpt2")),
                "importedAt": datetime.now(UTC).isoformat(),
            },
        )
        return self._checkpointRepo.save(checkpoint)

    # ------------------------------------------------------------- internals

    def _resolveExportDir(self, name: str) -> Path:
        """Validate an export folder name and resolve it inside exportsDir."""
        cleaned = name.strip()
        if (
            not cleaned
            or cleaned in {".", ".."}
            or ".." in cleaned
            or any(character in cleaned for character in FORBIDDEN_NAME_CHARACTERS)
        ):
            raise ValidationError(
                "Nom de dossier d'export invalide",
                details={"outputName": name},
            )
        baseDir = self._exportsDir.resolve()
        target = (baseDir / cleaned).resolve()
        if not target.is_relative_to(baseDir) or target == baseDir:
            raise ValidationError(
                "Nom de dossier d'export invalide",
                details={"outputName": name},
            )
        return target

    def _validateModelName(self, modelName: str) -> str:
        """Reject traversal and local escape attempts before loading weights."""
        cleaned = modelName.strip()
        windowsPath = PureWindowsPath(cleaned)
        parts = Path(cleaned).parts
        if (
            not cleaned
            or "\\" in cleaned
            or ":" in cleaned
            or cleaned.startswith("/")
            or windowsPath.is_absolute()
            or any(part in {"", ".", ".."} for part in parts)
        ):
            raise ValidationError(
                "Nom de modele invalide",
                details={"modelName": modelName},
            )
        return cleaned

    def _resolveImportCheckpointId(self, checkpointId: str | None, modelName: str) -> str:
        """Validate or derive the checkpoint identifier of an import."""
        if checkpointId is not None:
            if (
                not checkpointId
                or ".." in checkpointId
                or not CHECKPOINT_ID_PATTERN.match(checkpointId)
            ):
                raise ValidationError(
                    "Identifiant de checkpoint invalide",
                    details={"checkpointId": checkpointId},
                )
            return checkpointId
        return f"{slugify(modelName)}:hf-import"

    def _loadCheckpointState(self, checkpoint: Checkpoint) -> Mapping[str, torch.Tensor]:
        """Load model weights from a `.pt` checkpoint without executing code."""
        path = checkpoint.path
        if not path.is_file():
            raise ValidationError(
                "Fichier de checkpoint introuvable",
                details={"checkpointId": checkpoint.id, "path": str(path)},
            )
        try:
            payload = torch.load(
                path,
                map_location="cpu",
                weights_only=True,
            )
        except Exception as error:  # noqa: BLE001 - report corrupt/unsafe files
            raise ValidationError(
                "Impossible de charger les poids du checkpoint",
                details={"checkpointId": checkpoint.id, "reason": str(error)},
            ) from error
        rawState = payload.get("model", payload) if isinstance(payload, dict) else payload
        if not isinstance(rawState, dict):
            raise ValidationError(
                "Format de checkpoint invalide",
                details={"checkpointId": checkpoint.id},
            )
        state: dict[str, torch.Tensor] = {}
        for key, value in rawState.items():
            if isinstance(value, torch.Tensor):
                state[str(key)] = value
        return state

    def _writeMetadata(self, record: ExportRecord) -> None:
        """Persist export metadata inside the exported folder."""
        payload = {
            "exportId": record.exportId,
            "checkpointId": record.checkpointId,
            "modelName": record.modelName,
            "path": str(record.path),
            "files": list(record.files),
            "createdAt": record.createdAt.isoformat(),
        }
        (record.path / EXPORT_METADATA_FILE_NAME).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def _readMetadata(self, directory: Path) -> ExportRecord | None:
        """Read an export record from a folder, falling back to inference."""
        path = directory / EXPORT_METADATA_FILE_NAME
        if path.is_file():
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                createdAt = datetime.fromisoformat(str(payload["createdAt"]))
                if createdAt.tzinfo is None:
                    createdAt = createdAt.replace(tzinfo=UTC)
                return ExportRecord(
                    exportId=str(payload["exportId"]),
                    checkpointId=str(payload["checkpointId"]),
                    modelName=payload.get("modelName"),
                    path=directory.resolve(),
                    files=[str(name) for name in payload.get("files", [])],
                    createdAt=createdAt,
                )
            except (OSError, ValueError, KeyError, TypeError):
                return None
        try:
            config = json.loads((directory / CONFIG_FILE_NAME).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        del config
        stat = directory.stat()
        createdAt = datetime.fromtimestamp(stat.st_mtime, tz=UTC)
        createdAtIso = createdAt.isoformat()
        return ExportRecord(
            exportId=f"export-{slugify(directory.name)}",
            checkpointId=directory.name,
            modelName=None,
            path=directory.resolve(),
            files=sorted(item.name for item in directory.iterdir() if item.is_file()),
            createdAt=datetime.fromisoformat(createdAtIso),
        )

    @staticmethod
    def _defaultHfLoader(modelName: str) -> tuple[dict[str, Any], dict[str, torch.Tensor]]:
        """Load GPT-2 weights through Transformers (lazy, network only when called)."""
        from transformers import (  # type: ignore[import-not-found]  # noqa: PLC0415
            AutoConfig,
            AutoModelForCausalLM,
        )

        hfConfig = AutoConfig.from_pretrained(modelName)
        model = AutoModelForCausalLM.from_pretrained(modelName)
        stateDict = {
            str(key): value.detach().to("cpu").clone() for key, value in model.state_dict().items()
        }
        configPayload: dict[str, Any] = dict(hfConfig.to_dict())
        return configPayload, stateDict


__all__ = [
    "EXPORT_METADATA_FILE_NAME",
    "ExportRecord",
    "HfLoader",
    "ModelExportService",
    "slugify",
]
