# apps/modules/tokenizer/pipelines/tokenizerTrainerPipeline.py
"""Train a byte-level BPE tokenizer on clean corpus texts."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from itertools import chain

from tokenizers import Tokenizer, decoders, models, pre_tokenizers, processors, trainers
from tokenizers.normalizers import NFKC, Sequence

from apps.modules.shared.kernel.exceptions import ValidationError

from ..models.tokenizerModel import TokenizerConfig, VocabInfo

STATS_SAMPLE_DOCS = 200
STATS_SAMPLE_CHARS = 200_000


class TokenizerTrainer:
    """Build, train and evaluate one BPE tokenizer."""

    def __init__(self, config: TokenizerConfig) -> None:
        self._config = config
        self._hfTokenizer = self._buildTokenizer()

    @property
    def hfTokenizer(self) -> Tokenizer:
        """Underlying Hugging Face tokenizer, ready to be saved."""
        return self._hfTokenizer

    def _buildTokenizer(self) -> Tokenizer:
        tokenizer = Tokenizer(models.BPE(unk_token="<|unk|>"))
        tokenizer.normalizer = Sequence([NFKC()])
        tokenizer.pre_tokenizer = pre_tokenizers.ByteLevel(
            add_prefix_space=self._config.addPrefixSpace
        )
        tokenizer.decoder = decoders.ByteLevel()
        tokenizer.post_processor = processors.ByteLevel(trim_offsets=self._config.trimWhitespace)
        return tokenizer

    def train(self, corpusIterator: Iterable[str]) -> VocabInfo:
        """Train on a stream of texts and return vocabulary metadata.

        Texts are streamed into the BPE trainer instead of being loaded into
        memory. Statistics (compression ratio, OOV rate) are measured on a
        bounded sample so large corpora do not exhaust RAM.
        """
        iterator = iter(corpusIterator)
        firstText: str | None = None
        for text in iterator:
            if text and text.strip():
                firstText = text
                break

        if firstText is None:
            raise ValidationError(
                "Corpus vide: impossible d'entrainer le tokenizer",
            )

        sampleTexts: list[str] = []
        sampleChars = 0

        def streamedTexts() -> Iterator[str]:
            nonlocal sampleChars
            for text in chain((firstText,), iterator):
                if not text or not text.strip():
                    continue
                if len(sampleTexts) < STATS_SAMPLE_DOCS and sampleChars < STATS_SAMPLE_CHARS:
                    sampleTexts.append(text)
                    sampleChars += len(text)
                yield text

        trainer = trainers.BpeTrainer(
            vocab_size=self._config.vocabSize,
            min_frequency=self._config.minFrequency,
            special_tokens=list(self._config.specialTokens),
            show_progress=self._config.showProgress,
        )
        self._hfTokenizer.train_from_iterator(
            streamedTexts(),
            trainer=trainer,
        )
        return self._computeVocabInfo(sampleTexts)

    def _computeVocabInfo(self, texts: list[str]) -> VocabInfo:
        vocab = self._hfTokenizer.get_vocab()
        specialTokenIds = {
            token: vocab[token] for token in self._config.specialTokens if token in vocab
        }

        encodedSequences = self._encodeAll(texts)
        totalChars = sum(len(text) for text in texts)
        totalTokens = sum(len(sequence) for sequence in encodedSequences)
        compressionRatio = totalChars / totalTokens if totalTokens else 0.0

        unkTokenId = specialTokenIds.get("<|unk|>")
        oovCount = sum(
            1 for sequence in encodedSequences for tokenId in sequence if tokenId == unkTokenId
        )
        oovRate = oovCount / totalTokens if totalTokens else 0.0

        return VocabInfo(
            vocabSize=len(vocab),
            specialTokenIds=specialTokenIds,
            compressionRatio=compressionRatio,
            oovRate=oovRate,
            trainedAt=datetime.now(UTC),
            configHash=self._config.configHash(),
        )

    def _encodeAll(self, texts: list[str]) -> list[list[int]]:
        with ThreadPoolExecutor(max_workers=self._config.numThreads) as executor:
            return list(executor.map(self._encodeOne, texts))

    def _encodeOne(self, text: str) -> list[int]:
        return list(self._hfTokenizer.encode(text).ids)
