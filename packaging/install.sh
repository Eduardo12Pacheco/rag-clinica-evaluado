#!/bin/sh
# Install a released clinic-rag bundle for Linux or macOS (S63, D38).
#
# The archive is downloaded from the GitHub release, verified against
# SHA256SUMS, extracted under PREFIX/<version> and exposed through a launcher.
# Data in CLINIC_HOME is never touched unless --purge is passed.
set -eu

VERSION="${CLINIC_INSTALL_VERSION:-0.1.0}"
PREFIX="${CLINIC_INSTALL_PREFIX:-$HOME/.local/share/rag-clinica-evaluado}"
LAUNCHER_DIR="${CLINIC_INSTALL_LAUNCHER_DIR:-$HOME/.local/bin}"
BASE_URL="${CLINIC_INSTALL_BASE_URL:-https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/releases/download/v$VERSION}"
ASSUME_YES=0
CHECK_ONLY=0
UNINSTALL=0
PURGE=0
MIN_DISK_KB=614400

usage() {
    cat <<'EOF'
Usage: install.sh [options]

Options:
  --version V     Release version to install (default: 0.1.0)
  --prefix DIR    Installation root (default: ~/.local/share/rag-clinica-evaluado)
  --check         Check prerequisites only
  --uninstall     Remove installed versions and the launcher (keeps data)
  --purge         With --uninstall, also remove the installation/data directory
  --yes           Do not ask for confirmation
  -h, --help      Show this help

Environment:
  CLINIC_INSTALL_BASE_URL  Release asset base URL (accepts file:// for tests)
  CLINIC_INSTALL_PREFIX    Same as --prefix
  CLINIC_INSTALL_LAUNCHER_DIR  Launcher directory (default: ~/.local/bin)
EOF
}

log() {
    printf '%s\n' "$*"
}

fail() {
    printf 'error: %s\n' "$*" >&2
    exit 1
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --version)
            [ "$#" -ge 2 ] || fail "--version needs a value"
            VERSION="$2"
            shift 2
            ;;
        --prefix)
            [ "$#" -ge 2 ] || fail "--prefix needs a value"
            PREFIX="$2"
            shift 2
            ;;
        --check)
            CHECK_ONLY=1
            shift
            ;;
        --uninstall)
            UNINSTALL=1
            shift
            ;;
        --purge)
            PURGE=1
            shift
            ;;
        --yes)
            ASSUME_YES=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            fail "unknown option: $1"
            ;;
    esac
done

detect_platform() {
    kernel=$(uname -s 2>/dev/null || true)
    machine=$(uname -m 2>/dev/null || true)
    case "$kernel:$machine" in
        Linux:x86_64|Linux:amd64) printf 'linux-x64' ;;
        Darwin:arm64|Darwin:aarch64) printf 'macos-arm64' ;;
        *)
            fail "unsupported platform: ${kernel:-unknown} ${machine:-unknown}"
            ;;
    esac
}

PLATFORM=$(detect_platform)
ARCHIVE="rag-clinica-evaluado-$VERSION-$PLATFORM.tar.gz"

sha256_file() {
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" | awk '{print $1}'
    elif command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$1" | awk '{print $1}'
    else
        return 1
    fi
}

check_prerequisites() {
    for tool in curl tar awk; do
        command -v "$tool" >/dev/null 2>&1 || fail "missing required tool: $tool"
    done
    if ! command -v sha256sum >/dev/null 2>&1 && ! command -v shasum >/dev/null 2>&1; then
        fail "missing required tool: sha256sum or shasum"
    fi
    mkdir -p "$PREFIX" 2>/dev/null || fail "prefix is not writable: $PREFIX"
    probe="$PREFIX/.write-probe.$$"
    if ! ( : > "$probe" ) 2>/dev/null; then
        fail "prefix is not writable: $PREFIX"
    fi
    rm -f "$probe"
    mkdir -p "$LAUNCHER_DIR" 2>/dev/null || fail "launcher directory is not writable: $LAUNCHER_DIR"
    probe="$LAUNCHER_DIR/.write-probe.$$"
    if ! ( : > "$probe" ) 2>/dev/null; then
        fail "launcher directory is not writable: $LAUNCHER_DIR"
    fi
    rm -f "$probe"
    if command -v df >/dev/null 2>&1; then
        available=$(df -Pk "$PREFIX" 2>/dev/null | awk 'NR==2 {print $4}')
        if [ -n "${available:-}" ] && [ "$available" -lt "$MIN_DISK_KB" ]; then
            fail "not enough free disk space under $PREFIX (need 600 MB)"
        fi
    fi
}

uninstall() {
    log "Removing clinic-rag from $PREFIX"
    rm -f "$LAUNCHER_DIR/clinic-rag"
    rm -f "$PREFIX/current"
    for entry in "$PREFIX"/*; do
        [ -e "$entry" ] || continue
        name=$(basename "$entry")
        case "$name" in
            clinic.db|clinic.db-*|checkpoints.sqlite|checkpoints.sqlite-*|logs|runs|models|secrets)
                continue
                ;;
        esac
        case "$name" in
            [0-9]*)
                rm -rf "$entry"
                ;;
        esac
    done
    if [ "$PURGE" -eq 1 ]; then
        case "$PREFIX" in
            ""|"/"|"$HOME")
                fail "refusing to purge unsafe path: $PREFIX"
                ;;
        esac
        rm -rf "$PREFIX"
        log "Purged $PREFIX"
    fi
    log "Uninstalled clinic-rag (data kept)"
}

if [ "$UNINSTALL" -eq 1 ]; then
    uninstall
    exit 0
fi

if [ "$CHECK_ONLY" -eq 1 ]; then
    check_prerequisites
    log "check: ok (platform $PLATFORM, prefix $PREFIX)"
    exit 0
fi

check_prerequisites

installed_binary="$PREFIX/$VERSION/clinic-rag/clinic-rag"
if [ -L "$PREFIX/current" ] && [ -x "$installed_binary" ] &&
    [ "$(readlink "$PREFIX/current")" = "$VERSION" ]; then
    log "already installed: clinic-rag $VERSION at $PREFIX/$VERSION"
    exit 0
fi

if [ "$ASSUME_YES" -eq 0 ]; then
    printf 'Install clinic-rag %s into %s? [y/N] ' "$VERSION" "$PREFIX"
    read -r answer || answer=""
    case "$answer" in
        y|Y|yes|YES|si|SI|sí|SÍ) ;;
        *) fail "cancelled" ;;
    esac
fi

work=$(mktemp -d "${TMPDIR:-/tmp}/clinic-rag-install.XXXXXX")
cleanup() {
    rm -rf "$work"
}
trap cleanup EXIT INT TERM

log "Downloading $ARCHIVE"
curl -fsSL "$BASE_URL/SHA256SUMS" -o "$work/SHA256SUMS" ||
    fail "could not download SHA256SUMS from $BASE_URL"
curl -fsSL "$BASE_URL/$ARCHIVE" -o "$work/$ARCHIVE" ||
    fail "could not download $ARCHIVE from $BASE_URL"

expected=$(awk -v name="$ARCHIVE" '$2 == name {print $1; exit}' "$work/SHA256SUMS")
[ -n "${expected:-}" ] || fail "checksum for $ARCHIVE is missing from SHA256SUMS"
actual=$(sha256_file "$work/$ARCHIVE") || fail "no SHA-256 tool available"
if [ "$actual" != "$expected" ]; then
    fail "checksum mismatch for $ARCHIVE (expected $expected, got $actual)"
fi

staging="$PREFIX/.staging.$$"
rm -rf "$staging"
mkdir -p "$staging"
tar -xzf "$work/$ARCHIVE" -C "$staging" || fail "could not extract $ARCHIVE"
[ -x "$staging/clinic-rag/clinic-rag" ] || fail "archive does not contain clinic-rag/clinic-rag"

rm -rf "${PREFIX:?}/$VERSION"
mv "$staging" "$PREFIX/$VERSION"
ln -s "$VERSION" "$PREFIX/current.new"
mv -f "$PREFIX/current.new" "$PREFIX/current"

mkdir -p "$LAUNCHER_DIR"
launcher="$LAUNCHER_DIR/clinic-rag"
{
    printf '#!/bin/sh\n'
    printf 'exec "%s/current/clinic-rag/clinic-rag" "$@"\n' "$PREFIX"
} > "$launcher"
chmod 0755 "$launcher"

log "Installed clinic-rag $VERSION at $PREFIX/$VERSION"
log "Launcher: $launcher"
case ":${PATH:-}:" in
    *":$LAUNCHER_DIR:"*) ;;
    *) log "Add $LAUNCHER_DIR to PATH to run clinic-rag from any directory." ;;
esac
