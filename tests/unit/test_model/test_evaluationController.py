"""Evaluation, export and combined job-evaluation controller tests."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from controllerTestFixtures import AUTH_HEADERS, buildApp, errorCode
from tinyModel import tinyModelConfig

from apps.modules.model.controllers.evaluationController import (
    EvaluationContainer,
    evaluationBlueprint,
)
from apps.modules.model.controllers.exportController import (
    ExportContainer,
    exportBlueprint,
)
from apps.modules.model.controllers.inferenceController import InferenceContainer
from apps.modules.model.controllers.trainingController import (
    TrainingContainer,
    trainingBlueprint,
)
from apps.modules.model.models.evaluationModel import (
    EvaluationReport,
    EvaluationRequest,
)
from apps.modules.model.models.trainingModel import (
    Checkpoint,
    TrainingConfig,
)
from apps.modules.shared.kernel.exceptions import (
    ResourceNotFoundError,
    ValidationError,
)


class FakeGenerationResult:
    """Minimal generation output exposing `toDict`."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.receivedPrompt: str | None = None

    def toDict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "prompt": self.receivedPrompt,
            "finishReason": "eos",
            "generatedTokens": 2,
        }


class FakeTrainingService:
    """Return configured checkpoints for a job or raise when empty."""

    def __init__(self, checkpoints: list[Checkpoint]) -> None:
        self.checkpoints = checkpoints
        self.calls: list[tuple[str, str]] = []

    def listJobCheckpoints(self, jobId: str, userId: str) -> list[Checkpoint]:
        self.calls.append((jobId, userId))
        return list(self.checkpoints)


class FakeInferenceService:
    """Capture generation arguments and return a deterministic result."""

    def __init__(self, fail: Exception | None = None) -> None:
        self.calls: list[tuple[str, Any, str | None]] = []
        self.fail = fail

    def generate(self, prompt: str, options: Any, checkpointId: str | None = None) -> Any:
        self.calls.append((prompt, options, checkpointId))
        if self.fail is not None:
            raise self.fail
        result = FakeGenerationResult("bonjour")
        result.receivedPrompt = prompt
        return result


class FakeEvaluationService:
    """Record evaluation requests and return canned reports."""

    def __init__(self) -> None:
        self.evaluateCalls: list[tuple[EvaluationRequest, str | None, str | None]] = []
        self.promptCalls: list[Any] = []
        self.listCalls: list[tuple[str, str | None]] = []
        self.report = EvaluationReport(
            evaluationId="eval-1",
            checkpointId="ckpt-1",
            jobId="job-1",
            modelName="tiny",
            evalLoss=1.5,
            perplexity=4.4817,
            tokensEvaluated=64,
            durationSeconds=0.2,
            evalSteps=2,
            batchSize=2,
            stride=2,
        )
        self.promptReport = EvaluationReport(
            evaluationId="eval-prompts",
            checkpointId="ckpt-1",
            evalLoss=None,
            perplexity=None,
            tokensEvaluated=0,
            durationSeconds=0.0,
            evalSteps=0,
            batchSize=1,
        )

    def evaluateCheckpoint(
        self,
        request: EvaluationRequest,
        jobId: str | None = None,
        userId: str | None = None,
    ) -> EvaluationReport:
        self.evaluateCalls.append((request, jobId, userId))
        return self.report

    def runPromptSuite(self, request: Any) -> EvaluationReport:
        self.promptCalls.append(request)
        return self.promptReport

    def listJobEvaluations(self, jobId: str, userId: str | None = None) -> list[EvaluationReport]:
        self.listCalls.append((jobId, userId))
        return [self.report]

    def getEvaluation(self, evaluationId: str) -> EvaluationReport:
        if evaluationId != "eval-1":
            raise ResourceNotFoundError(
                "Evaluation introuvable",
                details={"evaluationId": evaluationId},
            )
        return self.report


class FakeCheckpoint(dict):
    """Stand-in checkpoint payload returned by the import endpoint."""

    def toDict(self) -> dict[str, Any]:
        return dict(self)


class FakeExportService:
    """Record export/import requests and return canned records."""

    def __init__(self) -> None:
        self.exportCalls: list[Any] = []
        self.importCalls: list[Any] = []

    def exportCheckpoint(self, request: Any) -> Any:
        self.exportCalls.append(request)

        class Record:
            def toDict(self) -> dict[str, Any]:
                return {
                    "exportId": "export-1",
                    "checkpointId": request.checkpointId,
                    "path": "exports/ckpt-hf",
                    "files": ["config.json"],
                }

        return Record()

    def listExports(self) -> list[Any]:
        class Record:
            def toDict(self) -> dict[str, Any]:
                return {"exportId": "export-1", "checkpointId": "ckpt-1"}

        return [Record()]

    def importPretrainedWeights(self, request: Any) -> Any:
        self.importCalls.append(request)
        return FakeCheckpoint(
            {
                "id": "gpt2:hf-import",
                "metadata": {"source": "hf-import"},
                "modelName": request.modelName,
            }
        )


def makeCheckpoint(
    *,
    checkpointId: str = "ckpt-1",
    isBest: bool = False,
    trainingMode: str = "pretrain",
) -> Checkpoint:
    """Build an in-memory checkpoint fixture."""
    trainingConfig = TrainingConfig(
        modelConfig=tinyModelConfig(),
        trainingMode=trainingMode,  # type: ignore[arg-type]
        seqLen=8,
    )
    return Checkpoint(
        id=checkpointId,
        path=Path("unused.pt"),
        step=4,
        epoch=0,
        loss=1.0,
        modelConfig=tinyModelConfig(),
        trainingConfig=trainingConfig,
        createdAt=datetime.now(UTC),
        isBest=isBest,
        modelName="tiny",
    )


@pytest.fixture
def combinedApp(monkeypatch: pytest.MonkeyPatch):
    """Flask app exposing the training blueprint with fake containers."""
    app = buildApp(trainingBlueprint)
    trainingService = FakeTrainingService([makeCheckpoint(isBest=True)])
    inferenceService = FakeInferenceService()
    evaluationService = FakeEvaluationService()
    monkeypatch.setattr(TrainingContainer, "_service", trainingService)
    monkeypatch.setattr(InferenceContainer, "_service", inferenceService)
    monkeypatch.setattr(EvaluationContainer, "_service", evaluationService)
    return app.test_client(), trainingService, inferenceService, evaluationService


class TestEvaluateCheckpointWithInferenceRoute:
    """POST /jobs/<jobId>/evaluations combines qualitative and quantitative modes."""

    def test_quantitative_payload_without_prompt_runs_loss_evaluation(self, combinedApp) -> None:
        client, trainingService, inferenceService, evaluationService = combinedApp

        response = client.post(
            "/api/training/jobs/job-1/evaluations",
            headers=AUTH_HEADERS,
            json={"checkpointId": "ckpt-1", "evalSteps": 2, "batchSize": 2, "stride": 2},
        )

        assert response.status_code == 200
        payload = response.get_json()
        assert payload["evaluationId"] == "eval-1"
        assert payload["evalLoss"] == 1.5
        assert payload["perplexity"] == 4.4817
        assert payload["tokensEvaluated"] == 64
        assert inferenceService.calls == []
        assert trainingService.calls == []
        assert len(evaluationService.evaluateCalls) == 1
        request, jobId, userId = evaluationService.evaluateCalls[0]
        assert request == EvaluationRequest(
            checkpointId="ckpt-1",
            evalSteps=2,
            batchSize=2,
            stride=2,
        )
        assert jobId == "job-1"
        assert userId == "dev-user"

    def test_prompt_payload_runs_qualitative_generation(self, combinedApp) -> None:
        client, trainingService, inferenceService, evaluationService = combinedApp

        response = client.post(
            "/api/training/jobs/job-1/evaluations",
            headers=AUTH_HEADERS,
            json={"prompt": "Salut", "maxTokens": 5, "temperature": 0},
        )

        assert response.status_code == 200
        payload = response.get_json()
        assert payload["text"] == "bonjour"
        assert payload["prompt"] == "Salut"
        assert evaluationService.evaluateCalls == []
        assert trainingService.calls == [("job-1", "dev-user")]
        assert len(inferenceService.calls) == 1
        prompt, options, checkpointId = inferenceService.calls[0]
        assert prompt == "Salut"
        assert options.maxTokens == 5
        assert checkpointId == "ckpt-1"

    def test_prompt_uses_best_checkpoint_when_multiple_exist(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = buildApp(trainingBlueprint)
        trainingService = FakeTrainingService(
            [
                makeCheckpoint(checkpointId="latest"),
                makeCheckpoint(checkpointId="best", isBest=True),
            ]
        )
        inferenceService = FakeInferenceService()
        monkeypatch.setattr(TrainingContainer, "_service", trainingService)
        monkeypatch.setattr(InferenceContainer, "_service", inferenceService)
        client = app.test_client()

        response = client.post(
            "/api/training/jobs/job-1/evaluations",
            headers=AUTH_HEADERS,
            json={"prompt": "Salut"},
        )

        assert response.status_code == 200
        assert inferenceService.calls[0][2] == "best"

    def test_sft_training_mode_formats_prompt(self, monkeypatch: pytest.MonkeyPatch) -> None:
        app = buildApp(trainingBlueprint)
        trainingService = FakeTrainingService([makeCheckpoint(trainingMode="sft")])
        inferenceService = FakeInferenceService()
        monkeypatch.setattr(TrainingContainer, "_service", trainingService)
        monkeypatch.setattr(InferenceContainer, "_service", inferenceService)
        client = app.test_client()

        response = client.post(
            "/api/training/jobs/job-1/evaluations",
            headers=AUTH_HEADERS,
            json={"prompt": "Salut"},
        )

        assert response.status_code == 200
        assert inferenceService.calls[0][0] != "Salut"
        assert "Salut" in inferenceService.calls[0][0]

    def test_prompt_without_checkpoints_returns_validation_error(self, monkeypatch) -> None:
        app = buildApp(trainingBlueprint)
        monkeypatch.setattr(TrainingContainer, "_service", FakeTrainingService([]))
        monkeypatch.setattr(InferenceContainer, "_service", FakeInferenceService())
        client = app.test_client()

        response = client.post(
            "/api/training/jobs/job-1/evaluations",
            headers=AUTH_HEADERS,
            json={"prompt": "Salut"},
        )

        assert response.status_code == 400
        assert errorCode(response) == "VALIDATION_ERROR"
        assert "Aucun checkpoint" in response.get_json()["error"]["message"]

    def test_rejects_invalid_stride(self, combinedApp) -> None:
        client, _, _, _ = combinedApp

        response = client.post(
            "/api/training/jobs/job-1/evaluations",
            headers=AUTH_HEADERS,
            json={"stride": 0},
        )

        assert response.status_code == 400
        assert errorCode(response) == "VALIDATION_ERROR"

    def test_requires_auth(self, combinedApp) -> None:
        client, _, _, _ = combinedApp

        response = client.post("/api/training/jobs/job-1/evaluations", json={})

        assert response.status_code == 401
        assert errorCode(response) == "UNAUTHORIZED"


class TestLegacyEvaluateCheckpointRoute:
    """The historical POST /jobs/<jobId>/evaluate route stays intact."""

    def test_legacy_route_generates_with_generate_request(self, combinedApp) -> None:
        client, trainingService, inferenceService, evaluationService = combinedApp

        response = client.post(
            "/api/training/jobs/job-1/evaluate",
            headers=AUTH_HEADERS,
            json={"prompt": "Hello", "maxTokens": 3},
        )

        assert response.status_code == 200
        assert response.get_json()["text"] == "bonjour"
        assert evaluationService.evaluateCalls == []
        assert trainingService.calls == [("job-1", "dev-user")]
        assert len(inferenceService.calls) == 1
        assert inferenceService.calls[0][0] == "Hello"
        assert inferenceService.calls[0][1].maxTokens == 3

    def test_legacy_route_still_requires_prompt(self, combinedApp) -> None:
        client, _, _, _ = combinedApp

        response = client.post(
            "/api/training/jobs/job-1/evaluate",
            headers=AUTH_HEADERS,
            json={"checkpointId": "ckpt-1"},
        )

        assert response.status_code == 400
        assert errorCode(response) == "VALIDATION_ERROR"

    def test_legacy_route_requires_auth(self, combinedApp) -> None:
        client, _, _, _ = combinedApp

        response = client.post("/api/training/jobs/job-1/evaluate", json={"prompt": "Hi"})

        assert response.status_code == 401


@pytest.fixture
def evaluationClient(monkeypatch: pytest.MonkeyPatch):
    """Flask app exposing the evaluation blueprint with a fake service."""
    app = buildApp(evaluationBlueprint)
    service = FakeEvaluationService()
    monkeypatch.setattr(EvaluationContainer, "_service", service)
    return app.test_client(), service


class TestEvaluationController:
    """History, report lookup and prompt-suite endpoints."""

    def test_list_job_evaluations_returns_history(self, evaluationClient) -> None:
        client, service = evaluationClient

        response = client.get(
            "/api/training/jobs/job-1/evaluations",
            headers=AUTH_HEADERS,
        )

        assert response.status_code == 200
        payload = response.get_json()
        assert len(payload["evaluations"]) == 1
        assert payload["evaluations"][0]["evaluationId"] == "eval-1"
        assert service.listCalls == [("job-1", "dev-user")]

    def test_get_evaluation_returns_report(self, evaluationClient) -> None:
        client, _ = evaluationClient

        response = client.get(
            "/api/training/evaluations/eval-1",
            headers=AUTH_HEADERS,
        )

        assert response.status_code == 200
        assert response.get_json()["perplexity"] == 4.4817

    def test_get_unknown_evaluation_returns_404(self, evaluationClient) -> None:
        client, _ = evaluationClient

        response = client.get(
            "/api/training/evaluations/missing",
            headers=AUTH_HEADERS,
        )

        assert response.status_code == 404
        assert errorCode(response) == "RESOURCE_NOT_FOUND"

    def test_prompt_suite_endpoint_validates_and_runs(self, evaluationClient) -> None:
        client, service = evaluationClient

        response = client.post(
            "/api/training/evaluations/prompts",
            headers=AUTH_HEADERS,
            json={
                "checkpointId": "ckpt-1",
                "prompts": ["Bonjour", "Salut"],
                "maxTokens": 4,
            },
        )

        assert response.status_code == 200
        assert response.get_json()["evaluationId"] == "eval-prompts"
        assert len(service.promptCalls) == 1
        request = service.promptCalls[0]
        assert request.prompts == ["Bonjour", "Salut"]
        assert request.maxTokens == 4

    def test_prompt_suite_rejects_empty_prompt(self, evaluationClient) -> None:
        client, _ = evaluationClient

        response = client.post(
            "/api/training/evaluations/prompts",
            headers=AUTH_HEADERS,
            json={"prompts": ["   "]},
        )

        assert response.status_code == 400
        assert errorCode(response) == "VALIDATION_ERROR"

    def test_prompt_suite_requires_auth(self, evaluationClient) -> None:
        client, _ = evaluationClient

        response = client.post("/api/training/evaluations/prompts", json={"prompts": ["Hi"]})

        assert response.status_code == 401


@pytest.fixture
def exportClient(monkeypatch: pytest.MonkeyPatch):
    """Flask app exposing the export blueprint with a fake service."""
    app = buildApp(exportBlueprint)
    service = FakeExportService()
    monkeypatch.setattr(ExportContainer, "_service", service)
    return app.test_client(), service


class TestExportController:
    """Export list and GPT-2 import endpoints."""

    def test_export_returns_201(self, exportClient) -> None:
        client, service = exportClient

        response = client.post(
            "/api/models/export",
            headers=AUTH_HEADERS,
            json={"checkpointId": "ckpt-1", "outputName": "public", "maxTokens": 32},
        )

        assert response.status_code == 201
        payload = response.get_json()
        assert payload["exportId"] == "export-1"
        assert payload["checkpointId"] == "ckpt-1"
        assert len(service.exportCalls) == 1
        assert service.exportCalls[0].outputName == "public"
        assert service.exportCalls[0].maxTokens == 32

    @pytest.mark.parametrize("outputName", ["../escape", "sub/dir", "C:evil"])
    def test_export_rejects_traversal_output_name(self, exportClient, outputName: str) -> None:
        client, service = exportClient

        response = client.post(
            "/api/models/export",
            headers=AUTH_HEADERS,
            json={"checkpointId": "ckpt-1", "outputName": outputName},
        )

        assert response.status_code == 400
        assert errorCode(response) == "VALIDATION_ERROR"
        assert service.exportCalls == []

    def test_list_exports_returns_array(self, exportClient) -> None:
        client, _ = exportClient

        response = client.get("/api/models/exports", headers=AUTH_HEADERS)

        assert response.status_code == 200
        assert response.get_json() == [{"exportId": "export-1", "checkpointId": "ckpt-1"}]

    def test_import_returns_201_and_source(self, exportClient) -> None:
        client, service = exportClient

        response = client.post(
            "/api/models/import",
            headers=AUTH_HEADERS,
            json={"modelName": "gpt2", "checkpointId": "gpt2-import"},
        )

        assert response.status_code == 201
        payload = response.get_json()
        assert payload["id"] == "gpt2:hf-import"
        assert payload["metadata"]["source"] == "hf-import"
        assert len(service.importCalls) == 1
        assert service.importCalls[0].checkpointId == "gpt2-import"

    @pytest.mark.parametrize("modelName", ["../escape", "a\\b", ".."])
    def test_import_rejects_traversal_model_name(self, exportClient, modelName: str) -> None:
        client, service = exportClient

        response = client.post(
            "/api/models/import",
            headers=AUTH_HEADERS,
            json={"modelName": modelName},
        )

        assert response.status_code == 400
        assert errorCode(response) == "VALIDATION_ERROR"
        assert service.importCalls == []

    def test_export_and_import_require_auth(self, exportClient) -> None:
        client, _ = exportClient

        assert client.post("/api/models/export", json={"checkpointId": "ckpt-1"}).status_code == 401
        assert client.post("/api/models/import", json={"modelName": "gpt2"}).status_code == 401
        assert client.get("/api/models/exports").status_code == 401

    def test_export_propagates_domain_validation_error(
        self, exportClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        client, service = exportClient

        def fail(_request: Any) -> Any:
            raise ValidationError("Architecture non supportee")

        monkeypatch.setattr(service, "exportCheckpoint", fail)
        response = client.post(
            "/api/models/export",
            headers=AUTH_HEADERS,
            json={"checkpointId": "ckpt-1"},
        )

        assert response.status_code == 400
        assert errorCode(response) == "VALIDATION_ERROR"
