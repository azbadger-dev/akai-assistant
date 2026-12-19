"""Orquestador de compilación reproducible de Akai-Setup.exe (Spec 038).

Solo librería estándar de Python.
Códigos de salida:
  0: build y auditoría OK
  2: argumento inválido
  3: fallo auditoría de privacidad/payload
  4: fallo descarga/hash de binarios en cache/
  5: no se pudo obtener/instalar ISCC.exe
  6: fallo de compilación ISCC.exe
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import payload_manifest  # noqa: E402

CREATE_NO_WINDOW = 0x08000000
USER_AGENT = "AkaiSetupBuilder/1.0 (+https://github.com/azbadger-dev/akai-assistant)"

EMBEDDED_BINARIES: Tuple[Dict[str, object], ...] = (
    {"name": "python-3.11.9-amd64.exe", "url": "https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe", "min_bytes": 10_000_000},
    {"name": "vc_redist.x64.exe", "url": "https://aka.ms/vs/17/release/vc_redist.x64.exe", "min_bytes": 10_000_000},
    {"name": "MicrosoftEdgeWebview2Setup.exe", "url": "https://go.microsoft.com/fwlink/p/?LinkId=2124703", "min_bytes": 500_000},
)

INNO_FALLBACK_URL = "https://jrsoftware.org/download.php/is.exe"

EXIT_OK = 0
EXIT_BAD_ARGS = 2
EXIT_AUDIT_FAIL = 3
EXIT_CACHE_FAIL = 4
EXIT_ISCC_MISSING = 5
EXIT_ISCC_FAIL = 6


class CacheError(RuntimeError):
    """Fallo descargando o validando un binario embebido."""


class IsccError(RuntimeError):
    """Fallo localizando, instalando o ejecutando Inno Setup 6."""


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_pe_and_hash(
    path: Path,
    expected_sha256: Optional[str] = None,
    min_bytes: int = 1024,
) -> str:
    """Verifica existencia, tamaño mínimo, cabecera PE 'MZ' y SHA-256 opcional."""
    if not path.is_file():
        raise CacheError(f"Archivo faltante en caché: {path}")
    size = path.stat().st_size
    if size < min_bytes:
        raise CacheError(f"Tamaño inválido para {path.name}: {size} B (< {min_bytes} B)")
    with path.open("rb") as fh:
        header = fh.read(2)
    if header != b"MZ":
        raise CacheError(f"Cabecera PE inválida en {path.name}: se esperaba b'MZ', se obtuvo {header!r}")
    actual = _sha256_file(path)
    if expected_sha256 and actual.lower() != expected_sha256.lower():
        raise CacheError(f"SHA-256 no coincide para {path.name}: {actual} != {expected_sha256}")
    return actual


def download_file_atomic(url: str, dest: Path, min_bytes: int = 1024, timeout: int = 120) -> str:
    """Descarga atómica a .tmp validando cabecera PE 'MZ' y tamaño mínimo."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    if tmp.exists():
        tmp.unlink()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, tmp.open("wb") as fh:
            status = getattr(resp, "status", 200)
            if status >= 400:
                raise CacheError(f"HTTP {status} descargando {url}")
            shutil.copyfileobj(resp, fh, length=65536)
        digest = verify_pe_and_hash(tmp, min_bytes=min_bytes)
        os.replace(tmp, dest)
        return digest
    except (urllib.error.URLError, OSError, CacheError) as exc:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        raise CacheError(f"Error descargando {dest.name} desde {url}: {exc}") from exc


def ensure_binary_cache(
    cache_dir: Path,
    skip_download: bool = False,
    downloader: Callable[[str, Path, int], str] = download_file_atomic,
) -> Dict[str, str]:
    """Garantiza que los 3 instaladores embebidos estén cacheados y verificados."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    checksums_path = cache_dir / "checksums.json"
    checksums: Dict[str, str] = {}
    if checksums_path.is_file():
        try:
            loaded = json.loads(checksums_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                checksums = {str(k): str(v) for k, v in loaded.items()}
        except (OSError, json.JSONDecodeError):
            checksums = {}

    updated: Dict[str, str] = {}
    for entry in EMBEDDED_BINARIES:
        name = str(entry["name"])
        url = str(entry["url"])
        min_bytes = int(entry["min_bytes"])  # type: ignore[arg-type]
        target = cache_dir / name
        expected = checksums.get(name)

        if target.is_file():
            try:
                updated[name] = verify_pe_and_hash(target, expected_sha256=expected, min_bytes=min_bytes)
                continue
            except CacheError:
                if skip_download:
                    raise
                target.unlink(missing_ok=True)

        if skip_download:
            raise CacheError(f"Binario faltante en caché y --skip-cache-download activo: {target}")

        print(f"[Cache] Descargando {name}...")
        digest = downloader(url, target, min_bytes)
        updated[name] = digest

    checksums_path.write_text(json.dumps(updated, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return updated


def find_iscc(
    env: Optional[Mapping[str, str]] = None,
    candidates: Optional[Sequence[Path]] = None,
    which_fn: Callable[[str], Optional[str]] = shutil.which,
) -> Optional[Path]:
    """Localiza ISCC.exe de Inno Setup 6 en PATH o rutas estándar."""
    for cmd in ("ISCC.exe", "ISCC"):
        found = which_fn(cmd)
        if found and Path(found).is_file():
            return Path(found)

    env_map = env if env is not None else os.environ
    local_app = env_map.get("LOCALAPPDATA", "")
    search_list = list(candidates) if candidates is not None else [
        Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
        Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
        Path(local_app) / "Programs" / "Inno Setup 6" / "ISCC.exe" if local_app else Path(""),
    ]
    for path in search_list:
        if path and str(path) not in (".", "") and path.is_file():
            return path
    return None


def _run_silent(cmd: Sequence[str], timeout: int = 300) -> subprocess.CompletedProcess[str]:
    flags = CREATE_NO_WINDOW if os.name == "nt" else 0
    return subprocess.run(
        list(cmd),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=flags,
    )


def install_inno_setup(
    cache_dir: Path,
    finder: Callable[[], Optional[Path]] = find_iscc,
    runner: Callable[[Sequence[str]], subprocess.CompletedProcess[str]] = _run_silent,
    downloader: Callable[[str, Path, int], str] = download_file_atomic,
) -> Path:
    """Instala Inno Setup 6 vía winget o instalador oficial silencioso."""
    winget = shutil.which("winget")
    if winget:
        print("[ISCC] Instalando Inno Setup 6 vía winget...")
        try:
            cmd = [winget, "install", "--id", "JRSoftware.InnoSetup", "-e", "--silent", "--accept-package-agreements", "--accept-source-agreements"]
            res = runner(cmd)
            if res.returncode == 0:
                found = finder()
                if found:
                    return found
        except (OSError, subprocess.SubprocessError) as exc:
            print(f"[ISCC] Aviso winget: {exc}")

    print("[ISCC] Intentando fallback con instalador oficial de Inno Setup 6...")
    setup_exe = cache_dir / "innosetup-6-setup.tmp.exe"
    try:
        downloader(INNO_FALLBACK_URL, setup_exe, 2_000_000)
        res = runner([str(setup_exe), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CURRENTUSER"])
        if res.returncode not in (0, 3010):
            raise IsccError(f"Instalador oficial Inno Setup salió con código {res.returncode}")
    except (CacheError, OSError, subprocess.SubprocessError) as exc:
        raise IsccError(f"No se pudo instalar Inno Setup 6 automáticamente: {exc}") from exc
    finally:
        if setup_exe.exists():
            try:
                setup_exe.unlink()
            except OSError:
                pass

    found = finder()
    if not found:
        raise IsccError("Inno Setup 6 se instaló pero no se encontró ISCC.exe.")
    return found


def compile_iss(
    iscc_path: Path,
    iss_path: Path,
    defines: Mapping[str, str],
    runner: Callable[[Sequence[str]], subprocess.CompletedProcess[str]] = _run_silent,
) -> None:
    """Invoca ISCC.exe con las directivas /D requeridas."""
    if not iss_path.is_file():
        raise IsccError(f"Script Inno Setup no encontrado: {iss_path}")
    cmd: List[str] = [str(iscc_path)]
    for key, value in defines.items():
        cmd.append(f"/D{key}={value}")
    cmd.append(str(iss_path))
    print(f"[ISCC] Compilando {iss_path.name}...")
    res = runner(cmd)
    if res.returncode != 0:
        detail = (res.stdout + "\n" + res.stderr).strip()[-1500:]
        raise IsccError(f"ISCC falló (exit {res.returncode}):\n{detail}")


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    repo_default = SCRIPT_DIR.parent
    parser = argparse.ArgumentParser(description="Compila installer/dist/Akai-Setup.exe con Inno Setup 6.")
    parser.add_argument("--repo-root", type=Path, default=repo_default)
    parser.add_argument("--output", type=Path, default=SCRIPT_DIR / "dist" / "Akai-Setup.exe")
    parser.add_argument("--cache-dir", type=Path, default=SCRIPT_DIR / "cache")
    parser.add_argument("--staging-dir", type=Path, default=SCRIPT_DIR / "build" / "staging")
    parser.add_argument("--version", default="1.0.0")
    parser.add_argument("--skip-cache-download", action="store_true")
    parser.add_argument("--skip-iscc-install", action="store_true")
    parser.add_argument("--keep-staging", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def _cleanup_staging(staging_dir: Path) -> None:
    if staging_dir.exists():
        payload_manifest.remove_tree_force(staging_dir)
    manifest_file = staging_dir.parent / "manifest.json"
    if manifest_file.exists():
        try:
            manifest_file.unlink()
        except OSError:
            pass
    parent = staging_dir.parent
    if parent.exists():
        try:
            if not any(parent.iterdir()):
                parent.rmdir()
        except OSError:
            pass


def main(argv: Sequence[str] | None = None) -> int:
    try:
        args = _parse_args(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else EXIT_BAD_ARGS
        return EXIT_OK if code == 0 else EXIT_BAD_ARGS

    repo_root = args.repo_root.resolve()
    output_path = args.output.resolve()
    cache_dir = args.cache_dir.resolve()
    staging_dir = args.staging_dir.resolve()
    iss_path = SCRIPT_DIR / "akai_setup.iss"
    helpers_dir = SCRIPT_DIR / "scripts"

    try:
        manifest = payload_manifest.stage_payload(repo_root, staging_dir, version=args.version)
        print(f"[Payload] OK: {manifest['file_count']} archivos ({manifest['total_bytes']} bytes)")
    except payload_manifest.PayloadAuditError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return EXIT_AUDIT_FAIL

    try:
        if args.dry_run:
            print("[Dry-Run] Staging auditado; omitiendo descarga de binarios y compilación ISCC.")
            return EXIT_OK

        try:
            ensure_binary_cache(cache_dir, skip_download=args.skip_cache_download)
        except CacheError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return EXIT_CACHE_FAIL

        iscc = find_iscc()
        if not iscc:
            if args.skip_iscc_install:
                print("[ERROR] ISCC.exe no encontrado y --skip-iscc-install activo.", file=sys.stderr)
                return EXIT_ISCC_MISSING
            try:
                iscc = install_inno_setup(cache_dir)
            except IsccError as exc:
                print(f"[ERROR] {exc}", file=sys.stderr)
                return EXIT_ISCC_MISSING

        output_path.parent.mkdir(parents=True, exist_ok=True)
        defines = {
            "MyAppVersion": args.version,
            "StagingDir": str(staging_dir),
            "CacheDir": str(cache_dir),
            "HelpersDir": str(helpers_dir),
            "OutputDir": str(output_path.parent),
            "OutputBaseName": output_path.stem,
            "RepoRoot": str(repo_root),
        }
        try:
            compile_iss(iscc, iss_path, defines)
            digest = verify_pe_and_hash(output_path, min_bytes=500_000)
        except (IsccError, CacheError) as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return EXIT_ISCC_FAIL

        size_mb = output_path.stat().st_size / (1024 * 1024)
        print(f"[OK] Instalador generado: {output_path} ({size_mb:.2f} MB) SHA-256={digest}")
        return EXIT_OK
    finally:
        if not args.keep_staging:
            _cleanup_staging(staging_dir)


if __name__ == "__main__":
    raise SystemExit(main())
