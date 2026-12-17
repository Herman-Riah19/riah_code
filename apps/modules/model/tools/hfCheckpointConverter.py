"""Convert Riah Code Transformer weights to and from Hugging Face GPT-2."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import torch

from apps.modules.shared.chatTemplate import (
    ASSISTANT_MARKER,
    DEFAULT_SYSTEM_PROMPT,
    EOS_TOKEN,
)
from apps.modules.shared.kernel.exceptions import ValidationError

from ..models.generationModel import GenerationOptions
from ..models.modelConfig import ModelConfig

GPT2_MODEL_TYPE = "gpt2"
TOKENIZER_FILE_NAME = "tokenizer.json"
TOKENIZER_CONFIG_FILE_NAME = "tokenizer_config.json"
CONFIG_FILE_NAME = "config.json"
SAFETENSORS_FILE_NAME = "model.safetensors"
PYTORCH_BIN_FILE_NAME = "pytorch_model.bin"
GENERATION_CONFIG_FILE_NAME = "generation_config.json"
README_FILE_NAME = "README.md"
SPECIAL_TOKENS = ("<|endoftext|>", "<|pad|>", "<|unk|>")

CHAT_JINJA_TEMPLATE = (
    "{% for message in messages %}"
    "{{ message['role'] }}: {{ message['content'] }}" + EOS_TOKEN + "\n"
    "{% endfor %}"
    "{% if add_generation_prompt %}" + ASSISTANT_MARKER + "{% endif %}"
)


def validateExportableConfig(config: ModelConfig) -> None:
    """Reject architectures that cannot be represented as GPT-2 weights."""
    reasons: list[str] = []
    if config.useRoPE:
        reasons.append("RoPE doit etre desactive (useRoPE=False) pour un export GPT-2")
    if config.normType != "layernorm":
        reasons.append("normType doit etre 'layernorm' pour un export GPT-2")
    if config.activation != "gelu":
        reasons.append("activation doit etre 'gelu' pour un export GPT-2")
    if config.resolvedKvHeads != config.nHeads:
        reasons.append("GQA (nKvHeads < nHeads) n'est pas supporte par l'export GPT-2")
    if reasons:
        raise ValidationError(
            "Architecture non supportee pour l'export Hugging Face",
            details={"reasons": reasons, "modelConfig": config.toDict()},
        )


def buildHfConfig(
    config: ModelConfig,
    generationOptions: GenerationOptions | None = None,
) -> dict[str, Any]:
    """Build a ``GPT2Config``-compatible ``config.json`` payload."""
    validateExportableConfig(config)
    payload: dict[str, Any] = {
        "architectures": ["GPT2LMHeadModel"],
        "model_type": GPT2_MODEL_TYPE,
        "vocab_size": config.vocabSize,
        "n_positions": config.maxSeqLen,
        "n_ctx": config.maxSeqLen,
        "n_embd": config.dim,
        "n_layer": config.nLayers,
        "n_head": config.nHeads,
        "n_inner": config.resolvedDimFF,
        "activation_function": "gelu",
        "resid_pdrop": config.residDropout,
        "embd_pdrop": 0.0,
        "attn_pdrop": config.attnDropout,
        "layer_norm_epsilon": config.normEps,
        "initializer_range": config.initStd,
        "bos_token_id": config.bosTokenId,
        "eos_token_id": config.eosTokenId,
        "pad_token_id": config.padTokenId,
        "tie_word_embeddings": config.tieEmbeddings,
    }
    if generationOptions is not None:
        payload["riah_generation"] = generationOptions.toDict()
    return payload


def buildGenerationConfig(
    config: ModelConfig,
    options: GenerationOptions | None = None,
) -> dict[str, Any]:
    """Build the ``generation_config.json`` payload."""
    resolved = options or GenerationOptions()
    return {
        "bos_token_id": config.bosTokenId,
        "eos_token_id": config.eosTokenId,
        "pad_token_id": config.padTokenId,
        "max_length": config.maxSeqLen,
        "max_new_tokens": resolved.maxTokens,
        "do_sample": resolved.temperature > 0,
        "temperature": resolved.temperature,
        "top_k": resolved.topK if resolved.topK is not None else 0,
        "top_p": resolved.topP,
        "repetition_penalty": resolved.repetitionPenalty,
    }


def buildTokenizerConfig() -> dict[str, Any]:
    """Build the ``tokenizer_config.json`` payload with the Riah chat template."""
    return {
        "tokenizer_class": "PreTrainedTokenizerFast",
        "bos_token": None,
        "eos_token": EOS_TOKEN,
        "pad_token": "<|pad|>",
        "unk_token": "<|unk|>",
        "additional_special_tokens": list(SPECIAL_TOKENS),
        "chat_template": CHAT_JINJA_TEMPLATE,
        "system_prompt": DEFAULT_SYSTEM_PROMPT,
        "model_max_length": 1024,
    }


def convertRiahStateToHf(
    stateDict: Mapping[str, torch.Tensor],
    config: ModelConfig,
) -> dict[str, torch.Tensor]:
    """Map a Riah ``TransformerLM`` state dict to GPT-2 tensor names."""
    validateExportableConfig(config)
    state = _stripStatePrefixes(stateDict)
    prefix = "transformer."
    tensors: dict[str, torch.Tensor] = {}

    wte = _requireTensor(state, "embedding.embedding.weight")
    wpe = _requireTensor(state, "positionEmbedding.weight")
    _assignTensor(tensors, f"{prefix}wte.weight", wte)
    _assignTensor(tensors, f"{prefix}wpe.weight", wpe)

    finalWeight = _requireTensor(state, "finalNorm.norm.weight")
    finalBias = _requireTensor(state, "finalNorm.norm.bias")
    _assignTensor(tensors, f"{prefix}ln_f.weight", finalWeight)
    _assignTensor(tensors, f"{prefix}ln_f.bias", finalBias)

    for layerIndex in range(config.nLayers):
        blockPrefix = f"blocks.{layerIndex}."
        hfPrefix = f"{prefix}h.{layerIndex}."
        _assignTensor(
            tensors,
            f"{hfPrefix}ln_1.weight",
            _requireTensor(state, f"{blockPrefix}attnNorm.norm.weight"),
        )
        _assignTensor(
            tensors,
            f"{hfPrefix}ln_1.bias",
            _requireTensor(state, f"{blockPrefix}attnNorm.norm.bias"),
        )
        _assignTensor(
            tensors,
            f"{hfPrefix}ln_2.weight",
            _requireTensor(state, f"{blockPrefix}ffnNorm.norm.weight"),
        )
        _assignTensor(
            tensors,
            f"{hfPrefix}ln_2.bias",
            _requireTensor(state, f"{blockPrefix}ffnNorm.norm.bias"),
        )

        qWeight = _requireTensor(state, f"{blockPrefix}attention.qProj.weight")
        kWeight = _requireTensor(state, f"{blockPrefix}attention.kProj.weight")
        vWeight = _requireTensor(state, f"{blockPrefix}attention.vProj.weight")
        _assignTensor(
            tensors,
            f"{hfPrefix}attn.c_attn.weight",
            torch.cat(
                (qWeight.transpose(0, 1), kWeight.transpose(0, 1), vWeight.transpose(0, 1)),
                dim=1,
            ),
        )
        qBias = _optionalBias(state, f"{blockPrefix}attention.qProj.bias", config.dim)
        kBias = _optionalBias(state, f"{blockPrefix}attention.kProj.bias", config.dim)
        vBias = _optionalBias(state, f"{blockPrefix}attention.vProj.bias", config.dim)
        _assignTensor(tensors, f"{hfPrefix}attn.c_attn.bias", torch.cat((qBias, kBias, vBias)))

        oWeight = _requireTensor(state, f"{blockPrefix}attention.oProj.weight")
        _assignTensor(tensors, f"{hfPrefix}attn.c_proj.weight", oWeight.transpose(0, 1))
        oBias = _optionalBias(state, f"{blockPrefix}attention.oProj.bias", config.dim)
        _assignTensor(tensors, f"{hfPrefix}attn.c_proj.bias", oBias)

        upWeight = _requireTensor(state, f"{blockPrefix}feedForward.upProj.weight")
        downWeight = _requireTensor(state, f"{blockPrefix}feedForward.downProj.weight")
        _assignTensor(tensors, f"{hfPrefix}mlp.c_fc.weight", upWeight.transpose(0, 1))
        _assignTensor(
            tensors,
            f"{hfPrefix}mlp.c_fc.bias",
            _optionalBias(state, f"{blockPrefix}feedForward.upProj.bias", config.resolvedDimFF),
        )
        _assignTensor(tensors, f"{hfPrefix}mlp.c_proj.weight", downWeight.transpose(0, 1))
        _assignTensor(
            tensors,
            f"{hfPrefix}mlp.c_proj.bias",
            _optionalBias(state, f"{blockPrefix}feedForward.downProj.bias", config.dim),
        )

    if not config.tieEmbeddings:
        lmHeadWeight = _requireTensor(state, "lmHead.weight")
        _assignTensor(tensors, "lm_head.weight", lmHeadWeight)
    return tensors


def writeHfExport(
    outputDir: Path,
    config: ModelConfig,
    stateDict: Mapping[str, torch.Tensor],
    tokenizerPath: Path,
    generationOptions: GenerationOptions | None = None,
    metadata: Mapping[str, Any] | None = None,
) -> list[str]:
    """Write a full Hugging Face export folder and return its file names."""
    if not tokenizerPath.is_file():
        raise ValidationError(
            "Tokenizer requis pour l'export Hugging Face",
            details={"path": str(tokenizerPath)},
        )
    hfConfig = buildHfConfig(config, generationOptions)
    hfTensors = convertRiahStateToHf(stateDict, config)

    outputDir.mkdir(parents=True, exist_ok=True)
    files: list[str] = []

    _writeJson(outputDir / CONFIG_FILE_NAME, hfConfig)
    files.append(CONFIG_FILE_NAME)

    safetensorsPath = outputDir / SAFETENSORS_FILE_NAME
    try:
        from safetensors.torch import (  # type: ignore[import-not-found]  # noqa: PLC0415
            save_file,
        )

        save_file(hfTensors, str(safetensorsPath))
        files.append(SAFETENSORS_FILE_NAME)
    except ImportError:  # pragma: no cover - safetensors is a declared dependency
        torch.save(hfTensors, outputDir / PYTORCH_BIN_FILE_NAME)
        files.append(PYTORCH_BIN_FILE_NAME)

    (outputDir / TOKENIZER_FILE_NAME).write_bytes(tokenizerPath.read_bytes())
    files.append(TOKENIZER_FILE_NAME)

    _writeJson(outputDir / TOKENIZER_CONFIG_FILE_NAME, buildTokenizerConfig())
    files.append(TOKENIZER_CONFIG_FILE_NAME)

    _writeJson(
        outputDir / GENERATION_CONFIG_FILE_NAME,
        buildGenerationConfig(config, generationOptions),
    )
    files.append(GENERATION_CONFIG_FILE_NAME)

    (outputDir / README_FILE_NAME).write_text(
        buildModelCard(config, metadata or {}),
        encoding="utf-8",
    )
    files.append(README_FILE_NAME)
    return files


def buildModelCard(
    config: ModelConfig,
    metadata: Mapping[str, Any],
) -> str:
    """Render a Markdown model card for an exported checkpoint."""
    checkpointId = str(metadata.get("checkpointId", "checkpoint"))
    modelName = str(metadata.get("modelName") or "riah-code")
    step = metadata.get("step", "n/a")
    epoch = metadata.get("epoch", "n/a")
    loss = metadata.get("loss")
    valLoss = metadata.get("valLoss")
    trainingMode = metadata.get("trainingMode", "pretrain")
    licenseName = str(metadata.get("license", "MIT"))
    params = config.nParams

    lines = [
        f"# Riah Code — {checkpointId}",
        "",
        "Checkpoint exporté depuis Riah Code au format Hugging Face `GPT2LMHeadModel`.",
        "",
        "## Architecture",
        "",
        "| Paramètre | Valeur |",
        "|---|---|",
        f"| Modèle | `{modelName}` |",
        f"| Paramètres | {params:,} |",
        f"| Vocabulaire | {config.vocabSize} |",
        f"| Contexte | {config.maxSeqLen} |",
        f"| Couches | {config.nLayers} |",
        f"| Têtes | {config.nHeads} |",
        f"| Dimension | {config.dim} |",
        "",
        "## Entraînement",
        "",
        "| Métrique | Valeur |",
        "|---|---|",
        f"| Mode | `{trainingMode}` |",
        f"| Step | {step} |",
        f"| Epoch | {epoch} |",
        f"| Loss | {loss if loss is not None else 'n/a'} |",
        f"| Val loss | {valLoss if valLoss is not None else 'n/a'} |",
        "",
        "## Utilisation",
        "",
        "```python",
        "from transformers import AutoModelForCausalLM, AutoTokenizer",
        "",
        f'model = AutoModelForCausalLM.from_pretrained("{checkpointId}-hf")',
        f'tokenizer = AutoTokenizer.from_pretrained("{checkpointId}-hf")',
        'outputs = model.generate(**tokenizer("Bonjour", return_tensors="pt"))',
        "print(tokenizer.decode(outputs[0]))",
        "```",
        "",
        "## Licence",
        "",
        licenseName,
        "",
    ]
    return "\n".join(lines)


def buildRiahConfigFromHf(hfConfig: Mapping[str, Any]) -> ModelConfig:
    """Translate a Hugging Face GPT-2 config into a Riah ``ModelConfig``."""
    modelType = str(hfConfig.get("model_type", GPT2_MODEL_TYPE))
    if modelType != GPT2_MODEL_TYPE:
        raise ValidationError(
            "Seuls les checkpoints GPT-2 peuvent etre importes",
            details={"modelType": modelType},
        )
    activation = str(hfConfig.get("activation_function", "gelu"))
    if activation not in {"gelu"}:
        raise ValidationError(
            "Fonction d'activation non supportee pour l'import GPT-2",
            details={"activationFunction": activation},
        )
    nEmbd = int(hfConfig["n_embd"])
    nInner = hfConfig.get("n_inner")
    eosTokenId = hfConfig.get("eos_token_id", 50_256)
    bosTokenId = hfConfig.get("bos_token_id")
    padTokenId = hfConfig.get("pad_token_id")
    return ModelConfig(
        vocabSize=int(hfConfig["vocab_size"]),
        maxSeqLen=int(hfConfig.get("n_positions", hfConfig.get("n_ctx", 1024))),
        nLayers=int(hfConfig["n_layer"]),
        nHeads=int(hfConfig["n_head"]),
        nKvHeads=None,
        dim=nEmbd,
        dimFF=int(nInner) if nInner is not None else 4 * nEmbd,
        normType="layernorm",
        normEps=float(hfConfig.get("layer_norm_epsilon", 1e-5)),
        attnDropout=float(hfConfig.get("attn_pdrop", 0.0)),
        residDropout=float(hfConfig.get("resid_pdrop", 0.0)),
        useBias=True,
        useRoPE=False,
        activation="gelu",
        tieEmbeddings=bool(hfConfig.get("tie_word_embeddings", True)),
        initStd=float(hfConfig.get("initializer_range", 0.02)),
        dtype="fp32",
        eosTokenId=int(eosTokenId) if eosTokenId is not None else 50_256,
        bosTokenId=int(bosTokenId) if bosTokenId is not None else None,
        padTokenId=int(padTokenId) if padTokenId is not None else 0,
    )


def convertHfStateToRiah(
    hfState: Mapping[str, torch.Tensor],
    config: ModelConfig,
) -> dict[str, torch.Tensor]:
    """Map GPT-2 tensors to Riah ``TransformerLM`` state dict keys."""
    state = _stripStatePrefixes(hfState, prefixes=("transformer.",))
    tensors: dict[str, torch.Tensor] = {}

    _assignTensor(
        tensors,
        "embedding.embedding.weight",
        _requireTensor(state, "wte.weight"),
    )
    _assignTensor(
        tensors,
        "positionEmbedding.weight",
        _requireTensor(state, "wpe.weight"),
    )
    _assignTensor(
        tensors,
        "finalNorm.norm.weight",
        _requireTensor(state, "ln_f.weight"),
    )
    _assignTensor(
        tensors,
        "finalNorm.norm.bias",
        _requireTensor(state, "ln_f.bias"),
    )

    for layerIndex in range(config.nLayers):
        sourcePrefix = f"h.{layerIndex}."
        blockPrefix = f"blocks.{layerIndex}."
        _assignTensor(
            tensors,
            f"{blockPrefix}attnNorm.norm.weight",
            _requireTensor(state, f"{sourcePrefix}ln_1.weight"),
        )
        _assignTensor(
            tensors,
            f"{blockPrefix}attnNorm.norm.bias",
            _requireTensor(state, f"{sourcePrefix}ln_1.bias"),
        )
        _assignTensor(
            tensors,
            f"{blockPrefix}ffnNorm.norm.weight",
            _requireTensor(state, f"{sourcePrefix}ln_2.weight"),
        )
        _assignTensor(
            tensors,
            f"{blockPrefix}ffnNorm.norm.bias",
            _requireTensor(state, f"{sourcePrefix}ln_2.bias"),
        )

        cAttnWeight = _requireTensor(state, f"{sourcePrefix}attn.c_attn.weight")
        cAttnBias = _requireTensor(state, f"{sourcePrefix}attn.c_attn.bias")
        qWeight, kWeight, vWeight = cAttnWeight.split(config.dim, dim=1)
        _assignTensor(
            tensors,
            f"{blockPrefix}attention.qProj.weight",
            qWeight.transpose(0, 1),
        )
        _assignTensor(
            tensors,
            f"{blockPrefix}attention.kProj.weight",
            kWeight.transpose(0, 1),
        )
        _assignTensor(
            tensors,
            f"{blockPrefix}attention.vProj.weight",
            vWeight.transpose(0, 1),
        )
        qBias, kBias, vBias = cAttnBias.split(config.dim)
        _assignTensor(tensors, f"{blockPrefix}attention.qProj.bias", qBias)
        _assignTensor(tensors, f"{blockPrefix}attention.kProj.bias", kBias)
        _assignTensor(tensors, f"{blockPrefix}attention.vProj.bias", vBias)

        _assignTensor(
            tensors,
            f"{blockPrefix}attention.oProj.weight",
            _requireTensor(state, f"{sourcePrefix}attn.c_proj.weight").transpose(0, 1),
        )
        _assignTensor(
            tensors,
            f"{blockPrefix}attention.oProj.bias",
            _requireTensor(state, f"{sourcePrefix}attn.c_proj.bias"),
        )

        _assignTensor(
            tensors,
            f"{blockPrefix}feedForward.upProj.weight",
            _requireTensor(state, f"{sourcePrefix}mlp.c_fc.weight").transpose(0, 1),
        )
        _assignTensor(
            tensors,
            f"{blockPrefix}feedForward.upProj.bias",
            _requireTensor(state, f"{sourcePrefix}mlp.c_fc.bias"),
        )
        _assignTensor(
            tensors,
            f"{blockPrefix}feedForward.downProj.weight",
            _requireTensor(state, f"{sourcePrefix}mlp.c_proj.weight").transpose(0, 1),
        )
        _assignTensor(
            tensors,
            f"{blockPrefix}feedForward.downProj.bias",
            _requireTensor(state, f"{sourcePrefix}mlp.c_proj.bias"),
        )

    if config.tieEmbeddings:
        if "lm_head.weight" in state:
            lmHead = state["lm_head.weight"]
            wte = tensors["embedding.embedding.weight"]
            if lmHead.shape != wte.shape:
                raise ValidationError(
                    "Poids lm_head incompatible avec les embeddings lies",
                    details={"lmHeadShape": list(lmHead.shape), "wteShape": list(wte.shape)},
                )
    else:
        _assignTensor(tensors, "lmHead.weight", _requireTensor(state, "lm_head.weight"))
    return tensors


def loadHfStateDict(directory: Path) -> tuple[dict[str, torch.Tensor], dict[str, Any]]:
    """Read an exported folder back into tensors plus its config."""
    configPath = directory / CONFIG_FILE_NAME
    if not configPath.is_file():
        raise ValidationError("config.json introuvable dans le dossier d'export")
    hfConfig: dict[str, Any] = json.loads(configPath.read_text(encoding="utf-8"))

    safetensorsPath = directory / SAFETENSORS_FILE_NAME
    pytorchPath = directory / PYTORCH_BIN_FILE_NAME
    if safetensorsPath.is_file():
        from safetensors.torch import (  # type: ignore[import-not-found]  # noqa: PLC0415
            load_file,
        )

        tensors = load_file(str(safetensorsPath))
    elif pytorchPath.is_file():
        loaded = torch.load(pytorchPath, map_location="cpu", weights_only=True)
        if not isinstance(loaded, dict):
            raise ValidationError("pytorch_model.bin invalide")
        tensors = {str(key): value for key, value in loaded.items()}
    else:
        raise ValidationError("Poids du modele introuvables dans le dossier d'export")
    return tensors, hfConfig


def _stripStatePrefixes(
    stateDict: Mapping[str, torch.Tensor],
    prefixes: tuple[str, ...] = ("module.", "_orig_mod."),
) -> dict[str, torch.Tensor]:
    """Remove DataParallel / torch.compile wrappers from state keys."""
    normalized: dict[str, torch.Tensor] = {}
    for key, value in stateDict.items():
        strippedKey = key
        for prefix in prefixes:
            if strippedKey.startswith(prefix):
                strippedKey = strippedKey[len(prefix) :]
        normalized[strippedKey] = value
    return normalized


def _requireTensor(state: Mapping[str, torch.Tensor], key: str) -> torch.Tensor:
    """Return a required tensor or raise an explicit validation error."""
    tensor = state.get(key)
    if tensor is None:
        raise ValidationError(
            "Poids manquants pour la conversion Hugging Face",
            details={"missingKey": key},
        )
    return tensor


def _optionalBias(
    state: Mapping[str, torch.Tensor],
    key: str,
    size: int,
) -> torch.Tensor:
    """Return an existing bias or zero-fill it for bias-free Riah layers."""
    tensor = state.get(key)
    if tensor is not None:
        return tensor
    reference = next(iter(state.values())) if state else None
    dtype = reference.dtype if reference is not None else torch.float32
    return torch.zeros(size, dtype=dtype)


def _assignTensor(
    tensors: dict[str, torch.Tensor],
    key: str,
    tensor: torch.Tensor,
) -> None:
    """Store a detached contiguous copy so no shared storage is exported."""
    tensors[key] = tensor.detach().contiguous().clone()


def _writeJson(path: Path, payload: Mapping[str, Any]) -> None:
    """Write one indented UTF-8 JSON file."""
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


__all__ = [
    "CHAT_JINJA_TEMPLATE",
    "buildGenerationConfig",
    "buildHfConfig",
    "buildModelCard",
    "buildRiahConfigFromHf",
    "buildTokenizerConfig",
    "convertHfStateToRiah",
    "convertRiahStateToHf",
    "loadHfStateDict",
    "validateExportableConfig",
    "writeHfExport",
]
