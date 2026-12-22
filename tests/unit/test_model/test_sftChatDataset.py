"""Tests for SFT validation, template encoding, dataset windows and training."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fakes import FakeTokenizer, FakeTokenizerRepository, InlineWorkerPool, cpuModelFactory
from tinyModel import tinyTrainingConfig

from apps.modules.corpus.repositories.corpusRepository import CorpusRepository
from apps.modules.model.ml.loss import IGNORE_INDEX
from apps.modules.model.models.sftModel import loadSftExamples, validateSftMessages
from apps.modules.model.repositories.checkpointRepository import CheckpointRepository
from apps.modules.model.repositories.sftDatasetRepository import SftDatasetRepository
from apps.modules.model.services.gpuExecutionCoordinator import GPUExecutionCoordinator
from apps.modules.model.services.trainingService import TrainingService
from apps.modules.model.tools.sftChatDataset import SftChatDataset
from apps.modules.shared.chatTemplate import buildChatPrompt, encodeChatExample
from apps.modules.shared.kernel.exceptions import ValidationError
from apps.modules.shared.kernel.job import JobRepository, JobStatus
from apps.modules.tokenizer.repositories.tokenizerRepository import TokenizerRepository

EXAMPLES: list[dict[str, object]] = [
    {
        "messages": [
            {"role": "user", "content": "Bonjour"},
            {"role": "assistant", "content": "Salut"},
        ]
    },
    {
        "messages": [
            {"role": "system", "content": "Reponds brievement."},
            {"role": "user", "content": "Qui es-tu ?"},
            {"role": "assistant", "content": "Un modele."},
        ]
    },
]


def _writeExamples(path: Path, examples: list[dict[str, object]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(example, ensure_ascii=False) for example in examples) + "\n",
        encoding="utf-8",
    )
    return path


class TestSftValidation:
    """JSONL chat datasets are validated strictly."""

    def test_valid_messages_are_normalized(self) -> None:
        messages = validateSftMessages(
            {
                "messages": [
                    {"role": "user", "content": "  Salut  "},
                    {"role": "assistant", "content": "Ca va"},
                ]
            }
        )
        assert messages == [
            {"role": "user", "content": "Salut"},
            {"role": "assistant", "content": "Ca va"},
        ]

    @pytest.mark.parametrize(
        "payload",
        [
            {"messages": []},
            {"messages": [{"role": "tool", "content": "x"}]},
            {"messages": [{"role": "assistant", "content": "x"}]},
            {"messages": [{"role": "user", "content": "x"}]},
            {"messages": [{"role": "system", "content": "x"}]},
            {
                "messages": [
                    {"role": "user", "content": " "},
                    {"role": "assistant", "content": "x"},
                ]
            },
        ],
    )
    def test_invalid_payloads_raise(self, payload: dict[str, object]) -> None:
        with pytest.raises(ValueError):
            validateSftMessages(payload)

    def test_load_examples_reads_jsonl(self, tmp_path: Path) -> None:
        path = _writeExamples(tmp_path / "chat.jsonl", EXAMPLES)
        assert len(loadSftExamples(path)) == 2

    def test_repository_lists_and_resolves_inside_directory(self, tmp_path: Path) -> None:
        _writeExamples(tmp_path / "chat.jsonl", EXAMPLES)
        repository = SftDatasetRepository(tmp_path)

        datasets = repository.listDatasets()

        assert [dataset.name for dataset in datasets] == ["chat.jsonl"]
        assert datasets[0].exampleCount == 2
        assert datasets[0].assistantMessageCount == 2
        assert repository.resolveDataset("chat").name == "chat.jsonl"
        with pytest.raises(ValidationError):
            repository.resolveDataset("../chat")


class TestChatTemplate:
    """Training, evaluation and chat share one transcript format."""

    def test_prompt_ends_with_assistant_marker_and_default_system(self) -> None:
        prompt = buildChatPrompt([{"role": "user", "content": "Salut"}])

        assert prompt.startswith("system: ")
        assert prompt.endswith("assistant:")
        assert "\nuser: Salut<|endoftext|>\nassistant:" in prompt

    def test_encoder_masks_prompt_and_marks_assistant_targets(self) -> None:
        tokenizer = FakeTokenizer()

        tokens, trainable = encodeChatExample(
            tokenizer,
            EXAMPLES[0]["messages"],  # type: ignore[arg-type]
        )

        assert len(tokens) == len(trainable)
        assert tokens[-1] == tokenizer.eosTokenId
        assert trainable[-1] is True
        assert any(trainable)
        assert not all(trainable)
        firstTrainable = trainable.index(True)
        assert all(not flag for flag in trainable[:firstTrainable])


class TestSftChatDataset:
    """Dataset split and shifted window labels."""

    def test_val_ratio_split_is_deterministic_and_disjoint(self, tmp_path: Path) -> None:
        path = _writeExamples(tmp_path / "chat.jsonl", EXAMPLES)
        tokenizer = FakeTokenizer()

        train = SftChatDataset(path, tokenizer, seqLen=16, split="train", valRatio=0.5)
        val = SftChatDataset(path, tokenizer, seqLen=16, split="val", valRatio=0.5)
        valAgain = SftChatDataset(path, tokenizer, seqLen=16, split="val", valRatio=0.5)

        assert train.exampleCount == 1
        assert val.exampleCount == 1
        assert val.exampleCount == valAgain.exampleCount

    def test_windows_mask_prompt_tokens_and_keep_assistant_labels(self, tmp_path: Path) -> None:
        path = _writeExamples(tmp_path / "chat.jsonl", EXAMPLES[:1])
        tokenizer = FakeTokenizer()
        dataset = SftChatDataset(
            path,
            tokenizer,
            seqLen=8,
            split="train",
            valRatio=0.5,
            vocabSize=tokenizer.vocabSize,
        )

        windows = list(dataset)

        assert len(windows) == len(dataset)
        assert windows
        for window in windows:
            assert window["input_ids"].shape == (8,)
            assert window["labels"].shape == (8,)
            assert (window["labels"] != IGNORE_INDEX).any()
        firstLabels = windows[0]["labels"].tolist()
        assert firstLabels[0] == IGNORE_INDEX

    def test_dataset_rejects_vocabulary_smaller_than_tokens(self, tmp_path: Path) -> None:
        path = _writeExamples(tmp_path / "chat.jsonl", EXAMPLES[:1])

        with pytest.raises(ValueError, match="vocabulary size"):
            SftChatDataset(path, FakeTokenizer(), seqLen=8, vocabSize=4)


class TestSftTraining:
    """TrainingService runs a tiny SFT job end to end."""

    def test_sft_training_completes_with_chat_dataset(self, tmp_path: Path) -> None:
        datasetPath = _writeExamples(tmp_path / "sft" / "chat.jsonl", EXAMPLES)
        service = TrainingService(
            modelFactory=cpuModelFactory,
            tokenizerRepo=FakeTokenizerRepository(),
            checkpointRepo=CheckpointRepository(tmp_path / "checkpoints"),
            corpusRepo=CorpusRepository(tmp_path / "corpus"),
            jobRepo=JobRepository(),
            workerPool=InlineWorkerPool(),
            gpuCoordinator=GPUExecutionCoordinator(),
            defaultCheckpointDir=tmp_path / "runs",
        )
        config = tinyTrainingConfig(
            trainingMode="sft",
            sftDatasetPath=datasetPath,
            checkpointDir=tmp_path / "runs",
            numWorkers=0,
            dtype="fp32",
            compileModel=False,
            maxSteps=2,
            evalInterval=1,
            checkpointInterval=1,
            logInterval=0,
        )

        job = service.startTraining(config, "user-1")

        assert job.status is JobStatus.COMPLETED, job.error
        assert job.result is not None
        assert job.result["steps"] == 2

    def test_sft_requires_tokenizer(self, tmp_path: Path) -> None:
        datasetPath = _writeExamples(tmp_path / "sft" / "chat.jsonl", EXAMPLES)
        service = TrainingService(
            modelFactory=cpuModelFactory,
            tokenizerRepo=TokenizerRepository(tmp_path / "tokenizer"),
            checkpointRepo=CheckpointRepository(tmp_path / "checkpoints"),
            corpusRepo=CorpusRepository(tmp_path / "corpus"),
            jobRepo=JobRepository(),
            workerPool=InlineWorkerPool(),
            gpuCoordinator=GPUExecutionCoordinator(),
            defaultCheckpointDir=tmp_path / "runs",
        )
        config = tinyTrainingConfig(trainingMode="sft", sftDatasetPath=datasetPath)

        with pytest.raises(ValidationError, match="Tokenizer requis"):
            service.startTraining(config, "user-1")

    def test_sft_requires_dataset(self, tmp_path: Path) -> None:
        service = TrainingService(
            modelFactory=cpuModelFactory,
            tokenizerRepo=FakeTokenizerRepository(),
            checkpointRepo=CheckpointRepository(tmp_path / "checkpoints"),
            corpusRepo=CorpusRepository(tmp_path / "corpus"),
            jobRepo=JobRepository(),
            workerPool=InlineWorkerPool(),
            gpuCoordinator=GPUExecutionCoordinator(),
            defaultCheckpointDir=tmp_path / "runs",
        )
        config = tinyTrainingConfig(trainingMode="sft", sftDatasetPath=None)

        with pytest.raises(ValidationError, match="Dataset SFT requis"):
            service.startTraining(config, "user-1")
