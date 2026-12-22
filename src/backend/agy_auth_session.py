"""
Resolución viva de Antigravity CLI (`agy`), instalación directa y sesión de login interactiva (Spec 035).

Módulo puro desacoplado de core.py y onboarding_manager.py (`<= 350` L, `0` deps nuevas).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from fail_gracefully import build_error_card, classify_agy_error, log_technical_error


CREATE_NO_WINDOW: int = 0x08000000
_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07|\r")
_ACCOUNTS_URL_RE = re.compile(r"https://accounts\.google\.com/[^\s\"'<>]+")
_CODE_PROMPT_MARKERS = ("authorization code", "paste the authorization", "callback url", "enter code", "code:")
_VERIFY_MARKERS = ("not eligible", "verify your account", "verify:")


def _read_windows_registry_paths() -> List[str]:
    """Lee las entradas actuales de PATH desde el registro de Windows sin reiniciar el proceso."""
    if sys.platform != "win32":
        return []
    import winreg

    raw_segments: List[str] = []
    targets = (
        (winreg.HKEY_CURRENT_USER, r"Environment"),
        (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
    )
    for hive, subkey in targets:
        try:
            with winreg.OpenKey(hive, subkey) as key:
                val, _ = winreg.QueryValueEx(key, "Path")
                if isinstance(val, str) and val.strip():
                    raw_segments.extend(val.split(os.pathsep))
        except OSError:
            pass
    local_app = os.environ.get("LOCALAPPDATA", "")
    user_prof = os.environ.get("USERPROFILE", "")
    if local_app:
        raw_segments.append(os.path.join(local_app, "agy", "bin"))
    if user_prof:
        raw_segments.append(os.path.join(user_prof, ".local", "bin"))
    expanded: List[str] = []
    seen: Set[str] = set()
    for seg in raw_segments:
        clean = os.path.expandvars(seg.strip().strip('"'))
        norm = os.path.normcase(os.path.normpath(clean)) if clean else ""
        if clean and norm not in seen:
            seen.add(norm)
            expanded.append(clean)
    return expanded


def resolve_agy_bin_live() -> Optional[str]:
    """Localiza `agy.exe`/`agy` revisando PATH actual, registro vivo de Windows y rutas estándar."""
    direct = shutil.which("agy.exe") or shutil.which("agy")
    if direct:
        return direct
    for folder in _read_windows_registry_paths():
        for exe_name in ("agy.exe", "agy.cmd", "agy"):
            cand = os.path.join(folder, exe_name)
            if os.path.isfile(cand):
                cur_path = os.environ.get("PATH", "")
                if os.path.normcase(folder) not in os.path.normcase(cur_path):
                    os.environ["PATH"] = folder + (os.pathsep + cur_path if cur_path else "")
                return cand
    return None


def build_refreshed_env() -> Dict[str, str]:
    """Retorna copia de `os.environ` con PATH actualizado desde registro para subprocesos/reinicios."""
    env = os.environ.copy()
    resolve_agy_bin_live()
    reg_dirs = _read_windows_registry_paths()
    cur_parts = [p for p in env.get("PATH", "").split(os.pathsep) if p.strip()]
    seen = {os.path.normcase(os.path.normpath(p)) for p in cur_parts}
    merged = list(cur_parts)
    for folder in reg_dirs:
        norm = os.path.normcase(os.path.normpath(folder))
        if norm not in seen and os.path.isdir(folder):
            seen.add(norm)
            merged.append(folder)
    env["PATH"] = os.pathsep.join(merged)
    return env


def _execute_agy_install_ps1(
    logger_tag: str,
    repo_root: Optional[str] = None,
    require_zero_rc: bool = False,
) -> Tuple[Optional[str], Optional[str], str]:
    """Ejecuta `install.ps1` en Windows sin consola visible y retorna `(agy_path, error_code, output)`."""
    cmd = [
        "powershell.exe",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-Command",
        "irm https://antigravity.google/cli/install.ps1 | iex",
    ]
    try:
        proc = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120.0,
            creationflags=CREATE_NO_WINDOW,
        )
        combined = "\n".join(p for p in (proc.stdout, proc.stderr) if p).strip()
        agy_path = resolve_agy_bin_live()
        if agy_path and (not require_zero_rc or proc.returncode == 0):
            return agy_path, None, combined
        low = combined.lower()
        code = (
            "NETWORK_OFFLINE"
            if any(tok in low for tok in ("network", "resolve", "connect", "timed out", "timeout"))
            else "AGY_NOT_FOUND"
        )
        log_technical_error(logger_tag, code, combined or f"rc={proc.returncode}", repo_root=repo_root)
        return None, code, combined
    except subprocess.TimeoutExpired:
        log_technical_error(logger_tag, "NETWORK_OFFLINE", "install.ps1 timeout 120s", repo_root=repo_root)
        return None, "NETWORK_OFFLINE", ""
    except Exception as exc:
        log_technical_error(logger_tag, "AGY_NOT_FOUND", str(exc), repo_root=repo_root)
        return None, "AGY_NOT_FOUND", str(exc)


def install_agy_cli_windows(repo_root: Optional[str] = None) -> Dict[str, Any]:
    """Ejecuta el instalador oficial de Google Antigravity CLI en Windows sin consola visible."""
    if sys.platform != "win32":
        return {"ok": False, "agy_path": None, "error": build_error_card("AGY_NOT_FOUND")}
    existing = resolve_agy_bin_live()
    if existing:
        return {"ok": True, "agy_path": existing, "already_installed": True, "error": None}
    agy_path, code, combined = _execute_agy_install_ps1("AgyInstaller", repo_root=repo_root)
    if agy_path:
        return {"ok": True, "agy_path": agy_path, "already_installed": False, "error": None}
    return {"ok": False, "agy_path": None, "error": build_error_card(code or "AGY_NOT_FOUND", combined)}


def reinstall_agy_cli_windows(repo_root: Optional[str] = None) -> Dict[str, Any]:
    """Reinstala Antigravity CLI con respaldo temporal del binario previo y rollback automático."""
    if sys.platform != "win32":
        return {
            "ok": False,
            "agy_path": None,
            "reinstalled": False,
            "restored_previous": False,
            "error": build_error_card("AGY_NOT_FOUND"),
        }
    existing = resolve_agy_bin_live()
    if not existing or not os.path.isfile(existing):
        log_technical_error("AgyReinstaller", "AGY_NOT_FOUND", "No previous agy binary found", repo_root=repo_root)
        return {
            "ok": False,
            "agy_path": None,
            "reinstalled": False,
            "restored_previous": False,
            "error": build_error_card("AGY_NOT_FOUND"),
        }

    with tempfile.TemporaryDirectory(prefix="akai_agy_backup_") as tmp_dir:
        backup_file = os.path.join(tmp_dir, os.path.basename(existing))
        shutil.copy2(existing, backup_file)
        try:
            os.remove(existing)
        except OSError:
            pass

        agy_path, code, combined = _execute_agy_install_ps1(
            "AgyReinstaller",
            repo_root=repo_root,
            require_zero_rc=True,
        )
        if agy_path:
            return {
                "ok": True,
                "agy_path": agy_path,
                "reinstalled": True,
                "restored_previous": False,
                "error": None,
            }

        restored_previous = False
        try:
            parent_dir = os.path.dirname(existing)
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)
            shutil.copy2(backup_file, existing)
            restored_previous = os.path.isfile(existing)
        except OSError as restore_exc:
            log_technical_error("AgyReinstaller", "AGY_NOT_FOUND", f"rollback failed: {restore_exc}", repo_root=repo_root)

        return {
            "ok": False,
            "agy_path": existing if restored_previous else None,
            "reinstalled": False,
            "restored_previous": restored_previous,
            "error": build_error_card(code or "AGY_NOT_FOUND", combined),
        }


class AgyInteractiveLoginSession:
    """Administra `agy login` por tubería capturando enlaces de código OAuth y verificación Google."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: Optional[subprocess.Popen[str]] = None
        self._status: str = "idle"
        self._auth_url: Optional[str] = None
        self._verify_url: Optional[str] = None
        self._error: Optional[Dict[str, Any]] = None
        self._allowed_urls: Set[str] = set()
        self._lines: List[str] = []
        self._no_browser: bool = False
        self._repo_root: Optional[str] = None

    def is_allowed_dynamic_url(self, url: str) -> bool:
        clean = (url or "").strip()
        if not clean.startswith("https://accounts.google.com/"):
            return False
        with self._lock:
            return clean in self._allowed_urls

    def _extract_last_accounts_url(self, lines: List[str]) -> Optional[str]:
        merged_lines: List[str] = []
        for raw in lines:
            stripped = raw.strip()
            if (
                merged_lines
                and "https://accounts.google.com/" in merged_lines[-1]
                and stripped
                and " " not in stripped
                and not stripped.lower().startswith(("paste", "verification", "open", "select"))
            ):
                merged_lines[-1] = merged_lines[-1] + stripped
            else:
                merged_lines.append(stripped)
        matches = _ACCOUNTS_URL_RE.findall("\n".join(merged_lines))
        return matches[-1] if matches else None

    def _parse_buffer_locked(self) -> None:
        text = "\n".join(self._lines)
        low = text.lower()
        found_url = self._extract_last_accounts_url(self._lines)
        if found_url:
            self._allowed_urls.add(found_url)
        if any(m in low for m in _VERIFY_MARKERS):
            if found_url:
                self._verify_url = found_url
            self._status = "needs_verification"
            return
        if any(m in low for m in _CODE_PROMPT_MARKERS):
            if found_url:
                self._auth_url = found_url
            if self._status not in ("submitting_code", "authenticated", "needs_verification"):
                self._status = "needs_code"

    def _reader_worker(self, proc: subprocess.Popen[str]) -> None:
        try:
            stdout = proc.stdout
            if stdout is not None:
                for raw_line in iter(stdout.readline, ""):
                    clean = _ANSI_RE.sub("", raw_line).rstrip("\n")
                    with self._lock:
                        if self._proc is not proc:
                            return
                        self._lines.append(clean)
                        if len(self._lines) > 120:
                            self._lines = self._lines[-120:]
                        self._parse_buffer_locked()
            rc = proc.wait(timeout=5.0)
        except Exception as exc:
            with self._lock:
                if self._proc is proc:
                    self._status = "error"
                    self._error = build_error_card("GOOGLE_AUTH_REQUIRED", str(exc))
            return

        with self._lock:
            if self._proc is not proc:
                return
            combined = "\n".join(self._lines).strip()
            low = combined.lower()
            if rc == 0 and not any(tok in low for tok in ("not logged in", "not eligible", "unauthenticated", "signed out")):
                self._status = "authenticated"
                self._error = None
            elif self._status != "needs_verification":
                code = classify_agy_error(combined, returncode=rc)
                code = "GOOGLE_AUTH_REQUIRED" if code == "AGY_OUTPUT_INVALID" else code
                log_technical_error("AgyLogin", code, combined, repo_root=self._repo_root)
                self._status = "error"
                self._error = build_error_card(code, combined)

    def _terminate_locked(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=1.5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    def start(self, no_browser: bool = False, repo_root: Optional[str] = None) -> Dict[str, Any]:
        agy_bin = resolve_agy_bin_live()
        if not agy_bin:
            return {"ok": False, "status": "error", "error": build_error_card("AGY_NOT_FOUND")}

        with self._lock:
            self._terminate_locked()
            self._no_browser = bool(no_browser)
            self._repo_root = repo_root
            self._status = "waiting_browser"
            self._auth_url = None
            self._verify_url = None
            self._error = None
            self._lines = []

            cmd = [agy_bin, "login"] + (["--no-browser"] if no_browser else [])
            try:
                proc = subprocess.Popen(
                    cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=CREATE_NO_WINDOW,
                )
            except FileNotFoundError:
                self._status = "error"
                self._error = build_error_card("AGY_NOT_FOUND")
                return self.poll()
            except Exception as exc:
                self._status = "error"
                self._error = build_error_card("GOOGLE_AUTH_REQUIRED", str(exc))
                return self.poll()
            self._proc = proc
            threading.Thread(target=self._reader_worker, args=(proc,), daemon=True).start()
        time.sleep(0.35)
        return self.poll()

    def poll(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "ok": self._status != "error",
                "status": self._status,
                "auth_url": self._auth_url,
                "verify_url": self._verify_url,
                "error": self._error,
            }

    def submit_code(self, raw_code: str) -> Dict[str, Any]:
        code = (raw_code or "").strip()
        if not code:
            return {"ok": False, "status": "needs_code", "error": build_error_card("GOOGLE_AUTH_REQUIRED", "Código vacío.")}
        with self._lock:
            proc = self._proc
            if proc is None or proc.poll() is not None or proc.stdin is None:
                return {"ok": False, "status": "error", "error": build_error_card("GOOGLE_AUTH_REQUIRED")}
            try:
                proc.stdin.write(code + "\n")
                proc.stdin.flush()
                self._status = "submitting_code"
                self._error = None
            except Exception as exc:
                self._status = "error"
                self._error = build_error_card("GOOGLE_AUTH_REQUIRED", str(exc))
        return self.poll()

    def retry_verification(self) -> Dict[str, Any]:
        agy_bin = resolve_agy_bin_live()
        if not agy_bin:
            return {"ok": False, "status": "error", "error": build_error_card("AGY_NOT_FOUND")}
        try:
            chk = subprocess.run(
                [agy_bin, "login", "--status"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=8.0,
                creationflags=CREATE_NO_WINDOW,
            )
            if chk.returncode == 0 and "not logged in" not in (chk.stdout + chk.stderr).lower():
                with self._lock:
                    self._terminate_locked()
                    self._status = "authenticated"
                    self._error = None
                return self.poll()
        except Exception:
            pass
        return self.start(no_browser=self._no_browser, repo_root=self._repo_root)

    def cancel(self) -> None:
        with self._lock:
            self._terminate_locked()
            self._status = "idle"


_LOGIN_SESSION = AgyInteractiveLoginSession()


def start_interactive_login(no_browser: bool = False, repo_root: Optional[str] = None) -> Dict[str, Any]:
    return _LOGIN_SESSION.start(no_browser=no_browser, repo_root=repo_root)


def poll_login_status() -> Dict[str, Any]:
    return _LOGIN_SESSION.poll()


def submit_login_code(code: str) -> Dict[str, Any]:
    return _LOGIN_SESSION.submit_code(code)


def retry_login_verification() -> Dict[str, Any]:
    return _LOGIN_SESSION.retry_verification()


def cancel_login() -> None:
    _LOGIN_SESSION.cancel()


def is_allowed_dynamic_url(url: str) -> bool:
    return _LOGIN_SESSION.is_allowed_dynamic_url(url)
