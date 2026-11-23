"""Shared types for command modules that receive the composition root from main."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager

import typer

from clinic_rag.bootstrap import Container

ContainerFactory = Callable[[typer.Context], AbstractContextManager[Container]]


__all__ = ["ContainerFactory"]
