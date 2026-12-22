"""Manifest determinista y empaquetado limpio del payload de A.K.A.I. (Spec 038).

Solo librería estándar de Python. Garantiza:
- Lista blanca explícita de código fuente y activos editables.
- Exclusión estricta de secretos, datos personales, cachés y entornos virtuales.
- Limpieza de FILE_ATTRIBUTE_READONLY en archivos y directorios.
- Marcador vacío `src/akai_brain/.git` (0 bytes) para aislamiento cognitivo de `agy.exe`.
- Auditoría anti-fugas y generación de `manifest.json` con SHA-256.
"""

from __future__ import annotations

import argparse
import ctypes
import fnmatch
import hashlib
import json
import os
import shutil
import stat
import sys
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

FILE_ATTRIBUTE_READONLY = 0x00000001
MARKER_RELPATH = "src/akai_brain/.git"

PAYLOAD_INCLUDE: Tuple[str, ...] = (
    "src/backend",
    "src/frontend",
    "src/akai_brain",
    "models",
    "blueprints",
    "tools",
    "assets",
    "requirements.txt",
    ".env.example",
    ".gitignore",
    "README.md",
    "CHANGELOG.md",
    "LICENSE",
    "docs/constitution.md",
)

PERSONAL_DATA_PATTERNS: Tuple[str, ...] = (
    ".env",
    "config.json",
    "USER.md",
    "src/akai_brain/long_term_memory.json",
    "src/akai_brain/long_term_memory.json.bak",
    "src/akai_brain/last_session_context.json",
    "src/akai_brain/fast_path_config.json",
    "src/akai_brain/fast_path_config.json.bak",
    "src/akai_brain/lighting_*.json",
    "src/akai_brain/tuya_devices.json",
    "src/akai_brain/tuya_devices.json.bak",
    "src/akai_brain/tinytuya.json",
    "src/akai_brain/devices.json",
    "src/akai_brain/mcp_config.json",
)

PAYLOAD_EXCLUDE_PATTERNS: Tuple[str, ...] = PERSONAL_DATA_PATTERNS + (
    ".git-archive-log.md",
    "tuya_devices.json",
    "src/akai_brain/.git",
    "src/akai_brain/.venv_mcp",
    "src/akai_brain/.venv_mcp/*",
    "assets/cached_fastpath",
    "assets/cached_fastpath/*",
    ".venv",
    ".venv/*",
    ".vscode",
    ".vscode/*",
    ".git",
    ".git/*",
    "logs",
    "logs/*",
    "scratch",
    "scratch/*",
    "__pycache__",
    "*/__pycache__",
    "*/__pycache__/*",
    "*.pyc",
    "*.pyo",
    "*.bak",
    "*.log",
    "*.tmp",
    "*.corrupt.bak",
    "*.exe",
)

FORBIDDEN_SEGMENTS = frozenset(
    {".venv", ".venv_mcp", ".vscode", ".git", "logs", "scratch", "__pycache__", "cached_fastpath"}
)


class PayloadAuditError(RuntimeError):
    """Error lanzado cuando el staging viola privacidad, exclusiones o ReadOnly."""


def _to_posix_rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def is_excluded_relpath(rel_posix: str, is_dir: bool = False) -> bool:
    """Determina si una ruta relativa POSIX debe excluirse del payload."""
    normalized = rel_posix.strip("/")
    if not normalized:
        return False
    parts = normalized.split("/")
    if any(seg in FORBIDDEN_SEGMENTS for seg in parts):
        return True
    norm_low, name_low = normalized.lower(), parts[-1].lower()
    for pattern in PAYLOAD_EXCLUDE_PATTERNS:
        pat_low = pattern.lower()
        if fnmatch.fnmatch(norm_low, pat_low):
            return True
        if "/" not in pat_low and fnmatch.fnmatch(name_low, pat_low):
            return True
        if is_dir and pat_low.endswith("/*") and norm_low == pat_low[:-2]:
            return True
    return False


def clear_readonly(path: Path) -> None:
    """Limpia el atributo ReadOnly en archivos o directorios (Windows + POSIX)."""
    try:
        current = os.stat(path, follow_symlinks=False)
        os.chmod(path, current.st_mode | stat.S_IWRITE | stat.S_IREAD)
    except OSError:
        pass
    if os.name == "nt":
        try:
            attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
            if attrs != -1 and (attrs & FILE_ATTRIBUTE_READONLY):
                ctypes.windll.kernel32.SetFileAttributesW(str(path), attrs & ~FILE_ATTRIBUTE_READONLY)
        except Exception:
            pass


def has_readonly(path: Path) -> bool:
    """Comprueba si el archivo o directorio conserva FILE_ATTRIBUTE_READONLY."""
    if os.name == "nt":
        attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
        if attrs != -1:
            return bool(attrs & FILE_ATTRIBUTE_READONLY)
    mode = os.stat(path, follow_symlinks=False).st_mode
    return (mode & stat.S_IWRITE) == 0


def clear_readonly_tree(root: Path) -> None:
    """Elimina recursivamente el atributo ReadOnly en todo el árbol."""
    if not root.exists():
        return
    clear_readonly(root)
    for dirpath, dirnames, filenames in os.walk(root):
        base = Path(dirpath)
        for d in dirnames:
            clear_readonly(base / d)
        for f in filenames:
            clear_readonly(base / f)


def remove_tree_force(root: Path) -> None:
    """Elimina un directorio incluso si contiene entradas marcadas como ReadOnly."""
    if not root.exists():
        return
    clear_readonly_tree(root)

    def _on_error(func: object, target: str, _exc: object) -> None:
        clear_readonly(Path(target))
        if callable(func):
            func(target)

    shutil.rmtree(root, onerror=_on_error)


def _copy_entry(repo_root: Path, staging_dir: Path, rel_entry: str) -> int:
    src = repo_root / Path(rel_entry)
    if not src.exists():
        return 0
    def _copy_one(src_file: Path) -> int:
        rel_posix = _to_posix_rel(src_file, repo_root)
        if is_excluded_relpath(rel_posix, is_dir=False):
            return 0
        dst_file = staging_dir / Path(rel_posix)
        dst_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dst_file)
        clear_readonly(dst_file)
        return 1
    if src.is_file():
        return _copy_one(src)
    copied = 0
    for dirpath, dirnames, filenames in os.walk(src):
        base = Path(dirpath)
        dirnames[:] = [
            d for d in sorted(dirnames)
            if not is_excluded_relpath(_to_posix_rel(base / d, repo_root), is_dir=True)
        ]
        for fname in sorted(filenames):
            copied += _copy_one(base / fname)
    return copied


def audit_staging_dir(staging_dir: Path, require_marker: bool = True) -> List[str]:
    """Audita el staging y devuelve la lista de violaciones encontradas."""
    violations: List[str] = []
    if not staging_dir.exists():
        return [f"Directorio staging inexistente: {staging_dir}"]

    marker_path = staging_dir / Path(MARKER_RELPATH)
    if require_marker:
        if not marker_path.is_file():
            violations.append(f"Falta marcador obligatorio: {MARKER_RELPATH}")
        elif marker_path.stat().st_size != 0:
            violations.append(f"Marcador no vacío ({marker_path.stat().st_size} B): {MARKER_RELPATH}")

    for dirpath, dirnames, filenames in os.walk(staging_dir):
        base = Path(dirpath)
        for dname in sorted(dirnames):
            dpath = base / dname
            rel = _to_posix_rel(dpath, staging_dir)
            if is_excluded_relpath(rel, is_dir=True):
                violations.append(f"Directorio prohibido en staging: {rel}")
            if has_readonly(dpath):
                violations.append(f"Directorio con atributo ReadOnly: {rel}")
        for fname in sorted(filenames):
            fpath = base / fname
            rel = _to_posix_rel(fpath, staging_dir)
            if rel == MARKER_RELPATH:
                if fpath.stat().st_size != 0:
                    violations.append(f"Marcador corrupto (>0 B): {rel}")
                if has_readonly(fpath):
                    violations.append(f"Marcador con atributo ReadOnly: {rel}")
                continue
            if is_excluded_relpath(rel, is_dir=False):
                violations.append(f"Archivo prohibido en staging: {rel}")
            if has_readonly(fpath):
                violations.append(f"Archivo con atributo ReadOnly: {rel}")
    return violations


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(staging_dir: Path, manifest_path: Path, version: str = "1.0.0") -> Dict[str, object]:
    """Genera manifest.json determinista con SHA-256 y tamaño de cada archivo."""
    files: List[Dict[str, object]] = []
    total_bytes = 0
    for dirpath, dirnames, filenames in os.walk(staging_dir):
        dirnames.sort()
        base = Path(dirpath)
        for fname in sorted(filenames):
            fpath = base / fname
            if fpath.resolve() == manifest_path.resolve():
                continue
            size = fpath.stat().st_size
            total_bytes += size
            files.append(
                {
                    "path": _to_posix_rel(fpath, staging_dir),
                    "size": size,
                    "sha256": _sha256_file(fpath),
                }
            )
    files.sort(key=lambda item: str(item["path"]))
    manifest: Dict[str, object] = {"schema_version": 1, "version": version, "file_count": len(files), "total_bytes": total_bytes, "files": files}
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def stage_payload(
    repo_root: Path,
    staging_dir: Path,
    manifest_path: Path | None = None,
    version: str = "1.0.0",
) -> Dict[str, object]:
    """Copia el payload limpio a staging, limpia ReadOnly, audita y genera manifest.json."""
    repo_root = repo_root.resolve()
    staging_dir = staging_dir.resolve()
    if manifest_path is None:
        manifest_path = staging_dir.parent / "manifest.json"
    else:
        manifest_path = manifest_path.resolve()

    remove_tree_force(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)

    for entry in PAYLOAD_INCLUDE:
        _copy_entry(repo_root, staging_dir, entry)

    marker = staging_dir / Path(MARKER_RELPATH)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_bytes(b"")

    clear_readonly_tree(staging_dir)
    violations = audit_staging_dir(staging_dir, require_marker=True)
    if violations:
        raise PayloadAuditError("Auditoría de payload fallida:\n- " + "\n- ".join(violations))

    return build_manifest(staging_dir, manifest_path, version=version)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Construye y audita el staging limpio del instalador A.K.A.I.")
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--staging-dir", type=Path, default=Path(__file__).resolve().parent / "build" / "staging")
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--version", default="1.0.0")
    args = parser.parse_args(argv)
    try:
        manifest = stage_payload(args.repo_root, args.staging_dir, args.manifest, version=args.version)
    except PayloadAuditError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 3
    print(f"[OK] Payload auditado: {manifest['file_count']} archivos ({manifest['total_bytes']} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
