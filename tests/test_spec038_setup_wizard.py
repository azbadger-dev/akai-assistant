"""Suite unittest determinista para Spec 038 (Setup Wizard / Instalador Portable)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
INSTALLER_DIR = REPO_ROOT / "installer"
SCRIPTS_DIR = INSTALLER_DIR / "scripts"
for _p in (str(INSTALLER_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_installer  # noqa: E402
import payload_manifest  # noqa: E402
import provision_helper  # noqa: E402


class TestPayloadManifest(unittest.TestCase):
    def _create_fake_repo(self, root: Path) -> None:
        files = {
            "src/backend/core.py": "print('ok')\n",
            "src/frontend/index.html": "<html></html>\n",
            "src/akai_brain/AGENTS.md": "# agents\n",
            "src/akai_brain/long_term_memory.json": '{"secret": 1}\n',
            "src/akai_brain/last_session_context.json": '{"ctx": 1}\n',
            "src/akai_brain/fast_path_config.json": '{"fp": 1}\n',
            "src/akai_brain/lighting_devices.json": '{"l": 1}\n',
            "src/akai_brain/tuya_devices.json": '{"t": 1}\n',
            "src/akai_brain/mcp_config.json": '{"m": 1}\n',
            "src/akai_brain/.git": "old-content",
            "src/akai_brain/.venv_mcp/lib.py": "x",
            "src/backend/__pycache__/core.cpython-311.pyc": "bin",
            "models/oye_akai.onnx": "onnx",
            "blueprints/config.blueprint.json": "{}\n",
            "tools/setup_system_integration.py": "# tool\n",
            "assets/akai.ico": "ico",
            "assets/cached_fastpath/a.mp3": "mp3",
            "requirements.txt": "requests\n",
            ".env.example": "KEY=\n",
            ".env": "SECRET=123\n",
            "config.json": '{"api": 1}\n',
            "USER.md": "private\n",
            ".gitignore": ".env\n",
            "README.md": "# readme\n",
            "docs/constitution.md": "# const\n",
            "logs/akai.log": "log\n",
            ".venv/Scripts/python.exe": "MZ",
            "src/backend/temp.bak": "bak",
        }
        for rel, content in files.items():
            p = root / Path(rel)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")

    def test_stage_payload_filters_and_clears_readonly_unicode_path(self) -> None:
        with tempfile.TemporaryDirectory(prefix="akai_s38_José María_") as tmp:
            repo = Path(tmp) / "repo origen"
            staging = Path(tmp) / "staging destino"
            self._create_fake_repo(repo)
            ro_file = repo / "src" / "backend" / "core.py"
            os.chmod(ro_file, stat.S_IREAD)
            try:
                manifest = payload_manifest.stage_payload(repo, staging, version="1.2.3")
            finally:
                os.chmod(ro_file, stat.S_IREAD | stat.S_IWRITE)

            self.assertEqual(manifest["version"], "1.2.3")
            self.assertTrue((staging / "src/backend/core.py").is_file())
            self.assertTrue((staging / "models/oye_akai.onnx").is_file())
            self.assertTrue((staging / "requirements.txt").is_file())
            marker = staging / "src/akai_brain/.git"
            self.assertTrue(marker.is_file())
            self.assertEqual(marker.stat().st_size, 0)
            self.assertFalse(payload_manifest.has_readonly(staging / "src/backend/core.py"))
            for forbidden in (
                ".env",
                "config.json",
                "USER.md",
                "src/akai_brain/long_term_memory.json",
                "src/akai_brain/last_session_context.json",
                "src/akai_brain/fast_path_config.json",
                "src/akai_brain/lighting_devices.json",
                "src/akai_brain/tuya_devices.json",
                "src/akai_brain/mcp_config.json",
                "src/akai_brain/.venv_mcp",
                "assets/cached_fastpath",
                "src/backend/__pycache__",
                "logs",
                ".venv",
                "src/backend/temp.bak",
            ):
                self.assertFalse((staging / Path(forbidden)).exists(), f"No debería existir: {forbidden}")

    def test_audit_detects_injected_secret_and_nonempty_marker(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            staging = Path(tmp) / "staging"
            (staging / "src/akai_brain").mkdir(parents=True)
            (staging / "src/akai_brain/.git").write_bytes(b"dirty")
            (staging / ".env").write_text("API=secret", encoding="utf-8")
            (staging / "config.json").write_text("{}", encoding="utf-8")
            (staging / "USER.md").write_text("bio", encoding="utf-8")
            (staging / "src/akai_brain/long_term_memory.json").write_text("{}", encoding="utf-8")
            (staging / "a.pyc").write_bytes(b"x")
            (staging / "__pycache__").mkdir()
            violations = payload_manifest.audit_staging_dir(staging)
            joined = "\n".join(violations)
            for expected in (".env", "config.json", "USER.md", "long_term_memory.json", "a.pyc", "__pycache__", "no vacío"):
                self.assertIn(expected, joined)


class TestBuildInstaller(unittest.TestCase):
    def test_find_iscc_from_path_and_candidates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_iscc = Path(tmp) / "ISCC.exe"
            fake_iscc.write_bytes(b"MZ" + b"\x00" * 16)
            found = build_installer.find_iscc(env={}, candidates=[fake_iscc], which_fn=lambda _n: None)
            self.assertEqual(found, fake_iscc)
            found_path = build_installer.find_iscc(env={}, candidates=[], which_fn=lambda n: str(fake_iscc) if n == "ISCC.exe" else None)
            self.assertEqual(found_path, fake_iscc)

    def test_install_inno_setup_fallback_after_winget_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp)
            fake_iscc = cache_dir / "ISCC.exe"
            calls = []

            def fake_runner(cmd):
                calls.append(cmd)
                if "winget" in cmd[0]:
                    return subprocess.CompletedProcess(cmd, 1, "", "winget fail")
                fake_iscc.write_bytes(b"MZ" + b"\x00" * 32)
                return subprocess.CompletedProcess(cmd, 0, "", "")

            def fake_dl(_url, dest: Path, _min_b: int) -> str:
                dest.write_bytes(b"MZ" + b"\x00" * 64)
                return "abc"

            with mock.patch("build_installer.shutil.which", return_value="winget.exe"):
                result = build_installer.install_inno_setup(
                    cache_dir=cache_dir,
                    finder=lambda: fake_iscc if fake_iscc.is_file() else None,
                    runner=fake_runner,
                    downloader=fake_dl,
                )
            self.assertEqual(result, fake_iscc)
            self.assertEqual(len(calls), 2)

    def test_verify_pe_and_hash_detects_corrupt_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.exe"
            bad.write_bytes(b"XX" + b"\x00" * 2000)
            with self.assertRaises(build_installer.CacheError):
                build_installer.verify_pe_and_hash(bad, min_bytes=100)

            good = Path(tmp) / "good.exe"
            payload = b"MZ" + b"A" * 2000
            good.write_bytes(payload)
            digest = hashlib.sha256(payload).hexdigest()
            self.assertEqual(build_installer.verify_pe_and_hash(good, expected_sha256=digest, min_bytes=100), digest)
            with self.assertRaises(build_installer.CacheError):
                build_installer.verify_pe_and_hash(good, expected_sha256="0" * 64, min_bytes=100)

    def test_main_exit_codes_3_4_5_6(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with mock.patch("build_installer.payload_manifest.stage_payload", side_effect=payload_manifest.PayloadAuditError("leak")):
                self.assertEqual(build_installer.main(["--repo-root", str(root)]), build_installer.EXIT_AUDIT_FAIL)

            with mock.patch("build_installer.payload_manifest.stage_payload", return_value={"file_count": 1, "total_bytes": 1}), \
                 mock.patch("build_installer.ensure_binary_cache", side_effect=build_installer.CacheError("bad")):
                self.assertEqual(build_installer.main(["--repo-root", str(root), "--keep-staging"]), build_installer.EXIT_CACHE_FAIL)

            with mock.patch("build_installer.payload_manifest.stage_payload", return_value={"file_count": 1, "total_bytes": 1}), \
                 mock.patch("build_installer.ensure_binary_cache", return_value={}), \
                 mock.patch("build_installer.find_iscc", return_value=None):
                self.assertEqual(build_installer.main(["--repo-root", str(root), "--skip-iscc-install", "--keep-staging"]), build_installer.EXIT_ISCC_MISSING)

            with mock.patch("build_installer.payload_manifest.stage_payload", return_value={"file_count": 1, "total_bytes": 1}), \
                 mock.patch("build_installer.ensure_binary_cache", return_value={}), \
                 mock.patch("build_installer.find_iscc", return_value=Path("ISCC.exe")), \
                 mock.patch("build_installer.compile_iss", side_effect=build_installer.IsccError("boom")):
                self.assertEqual(build_installer.main(["--repo-root", str(root), "--keep-staging"]), build_installer.EXIT_ISCC_FAIL)


class TestProvisionHelper(unittest.TestCase):
    def test_validate_python_rejects_windowsapps_zero_and_wrong_version(self) -> None:
        res_stub = provision_helper.validate_python_executable(r"C:\Users\User\AppData\Local\Microsoft\WindowsApps\python.exe")
        self.assertFalse(res_stub["valid"])
        self.assertIn("WindowsApps", str(res_stub["reason"]))

        with tempfile.TemporaryDirectory() as tmp:
            zero = Path(tmp) / "python.exe"
            zero.write_bytes(b"")
            res_zero = provision_helper.validate_python_executable(str(zero))
            self.assertFalse(res_zero["valid"])

            fake = Path(tmp) / "py_fake.exe"
            fake.write_bytes(b"MZ" + b"\x00" * 16)
            for out_line in ("3.12.1|64|C:\\Py312\\python.exe", "3.10.9|64|C:\\Py310\\python.exe", "3.11.9|32|C:\\Py311x86\\python.exe"):
                proc = subprocess.CompletedProcess([str(fake)], 0, out_line + "\n", "")
                with mock.patch("provision_helper.subprocess.run", return_value=proc):
                    self.assertFalse(provision_helper.validate_python_executable(str(fake))["valid"])

            ok_proc = subprocess.CompletedProcess([str(fake)], 0, "3.11.9|64|C:\\Py311\\python.exe\n", "")
            with mock.patch("provision_helper.subprocess.run", return_value=ok_proc):
                res_ok = provision_helper.validate_python_executable(str(fake))
                self.assertTrue(res_ok["valid"])
                self.assertEqual(res_ok["version"], "3.11.9")
                self.assertEqual(res_ok["bits"], 64)

    def test_download_oww_atomic_corrupt_http_error_and_cancel(self) -> None:
        captured_timeouts = []

        class FakeResp:
            def __init__(self, status: int, body: bytes) -> None:
                self.status = status
                self._body = body

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def raise_for_status(self) -> None:
                if self.status >= 400:
                    raise RuntimeError(f"HTTP {self.status}")

            def iter_content(self, chunk_size: int = 65536):
                for i in range(0, len(self._body), chunk_size):
                    yield self._body[i : i + chunk_size]

        def fake_get(url: str, stream: bool = True, timeout=None):
            captured_timeouts.append((stream, timeout))
            if url.endswith("/good.onnx"):
                return FakeResp(200, b"X" * 70_000)
            if url.endswith("/tiny.onnx"):
                return FakeResp(200, b"small")
            return FakeResp(500, b"")

        with tempfile.TemporaryDirectory() as tmp, mock.patch("requests.get", side_effect=fake_get):
            base = Path(tmp)
            status = base / "progress.json"
            models = base / "models"
            models.mkdir()
            truncated = models / "good.onnx"
            truncated.write_bytes(b"corrupt")
            res, code = provision_helper.download_oww_models(status, models_dir=models, url_map={"good.onnx": "https://mock.local/good.onnx"})
            self.assertEqual(code, 0)
            self.assertTrue(res["ok"])
            self.assertGreaterEqual(truncated.stat().st_size, provision_helper.MIN_ONNX_BYTES)
            self.assertFalse((models / "good.onnx.tmp").exists())
            self.assertEqual(captured_timeouts[0], (True, (10, 60)))

            _res2, code2 = provision_helper.download_oww_models(status, models_dir=models, url_map={"tiny.onnx": "https://mock.local/tiny.onnx"})
            self.assertEqual(code2, provision_helper.EXIT_OWW_CORRUPT)
            self.assertFalse((models / "tiny.onnx").exists())

            _res3, code3 = provision_helper.download_oww_models(status, models_dir=models, url_map={"err.onnx": "https://mock.local/err.onnx"})
            self.assertEqual(code3, provision_helper.EXIT_OWW_NET)

            cancel = base / "cancel.flag"
            cancel.write_text("1", encoding="utf-8")
            _res4, code4 = provision_helper.download_oww_models(status, cancel_file=cancel, models_dir=models, url_map={"c.onnx": "https://mock.local/good.onnx"})
            self.assertEqual(code4, provision_helper.EXIT_CANCELLED)

    def test_verify_deps(self) -> None:
        ok_res, ok_code = provision_helper.verify_packages(["json", "pathlib"])
        self.assertEqual(ok_code, 0)
        self.assertTrue(ok_res["ok"])
        bad_res, bad_code = provision_helper.verify_packages(["json", "__definitely_missing_pkg_akai__"])
        self.assertEqual(bad_code, provision_helper.EXIT_DEPS_MISSING)
        self.assertIn("__definitely_missing_pkg_akai__", bad_res["missing"])


class TestStaticContracts(unittest.TestCase):
    def test_personal_data_patterns_sync_python_and_ps1(self) -> None:
        ps1 = (SCRIPTS_DIR / "uninstall_akai.ps1").read_text(encoding="utf-8-sig")
        block_match = re.search(r"\$PERSONAL_DATA_PATTERNS\s*=\s*@\((.*?)\)", ps1, re.S)
        self.assertIsNotNone(block_match)
        ps_patterns = tuple(re.findall(r'"([^"]+)"', block_match.group(1)))  # type: ignore[union-attr]
        self.assertEqual(ps_patterns, payload_manifest.PERSONAL_DATA_PATTERNS)

    def test_iss_contract_assertions(self) -> None:
        raw_iss = (INSTALLER_DIR / "akai_setup.iss").read_bytes()
        self.assertTrue(raw_iss.startswith(b"\xef\xbb\xbf"), "akai_setup.iss debe guardarse con BOM UTF-8")
        iss = raw_iss.decode("utf-8-sig")
        for token in (
            "AppName=A.K.A.I. OS Assistant",
            "AppPublisherURL=https://github.com/azbadger-dev/akai-assistant",
            "PrivilegesRequired=lowest",
            "DefaultDirName={localappdata}\\Akai",
            "ArchitecturesAllowed=x64",
            "Compression=zip",
            "SolidCompression=no",
            "VersionInfoCompany=azbadger-dev",
            "VersionInfoProductName=A.K.A.I. OS Assistant",
            "VersionInfoOriginalFileName=Akai-Setup.exe",
            "Flags: dontcopy",
            "CREATE_NO_WINDOW",
            "$08000000",
            "Reintentar paso",
            "Iniciar A.K.A.I. al finalizar",
            "-2147219198",
            "0x80040902",
            "Conservar datos personales",
            "Borrado 100% completo",
            "Chr(HexCode)",
            "PerformCancelCleanup",
            "rollback-fresh",
            "UninstallLogPath",
            "-LogFile",
            "OpenLogButton",
            "ReadLogTail",
            "Abrir log completo",
            "ScaleY(26)",
        ):
            self.assertIn(token, iss, f"Falta token requerido en akai_setup.iss: {token}")
        run_line = next(line for line in iss.splitlines() if "Iniciar A.K.A.I. al finalizar" in line)
        self.assertNotIn("unchecked", run_line.lower())
        self.assertNotIn("tasklist", iss.lower())

        cancel_match = re.search(r"procedure CancelButtonClick\(.*?\nend;", iss, re.S)
        self.assertIsNotNone(cancel_match)
        cancel_body = cancel_match.group(0)  # type: ignore[union-attr]
        prov_branch = cancel_body.split("if IsProvisioning then", 1)[1]
        self.assertIn("Cancel := False;", prov_branch)
        self.assertNotIn("Cancel := True;", prov_branch)

        init_uninst = re.search(r"function InitializeUninstall: Boolean;.*?\nend;", iss, re.S)
        self.assertIsNotNone(init_uninst)
        self.assertIn("ExitCode <> 0", init_uninst.group(0))  # type: ignore[union-attr]
        cur_uninst = re.search(r"procedure CurUninstallStepChanged\(.*?\nend;", iss, re.S)
        self.assertIsNotNone(cur_uninst)
        self.assertIn("ExitCode <> 0", cur_uninst.group(0))  # type: ignore[union-attr]
        self.assertIn("-LogFile", cur_uninst.group(0))  # type: ignore[union-attr]

    def test_ps1_and_gitignore_contracts(self) -> None:
        prov = (SCRIPTS_DIR / "provision_akai.ps1").read_text(encoding="utf-8-sig")
        uninst = (SCRIPTS_DIR / "uninstall_akai.ps1").read_text(encoding="utf-8-sig")
        gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")

        for name, content in (("provision_akai.ps1", prov), ("uninstall_akai.ps1", uninst)):
            self.assertNotIn("tasklist", content.lower(), f"Prohibido tasklist en {name}")
            self.assertIn("Get-CimInstance", content, f"Falta CIM en {name}")
            self.assertIn("Win32_Process", content, f"Falta Win32_Process en {name}")
            self.assertNotRegex(content.lower(), r"desktop.*\.bat", f"Prohibido .bat en Escritorio en {name}")

        self.assertNotIn('struct.calcsize(""P"")', prov)
        self.assertIn("Stop-ProcessTree", prov)
        self.assertIn("System.Diagnostics.ProcessStartInfo", prov)
        self.assertIn("CreateNoWindow = $true", prov)
        self.assertIn("ReadToEndAsync()", prov)
        self.assertIn("$proc.Dispose()", prov)
        self.assertIn("$exitVal = 124", prov)
        self.assertIn("[int]$TimeoutSeconds = 0", prov)
        self.assertNotIn("AddSeconds(360)", prov)
        self.assertIn("rollback-fresh", prov)

        for token in (
            "https://github.com/azbadger-dev/akai-assistant.git",
            "main",
            "remote get-url origin",
            "remote set-url origin",
            "remote add origin",
            "reset --mixed origin/main",
            "check-ignore -q src/akai_brain/.git",
            "-2147219198",
            "0x80040902",
            '"/passive"',
        ):
            self.assertIn(token, prov, f"Falta token en provision_akai.ps1: {token}")
        self.assertNotIn("SimpleInstall=1", prov)
        self.assertIn("SHChangeNotify", uninst)
        self.assertTrue((SCRIPTS_DIR / "provision_akai.ps1").read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertTrue((SCRIPTS_DIR / "uninstall_akai.ps1").read_bytes().startswith(b"\xef\xbb\xbf"))

        # Idempotencia Git: fetch/reset/check-ignore fuera del bloque if (-not (Test-Path ... $gitDir))
        git_if_match = re.search(r"if \(-not \(Test-Path -LiteralPath \$gitDir\)\) \{(.*?)\n        \}", prov, re.S)
        self.assertIsNotNone(git_if_match)
        git_if_body = git_if_match.group(1)  # type: ignore[union-attr]
        self.assertNotIn("fetch --depth 1 origin main", git_if_body)
        self.assertNotIn("reset --mixed origin/main", git_if_body)

        for entry in ("installer/dist/", "installer/cache/", "installer/build/", "*.exe"):
            self.assertIn(entry, gitignore)

    def test_ps1_python_probe_executes_cleanly(self) -> None:
        prov = (SCRIPTS_DIR / "provision_akai.ps1").read_text(encoding="utf-8-sig")
        match = re.search(r'\$probe\s*=\s*"([^"]+)"', prov)
        self.assertIsNotNone(match, "No se encontró la sonda $probe en provision_akai.ps1")
        probe_code = match.group(1)  # type: ignore[union-attr]
        res = subprocess.run(
            [sys.executable, "-c", probe_code],
            capture_output=True,
            text=True,
            timeout=10,
            stdin=subprocess.DEVNULL,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertRegex(res.stdout.strip(), r"^3\.11\.\d+\|64\|.+$")

    def test_ps1_invoke_hidden_process_preserves_nonzero_exit_code(self) -> None:
        env = os.environ.copy()
        env["AKAI_TEST_PROV"] = str(SCRIPTS_DIR / "provision_akai.ps1")
        env["AKAI_TEST_PY"] = sys.executable
        ps_cmd = (
            "$tokens=$null; $errs=$null; "
            "$ast=[System.Management.Automation.Language.Parser]::ParseFile($env:AKAI_TEST_PROV, [ref]$tokens, [ref]$errs); "
            "if ($errs.Count -gt 0) { throw ($errs | Out-String) }; "
            "$fn=$ast.Find({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Invoke-HiddenProcess' }, $true); "
            "function Write-Log { param([string]$Message) }; "
            "function Write-Status { }; "
            "function Stop-ProcessTree { param([int]$RootPid) }; "
            "Invoke-Expression $fn.Extent.Text; "
            "$r=Invoke-HiddenProcess -FilePath $env:AKAI_TEST_PY -Arguments '-c \"import sys; print(123); print(456, file=sys.stderr); sys.exit(2)\"' -TimeoutSeconds 10; "
            "Write-Output \"EXIT=$($r.ExitCode)|OUT=$($r.StdOut.Trim())|ERR=$($r.StdErr.Trim())\""
        )
        res = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            env=env,
            timeout=15,
            stdin=subprocess.DEVNULL,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("EXIT=2|OUT=123|ERR=456", res.stdout.strip())


if __name__ == "__main__":
    unittest.main()
