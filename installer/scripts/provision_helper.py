"""Helper Python de provisión y validación para A.K.A.I. Setup Wizard (Spec 038).

Subcomandos:
  validate-python --python <ruta>
  download-oww    --status-file <path> [--cancel-file <path>] [--timeout 60]
  verify-deps     --packages pystray,PIL,psutil,openwakeword,webview,edge_tts,requests
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import stat
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

CREATE_NO_WINDOW = 0x08000000
FILE_ATTRIBUTE_REPARSE_POINT = 0x00000400
MIN_ONNX_BYTES = 65_536
DEFAULT_PACKAGES = "pystray,PIL,psutil,openwakeword,webview,edge_tts,requests"
PROBE_RE = re.compile(r"^(3\.11\.\d+)\|(64)\|(.+)$")

EXIT_OK = 0
EXIT_PYTHON_INVALID = 10
EXIT_OWW_NET = 20
EXIT_OWW_CORRUPT = 21
EXIT_DEPS_MISSING = 22
EXIT_CANCELLED = 130


def _iso_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_status_json(status_file: Optional[Path], payload: Dict[str, object]) -> None:
    """Escribe progress.json de forma atómica (*.tmp -> os.replace)."""
    if not status_file:
        return
    status_file.parent.mkdir(parents=True, exist_ok=True)
    data = dict(payload)
    data.setdefault("schema_version", 1)
    data.setdefault("timestamp", _iso_now())
    tmp = status_file.with_suffix(status_file.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, status_file)


def _is_windowsapps_path(raw: str) -> bool:
    norm = raw.replace("/", "\\").lower()
    return "\\microsoft\\windowsapps\\" in norm or norm.endswith("\\windowsapps\\python.exe")


def _is_reparse_or_link(path: Path) -> bool:
    if os.path.islink(path):
        return True
    try:
        st = os.lstat(path)
        attrs = getattr(st, "st_file_attributes", 0)
        if attrs & FILE_ATTRIBUTE_REPARSE_POINT:
            return True
    except OSError:
        return True
    return False


def validate_python_executable(candidate: str, timeout: int = 5) -> Dict[str, object]:
    """Valida que el intérprete sea Python 3.11 x64 real y no un stub de WindowsApps."""
    if not candidate or not candidate.strip():
        return {"valid": False, "version": "", "bits": 0, "executable": "", "reason": "ruta vacía"}
    raw = candidate.strip().strip('"')
    if _is_windowsapps_path(raw):
        return {"valid": False, "version": "", "bits": 0, "executable": raw, "reason": "stub WindowsApps"}

    path = Path(raw)
    if not path.is_file():
        return {"valid": False, "version": "", "bits": 0, "executable": raw, "reason": "archivo inexistente"}
    if _is_reparse_or_link(path):
        return {"valid": False, "version": "", "bits": 0, "executable": raw, "reason": "reparse point/symlink"}
    try:
        if path.stat().st_size == 0:
            return {"valid": False, "version": "", "bits": 0, "executable": raw, "reason": "archivo de 0 bytes"}
    except OSError as exc:
        return {"valid": False, "version": "", "bits": 0, "executable": raw, "reason": str(exc)}

    probe_code = (
        "import sys,struct,venv; "
        "print(f'{sys.version_info[0]}.{sys.version_info[1]}.{sys.version_info[2]}|{struct.calcsize(\"P\")*8}|{sys.executable}')"
    )
    flags = CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        proc = subprocess.run(
            [str(path), "-c", probe_code],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=flags,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return {"valid": False, "version": "", "bits": 0, "executable": raw, "reason": f"sonda fallida: {exc}"}

    if proc.returncode != 0:
        return {"valid": False, "version": "", "bits": 0, "executable": raw, "reason": f"exit {proc.returncode}"}

    line = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""
    match = PROBE_RE.match(line)
    if not match:
        return {"valid": False, "version": "", "bits": 0, "executable": raw, "reason": f"versión no soportada: {line}"}

    ver, bits_str, exe_real = match.groups()
    if _is_windowsapps_path(exe_real):
        return {"valid": False, "version": ver, "bits": int(bits_str), "executable": exe_real, "reason": "resuelve a WindowsApps"}
    return {"valid": True, "version": ver, "bits": int(bits_str), "executable": exe_real, "reason": ""}


def _resolve_oww_targets(
    models_dir: Optional[Path] = None,
    url_map: Optional[Dict[str, str]] = None,
) -> Tuple[Path, List[Tuple[str, str]]]:
    if url_map is not None and models_dir is not None:
        return models_dir, sorted(url_map.items())

    import openwakeword  # type: ignore[import-untyped]

    feature_models = getattr(openwakeword, "FEATURE_MODELS", {})
    target_dir = models_dir or (Path(openwakeword.__file__).resolve().parent / "resources" / "models")
    targets: List[Tuple[str, str]] = []
    for key in ("melspectrogram", "embedding"):
        info = feature_models.get(key)
        if not isinstance(info, dict) or "download_url" not in info:
            raise RuntimeError(f"FEATURE_MODELS no contiene '{key}'")
        url = str(info["download_url"]).replace(".tflite", ".onnx")
        fname = url.rsplit("/", 1)[-1]
        targets.append((fname, url))
    return target_dir, targets


def _is_cancelled(cancel_file: Optional[Path]) -> bool:
    return bool(cancel_file and cancel_file.exists())


def _download_single_onnx(
    url: str,
    dest: Path,
    timeout: int,
    cancel_file: Optional[Path],
    session_get: object,
) -> Tuple[bool, str, int]:
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    if tmp.exists():
        tmp.unlink(missing_ok=True)
    if _is_cancelled(cancel_file):
        return False, "USER_CANCELLED", EXIT_CANCELLED
    try:
        with session_get(url, stream=True, timeout=(10, timeout)) as resp:  # type: ignore[operator]
            resp.raise_for_status()
            written = 0
            with tmp.open("wb") as fh:
                for chunk in resp.iter_content(chunk_size=65536):
                    if _is_cancelled(cancel_file):
                        fh.close()
                        tmp.unlink(missing_ok=True)
                        return False, "USER_CANCELLED", EXIT_CANCELLED
                    if chunk:
                        fh.write(chunk)
                        written += len(chunk)
        if written < MIN_ONNX_BYTES:
            tmp.unlink(missing_ok=True)
            dest.unlink(missing_ok=True)
            return False, f"OWW_CORRUPT: {dest.name} ({written} B < {MIN_ONNX_BYTES} B)", EXIT_OWW_CORRUPT
        os.replace(tmp, dest)
        return True, "", EXIT_OK
    except Exception as exc:
        tmp.unlink(missing_ok=True)
        return False, f"{dest.name}: {exc}", EXIT_OWW_NET


def download_oww_models(
    status_file: Optional[Path],
    cancel_file: Optional[Path] = None,
    timeout: int = 60,
    models_dir: Optional[Path] = None,
    url_map: Optional[Dict[str, str]] = None,
) -> Tuple[Dict[str, object], int]:
    """Descarga atómicamente melspectrogram.onnx y embedding_model.onnx."""
    import requests  # type: ignore[import-untyped]

    try:
        target_dir, targets = _resolve_oww_targets(models_dir=models_dir, url_map=url_map)
    except Exception as exc:
        msg = f"No se pudieron resolver modelos OpenWakeWord: {exc}"
        write_status_json(status_file, {"step": 3, "substep": "oww_models", "percent": 75, "state": "failed", "message": msg, "error_code": "OWW_DOWNLOAD_FAILED", "error_detail": str(exc)})
        return {"ok": False, "models": [], "error_code": "OWW_DOWNLOAD_FAILED", "error_detail": msg}, EXIT_OWW_NET

    target_dir.mkdir(parents=True, exist_ok=True)
    done: List[str] = []
    for idx, (fname, url) in enumerate(targets):
        dest = target_dir / fname
        if dest.is_file() and dest.stat().st_size < MIN_ONNX_BYTES:
            dest.unlink(missing_ok=True)
        if dest.is_file() and dest.stat().st_size >= MIN_ONNX_BYTES:
            done.append(fname)
            continue

        pct = 72 + idx * 4
        write_status_json(status_file, {"step": 3, "step_name": "Entorno virtual y dependencias", "substep": "oww_models", "percent": pct, "state": "running", "message": f"Descargando modelo de voz {fname}...", "error_code": "", "error_detail": "", "log_tail": url})
        ok, err, code = _download_single_onnx(url, dest, timeout, cancel_file, requests.get)
        if not ok:
            state = "cancelled" if code == EXIT_CANCELLED else "failed"
            err_code = "USER_CANCELLED" if code == EXIT_CANCELLED else "OWW_DOWNLOAD_FAILED"
            write_status_json(status_file, {"step": 3, "step_name": "Entorno virtual y dependencias", "substep": "oww_models", "percent": pct, "state": state, "message": "Descarga cancelada." if code == EXIT_CANCELLED else f"Error descargando {fname}.", "error_code": err_code, "error_detail": err, "log_tail": err})
            return {"ok": False, "models": done, "error_code": err_code, "error_detail": err}, code
        done.append(fname)

    write_status_json(status_file, {"step": 3, "step_name": "Entorno virtual y dependencias", "substep": "oww_models", "percent": 78, "state": "running", "message": "Modelos base de OpenWakeWord listos.", "error_code": "", "error_detail": "", "log_tail": ", ".join(done)})
    return {"ok": True, "models": done, "error_code": "", "error_detail": ""}, EXIT_OK


def verify_packages(packages: Sequence[str]) -> Tuple[Dict[str, object], int]:
    """Comprueba que los módulos críticos puedan importarse en el entorno actual."""
    missing: List[str] = []
    for pkg in packages:
        name = pkg.strip()
        if not name:
            continue
        try:
            importlib.import_module(name)
        except Exception:
            missing.append(name)
    ok = len(missing) == 0
    return {"ok": ok, "missing": missing}, EXIT_OK if ok else EXIT_DEPS_MISSING


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Helper interno de provisión para A.K.A.I. Setup Wizard.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate-python")
    p_val.add_argument("--python", required=True)
    p_val.add_argument("--timeout", type=int, default=5)

    p_oww = sub.add_parser("download-oww")
    p_oww.add_argument("--status-file", type=Path, default=None)
    p_oww.add_argument("--cancel-file", type=Path, default=None)
    p_oww.add_argument("--timeout", type=int, default=60)
    p_oww.add_argument("--models-dir", type=Path, default=None)
    p_oww.add_argument("--url-map-json", type=str, default=None)

    p_dep = sub.add_parser("verify-deps")
    p_dep.add_argument("--packages", default=DEFAULT_PACKAGES)

    args = parser.parse_args(argv)
    if args.cmd == "validate-python":
        result = validate_python_executable(args.python, timeout=args.timeout)
        print(json.dumps(result, ensure_ascii=False))
        return EXIT_OK if result["valid"] else EXIT_PYTHON_INVALID
    if args.cmd == "download-oww":
        url_map = json.loads(args.url_map_json) if args.url_map_json else None
        result, code = download_oww_models(args.status_file, args.cancel_file, args.timeout, args.models_dir, url_map)
        print(json.dumps(result, ensure_ascii=False))
        return code
    result, code = verify_packages(args.packages.split(","))
    print(json.dumps(result, ensure_ascii=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
