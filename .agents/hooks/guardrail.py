#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
guardrail.py — PreToolUse deterministic guardrail hook for Antigravity (Akai OS Assistant).

Reads the Antigravity PreToolUse JSON payload from stdin and enforces:
  1. DENY: `tasklist` invocations on Windows (hangs under isolated agent shells; use Get-Process).
  2. DENY: `git add` targeting private/dynamic files (USER.md, .git-archive-log.md, .env, config.json).
  3. FORCE_ASK: `git commit` or `git push` (requires explicit developer approval after manual validation).

For all other commands:
  - Emits `{"decision": "ask"}` when `BypassSandbox` is True (never auto-bypasses unsandboxed approval).
  - Emits `{"decision": "allow"}` for safe sandboxed commands (Antigravity requires an explicit `decision`).
"""

from __future__ import annotations

import json
import re
import sys
from typing import Any, Dict


TASKLIST_RE = re.compile(
    r"(?:^|[;&|(\r\n]\s*)(?:&\s*)?(?:cmd(?:\.exe)?\s+/c\s+)?tasklist(?:\.exe)?(?:\s|$|[;&|)])",
    re.IGNORECASE,
)

GIT_COMMIT_PUSH_RE = re.compile(
    r"(?:^|[;&|(\r\n]\s*)(?:&\s*)?git(?:\.exe)?\b"
    r"(?:\s+(?:-[Cc]\s+\S+|--[a-z-]+(?:=\S+)?))*\s+"
    r"(commit|push)\b",
    re.IGNORECASE,
)

GIT_ADD_PRIVATE_RE = re.compile(
    r"(?:^|[;&|(\r\n]\s*)(?:&\s*)?git(?:\.exe)?\b"
    r"(?:\s+(?:-[Cc]\s+\S+|--[a-z-]+(?:=\S+)?))*\s+"
    r"add\b[^\r\n;&|]*(?:(?<=[\s\"'/\\])(?:USER\.md|\.git-archive-log\.md|config\.json|\.env)(?=[\s\"']|$))",
    re.IGNORECASE,
)


def evaluate_command(command_line: str, bypass_sandbox: bool = False) -> Dict[str, Any]:
    if not command_line:
        return {"decision": "ask"} if bypass_sandbox else {"decision": "allow"}

    if TASKLIST_RE.search(command_line):
        return {
            "decision": "deny",
            "reason": (
                "Guardrail (ENVIRONMENT.md): `tasklist` esta prohibido porque se cuelga "
                "en shells aislados de Windows. Usa `Get-Process` en su lugar."
            ),
        }

    if GIT_ADD_PRIVATE_RE.search(command_line):
        return {
            "decision": "deny",
            "reason": (
                "Guardrail (AGENTS.md §8): prohibido agregar al indice Git archivos privados "
                "o locales (USER.md, .git-archive-log.md, .env, config.json)."
            ),
        }

    match = GIT_COMMIT_PUSH_RE.search(command_line)
    if match:
        subcmd = match.group(1).lower()
        return {
            "decision": "force_ask",
            "reason": (
                f"Guardrail (AGENTS.md §8): `git {subcmd}` requiere confirmacion explicita "
                "del desarrollador tras validacion manual."
            ),
        }

    if bypass_sandbox:
        return {"decision": "ask", "reason": "Comando fuera del sandbox (BypassSandbox: true)."}

    return {"decision": "allow"}


def main() -> int:
    try:
        raw = sys.stdin.read()
        if not raw.strip():
            print(json.dumps({"decision": "allow"}))
            return 0
        payload = json.loads(raw)
    except Exception:
        print(json.dumps({"decision": "allow"}))
        return 0

    tool_call = payload.get("toolCall") or {}
    tool_name = str(tool_call.get("name") or "").lower()
    if tool_name != "run_command":
        print(json.dumps({"decision": "allow"}))
        return 0

    args = tool_call.get("args") or {}
    command_line = str(args.get("CommandLine") or args.get("commandLine") or "")
    bypass_sandbox = bool(args.get("BypassSandbox") or args.get("bypassSandbox") or False)
    result = evaluate_command(command_line, bypass_sandbox=bypass_sandbox)
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
