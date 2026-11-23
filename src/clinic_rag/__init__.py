"""Public package for the measured Clínica Dental Ceibo RAG assistant."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("rag-clinica-evaluado")
except PackageNotFoundError:  # pragma: no cover - only when running from a bare checkout
    __version__ = "0.0.0"

__all__ = ["__version__"]
