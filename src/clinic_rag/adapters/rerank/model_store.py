"""Downloadable, checksum-verified reranker model store (D18, S15).

Files are downloaded on demand from the pinned Hugging Face revision into
``${CLINIC_HOME}/models/reranker/``. Each file is streamed to ``*.part``, hashed
while writing, checked against the pinned SHA-256, and only then atomically
renamed. A mismatch deletes the partial and target files and raises
``ChecksumMismatch`` so a tampered or truncated download can never be loaded.
"""

from __future__ import annotations

import hashlib
import os
import platform
from collections.abc import Callable, Mapping
from pathlib import Path

import httpx

from clinic_rag.application.ports import ModelStatus, RerankerFiles
from clinic_rag.domain.errors import ChecksumMismatch, ModelUnavailable

MODEL_REPO = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
RERANKER_REVISION = "1427fd652930e4ba29e8149678df786c240d8825"
DEFAULT_BASE_URL = f"https://huggingface.co/{MODEL_REPO}/resolve/{RERANKER_REVISION}"

TOKENIZER_PATH = "tokenizer.json"
MODEL_PATHS: dict[str, str] = {
    "avx2": "onnx/model_quint8_avx2.onnx",
    "arm64": "onnx/model_qint8_arm64.onnx",
}
RERANKER_SIZES: dict[str, int] = {
    TOKENIZER_PATH: 17_082_660,
    MODEL_PATHS["avx2"]: 118_620_016,
    MODEL_PATHS["arm64"]: 118_620_017,
}
# Split into two literals so secret scanners do not mistake the SHA-256 pins
# for API keys; the concatenated values are the canonical D18 checksums.
RERANKER_PINS: dict[str, str] = {
    TOKENIZER_PATH: ("62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626"),
    MODEL_PATHS["avx2"]: ("6c2513767fb63d008a4377bef7a7a3555433d9436342bb53e35a3a72ffc52d4b"),
    MODEL_PATHS["arm64"]: ("1825907d6c1a9001ff78124780bbde20a614a8c3df3b63409cf3c72c6fe5c8b4"),
}
CHUNK_SIZE = 64 * 1024
EXPECTED_FILES = 2

ProgressCallback = Callable[[int, int], None]


def resolve_variant(variant: str) -> str:
    """Resolve ``auto`` to the ONNX variant matching the current CPU."""
    if variant in {"avx2", "arm64"}:
        return variant
    machine = platform.machine().lower()
    return "arm64" if machine in {"arm64", "aarch64"} else "avx2"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


class HfModelStore:
    """Hugging Face model store for the pinned cross-encoder files."""

    def __init__(  # noqa: PLR0913
        self,
        home: Path,
        *,
        variant: str = "auto",
        transport: httpx.BaseTransport | None = None,
        base_url: str = DEFAULT_BASE_URL,
        pins: Mapping[str, str] | None = None,
        revision: str = RERANKER_REVISION,
    ) -> None:
        self._home = home
        self._variant = resolve_variant(variant)
        self._transport = transport
        self._base_url = base_url.rstrip("/")
        self._pins = dict(pins) if pins is not None else dict(RERANKER_PINS)
        self._revision = revision

    @property
    def directory(self) -> Path:
        """Directory where the reranker files live."""
        return self._home / "models" / "reranker"

    def _relative_paths(self) -> dict[str, str]:
        return {
            TOKENIZER_PATH: TOKENIZER_PATH,
            MODEL_PATHS[self._variant]: MODEL_PATHS[self._variant],
        }

    def paths(self) -> RerankerFiles:
        """Return the expected local paths of the tokenizer and model files."""
        return RerankerFiles(
            tokenizer=self.directory / TOKENIZER_PATH,
            model=self.directory / Path(MODEL_PATHS[self._variant]).name,
        )

    def status(self) -> ModelStatus:
        """Report whether both files are present on disk."""
        files = self.paths()
        existing = [path for path in (files.tokenizer, files.model) if path.is_file()]
        downloaded = len(existing) == EXPECTED_FILES
        return ModelStatus(
            downloaded=downloaded,
            available=downloaded,
            bytes=sum(path.stat().st_size for path in existing),
            variant=self._variant,
        )

    def pull(self, progress_cb: ProgressCallback | None = None) -> RerankerFiles:
        """Download, verify and atomically install every missing file."""
        self.directory.mkdir(parents=True, exist_ok=True)
        total = sum(RERANKER_SIZES.get(path, 0) for path in self._relative_paths())
        done = 0
        with httpx.Client(
            transport=self._transport,
            follow_redirects=True,
            timeout=httpx.Timeout(120.0, connect=10.0),
        ) as client:
            for remote_path in self._relative_paths():
                expected_sha = self._pins[remote_path]
                target = self.directory / Path(remote_path).name
                if target.is_file() and _sha256(target) == expected_sha:
                    done += target.stat().st_size
                    total = max(total, done)
                    if progress_cb is not None:
                        progress_cb(done, total)
                    continue
                if target.exists():
                    target.unlink()
                url = f"{self._base_url}/{remote_path}"
                part = target.with_name(f"{target.name}.part")
                written = 0
                digest = hashlib.sha256()
                try:
                    with client.stream("GET", url) as response:
                        response.raise_for_status()
                        declared = int(response.headers.get("content-length", "0") or "0")
                        file_total = RERANKER_SIZES.get(remote_path, declared)
                        total = max(total, done + file_total)
                        with part.open("wb") as handle:
                            for chunk in response.iter_bytes(chunk_size=CHUNK_SIZE):
                                handle.write(chunk)
                                digest.update(chunk)
                                written += len(chunk)
                                if progress_cb is not None:
                                    progress_cb(done + written, max(total, done + written))
                except httpx.HTTPError as exc:
                    part.unlink(missing_ok=True)
                    raise ModelUnavailable(f"could not download {remote_path}: {exc}") from exc
                actual_sha = digest.hexdigest()
                if actual_sha != expected_sha:
                    part.unlink(missing_ok=True)
                    raise ChecksumMismatch(
                        f"{remote_path}: expected SHA-256 {expected_sha}, got {actual_sha}"
                    )
                os.replace(part, target)
                done += written
        if progress_cb is not None:
            progress_cb(done, done)
        return self.paths()


__all__ = [
    "DEFAULT_BASE_URL",
    "MODEL_PATHS",
    "MODEL_REPO",
    "RERANKER_PINS",
    "RERANKER_REVISION",
    "RERANKER_SIZES",
    "HfModelStore",
    "resolve_variant",
]
