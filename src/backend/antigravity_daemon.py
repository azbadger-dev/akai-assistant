import asyncio
from collections import deque
import json
import logging
import os
import re
import sys
from typing import Any, Callable, Deque, Dict, List, Optional, Tuple

from fail_gracefully import classify_agy_error, format_runtime_dock_payload, log_technical_error, sanitize_secret_leaks
from presets_manager import get_active_preset, get_preset_display_labels, get_reasoning_profiles
from quota_monitor import is_quota_exhausted_text
from user_profile import get_user_profile


REASONING_PROFILES: Dict[str, Tuple[str, str]] = {
    "LOW": ("gemini-4-hydrogen-high", "high"),
    "HIGH": ("gemini-4-neon-high", "high"),
}
BASE_REASONING_MODE: str = "LOW"
DEFAULT_BASE_MODEL, DEFAULT_BASE_EFFORT = REASONING_PROFILES[BASE_REASONING_MODE]
HIGH_REASONING_MODEL, HIGH_REASONING_EFFORT = REASONING_PROFILES["HIGH"]
SWITCH_WATCHDOG_TIMEOUT: float = 8.0

# Patrones de cierre espurio de razonamiento avanzado emitidos por inercia en modo LOW (HF-018)
_SPURIOUS_REASONING_CONJOINED_RE = re.compile(
    r"(?:\s*,\s*|\s+y\s+)(?:¿\s*)?"
    r"(?:deseas|quieres|te\s+gustar[ií]a|prefieres)\s+(?:que\s+)?"
    r"(?:contin[uú]e(?:mos)?|sigamos|siga|avance(?:mos)?|continuar|seguir)"
    r"(?:\s+con)?(?:\s+el\s+siguiente\s+paso)?"
    r"\s+(?:(?:con|en|usando|bajo)\s+)?(?:(?:el|tu)\s+)?"
    r"(?:razonamiento|pensamiento|modo)\s+(?:avanzado|extendido|profundo)"
    r"\s*\??\s*$",
    re.IGNORECASE,
)
_SPURIOUS_REASONING_STANDALONE_RE = re.compile(
    r"(?:^|(?<=[\.\!\?\n]))\s*¿?\s*"
    r"(?:(?:deseas|quieres|te\s+gustar[ií]a|prefieres)\s+(?:que\s+)?"
    r"(?:contin[uú]e(?:mos)?|sigamos|siga|avance(?:mos)?|continuar|seguir)|continuamos)"
    r"(?:\s+con)?(?:\s+el\s+siguiente\s+paso)?"
    r"\s+(?:(?:con|en|usando|bajo)\s+)?(?:(?:el|tu)\s+)?"
    r"(?:razonamiento|pensamiento|modo)\s+(?:avanzado|extendido|profundo)"
    r"\s*\??\s*$",
    re.IGNORECASE,
)


class AntigravityDaemon:
    def __init__(
        self,
        workspace_dir: Optional[str] = None,
        ltm_filepath: Optional[str] = None,
        log_filepath: str = "logs/akai.log"
    ):
        if workspace_dir is None:
            # Raíz del proyecto (2 niveles arriba de src/backend/)
            self.workspace_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        else:
            self.workspace_dir = os.path.abspath(workspace_dir)

        # Entorno cognitivo aislado (src/akai_brain/)
        self.brain_dir = os.path.abspath(os.path.join(self.workspace_dir, "src", "akai_brain"))
        os.makedirs(self.brain_dir, exist_ok=True)
        os.makedirs(os.path.join(self.brain_dir, ".agents", "skills"), exist_ok=True)

        if ltm_filepath is None:
            self.ltm_filepath = os.path.join(self.brain_dir, "long_term_memory.json")
        else:
            self.ltm_filepath = os.path.abspath(ltm_filepath) if os.path.isabs(ltm_filepath) else os.path.join(self.brain_dir, ltm_filepath)

        self.session_context_filepath = os.path.join(self.brain_dir, "last_session_context.json")
        self.log_filepath = os.path.join(self.workspace_dir, log_filepath) if not os.path.isabs(log_filepath) else log_filepath

        # Configurar logger local ligero
        os.makedirs(os.path.dirname(self.log_filepath), exist_ok=True)
        self.logger = logging.getLogger("AntigravityDaemon")
        self.logger.setLevel(logging.INFO)
        if not self.logger.handlers:
            fh = logging.FileHandler(self.log_filepath, encoding="utf-8")
            formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s")
            fh.setFormatter(formatter)
            self.logger.addHandler(fh)

        self._active_preset: str = get_active_preset(self.workspace_dir)
        self._reasoning_profiles: Dict[str, Tuple[str, str]] = get_reasoning_profiles(
            preset=self._active_preset, repo_root=self.workspace_dir
        )
        low_model, low_effort = self._reasoning_profiles[BASE_REASONING_MODE]

        self.process: Optional[asyncio.subprocess.Process] = None
        self._is_started: bool = False
        self._lock: Optional[asyncio.Lock] = None
        self._initialized_session: bool = False
        self.current_reasoning_mode: str = BASE_REASONING_MODE
        self.current_model: str = low_model
        self.current_effort: str = low_effort
        self._stderr_tail: Deque[str] = deque(maxlen=25)

    def _get_reasoning_profiles(self, refresh: bool = False) -> Dict[str, Tuple[str, str]]:
        """Resuelve dinámicamente `REASONING_PROFILES` según el preset vigente en `config.json`."""
        if refresh or not self._reasoning_profiles:
            self._active_preset = get_active_preset(self.workspace_dir)
            self._reasoning_profiles = get_reasoning_profiles(preset=self._active_preset, repo_root=self.workspace_dir)
        return self._reasoning_profiles

    def _resolve_reasoning_mode(self, model: str, reasoning_mode: Optional[str] = None) -> str:
        """
        Determina el modo lógico ('LOW' o 'HIGH') exclusivamente desde el parámetro explícito
        o el identificador del modelo, nunca desde el valor de --effort (Spec 019 RF-3 / Spec 035).
        """
        profiles = self._get_reasoning_profiles()
        if reasoning_mode is not None:
            mode_upper = reasoning_mode.strip().upper()
            if mode_upper in profiles:
                return mode_upper

        high_model = profiles["HIGH"][0].lower()
        low_model = profiles["LOW"][0].lower()
        model_lower = (model or "").strip().lower()
        if model_lower == high_model or "neon" in model_lower:
            return "HIGH"
        if model_lower == low_model or "hydrogen" in model_lower:
            return "LOW"
        return BASE_REASONING_MODE

    def _format_reasoning_mode_banner(self) -> str:
        """Genera un encabezado inequívoco del modo de razonamiento activo para agy.exe (HF-018 / Spec 035)."""
        labels = get_preset_display_labels(preset=self._active_preset, repo_root=self.workspace_dir)
        if self.current_reasoning_mode == "HIGH":
            return (
                f"[MODO DE RAZONAMIENTO ACTIVO: HIGH (Avanzado · {labels['high_label']}) — "
                "Razonamiento avanzado ACTIVO]"
            )
        return (
            f"[MODO DE RAZONAMIENTO ACTIVO: LOW (Base · {labels['low_label']}) — "
            "Razonamiento avanzado INACTIVO: NO preguntes ni ofrezcas continuar en razonamiento avanzado]"
        )

    @staticmethod
    def _strip_spurious_reasoning_offer(voz_text: str) -> str:
        """
        Elimina de forma quirúrgica cierres espurios de oferta de razonamiento avanzado
        cuando el turno corre en modo LOW o al hidratar historial previo (HF-018).
        """
        if not voz_text or not isinstance(voz_text, str):
            return voz_text

        original = voz_text.strip()
        if not original:
            return voz_text

        cleaned = _SPURIOUS_REASONING_STANDALONE_RE.sub("", original).strip()
        if cleaned == original:
            match = _SPURIOUS_REASONING_CONJOINED_RE.search(original)
            if match:
                prefix = original[:match.start()].rstrip()
                if prefix:
                    has_unclosed_q = prefix.rfind("¿") > prefix.rfind("?")
                    if has_unclosed_q:
                        cleaned = f"{prefix}?"
                    elif prefix[-1] not in ".!?":
                        cleaned = f"{prefix}."
                    else:
                        cleaned = prefix

        return cleaned if cleaned else original

    @property
    def lock(self) -> asyncio.Lock:
        try:
            current_loop = asyncio.get_running_loop()
        except RuntimeError:
            current_loop = None

        if self._lock is None:
            self._lock = asyncio.Lock()
        elif current_loop is not None:
            lock_loop = getattr(self._lock, '_loop', None)
            if lock_loop is not None and lock_loop is not current_loop:
                self._lock = asyncio.Lock()
            return self._lock
        return self._lock

    def _ensure_brain_environment(self) -> None:
        """
        Asegura que src/akai_brain/ cuente con el marcador de frontera de raíz (.git)
        para detener el escaneo ascendente de Antigravity CLI (RF-3).
        """
        marker_path = os.path.join(self.brain_dir, ".git")
        if not os.path.exists(marker_path):
            try:
                with open(marker_path, "w", encoding="utf-8") as f:
                    f.write("# Akai Brain Boundary Marker\n")
                self.logger.info(f"Marcador de frontera creado en {marker_path}")
            except Exception as e:
                self.logger.warning(f"No se pudo crear marcador .git en {marker_path}: {e}")

    def build_initial_context_prompt(self, user_text: str = "") -> str:
        """
        Construye el contexto de arranque en frío (turno #1) inyectando por única vez
        LTM y los últimos intercambios conversacionales de last_session_context.json (RF-11).
        """
        ltm_content = "Sin recuerdos registrados."
        if os.path.exists(self.ltm_filepath):
            try:
                with open(self.ltm_filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                lines = []
                for cat in ["contexto_general", "reglas", "contexto_usuario"]:
                    items = data.get(cat, [])
                    if items:
                        lines.append(f"[{cat.upper()}]:")
                        for it in items:
                            lines.append(f"- ID {it.get('id')}: {it.get('title', '')} -> {it.get('content', '')}")
                if lines:
                    ltm_content = "\n".join(lines)
            except Exception as e:
                self.logger.warning(f"No se pudo leer LTM al construir contexto inicial: {e}")

        recent_turns_str = ""
        if os.path.exists(self.session_context_filepath):
            try:
                with open(self.session_context_filepath, "r", encoding="utf-8") as f:
                    ctx_data = json.load(f)
                turns = ctx_data.get("session_turns", [])
                if isinstance(turns, list) and turns:
                    recent_turns = turns[-6:]
                    turn_lines = []
                    for t in recent_turns:
                        role = t.get("role")
                        if role == "user":
                            turn_lines.append(f"Usuario: {t.get('text', '')}")
                        elif role == "akai":
                            voz = self._strip_spurious_reasoning_offer(str(t.get("voz", "")))
                            turn_lines.append(f"Akai: {voz}")
                    if turn_lines:
                        recent_turns_str = "\n".join(turn_lines)
            except Exception as e:
                self.logger.warning(f"No se pudo leer last_session_context.json: {e}")

        mode_banner = self._format_reasoning_mode_banner()
        prompt_parts = [
            "[CONTEXTO DE ARRANQUE EN FRÍO - MEMORIA Y SESIÓN PREVIA]",
            mode_banner,
            "=== MEMORIA A LARGO PLAZO ===",
            ltm_content
        ]
        if recent_turns_str:
            prompt_parts.extend([
                "",
                "=== ÚLTIMOS INTERCAMBIOS CONVERSACIONALES ===",
                recent_turns_str
            ])
        if user_text:
            prompt_parts.extend([
                "",
                mode_banner,
                "[INSTRUCCIÓN DEL USUARIO]:",
                user_text
            ])
        return "\n".join(prompt_parts)

    def build_system_prompt(self) -> str:
        """Método de retrocompatibilidad que delega al contexto inicial."""
        return self.build_initial_context_prompt()

    def _record_turn_to_session_context(self, user_text: str, parsed_response: Dict[str, Any]) -> None:
        """
        Registra secuencialmente cada intercambio en last_session_context.json.
        Aplica política FIFO estricta manteniendo máximo 10 intercambios (20 mensajes) (RF-9, RF-10).
        """
        try:
            turns = []
            if os.path.exists(self.session_context_filepath):
                try:
                    with open(self.session_context_filepath, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        if isinstance(data, dict):
                            raw_turns = data.get("session_turns", [])
                            if isinstance(raw_turns, list):
                                turns = raw_turns
                except Exception:
                    turns = []

            # 1. Mensaje del usuario
            turns.append({
                "role": "user",
                "text": user_text
            })

            # 2. Respuesta de Akai (voz y modulo_izquierdo si no es null)
            akai_turn: Dict[str, Any] = {
                "role": "akai",
                "voz": str(parsed_response.get("voz", "")).strip()
            }
            mod = parsed_response.get("modulo_izquierdo")
            if mod:
                akai_turn["modulo_izquierdo"] = mod
            else:
                akai_turn["modulo_izquierdo"] = None

            turns.append(akai_turn)

            # Mantener política FIFO de máximo 10 intercambios (20 mensajes)
            if len(turns) > 20:
                turns = turns[-20:]

            with open(self.session_context_filepath, "w", encoding="utf-8") as f:
                json.dump({"session_turns": turns}, f, indent=2, ensure_ascii=False)

        except Exception as e:
            self.logger.warning(f"Error registrando intercambio en session context: {e}")

    async def _start_unlocked(
        self,
        model: Optional[str] = None,
        effort: Optional[str] = None,
        use_continue: bool = False,
        reasoning_mode: Optional[str] = None
    ) -> None:
        """Lógica interna de arranque (requiere que el llamador posea self.lock)."""
        if self.process and self.process.returncode is None:
            return

        self._ensure_brain_environment()
        profiles = self._get_reasoning_profiles(refresh=True)
        mode_key = (reasoning_mode or BASE_REASONING_MODE).strip().upper()
        if mode_key not in profiles:
            mode_key = BASE_REASONING_MODE
        default_model, default_effort = profiles[mode_key]
        model = model or default_model
        effort = effort or default_effort

        cmd = ["agy.exe"]
        if use_continue:
            cmd.append("--continue")
        cmd.extend([
            "--model", model,
            "--effort", effort,
            "--input-format", "stream-json",
            "--output-format", "stream-json",
            "--dangerously-skip-permissions"
        ])

        self.logger.info(f"Iniciando subproceso Antigravity (agy.exe) [model={model}, effort={effort}, continue={use_continue}] en src/akai_brain/...")
        try:
            CREATE_NO_WINDOW = 0x08000000
            self.process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.brain_dir,
                creationflags=CREATE_NO_WINDOW
            )
            self._is_started = True
            if use_continue:
                self._initialized_session = True
            else:
                self._initialized_session = False

            self.current_model = model
            self.current_effort = effort
            self.current_reasoning_mode = self._resolve_reasoning_mode(model, reasoning_mode)
            self.logger.info(f"AntigravityDaemon iniciado exitosamente con PID {self.process.pid} (modo {self.current_reasoning_mode}) en {self.brain_dir}.")
        except Exception as e:
            self.logger.error(f"Error fatal iniciando agy.exe: {e}", exc_info=True)
            raise

    async def start(self) -> None:
        """Inicia el subproceso agy.exe con pipes NDJSON en el entorno aislado (cwd = src/akai_brain/)."""
        async with self.lock:
            await self._start_unlocked()

    async def _stop_unlocked(self) -> None:
        """Lógica interna de parada (requiere que el llamador posea self.lock)."""
        if not self.process:
            return

        pid = self.process.pid
        self.logger.info(f"Deteniendo AntigravityDaemon (PID {pid})...")

        try:
            if self.process.stdin:
                self.process.stdin.close()
        except Exception:
            pass

        try:
            # Esperar hasta 1.5s a que cierre limpiamente
            await asyncio.wait_for(self.process.wait(), timeout=1.5)
        except (asyncio.TimeoutError, Exception):
            pass

        # Eliminación en cascada en Windows usando taskkill /F /T
        try:
            CREATE_NO_WINDOW = 0x08000000
            kill_proc = await asyncio.create_subprocess_shell(
                f"taskkill /F /T /PID {pid}",
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
                creationflags=CREATE_NO_WINDOW
            )
            await kill_proc.wait()
        except Exception as e:
            self.logger.warning(f"Error ejecutando taskkill sobre PID {pid}: {e}")

        self.process = None
        self._is_started = False
        self._initialized_session = False
        self.logger.info("AntigravityDaemon detenido completamente (0 procesos zombi).")

    async def stop(self) -> None:
        """Cierre ordenado y terminación en cascada para evitar procesos zombi en Windows (RF-8)."""
        async with self.lock:
            await self._stop_unlocked()

    async def _restart_unlocked(
        self,
        model: Optional[str] = None,
        effort: Optional[str] = None,
        use_continue: bool = False,
        reasoning_mode: Optional[str] = None
    ) -> None:
        """Lógica interna de reinicio en caliente (requiere que el llamador posea self.lock)."""
        target_model = model or self.current_model
        target_effort = effort or self.current_effort
        resolved_mode = self._resolve_reasoning_mode(target_model, reasoning_mode)
        self.logger.info(
            f"Reiniciando AntigravityDaemon en caliente "
            f"[model={target_model}, effort={target_effort}, mode={resolved_mode}, continue={use_continue}]..."
        )
        await self._stop_unlocked()
        await self._start_unlocked(
            model=target_model,
            effort=target_effort,
            use_continue=use_continue,
            reasoning_mode=resolved_mode
        )

    async def restart(self) -> None:
        """Reinicia el proceso demonio en caliente."""
        async with self.lock:
            await self._restart_unlocked()

    async def switch_reasoning_mode(self, target_mode: str) -> bool:
        """
        Conmuta dinámicamente el perfil de razonamiento (LOW <-> HIGH) mediante reinicio
        en caliente con --continue, preservando el contexto conversacional de la sesión viva (Spec 019 RF-5, RF-6).
        """
        profiles = self._get_reasoning_profiles(refresh=True)
        target_upper = (target_mode or BASE_REASONING_MODE).strip().upper()
        if target_upper not in profiles:
            self.logger.warning(f"switch_reasoning_mode: modo desconocido '{target_mode}', asumiendo {BASE_REASONING_MODE}.")
            target_upper = BASE_REASONING_MODE

        if target_upper == self.current_reasoning_mode and self.process and self.process.returncode is None:
            self.logger.info(f"switch_reasoning_mode: ya en modo {target_upper}. Conmutación omitida por idempotencia.")
            return True

        target_model, target_effort = profiles[target_upper]
        base_model, base_effort = profiles[BASE_REASONING_MODE]

        self.logger.info(
            f"Iniciando conmutación de razonamiento hacia {target_upper} "
            f"(modelo: {target_model}, effort: {target_effort}, watchdog: {SWITCH_WATCHDOG_TIMEOUT:.1f}s)..."
        )

        async with self.lock:
            # Re-verificar idempotencia con lock adquirido
            if target_upper == self.current_reasoning_mode and self.process and self.process.returncode is None:
                return True

            async def _do_switch() -> bool:
                await self._stop_unlocked()
                await self._start_unlocked(
                    model=target_model,
                    effort=target_effort,
                    use_continue=True,
                    reasoning_mode=target_upper
                )
                return True

            try:
                # Watchdog de 8.0 segundos (Spec 019 RF-5, RF-6)
                return await asyncio.wait_for(_do_switch(), timeout=SWITCH_WATCHDOG_TIMEOUT)
            except (asyncio.TimeoutError, Exception) as e:
                self.logger.warning(
                    f"Fallo o timeout (>{SWITCH_WATCHDOG_TIMEOUT:.1f}s) conmutando razonamiento a {target_upper}: {e}. "
                    f"Ejecutando recuperación resiliente al modo base {BASE_REASONING_MODE}..."
                )
                try:
                    await self._stop_unlocked()
                    await asyncio.wait_for(
                        self._start_unlocked(
                            model=base_model,
                            effort=base_effort,
                            use_continue=True,
                            reasoning_mode=BASE_REASONING_MODE
                        ),
                        timeout=SWITCH_WATCHDOG_TIMEOUT
                    )
                except Exception as rec_err:
                    self.logger.error(f"Error crítico en recuperación de daemon a {BASE_REASONING_MODE}: {rec_err}")
                    self.current_reasoning_mode = BASE_REASONING_MODE
                    self.current_model = base_model
                    self.current_effort = base_effort
                return False

    async def abort_in_flight(self, target_mode: str = BASE_REASONING_MODE) -> None:
        """
        Interrumpe y purga cualquier instrucción en curso, matando el subproceso huérfano
        y reiniciándolo con --continue en target_mode para dejar las tuberías limpias (HF-010, Spec 019).
        """
        async with self.lock:
            profiles = self._get_reasoning_profiles(refresh=True)
            target_upper = (target_mode or BASE_REASONING_MODE).strip().upper()
            if target_upper not in profiles:
                target_upper = BASE_REASONING_MODE
            target_model, target_effort = profiles[target_upper]
            self.logger.info(
                f"abort_in_flight: Purgando subproceso y reiniciando en {target_upper} "
                f"({target_model}) con --continue..."
            )
            try:
                await self._stop_unlocked()
                await self._start_unlocked(
                    model=target_model,
                    effort=target_effort,
                    use_continue=True,
                    reasoning_mode=target_upper
                )
            except Exception as e:
                self.logger.error(f"Error en abort_in_flight: {e}", exc_info=True)

    @staticmethod
    def _extract_event_error_text(event_data: Dict[str, Any]) -> str:
        """Extrae texto legible de eventos de error en stream-json."""
        parts: List[str] = []
        for key in ("error", "message", "detail", "reason"):
            val = event_data.get(key)
            if isinstance(val, str) and val.strip():
                parts.append(val.strip())
            elif isinstance(val, dict):
                for sub_key in ("message", "status", "detail", "reason", "code"):
                    sub_val = val.get(sub_key)
                    if sub_val is not None and str(sub_val).strip():
                        parts.append(str(sub_val).strip())
        if not parts:
            parts.append(json.dumps(event_data, ensure_ascii=False))
        return " | ".join(parts)

    _RUNTIME_FAIL_CODES = ("MODEL_NOT_ALLOWED", "GOOGLE_AUTH_REQUIRED", "AGY_NOT_FOUND", "NETWORK_OFFLINE")

    def _classify_runtime_error(self, text: str, returncode: Optional[int] = None) -> Optional[str]:
        code = classify_agy_error(text, returncode=returncode)
        return code if code in self._RUNTIME_FAIL_CODES else None

    async def _fail_gracefully_unlocked(self, error_code: str, detail_text: str) -> Dict[str, Any]:
        """Registra detalle sanitizado, detiene subproceso y devuelve payload tipificado."""
        log_technical_error("AntigravityDaemon", error_code, detail_text, repo_root=self.workspace_dir)
        await self._stop_unlocked()
        payload = format_runtime_dock_payload(error_code)
        payload["failed_model"] = self.current_model
        payload["error_detail"] = sanitize_secret_leaks(detail_text or "")[:400]
        return payload

    @staticmethod
    def _build_quota_exceeded_response(combined_error_text: str) -> Dict[str, Any]:
        """Construye respuesta tipada para intercepción 429 / RESOURCE_EXHAUSTED (Spec 023)."""
        return {
            "voz": "",
            "texto_orbe": "Cuota agotada",
            "modulo_izquierdo": None,
            "espera_respuesta": False,
            "quota_exceeded": True,
            "quota_error_text": (combined_error_text or "").strip(),
        }

    async def _drain_stderr_unlocked(self, timeout: float = 0.3) -> str:
        """Drena de forma no bloqueante las líneas pendientes de stderr del subproceso."""
        proc = self.process
        if not proc or not getattr(proc, "stderr", None):
            return "\n".join(self._stderr_tail)

        deadline = asyncio.get_running_loop().time() + timeout
        try:
            while True:
                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0:
                    break
                line_bytes = await asyncio.wait_for(proc.stderr.readline(), timeout=remaining)
                if not line_bytes:
                    break
                line_str = line_bytes.decode("utf-8", errors="replace").strip()
                if line_str:
                    self._stderr_tail.append(line_str)
        except (asyncio.TimeoutError, Exception):
            pass
        return "\n".join(self._stderr_tail)

    async def send_instruction(
        self,
        user_text: str,
        on_stream_callback: Optional[Callable[[str], None]] = None
    ) -> Dict[str, Any]:
        """
        Envía la instrucción al subproceso agy.exe vía stream-json y clasifica eventos en tiempo real.
        Garantiza la tolerancia a fallos silenciosa (RF-9) e intercepción tipada de cuota 429 (Spec 023).
        """
        if not user_text or not user_text.strip():
            user_name = get_user_profile(ltm_path=self.ltm_filepath).name
            name_suffix = f", {user_name}" if user_name else ""
            return {
                "voz": f"No alcancé a escucharte bien{name_suffix}. ¿Me repites qué necesitas?",
                "texto_orbe": "¿Me repites?",
                "modulo_izquierdo": None,
                "espera_respuesta": False
            }

        async with self.lock:
            stdout_error_fragments: List[str] = []
            stderr_task: Optional[asyncio.Task[None]] = None

            async def _cancel_stderr_task() -> None:
                nonlocal stderr_task
                if stderr_task is None:
                    return
                if not stderr_task.done():
                    stderr_task.cancel()
                try:
                    await stderr_task
                except (asyncio.CancelledError, Exception):
                    pass
                stderr_task = None

            try:
                if self._is_started and self.process is not None and self.process.returncode is not None:
                    pre_stderr = await self._drain_stderr_unlocked(timeout=0.35)
                    if is_quota_exhausted_text(pre_stderr, allow_bare_429=True):
                        self.logger.warning(f"Cuota agotada detectada en stderr previo de agy.exe: {pre_stderr[:250]}")
                        await self._stop_unlocked()
                        return self._build_quota_exceeded_response(pre_stderr)
                    pre_code = self._classify_runtime_error(pre_stderr, returncode=self.process.returncode)
                    if pre_code:
                        return await self._fail_gracefully_unlocked(pre_code, pre_stderr)
                    raise RuntimeError(f"agy.exe fue terminado externamente (código {self.process.returncode})")

                if not self.process or self.process.returncode is not None:
                    await self._start_unlocked()

                self._stderr_tail.clear()
                proc = self.process

                async def _pump_stderr() -> None:
                    if not proc or not getattr(proc, "stderr", None):
                        return
                    try:
                        while True:
                            err_bytes = await proc.stderr.readline()
                            if not err_bytes:
                                break
                            err_line = err_bytes.decode("utf-8", errors="replace").strip()
                            if err_line:
                                self._stderr_tail.append(err_line)
                    except asyncio.CancelledError:
                        raise
                    except Exception:
                        pass

                if proc and getattr(proc, "stderr", None):
                    stderr_task = asyncio.create_task(_pump_stderr())

                # Inyectar el contexto de arranque en frío por única vez en el turno #1 (RF-11, RF-12)
                # e incluir siempre el encabezado explícito del modo de razonamiento activo (HF-018)
                if not self._initialized_session:
                    prompt_to_send = self.build_initial_context_prompt(user_text)
                    self._initialized_session = True
                else:
                    prompt_to_send = (
                        f"{self._format_reasoning_mode_banner()}\n\n"
                        f"[INSTRUCCIÓN DEL USUARIO]:\n{user_text}"
                    )

                message_payload = {
                    "event": "user",
                    "message": {
                        "content": prompt_to_send
                    }
                }

                raw_json_line = json.dumps(message_payload, ensure_ascii=False) + "\n"
                assert self.process.stdin is not None
                self.process.stdin.write(raw_json_line.encode("utf-8"))
                await self.process.stdin.drain()

                raw_response = ""
                quota_detected = False
                classified_error_code: Optional[str] = None
                stdout_eof = False
                assert self.process.stdout is not None

                # Bucle asíncrono para leer eventos NDJSON
                while True:
                    line_bytes = await self.process.stdout.readline()
                    if not line_bytes:
                        stdout_eof = True
                        break

                    line_str = line_bytes.decode("utf-8", errors="replace").strip()
                    if not line_str:
                        continue

                    try:
                        event_data = json.loads(line_str)
                    except json.JSONDecodeError:
                        stdout_error_fragments.append(line_str)
                        if is_quota_exhausted_text(line_str, allow_bare_429=True):
                            quota_detected = True
                            break
                        continue

                    event_type = event_data.get("event")

                    # Clasificación reactiva de eventos en streaming
                    if event_type == "step_update":
                        step = event_data.get("step_update", {})
                        step_type = step.get("step_type", "")
                        state = step.get("state", "")

                        if step_type == "tool":
                            tool_name = step.get("tool_name", "")
                            tool_info = str(step.get("tool_info", ""))

                            status_label = "[Pensando...]"
                            tool_info_lower = tool_info.lower()
                            if any(k in tool_info_lower for k in ["get-childitem", "gci", "dir ", "search", "childitem", "find-item"]):
                                status_label = "[Buscando archivos...]"
                            elif "powershell" in tool_info_lower or tool_name in ["run_command", "command"] or "commandline" in tool_info_lower:
                                status_label = "[Ejecutando PowerShell...]"
                            elif "web" in tool_name or tool_name in ["search_web", "fetch", "browser_get_dom", "open_browser_url"]:
                                status_label = "[Investigando en la web...]"

                            if on_stream_callback:
                                on_stream_callback(status_label)

                        elif step_type == "agent_response":
                            if state == "ACTIVE" and not step.get("text_delta"):
                                if on_stream_callback:
                                    on_stream_callback("[Pensando...]")

                    elif event_type == "error" or str(event_data.get("status", "")).upper() == "ERROR" or (
                        "error" in event_data and event_data.get("error")
                    ):
                        err_text = self._extract_event_error_text(event_data)
                        stdout_error_fragments.append(err_text)
                        if is_quota_exhausted_text(err_text, allow_bare_429=True):
                            quota_detected = True
                            break
                        classified_error_code = self._classify_runtime_error(err_text)
                        if classified_error_code:
                            break

                    elif event_type == "result":
                        result_dict = event_data.get("result", {})
                        if isinstance(result_dict, dict):
                            raw_response = str(result_dict.get("response", "") or "")
                            extra_err = str(result_dict.get("error", "") or result_dict.get("message", "") or "")
                            is_err_flag = bool(result_dict.get("is_error")) or str(event_data.get("status", "")).upper() == "ERROR"
                        else:
                            raw_response = str(result_dict or "")
                            extra_err = ""
                            is_err_flag = False

                        candidate_text = "\n".join(p for p in (raw_response, extra_err) if p)
                        is_akai_json = ('"voz"' in raw_response and '"texto_orbe"' in raw_response)
                        if is_err_flag or not is_akai_json:
                            if is_quota_exhausted_text(candidate_text, allow_bare_429=True):
                                stdout_error_fragments.append(candidate_text)
                                quota_detected = True
                            else:
                                detected_err = self._classify_runtime_error(candidate_text)
                                if detected_err:
                                    stdout_error_fragments.append(candidate_text)
                                    classified_error_code = detected_err
                        elif re.search(
                            r"(RESOURCE_EXHAUSTED|Individual\s+quota\s+reached|Resets?\s+in\s+(?:\d+\s*[dhms])+)",
                            candidate_text,
                            re.IGNORECASE,
                        ):
                            stdout_error_fragments.append(candidate_text)
                            quota_detected = True
                        break

                if stderr_task is not None:
                    if quota_detected or classified_error_code or stdout_eof:
                        try:
                            await asyncio.wait_for(asyncio.shield(stderr_task), timeout=0.35)
                        except (asyncio.TimeoutError, Exception):
                            pass
                    else:
                        await asyncio.sleep(0)
                    await _cancel_stderr_task()

                stderr_text = "\n".join(self._stderr_tail)
                stdout_err_text = "\n".join(stdout_error_fragments)
                if quota_detected or is_quota_exhausted_text(stderr_text, allow_bare_429=True) or is_quota_exhausted_text(
                    stdout_err_text, allow_bare_429=True
                ):
                    combined_error = "\n".join(p for p in (stdout_err_text, stderr_text) if p)
                    self.logger.warning(
                        f"Cuota agotada detectada en agy.exe ({self.current_model}): {combined_error[:300]}"
                    )
                    await self._stop_unlocked()
                    return self._build_quota_exceeded_response(combined_error)

                if classified_error_code:
                    combined_error = "\n".join(p for p in (stdout_err_text, stderr_text) if p)
                    return await self._fail_gracefully_unlocked(classified_error_code, combined_error)

                if stdout_eof and self.process and self.process.returncode is not None:
                    combined_eof_err = "\n".join(p for p in (stdout_err_text, stderr_text) if p)
                    eof_code = self._classify_runtime_error(combined_eof_err, returncode=self.process.returncode)
                    if eof_code:
                        return await self._fail_gracefully_unlocked(eof_code, combined_eof_err)
                    raise RuntimeError(f"agy.exe finalizó prematuramente con código {self.process.returncode}")

                parsed_response = self._sanitize_and_parse_response(raw_response)
                if self.current_reasoning_mode != "HIGH" and parsed_response.get("voz"):
                    cleaned_voz = self._strip_spurious_reasoning_offer(parsed_response["voz"])
                    if cleaned_voz != parsed_response["voz"]:
                        self.logger.info(
                            "[Guardrail HF-018] Suprimida oferta espuria de razonamiento avanzado en modo LOW."
                        )
                        parsed_response["voz"] = cleaned_voz
                self._record_turn_to_session_context(user_text, parsed_response)
                return parsed_response

            except asyncio.CancelledError:
                await _cancel_stderr_task()
                profiles = self._get_reasoning_profiles(refresh=True)
                base_model, base_effort = profiles[BASE_REASONING_MODE]
                self.logger.warning(
                    f"Instrucción cancelada mientras agy.exe procesaba. Reiniciando en {BASE_REASONING_MODE} ({base_model})..."
                )
                try:
                    await self._stop_unlocked()
                    await self._start_unlocked(model=base_model, effort=base_effort, use_continue=True, reasoning_mode=BASE_REASONING_MODE)
                except Exception as re_err:
                    self.logger.error(f"Error reiniciando daemon tras cancelación: {re_err}")
                    self.current_reasoning_mode, self.current_model, self.current_effort = BASE_REASONING_MODE, base_model, base_effort
                raise
            except FileNotFoundError as fnf:
                await _cancel_stderr_task()
                return await self._fail_gracefully_unlocked("AGY_NOT_FOUND", str(fnf))
            except Exception as e:
                await _cancel_stderr_task()
                extra_stderr = await self._drain_stderr_unlocked(timeout=0.25)
                combined_exc_text = "\n".join(p for p in (*stdout_error_fragments, extra_stderr, str(e)) if p)
                if is_quota_exhausted_text(combined_exc_text, allow_bare_429=True):
                    self.logger.warning(
                        f"Cuota agotada detectada tras fallo de agy.exe ({self.current_model}): {combined_exc_text[:300]}"
                    )
                    await self._stop_unlocked()
                    return self._build_quota_exceeded_response(combined_exc_text)

                exc_code = self._classify_runtime_error(combined_exc_text)
                if exc_code:
                    return await self._fail_gracefully_unlocked(exc_code, combined_exc_text)

                self.logger.error(f"Fallo durante ejecución de instrucción: {e}", exc_info=True)
                # Recuperación en caliente (RF-9)
                try:
                    await self._restart_unlocked()
                except Exception as re_err:
                    self.logger.error(f"Error reiniciando daemon en caliente: {re_err}")

                # Respuesta de recuperación suave
                return {
                    "voz": "Tuve una pequeña interrupción en mi núcleo; ya me restablecí, ¿puedes repetirme la instrucción?",
                    "texto_orbe": "Núcleo restablecido",
                    "modulo_izquierdo": None,
                    "espera_respuesta": True,
                    "recovered": True
                }

    def _sanitize_and_parse_response(self, raw_output: str) -> Dict[str, Any]:
        """
        Parser ultra-resiliente para garantizar que la respuesta contenga estrictamente
        los 4 campos requeridos sin generar excepciones en UI ni TTS, soportando rutas
        de Windows con barras invertidas (\), saltos de línea crudos y JSON anidado.
        """
        clean_text = raw_output.strip() if raw_output else ""

        # 1. Intentar extraer bloque JSON envuelto en Markdown (```json ... ```)
        json_match = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", clean_text)
        if json_match:
            candidate_str = json_match.group(1).strip()
        else:
            # Buscar el primer '{' y el último '}'
            start_idx = clean_text.find("{")
            end_idx = clean_text.rfind("}")
            if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                candidate_str = clean_text[start_idx : end_idx + 1]
            else:
                candidate_str = clean_text

        def repair_json_escapes(s: str) -> str:
            # Reemplaza cualquier barra invertida que no forme una secuencia de escape válida
            # (\", \\, \/, \b, \f, \n, \r, \t, \uXXXX) con doble barra invertida (\\)
            pattern = r'\\(?![\\\"/bfnrt]|u[0-9a-fA-F]{4})'
            return re.sub(pattern, r'\\\\', s)

        def extract_fields_regex(text: str) -> Dict[str, Any]:
            """Extrae por regex los campos clave si el JSON falla por comillas internas u otros errores sintácticos."""
            data = {}
            m_voz = re.search(r'"voz"\s*:\s*"((?:[^"\\]|\\.)*)"', text, re.DOTALL)
            if m_voz:
                try:
                    data["voz"] = json.loads(f'"{m_voz.group(1)}"')
                except Exception:
                    data["voz"] = m_voz.group(1)

            m_orbe = re.search(r'"texto_orbe"\s*:\s*"((?:[^"\\]|\\.)*)"', text, re.DOTALL)
            if m_orbe:
                try:
                    data["texto_orbe"] = json.loads(f'"{m_orbe.group(1)}"')
                except Exception:
                    data["texto_orbe"] = m_orbe.group(1)

            m_mod = re.search(r'"modulo_izquierdo"\s*:\s*(null|"((?:[^"\\]|\\.)*)")', text, re.DOTALL)
            if m_mod:
                if m_mod.group(1) == "null":
                    data["modulo_izquierdo"] = None
                else:
                    raw_val = m_mod.group(2) or ""
                    try:
                        data["modulo_izquierdo"] = json.loads(f'"{raw_val}"')
                    except Exception:
                        data["modulo_izquierdo"] = raw_val

            m_esp = re.search(r'"espera_respuesta"\s*:\s*(true|false)', text, re.IGNORECASE)
            if m_esp:
                data["espera_respuesta"] = (m_esp.group(1).lower() == "true")
            return data

        # Intentar parsear JSON directamente
        parsed: Dict[str, Any] = {}
        try:
            parsed = json.loads(candidate_str, strict=False)
            if not isinstance(parsed, dict):
                parsed = {}
        except Exception:
            # Reintentar reparando escapes de Windows (\Archivos, \Users, etc.)
            try:
                fixed_str = repair_json_escapes(candidate_str)
                parsed = json.loads(fixed_str, strict=False)
                if not isinstance(parsed, dict):
                    parsed = {}
            except Exception:
                # Reintentar mediante extracción regex
                parsed = extract_fields_regex(candidate_str)

        # Si 'voz' contiene un JSON anidado (comportamiento cuando el modelo anida la respuesta)
        if parsed and isinstance(parsed.get("voz"), str):
            inner_candidate = parsed["voz"].strip()
            if inner_candidate.startswith("{") and ("texto_orbe" in inner_candidate or "modulo_izquierdo" in inner_candidate):
                try:
                    inner_parsed = json.loads(inner_candidate, strict=False)
                    if isinstance(inner_parsed, dict) and "voz" in inner_parsed:
                        parsed = inner_parsed
                except Exception:
                    try:
                        inner_fixed = repair_json_escapes(inner_candidate)
                        inner_parsed = json.loads(inner_fixed, strict=False)
                        if isinstance(inner_parsed, dict) and "voz" in inner_parsed:
                            parsed = inner_parsed
                    except Exception:
                        pass

        # Validar y normalizar los 4 campos obligatorios
        if parsed and "voz" in parsed:
            voz = str(parsed.get("voz", "")).strip()
            texto_orbe = str(parsed.get("texto_orbe", "")).strip()
            modulo_izquierdo = parsed.get("modulo_izquierdo")
            espera_respuesta = bool(parsed.get("espera_respuesta", False))

            if isinstance(modulo_izquierdo, str) and (not modulo_izquierdo.strip() or modulo_izquierdo.strip().lower() == "null"):
                modulo_izquierdo = None

            if not texto_orbe and voz:
                words = voz.split()
                texto_orbe = " ".join(words[:7]) + ("..." if len(words) > 7 else "")

            return {
                "voz": voz,
                "texto_orbe": texto_orbe,
                "modulo_izquierdo": modulo_izquierdo,
                "espera_respuesta": espera_respuesta
            }

        # Fallback de seguridad ante texto completamente no estructurado
        voz_fallback = clean_text if clean_text else "He procesado la solicitud."
        words = voz_fallback.split()
        orbe_fallback = " ".join(words[:6]) + ("..." if len(words) > 6 else "")

        return {
            "voz": voz_fallback,
            "texto_orbe": orbe_fallback,
            "modulo_izquierdo": None,
            "espera_respuesta": False
        }
