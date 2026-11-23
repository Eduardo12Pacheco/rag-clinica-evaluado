# ADR 0008 — Packaging and distribution strategy

## Context

The portfolio needs a product that a reviewer can install without a Python
environment, plus artifacts that prove delivery engineering: wheel and sdist,
native bundles for three operating systems, a Compose stack and a tagged GitHub
Release with checksums. The host used to build the artifacts is Linux, while
reviewers may be on Windows or macOS. The UI must ship inside the binary and no
model weights or datasets may enter git.

## Decision

Ship one product through five channels:

1. **Python distribution** built with hatchling: wheel + sdist published as
   release assets (not PyPI in v0.1.0). `uv tool install <wheel-url>` is a
   documented path.
2. **PyInstaller onedir** bundles for `windows-x64`, `linux-x64` and
   `macos-arm64`, built by `scripts/build_bundle.py` in a CI matrix. Each bundle
   contains the built UI, `sample_data`, Alembic migrations and the `vec0`
   loadable library, and is smoke-tested with `version`, `doctor --offline`,
   `chat --script` and `mcp serve --selftest`.
3. **Installers** `install.sh` and `install.ps1`: detect OS/arch, download the
   matching archive from the GitHub Release, verify it against `SHA256SUMS`,
   install under a user prefix with a `current` pointer and a launcher, and
   support `--check`, `--uninstall` and idempotent re-runs. `CLINIC_INSTALL_BASE_URL`
   allows tests against a local `file://` release directory.
4. **Docker Compose bundle**: app + Ollama, project name `rag-clinica-evaluado`,
   loopback host ports 24000/24010, named volumes, GPU override and a fake
   override for offline CI.
5. **Tagged release** `v*`: the release workflow builds everything, regenerates
   `SHA256SUMS`, generates notes with git-cliff and runs `gh release create` with
   `GITHUB_TOKEN` only in the final job.

Archives are deterministic (sorted entries, `mtime=0`, uid/gid 0). Large assets
(models, reranker ONNX) are never committed or bundled: they are downloaded on
demand with pinned SHA-256, or pulled by Ollama in a Docker volume.

## Consequences

- A reviewer can run the product without Python, with three commands, and every
  artifact has a verifiable checksum.
- Cross-OS bundles cannot be produced locally from Linux; the CI matrix is the
  authority, and a billing lock leaves Windows/macOS unverified (recorded as an
  external gap rather than hidden).
- PyInstaller needs explicit data files and hidden imports; a missing `vec0`
  would silently downgrade to the brute-force backend, so `doctor` asserts the
  frozen mode and the extension status.
- The wheel and sdist are not on PyPI in v0.1.0, so the documented `uv tool`
  path uses the release URL.
- Compose builds from the wheel and does not publish a prebuilt image; this keeps
  the registry out of the zero-account contract.

## Alternatives considered

- **PyPI publication**: rejected for v0.1.0 to avoid an account/credential
  dependency and an irreversible release.
- **Single-file PyInstaller (`--onefile`)**: rejected; slow cold starts and a
  temporary extraction directory that complicates the SQLite extension path.
- **Nuitka / cx_Freeze**: rejected; PyInstaller has the verified hooks for the
  dependency set and the bootloader exception fits the MIT distribution.
- **Bundling model weights**: rejected; 1.1 GB+ per model, license bookkeeping
  and no benefit for a local-first product.
- **A hosted demo**: rejected; contradicts local-first and zero accounts.
