#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
qa_baseline.py — Harness determinista reutilizable de no-regresión y auditoría QA (Zero-Bloatware).

Centraliza las verificaciones repetitivas de todas las specs y hotfixes de Akai OS Assistant
usando exclusivamente la librería estándar de Python:
  - Compilación limpia (`--check-compile`) sin dejar residuos `__pycache__` en el repo.
  - Suite unitaria determinista (`--check-unit`) con `unittest` (`-B`, cero residuos `__pycache__`).
  - Auditoría estática de desacoplamiento e integridad (`--check-static`).
  - Higiene Git y preservación opcional de archivos protegidos (`--check-git`, `--strict-tray`, `--strict-reqs`).
  - Presupuesto de gobernanza y hooks (`--check-governance`: `MEMORY.md <= 10 KB`, `AGENTS.md <= 20 KB`, `.agents/hooks.json` válido).
  - Inspección de recursos CPU/RAM/VRAM y procesos zombi (`--check-resources`, `--strict-zombies`) usando `Get-Process` (nunca `tasklist`).
"""

from __future__ import annotations

import argparse
import ast
import glob
import hashlib
import json
import os
import py_compile
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


CREATE_NO_WINDOW = 0x08000000
REPO_ROOT = Path(__file__).resolve().parent.parent

# Hashes SHA-256 (16 hex) y patrones genéricos de privacidad para evitar exponer datos en claro
FORBIDDEN_TOKEN_HASHES: Tuple[Tuple[str, str], ...] = (
    ("c7b04530b1118f45", "nombre personal"),
    ("8330f6db5a89b832", "latitud privada"),
    ("635dadce8b234bcf", "longitud privada"),
    ("04c12969a7e15b5f", "IP LAN dispositivo 1"),
    ("ca0c748ab37dd4cf", "IP LAN dispositivo 2"),
    ("829ae1c1d6504665", "MAC hardware 1"),
    ("d27c75ff3f990b83", "MAC hardware 2"),
)

FORBIDDEN_REGEXES: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b192\.168\.\d+\.\d+\b"), "IP LAN 192.168.x.x"),
    (re.compile(r"[A-Za-z0-9._%+-]+@(?:gmail|hotmail|outlook|yahoo)\.[A-Za-z]{2,}", re.I), "correo personal"),
)

DYNAMIC_GIT_EXCLUSIONS: Tuple[str, ...] = (
    ".env",
    "config.json",
    "src/akai_brain/last_session_context.json",
    "src/akai_brain/long_term_memory.json",
    "src/akai_brain/long_term_memory.json.bak",
    "src/akai_brain/lighting_devices.json",
    "src/akai_brain/lighting_scenes.json",
    "src/akai_brain/fast_path_config.json",
    "src/akai_brain/fast_path_config.json.bak",
    "assets/cached_fastpath",
)

CA01_PERSONAL_REGEXES: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"d:\\proyectos", re.I), "ruta personal D:\\Proyectos"),
    (re.compile(r"d:\\documents", re.I), "ruta personal D:\\Documents"),
    (re.compile(r"samsung\s+notes|samsungnotes", re.I), "app personal Samsung Notes"),
    (re.compile(r"epic\s+games", re.I), "app personal Epic Games"),
    (re.compile(r"\bgit\s+bash\b", re.I), "app personal Git Bash"),
    (re.compile(r"\bwarp\b", re.I), "app personal Warp"),
    (re.compile(r"rtx\s*2060", re.I), "GPU personal hardcodeada"),
    (re.compile(r"\b(?:_MONITOR_TARGET_RE|_CAMA_TARGET_RE|DEFAULT_BASE_SCENES|_load_fallback_scenes)\b"), "símbolo legado hardcodeado"),
)


def _strip_accents(text: str) -> str:
    return (
        text.lower()
        .replace("á", "a")
        .replace("é", "e")
        .replace("í", "i")
        .replace("ó", "o")
        .replace("ú", "u")
    )


def _run_cmd(args: List[str], timeout: float = 10.0) -> Tuple[int, str, str]:
    proc = subprocess.run(
        args,
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=CREATE_NO_WINDOW,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


MEMORY_MAX_BYTES = 10240  # 10 KB (AGENTS.md §5)
AGENTS_MAX_BYTES = 20480  # 20 KB (margen seguro bajo limite de 24 KB de Antigravity)

MODULARITY_FILE_WARN_LINES = 700
MODULARITY_FILE_HARD_CAP_LINES = 850
MODULARITY_FUNC_WARN_LINES = 120
LEGACY_FILE_LINE_CAPS: Dict[str, int] = {
    "src/backend/core.py": 5020,
    "src/backend/fast_path_router.py": 1920,
    "src/backend/media_controller.py": 1250,
    "src/backend/audio_engine.py": 1050,
    "src/backend/antigravity_daemon.py": 1020,
    "src/frontend/app.js": 2220,
    "src/frontend/styles.css": 1900,
    "src/frontend/expanded.css": 1900,
    "src/frontend/expanded.js": 1640,
    "src/frontend/visualizer.js": 1200,
}


def check_compile() -> Dict[str, Any]:
    t0 = time.perf_counter()
    py_files: List[Path] = []
    for base in (
        REPO_ROOT / "src" / "backend",
        REPO_ROOT / "src" / "akai_brain",
        REPO_ROOT / "tools",
        REPO_ROOT / ".agents" / "hooks",
    ):
        if not base.exists():
            continue
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in {".venv_mcp", ".venv", "__pycache__", ".git", "biblioteca_voces"}]
            for fname in files:
                if fname.endswith(".py"):
                    py_files.append(Path(root) / fname)

    errors: List[str] = []
    with tempfile.TemporaryDirectory(prefix="akai_qa_pyc_") as tmp_dir:
        for idx, py_path in enumerate(sorted(py_files)):
            cfile = os.path.join(tmp_dir, f"mod_{idx}.pyc")
            try:
                py_compile.compile(str(py_path), cfile=cfile, doraise=True)
            except Exception as exc:
                rel = py_path.relative_to(REPO_ROOT)
                errors.append(f"{rel}: {exc}")

    return {
        "name": "compile",
        "passed": len(errors) == 0,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "checked_files": len(py_files),
        "errors": errors,
    }


def check_static() -> Dict[str, Any]:
    t0 = time.perf_counter()
    candidate_patterns = [
        "src/backend/*.py",
        "src/frontend/*",
        "src/akai_brain/AGENTS.md",
        "src/akai_brain/.agents/skills/*/*.md",
        "src/akai_brain/.agents/skills/*/scripts/*.py",
        "src/akai_brain/magichome_mcp/*.py",
        "blueprints/*.blueprint.json",
        ".env.example",
    ]
    files_to_scan: List[Path] = []
    for pattern in candidate_patterns:
        for match in sorted(glob.glob(str(REPO_ROOT / pattern))):
            p = Path(match)
            if p.is_file():
                files_to_scan.append(p)

    leaks: List[str] = []
    for fpath in files_to_scan:
        try:
            content = fpath.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            leaks.append(f"{fpath.relative_to(REPO_ROOT)}: unreadable ({exc})")
            continue
        norm = _strip_accents(content)
        tokens = set(re.findall(r"[a-z0-9._-]+", norm))
        hashed_tokens = {hashlib.sha256(t.encode("utf-8")).hexdigest()[:16]: t for t in tokens}
        for digest, label in FORBIDDEN_TOKEN_HASHES:
            if digest in hashed_tokens:
                leaks.append(f"{fpath.relative_to(REPO_ROOT)}: coincidencia privada ({label})")
        for rx, label in FORBIDDEN_REGEXES:
            if rx.search(content):
                leaks.append(f"{fpath.relative_to(REPO_ROOT)}: patrón prohibido ({label})")

    core_path = REPO_ROOT / "src" / "backend" / "core.py"
    app_id_ok = False
    if core_path.exists():
        app_id_ok = 'SetCurrentProcessExplicitAppUserModelID("azbadger.akai.assistant.v1")' in core_path.read_text(
            encoding="utf-8", errors="replace"
        )
    if not app_id_ok:
        leaks.append("src/backend/core.py: AppUserModelID 'azbadger.akai.assistant.v1' ausente")

    # Spec 032 (CA-01): Escaneo anti-datos-personales en router, cerebro, MCP, skills y blueprint fast_path
    ca01_patterns = [
        "src/backend/fast_path_router.py",
        "src/backend/fastpath_config.py",
        "src/backend/routine_executor.py",
        "src/backend/fastpath_audio_cache.py",
        "src/akai_brain/AGENTS.md",
        "src/akai_brain/magichome_mcp/*.py",
        "src/akai_brain/.agents/skills/*/*.md",
        "src/akai_brain/.agents/skills/*/scripts/*.py",
        "blueprints/fast_path_config.blueprint.json",
    ]
    for pattern in ca01_patterns:
        for match in sorted(glob.glob(str(REPO_ROOT / pattern))):
            p = Path(match)
            if not p.is_file():
                continue
            try:
                content = p.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            rel_str = str(p.relative_to(REPO_ROOT))
            for rx, label in CA01_PERSONAL_REGEXES:
                if rx.search(content):
                    leaks.append(f"{rel_str}: dato personal/hardcodeado CA-01 ({label})")

    # Validar estructura neutra de blueprints/fast_path_config.blueprint.json
    fp_bp = REPO_ROOT / "blueprints" / "fast_path_config.blueprint.json"
    if not fp_bp.is_file():
        leaks.append("blueprints/fast_path_config.blueprint.json: archivo faltante")
    else:
        try:
            bp_data = json.loads(fp_bp.read_text(encoding="utf-8"))
            req_mods = ("apps", "datetime", "weather", "telemetry", "lighting", "routines")
            if not isinstance(bp_data, dict) or bp_data.get("version") != 1:
                leaks.append("blueprints/fast_path_config.blueprint.json: 'version' debe ser 1")
            em = bp_data.get("enabled_modules") if isinstance(bp_data, dict) else None
            if not isinstance(em, dict) or not all(isinstance(em.get(m), bool) for m in req_mods):
                leaks.append("blueprints/fast_path_config.blueprint.json: 'enabled_modules' incompleto")
            apps_sec = bp_data.get("apps") if isinstance(bp_data, dict) else None
            if not isinstance(apps_sec, dict) or apps_sec.get("custom_apps") != {}:
                leaks.append("blueprints/fast_path_config.blueprint.json: 'apps.custom_apps' debe ser {}")
            light_sec = bp_data.get("lighting") if isinstance(bp_data, dict) else None
            if (
                not isinstance(light_sec, dict)
                or light_sec.get("device_aliases") != {}
                or light_sec.get("scene_voice_phrases") != {}
                or light_sec.get("device_phrases", {}) != {}
            ):
                leaks.append("blueprints/fast_path_config.blueprint.json: 'lighting' debe ser neutro vacío")
            if not isinstance(bp_data, dict) or bp_data.get("routines") != {}:
                leaks.append("blueprints/fast_path_config.blueprint.json: 'routines' debe ser {}")
        except Exception as exc:
            leaks.append(f"blueprints/fast_path_config.blueprint.json: JSON inválido ({exc})")

    return {
        "name": "static",
        "passed": len(leaks) == 0,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "scanned_files": len(files_to_scan),
        "app_user_model_id_ok": app_id_ok,
        "leaks": leaks,
    }


def check_git(strict_tray: bool = False, strict_reqs: bool = False) -> Dict[str, Any]:
    t0 = time.perf_counter()
    issues: List[str] = []

    rc, out, err = _run_cmd(["git", "ls-files", "--", *DYNAMIC_GIT_EXCLUSIONS])
    if rc != 0:
        issues.append(f"git ls-files error: {err}")
    elif out:
        issues.append(f"Archivos dinamicos aun rastreados en Git: {out.splitlines()}")

    rc_bak, out_bak, _ = _run_cmd(["git", "ls-files", "--", "*.bak", "assets/cached_fastpath/*"])
    if rc_bak == 0 and out_bak:
        issues.append(f"Respaldos o caché MP3 rastreados en Git: {out_bak.splitlines()}")

    if (REPO_ROOT / "scratch").exists():
        issues.append("Carpeta temporal scratch/ existe en el repositorio")

    temp_artifacts: List[str] = []
    for base in (REPO_ROOT, REPO_ROOT / "src"):
        for root, dirs, files in os.walk(base):
            if base == REPO_ROOT and Path(root) != REPO_ROOT:
                dirs[:] = []
                continue
            dirs[:] = [d for d in dirs if not d.startswith(".venv") and d not in {".git", "__pycache__"}]
            for fname in files:
                if fname.endswith(".tmp") or fname.endswith(".corrupt.bak"):
                    temp_artifacts.append(str((Path(root) / fname).relative_to(REPO_ROOT)))
    if temp_artifacts:
        issues.append(f"Artefactos temporales residuales: {temp_artifacts}")

    tray_clean = True
    if strict_tray:
        rc_t, out_t, err_t = _run_cmd(["git", "diff", "--", "src/backend/tray_manager.py"])
        if rc_t != 0 or out_t:
            tray_clean = False
            issues.append(f"src/backend/tray_manager.py modificado o diff fallido ({err_t})")

    reqs_clean = True
    if strict_reqs:
        rc_r, out_r, err_r = _run_cmd(["git", "diff", "--", "requirements.txt"])
        if rc_r != 0 or out_r:
            reqs_clean = False
            issues.append(f"requirements.txt modificado o diff fallido ({err_r})")

    return {
        "name": "git",
        "passed": len(issues) == 0,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "strict_tray_clean": tray_clean,
        "strict_reqs_clean": reqs_clean,
        "issues": issues,
    }


def check_resources(strict_zombies: bool = False) -> Dict[str, Any]:
    t0 = time.perf_counter()
    issues: List[str] = []
    my_pid = os.getpid()

    ps_script = (
        "Get-Process -Name python,pythonw -ErrorAction SilentlyContinue | "
        "Select-Object Id,ProcessName,@{N='WS_MB';E={[math]::Round($_.WorkingSet64/1MB,1)}},CPU | "
        "ConvertTo-Json -Compress"
    )
    python_procs: List[Dict[str, Any]] = []
    try:
        rc, out, _ = _run_cmd(["powershell", "-NoProfile", "-Command", ps_script], timeout=6.0)
        if rc == 0 and out:
            parsed = json.loads(out)
            items = parsed if isinstance(parsed, list) else [parsed]
            for item in items:
                pid = int(item.get("Id", 0))
                if pid and pid != my_pid:
                    python_procs.append({
                        "pid": pid,
                        "name": item.get("ProcessName"),
                        "ws_mb": item.get("WS_MB"),
                        "cpu_s": item.get("CPU"),
                    })
    except Exception as exc:
        issues.append(f"Error consultando Get-Process: {exc}")

    if strict_zombies and python_procs:
        issues.append(f"Procesos python/pythonw activos detectados: {python_procs}")

    gpu_python_apps: List[str] = []
    nvidia_available = True
    try:
        rc_nv, out_nv, _ = _run_cmd(
            ["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader"],
            timeout=5.0,
        )
        if rc_nv == 0 and out_nv:
            for line in out_nv.splitlines():
                lower = line.lower()
                if "python" in lower or "akai" in lower:
                    gpu_python_apps.append(line.strip())
    except FileNotFoundError:
        nvidia_available = False
    except Exception:
        nvidia_available = False

    if gpu_python_apps:
        issues.append(f"Uso de VRAM detectado para procesos Python/Akai: {gpu_python_apps}")

    return {
        "name": "resources",
        "passed": len(issues) == 0,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "other_python_processes": python_procs,
        "nvidia_smi_checked": nvidia_available,
        "gpu_python_vram_entries": gpu_python_apps,
        "issues": issues,
    }


def check_governance() -> Dict[str, Any]:
    t0 = time.perf_counter()
    issues: List[str] = []
    metrics: Dict[str, Any] = {}

    budget_specs = (
        ("MEMORY.md", MEMORY_MAX_BYTES),
        ("AGENTS.md", AGENTS_MAX_BYTES),
    )
    for rel_name, limit in budget_specs:
        fpath = REPO_ROOT / rel_name
        if not fpath.exists():
            issues.append(f"{rel_name} no existe en la raiz del repositorio")
            continue
        size = fpath.stat().st_size
        pct = round((size / limit) * 100.0, 1)
        metrics[rel_name] = {"bytes": size, "limit_bytes": limit, "pct_used": pct}
        if size > limit:
            issues.append(f"{rel_name} excede el presupuesto: {size} B > {limit} B ({pct}%)")

    hooks_path = REPO_ROOT / ".agents" / "hooks.json"
    if hooks_path.exists():
        try:
            json.loads(hooks_path.read_text(encoding="utf-8"))
            metrics["hooks_json_valid"] = True
        except Exception as exc:
            metrics["hooks_json_valid"] = False
            issues.append(f".agents/hooks.json invalido: {exc}")

    return {
        "name": "governance",
        "passed": len(issues) == 0,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "metrics": metrics,
        "issues": issues,
    }


def evaluate_modularity(
    repo_root: Path,
    file_warn: int = MODULARITY_FILE_WARN_LINES,
    file_hard_cap: int = MODULARITY_FILE_HARD_CAP_LINES,
    func_warn: int = MODULARITY_FUNC_WARN_LINES,
    legacy_caps: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """Evalúa techos de tamaño de archivo (Ratchet en legacy + cap regular) y funciones Python largas."""
    t0 = time.perf_counter()
    caps = LEGACY_FILE_LINE_CAPS if legacy_caps is None else legacy_caps
    issues: List[str] = []
    warnings: List[str] = []

    candidates: List[Path] = []
    backend_dir = repo_root / "src" / "backend"
    if backend_dir.is_dir():
        candidates.extend(sorted(p for p in backend_dir.glob("*.py") if p.is_file()))

    frontend_dir = repo_root / "src" / "frontend"
    if frontend_dir.is_dir():
        for ext in (".js", ".css", ".html"):
            candidates.extend(
                sorted(p for p in frontend_dir.glob(f"*{ext}") if p.is_file())
            )

    skills_dir = repo_root / "src" / "akai_brain" / ".agents" / "skills"
    if skills_dir.is_dir():
        candidates.extend(
            sorted(p for p in skills_dir.glob("*/scripts/*.py") if p.is_file())
        )

    for fpath in candidates:
        rel_posix = fpath.relative_to(repo_root).as_posix()
        try:
            content = fpath.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            issues.append(f"{rel_posix}: no se pudo leer ({exc})")
            continue

        line_count = len(content.splitlines())
        if rel_posix in caps:
            cap = caps[rel_posix]
            if line_count > cap:
                issues.append(
                    f"{rel_posix}: {line_count} líneas supera el techo Ratchet ({cap}L); extraer lógica a módulo nuevo"
                )
            elif line_count > max(0, cap - 40):
                warnings.append(
                    f"{rel_posix}: {line_count}/{cap} líneas se acerca al techo Ratchet"
                )
            continue

        if line_count > file_hard_cap:
            issues.append(
                f"{rel_posix}: {line_count} líneas supera el techo estándar ({file_hard_cap}L)"
            )
        elif line_count > file_warn:
            warnings.append(
                f"{rel_posix}: {line_count} líneas supera aviso ({file_warn}L), considerar modularizar"
            )

        if fpath.suffix == ".py":
            try:
                tree = ast.parse(content, filename=rel_posix)
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        span = (node.end_lineno or node.lineno) - node.lineno + 1
                        if span > func_warn:
                            warnings.append(
                                f"{rel_posix}:{node.lineno} función '{node.name}' ({span}L > {func_warn}L)"
                            )
            except SyntaxError:
                pass

    return {
        "name": "modularity",
        "passed": len(issues) == 0,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "checked_files": len(candidates),
        "issues": issues,
        "warnings": warnings,
    }


def check_modularity() -> Dict[str, Any]:
    return evaluate_modularity(REPO_ROOT)


_UNIT_RUNNER_CODE = """
import io, json, sys, time, unittest
issues = []
tests_run = 0
failures = 0
errors = 0
skipped = 0
was_successful = False
suite_ms = 0.0
try:
    loader = unittest.TestLoader()
    suite = loader.discover(start_dir="tests", pattern="test_*.py")
    stream = io.StringIO()
    t_suite = time.perf_counter()
    result = unittest.TextTestRunner(stream=stream, verbosity=1).run(suite)
    suite_ms = round((time.perf_counter() - t_suite) * 1000.0, 2)
    tests_run = result.testsRun
    failures = len(result.failures)
    errors = len(result.errors)
    skipped = len(result.skipped)
    was_successful = result.wasSuccessful()
    for test, tb in result.failures:
        last_line = tb.strip().splitlines()[-1] if tb.strip() else "AssertionError"
        issues.append(f"FAIL {test.id()}: {last_line}")
    for test, tb in result.errors:
        last_line = tb.strip().splitlines()[-1] if tb.strip() else "Error"
        issues.append(f"ERROR {test.id()}: {last_line}")
except Exception as exc:
    errors = 1
    issues.append(f"Error ejecutando unittest discover: {exc}")

payload = {
    "tests_run": tests_run,
    "failures": failures,
    "errors": errors,
    "skipped": skipped,
    "suite_ms": suite_ms,
    "was_successful": was_successful,
    "issues": issues,
}
print("__AKAI_UNIT_JSON__" + json.dumps(payload, ensure_ascii=False))
sys.exit(0 if (was_successful and tests_run > 0 and errors == 0 and failures == 0) else 1)
""".strip()


def check_unit(timeout_s: float = 15.0) -> Dict[str, Any]:
    t0 = time.perf_counter()
    tests_dir = REPO_ROOT / "tests"
    if not tests_dir.is_dir():
        return {
            "name": "unit",
            "passed": False,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "suite_ms": 0.0,
            "tests_run": 0,
            "failures": 0,
            "errors": 0,
            "skipped": 0,
            "slow_warning": None,
            "issues": ["No se descubrieron pruebas unitarias en tests/test_*.py"],
        }

    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    tests_run = 0
    failures = 0
    errors = 0
    skipped = 0
    suite_ms = 0.0
    issues: List[str] = []
    timed_out = False
    returncode = 1

    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-c", _UNIT_RUNNER_CODE],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            creationflags=CREATE_NO_WINDOW,
        )
        returncode = proc.returncode
        parsed: Optional[Dict[str, Any]] = None
        for line in reversed((proc.stdout or "").splitlines()):
            if line.startswith("__AKAI_UNIT_JSON__"):
                parsed = json.loads(line[len("__AKAI_UNIT_JSON__"):])
                break

        if parsed is not None:
            tests_run = int(parsed.get("tests_run", 0))
            failures = int(parsed.get("failures", 0))
            errors = int(parsed.get("errors", 0))
            skipped = int(parsed.get("skipped", 0))
            suite_ms = float(parsed.get("suite_ms", 0.0))
            issues.extend(str(item) for item in parsed.get("issues", []))
            if tests_run == 0 and not issues:
                issues.append("No se descubrieron pruebas unitarias en tests/test_*.py")
        else:
            err_tail = (proc.stderr or proc.stdout or f"código {returncode}").strip()
            issues.append(f"Salida inesperada de unittest ({err_tail[:300]})")
    except subprocess.TimeoutExpired:
        timed_out = True
        issues.append(f"Timeout (> {timeout_s:.1f}s) ejecutando unittest discover")
    except Exception as exc:
        issues.append(f"Error lanzando subproceso unittest: {exc}")

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    passed = (returncode == 0) and (tests_run > 0) and not timed_out and failures == 0 and errors == 0
    slow_warning: Optional[str] = None
    if passed and suite_ms > 1000.0:
        slow_warning = f"Ejecución lenta de suite unittest ({suite_ms:.2f} ms > 1000.0 ms)"

    return {
        "name": "unit",
        "passed": passed,
        "elapsed_ms": elapsed_ms,
        "suite_ms": suite_ms,
        "tests_run": tests_run,
        "failures": failures,
        "errors": errors,
        "skipped": skipped,
        "slow_warning": slow_warning,
        "issues": issues,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Akai OS Assistant — QA Baseline Harness")
    parser.add_argument("--all", action="store_true", help="Ejecuta todas las auditorías base")
    parser.add_argument("--check-compile", action="store_true", help="Compila archivos .py sin dejar residuos")
    parser.add_argument("--check-unit", action="store_true", help="Ejecuta pruebas unitarias unittest en tests/ sin residuos")
    parser.add_argument("--check-static", action="store_true", help="Escaneo estático de privacidad/desacoplamiento")
    parser.add_argument("--check-git", action="store_true", help="Verifica higiene Git y temporales")
    parser.add_argument("--check-governance", action="store_true", help="Verifica presupuesto de MEMORY.md/AGENTS.md y hooks.json")
    parser.add_argument("--check-modularity", action="store_true", help="Verifica techos de modularidad (Ratchet legacy + cap estándar)")
    parser.add_argument("--check-resources", action="store_true", help="Audita procesos Python y VRAM RTX 2060")
    parser.add_argument("--strict-tray", action="store_true", help="Exige git diff vacío en tray_manager.py")
    parser.add_argument("--strict-reqs", action="store_true", help="Exige git diff vacío en requirements.txt")
    parser.add_argument("--strict-zombies", action="store_true", help="Falla si existen otros procesos python/pythonw")
    parser.add_argument("--json", action="store_true", help="Salida estructurada en JSON")
    args = parser.parse_args()

    run_all = args.all or not (
        args.check_compile
        or args.check_unit
        or args.check_static
        or args.check_git
        or args.check_governance
        or args.check_modularity
        or args.check_resources
    )

    results: List[Dict[str, Any]] = []
    if run_all or args.check_compile:
        results.append(check_compile())
    if run_all or args.check_unit:
        results.append(check_unit())
    if run_all or args.check_static:
        results.append(check_static())
    if run_all or args.check_git:
        results.append(check_git(strict_tray=args.strict_tray, strict_reqs=args.strict_reqs))
    if run_all or args.check_governance:
        results.append(check_governance())
    if run_all or args.check_modularity:
        results.append(check_modularity())
    if run_all or args.check_resources:
        results.append(check_resources(strict_zombies=args.strict_zombies))

    overall_pass = all(r["passed"] for r in results)
    payload = {"passed": overall_pass, "checks": results}

    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print("=== AKAI QA BASELINE HARNESS ===")
        for r in results:
            status = "PASS" if r["passed"] else "FAIL"
            if r["name"] == "unit" and r["passed"]:
                suite_ms_val = float(r.get("suite_ms", 0.0))
                print(
                    f"[{status}] {r['name']:10s} ({r['elapsed_ms']:.2f} ms) — "
                    f"{r['tests_run']} tests OK (suite {suite_ms_val:.2f} ms)"
                )
            else:
                print(f"[{status}] {r['name']:10s} ({r['elapsed_ms']:.2f} ms)")
            if r["name"] == "unit" and r.get("slow_warning"):
                print(f"       - WARN: {r['slow_warning']}")
            if isinstance(r.get("warnings"), list):
                for warn_item in r["warnings"]:
                    print(f"       - WARN: {warn_item}")
            for key in ("errors", "leaks", "issues"):
                val = r.get(key)
                if isinstance(val, list):
                    for item in val:
                        print(f"       - {item}")
            if r["name"] == "governance" and r.get("metrics"):
                for fname in ("MEMORY.md", "AGENTS.md"):
                    info = r["metrics"].get(fname)
                    if isinstance(info, dict):
                        print(f"       - {fname}: {info['bytes']}/{info['limit_bytes']} B ({info['pct_used']}%)")
            if r["name"] == "resources" and r.get("other_python_processes"):
                print(f"       - Otros python/pythonw activos: {r['other_python_processes']}")
        print(f"VEREDICTO: {'PASS' if overall_pass else 'FAIL'}")

    return 0 if overall_pass else 1


if __name__ == "__main__":
    sys.exit(main())
