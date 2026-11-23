# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-11-22

### Added

- Initial project scaffold with the `clinic_rag` package, `clinic-rag` CLI and
  pinned uv dependency set.
- Layered architecture contracts (domain / application / adapters) enforced by
  import-linter, plus strict typing and lint configuration.
- CI skeleton covering lint, the three-OS test matrix and a security job.
- Architecture decision records for LangGraph and retrieval-time access control.

[0.1.0]: https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/releases/tag/v0.1.0
