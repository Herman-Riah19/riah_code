"""Tests for Riah <-> Hugging Face GPT-2 checkpoint conversion."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import torch
from tinyModel import tinyGenerationOptions, tinyModelConfig

from apps.modules.model.ml.modelRunner import ModelRunner
from apps.modules.model.models.modelConfig import ModelConfig
from apps.modules.model.tools.hfCheckpointConverter import (
    CONFIG_FILE_NAME,
    GENERATION_CONFIG_FILE_NAME,
    README_FILE_NAME,
    SAFETENSORS_FILE_NAME,
    TOKENIZER_CONFIG_FILE_NAME,
    TOKENIZER_FILE_NAME,
    buildHfConfig,
    buildRiahConfigFromHf,
    convertHfStateToRiah,
    convertRiahStateToHf,
    loadHfStateDict,
    validateExportableConfig,
    writeHfExport,
)
from apps.modules.shared.kernel.exceptions import ValidationError


def gpt2ModelConfig(**overrides: object) -> ModelConfig:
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


def randomStateDict(config: ModelConfig) -> dict[str, torch.Tensor]:
    """Build a deterministic non-trivial state dict for the config."""
    runner = ModelRunner(config, device=torch.device("cpu"))
    generator = torch.Generator().manual_seed(123)
    with torch.no_grad():
        for parameter in runner.model.parameters():
            parameter.copy_(torch.randn(parameter.shape, generator=generator) * 0.05)
    return {key: value.detach().clone() for key, value in runner.model.state_dict().items()}


def writeTokenizerFile(tmp_path: Path) -> Path:
    """Create a minimal tokenizer.json fixture."""
    path = tmp_path / "tokenizer.json"
    path.write_text('{"version": "1.0"}\n', encoding="utf-8")
    return path


class TestHfConfigConversion:
    """Config validation and GPT-2 config mapping."""

    def test_build_hf_config_matches_gpt2_contract(self) -> None:
        config = gpt2ModelConfig()

        payload = buildHfConfig(config, tinyGenerationOptions(maxTokens=12))

        assert payload["architectures"] == ["GPT2LMHeadModel"]
        assert payload["model_type"] == "gpt2"
        assert payload["vocab_size"] == config.vocabSize
        assert payload["n_positions"] == config.maxSeqLen
        assert payload["n_ctx"] == config.maxSeqLen
        assert payload["n_embd"] == config.dim
        assert payload["n_layer"] == config.nLayers
        assert payload["n_head"] == config.nHeads
        assert payload["n_inner"] == config.resolvedDimFF
        assert payload["activation_function"] == "gelu"
        assert payload["layer_norm_epsilon"] == config.normEps
        assert payload["tie_word_embeddings"] is True
        assert payload["riah_generation"]["maxTokens"] == 12

    @pytest.mark.parametrize(
        "overrides",
        [
            {"useRoPE": True},
            {"normType": "rmsnorm"},
            {"activation": "swiglu"},
            {"nKvHeads": 1},
        ],
    )
    def test_rejects_non_gpt2_architectures(self, overrides: dict[str, object]) -> None:
        config = gpt2ModelConfig(**overrides)

        with pytest.raises(ValidationError) as error:
            validateExportableConfig(config)

        assert "Architecture non supportee" in error.value.message
        assert error.value.details["reasons"]

    def test_rejects_invalid_export_in_build_and_convert(self) -> None:
        config = gpt2ModelConfig(useRoPE=True)
        state = randomStateDict(gpt2ModelConfig())

        with pytest.raises(ValidationError):
            buildHfConfig(config)
        with pytest.raises(ValidationError):
            convertRiahStateToHf(state, config)

    def test_build_riah_config_from_hf_config(self) -> None:
        hfConfig = {
            "model_type": "gpt2",
            "vocab_size": 50257,
            "n_positions": 1024,
            "n_ctx": 1024,
            "n_embd": 768,
            "n_layer": 12,
            "n_head": 12,
            "n_inner": 3072,
            "activation_function": "gelu",
            "layer_norm_epsilon": 1e-5,
            "attn_pdrop": 0.1,
            "resid_pdrop": 0.1,
            "initializer_range": 0.02,
            "tie_word_embeddings": True,
            "bos_token_id": 50256,
            "eos_token_id": 50256,
            "pad_token_id": 50256,
        }

        config = buildRiahConfigFromHf(hfConfig)

        assert config.vocabSize == 50257
        assert config.maxSeqLen == 1024
        assert config.nLayers == 12
        assert config.nHeads == 12
        assert config.dim == 768
        assert config.dimFF == 3072
        assert config.normType == "layernorm"
        assert config.activation == "gelu"
        assert config.useRoPE is False
        assert config.tieEmbeddings is True
        assert config.eosTokenId == 50256

    def test_build_riah_config_defaults_n_inner_to_four_dim(self) -> None:
        config = buildRiahConfigFromHf(
            {
                "model_type": "gpt2",
                "vocab_size": 64,
                "n_positions": 32,
                "n_embd": 16,
                "n_layer": 2,
                "n_head": 2,
            }
        )

        assert config.dimFF == 64
        assert config.eosTokenId == 50_256
        assert config.padTokenId == 0
        assert config.bosTokenId is None

    def test_rejects_non_gpt2_model_type(self) -> None:
        with pytest.raises(ValidationError) as error:
            buildRiahConfigFromHf({"model_type": "llama"})

        assert "GPT-2" in error.value.message

    def test_rejects_unsupported_activation(self) -> None:
        with pytest.raises(ValidationError) as error:
            buildRiahConfigFromHf(
                {
                    "model_type": "gpt2",
                    "activation_function": "relu",
                    "vocab_size": 64,
                    "n_embd": 16,
                    "n_layer": 2,
                    "n_head": 2,
                }
            )

        assert "activation" in error.value.message.lower()


class TestHfStateRoundTrip:
    """Lossless mapping between Riah and GPT-2 tensor names."""

    def test_roundtrip_tied_embeddings_is_lossless(self) -> None:
        config = gpt2ModelConfig()
        state = randomStateDict(config)
        assert "lmHead.weight" not in state

        hfState = convertRiahStateToHf(state, config)

        assert "transformer.wte.weight" in hfState
        assert "transformer.wpe.weight" in hfState
        assert "transformer.h.0.attn.c_attn.weight" in hfState
        assert "transformer.h.0.mlp.c_fc.weight" in hfState
        assert "lm_head.weight" not in hfState

        restoredConfig = buildRiahConfigFromHf(buildHfConfig(config))
        restored = convertHfStateToRiah(hfState, restoredConfig)

        assert set(restored) == set(state)
        for key, tensor in state.items():
            torch.testing.assert_close(restored[key], tensor)

    def test_roundtrip_untied_embeddings_keeps_lm_head(self) -> None:
        config = gpt2ModelConfig(tieEmbeddings=False)
        state = randomStateDict(config)
        assert "lmHead.weight" in state

        hfState = convertRiahStateToHf(state, config)
        restored = convertHfStateToRiah(hfState, buildRiahConfigFromHf(buildHfConfig(config)))

        assert "lm_head.weight" in hfState
        assert set(restored) == set(state)
        for key, tensor in state.items():
            torch.testing.assert_close(restored[key], tensor)

    def test_bias_free_export_fills_zero_biases(self) -> None:
        config = gpt2ModelConfig(useBias=False)
        state = randomStateDict(config)

        hfState = convertRiahStateToHf(state, config)

        cAttnBias = hfState["transformer.h.0.attn.c_attn.bias"]
        assert cAttnBias.shape == (3 * config.dim,)
        assert torch.count_nonzero(cAttnBias) == 0
        assert torch.count_nonzero(hfState["transformer.h.0.attn.c_proj.bias"]) == 0

    def test_convert_strips_compile_prefixes(self) -> None:
        config = gpt2ModelConfig()
        state = randomStateDict(config)
        wrapped = {f"_orig_mod.{key}": value for key, value in state.items()}

        hfState = convertRiahStateToHf(wrapped, config)

        assert hfState["transformer.wte.weight"].shape == (config.vocabSize, config.dim)

    def test_missing_weight_raises_validation_error(self) -> None:
        config = gpt2ModelConfig()
        state = randomStateDict(config)
        del state["finalNorm.norm.bias"]

        with pytest.raises(ValidationError) as error:
            convertRiahStateToHf(state, config)

        assert error.value.details["missingKey"] == "finalNorm.norm.bias"


class TestHfExportFolder:
    """Full folder export and re-reading."""

    def test_write_export_produces_complete_folder(self, tmp_path: Path) -> None:
        config = gpt2ModelConfig()
        state = randomStateDict(config)
        tokenizerPath = writeTokenizerFile(tmp_path)
        outputDir = tmp_path / "export"

        files = writeHfExport(
            outputDir,
            config,
            state,
            tokenizerPath,
            generationOptions=tinyGenerationOptions(maxTokens=9),
            metadata={
                "checkpointId": "ckpt-1",
                "modelName": "tiny-test",
                "step": 4,
                "trainingMode": "pretrain",
            },
        )

        weightsFiles = [
            name for name in files if name in {SAFETENSORS_FILE_NAME, "pytorch_model.bin"}
        ]
        assert len(weightsFiles) == 1
        expectedFiles = [
            CONFIG_FILE_NAME,
            weightsFiles[0],
            TOKENIZER_FILE_NAME,
            TOKENIZER_CONFIG_FILE_NAME,
            GENERATION_CONFIG_FILE_NAME,
            README_FILE_NAME,
        ]
        assert files == expectedFiles
        assert all((outputDir / name).is_file() for name in expectedFiles)

        configPayload = json.loads((outputDir / CONFIG_FILE_NAME).read_text(encoding="utf-8"))
        assert configPayload["model_type"] == "gpt2"
        assert configPayload["architectures"] == ["GPT2LMHeadModel"]
        assert configPayload["riah_generation"]["maxTokens"] == 9

        generationPayload = json.loads(
            (outputDir / GENERATION_CONFIG_FILE_NAME).read_text(encoding="utf-8")
        )
        assert generationPayload["max_new_tokens"] == 9
        assert generationPayload["eos_token_id"] == config.eosTokenId

        tokenizerConfig = json.loads(
            (outputDir / TOKENIZER_CONFIG_FILE_NAME).read_text(encoding="utf-8")
        )
        assert tokenizerConfig["tokenizer_class"] == "PreTrainedTokenizerFast"
        assert "chat_template" in tokenizerConfig
        assert (outputDir / TOKENIZER_FILE_NAME).read_bytes() == tokenizerPath.read_bytes()

        card = (outputDir / README_FILE_NAME).read_text(encoding="utf-8")
        assert "ckpt-1" in card
        assert "tiny-test" in card
        assert "GPT2LMHeadModel" in card

    def test_load_export_reads_tensors_and_config(self, tmp_path: Path) -> None:
        config = gpt2ModelConfig()
        state = randomStateDict(config)
        outputDir = tmp_path / "export"
        writeHfExport(outputDir, config, state, writeTokenizerFile(tmp_path))

        tensors, hfConfig = loadHfStateDict(outputDir)

        assert hfConfig["model_type"] == "gpt2"
        assert "transformer.wte.weight" in tensors
        torch.testing.assert_close(
            tensors["transformer.wte.weight"],
            state["embedding.embedding.weight"],
        )

    def test_export_requires_tokenizer(self, tmp_path: Path) -> None:
        config = gpt2ModelConfig()
        state = randomStateDict(config)

        with pytest.raises(ValidationError, match="Tokenizer"):
            writeHfExport(
                tmp_path / "export",
                config,
                state,
                tmp_path / "missing-tokenizer.json",
            )

        assert not (tmp_path / "export").exists()

    def test_load_rejects_missing_config(self, tmp_path: Path) -> None:
        directory = tmp_path / "empty"
        directory.mkdir()

        with pytest.raises(ValidationError, match="config.json"):
            loadHfStateDict(directory)

    def test_load_rejects_missing_weights(self, tmp_path: Path) -> None:
        directory = tmp_path / "config-only"
        directory.mkdir()
        (directory / CONFIG_FILE_NAME).write_text('{"model_type": "gpt2"}\n', encoding="utf-8")

        with pytest.raises(ValidationError, match="Poids"):
            loadHfStateDict(directory)
