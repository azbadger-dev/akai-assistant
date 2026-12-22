"""
Módulo Puro de Fast-Path para Control de Pantallas, Brillo y Pasos `display` (Spec 034).

0 imports de PyWebView, UI o Mutex Win32. Reutiliza como única fuente de verdad el
controlador nativo `display_control.py` (Spec 033) y `akai_logger.py` para trazas
silenciosas en `logs/akai.log`.
"""

from __future__ import annotations

from dataclasses import dataclass
import importlib.util
import os
import re
import sys
import threading
from typing import Any, Dict, Iterable, List, Optional, Tuple, Type
import unicodedata

from akai_logger import log_akai_message
from bootstrap import resolve_repo_root


DEFAULT_ADJUST_DELTA: int = 20
DEFAULT_POWER_OFF_DELAY: float = 1.5

_DISPLAY_MOD_LOCK = threading.Lock()
_DISPLAY_MOD_CACHE: Dict[str, Any] = {}

_UNIT_WORDS = {"cero": 0, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9}
_TEEN_WORDS = {"diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19}
_TWENTY_WORDS = {"veinte": 20, "veintiuno": 21, "veintiun": 21, "veintidos": 22, "veintitres": 23, "veinticuatro": 24, "veinticinco": 25, "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29}
_TENS_WORDS = {"treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90}
_MONITOR_INDEX_MAP = {
    "principal": "1", "primero": "1", "primer": "1", "primera": "1", "uno": "1", "un": "1", "una": "1",
    "secundario": "2", "secundaria": "2", "segundo": "2", "segunda": "2", "dos": "2",
    "tercero": "3", "tercer": "3", "tercera": "3", "tres": "3",
    "cuarto": "4", "cuarta": "4", "cuatro": "4", "quinto": "5", "cinco": "5", "sexto": "6", "seis": "6",
}
_DISPLAY_RESERVED_WORDS = frozenset({"pantalla", "pantallas", "monitor", "monitores", "display", "displays", "brillo", "luminosidad"})

_OPEN_QUESTION_RE = re.compile(
    r"\b(?:por\s+que|como\s+funciona|como\s+se|explica|explicame|que\s+es|que\s+son|"
    r"cuentame|hablame|para\s+que\s+sirve|significa|diferencia\s+entre|"
    r"sabes\s+como|sabes\s+por\s+que|dime\s+como|dime\s+por\s+que)\b"
)
_NEGATION_RE = re.compile(r"\b(?:no|nunca|evita|sin)\b")
_TIMER_FUTURE_RE = re.compile(
    r"\ben\s+(?:\d+|un|uno|una|dos|tres|cuatro|cinco|diez|quince|veinte|treinta)\s+"
    r"(?:segundos?|minutos?|horas?)\b|\ba\s+las\s+\d+|\bdespues\s+de\b|\bcuando\b"
)
_VOLUME_RE = re.compile(r"\b(?:volumen|sonido|audio|microfono|altavoz|altavoces|bocina|bocinas|parlante|parlantes)\b")
_SHUTDOWN_PC_RE = re.compile(r"\b(?:computadora|computador|pc|equipo|sistema|windows|ordenador)\b")
_LIGHTING_RE = re.compile(r"\b(?:luz|luces|lampara|lamparas|foco|focos|bombilla|bombillas|tira|tiras|led|leds|habitacion|cuarto)\b")

_BRIGHTNESS_WORD_RE = re.compile(r"\b(?:brillo|luminosidad)\b")
_SCREEN_WORD_RE = re.compile(r"\b(?:pantalla|pantallas|monitor|monitores|display|displays)\b")
_POWER_OFF_VERB_RE = re.compile(
    r"\b(?:apaga|apagar|apagame|apagate|apaguen|apagala|apagalas|apagalos|"
    r"duerme|dormir|duermete|suspende|suspender|desactiva|desactivar|en\s+reposo)\b"
)
_UP_VERB_RE = re.compile(r"\b(?:sube|subir|subele|subeme|aumenta|aumentar|aumentale|incrementa|incrementar|mas)\b")
_DOWN_VERB_RE = re.compile(
    r"\b(?:baja|bajar|bajale|bajame|disminuye|disminuir|reduce|reducir|"
    r"atenua|atenuar|oscurece|oscurecer|menos|quita|quitar|quitale)\b"
)
_ATTENUATE_DOWN_RE = re.compile(r"\b(?:atenua|atenuar|oscurece|oscurecer)\b")
_SET_VERB_RE = re.compile(r"\b(?:pon|poner|ponme|fija|fijar|ajusta|ajustar|establece|establecer|coloca|deja|dejar|cambia|cambiar)\b")
_GET_CUE_RE = re.compile(
    r"\b(?:que|cual|cuanto|cuanta|dime|consulta|consultar|muestra|muestrame|"
    r"ver|dame|como\s+esta|a\s+cuanto|actual|nivel|tengo|tiene|tienen)\b"
)

_COLLECTIVE_MON_RE = re.compile(
    r"\b(?:todos(?:\s+los\s+(?:monitores|displays))?|todas(?:\s+las\s+pantallas)?|"
    r"ambos(?:\s+(?:monitores|displays))?|ambas(?:\s+pantallas)?)\b"
)
_NUMBERED_MON_RE = re.compile(r"\b(?:monitor|pantalla|display)\s+(?:numero\s+)?([a-z0-9]+)\b")
_ORDINAL_BEFORE_MON_RE = re.compile(
    r"\b(?:(?:el|la|al|del)\s+)?(principal|primero|primer|primera|secundario|secundaria|"
    r"segundo|segunda|tercero|tercer|tercera|cuarto|cuarta)\s+(?:monitor|pantalla|display)\b"
)
_STANDALONE_ORDINAL_RE = re.compile(r"\b(?:el|del|al|la)\s+(principal|secundario|secundaria)\b")


@dataclass(frozen=True)
class DisplayIntent:
    """Intención estructurada de control de pantallas y brillo."""

    action: str
    monitor: str = "all"
    value: Optional[int] = None
    delta: Optional[int] = None


def _normalize_text_local(text: str) -> str:
    if not text:
        return ""
    norm = unicodedata.normalize("NFKD", str(text).strip().lower()).encode("ASCII", "ignore").decode("utf-8")
    return " ".join(re.sub(r"[^\w\s]", "", norm).split())


def _load_display_control_module(repo_root: Optional[str] = None) -> Any:
    """Carga y cachea el script único `display_control.py` de Spec 033 sin subprocesos."""
    resolved_root = resolve_repo_root(repo_root)
    script_path = os.path.join(
        resolved_root, "src", "akai_brain", ".agents", "skills", "akai-os-control", "scripts", "display_control.py"
    )
    with _DISPLAY_MOD_LOCK:
        cached = _DISPLAY_MOD_CACHE.get(script_path)
        if cached is not None:
            return cached
        if not os.path.isfile(script_path):
            log_akai_message("FastPathDisplay", "ERROR", f"No existe display_control.py en {script_path}", repo_root=resolved_root)
            return None
        try:
            spec = importlib.util.spec_from_file_location("akai_display_control_backend", script_path)
            if spec is None or spec.loader is None:
                return None
            mod = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
            _DISPLAY_MOD_CACHE[script_path] = mod
            return mod
        except Exception as exc:
            log_akai_message("FastPathDisplay", "ERROR", f"Error cargando display_control.py: {exc}", repo_root=resolved_root)
            return None


def _passes_anti_collision(clean: str, lighting_aliases: Optional[Iterable[str]]) -> bool:
    """Aplica guardas estrictas RF-05 contra colisiones con otros dominios o conversación abierta."""
    if not clean or "silencio" in clean:
        return False
    if _OPEN_QUESTION_RE.search(clean) or _NEGATION_RE.search(clean) or _TIMER_FUTURE_RE.search(clean):
        return False
    if _VOLUME_RE.search(clean) or _SHUTDOWN_PC_RE.search(clean) or _LIGHTING_RE.search(clean):
        return False
    for raw_alias in lighting_aliases or ():
        alias = _normalize_text_local(str(raw_alias))
        if alias and alias not in _DISPLAY_RESERVED_WORDS and re.search(rf"\b{re.escape(alias)}\b", clean):
            return False
    return True


def _extract_monitor_selector(clean: str) -> Tuple[str, str]:
    """Extrae selector de monitor (`all` o `1`..`N`) y devuelve el texto restante sin ese selector."""
    m_num = _NUMBERED_MON_RE.search(clean)
    if m_num:
        tok = m_num.group(1)
        idx = tok if tok.isdigit() else _MONITOR_INDEX_MAP.get(tok)
        if idx is not None:
            return idx, " ".join((clean[:m_num.start()] + " " + clean[m_num.end():]).split())

    m_ord = _ORDINAL_BEFORE_MON_RE.search(clean)
    if m_ord:
        idx = _MONITOR_INDEX_MAP.get(m_ord.group(1), "1")
        return idx, " ".join((clean[:m_ord.start()] + " " + clean[m_ord.end():]).split())

    m_col = _COLLECTIVE_MON_RE.search(clean)
    if m_col:
        return "all", " ".join((clean[:m_col.start()] + " " + clean[m_col.end():]).split())

    m_stand = _STANDALONE_ORDINAL_RE.search(clean)
    if m_stand:
        idx = _MONITOR_INDEX_MAP.get(m_stand.group(1), "1")
        return idx, " ".join((clean[:m_stand.start()] + " " + clean[m_stand.end():]).split())

    return "all", clean


def _parse_preset_value(text: str) -> Optional[int]:
    if re.search(r"\b(?:al\s+minimo|minimo)\b", text):
        return 0
    if re.search(r"\b(?:a\s+la\s+mitad|mitad|medio)\b", text):
        return 50
    if re.search(r"\b(?:al\s+maximo|maximo|al\s+tope|tope)\b", text):
        return 100
    return None


def _parse_spanish_number(text: str) -> Optional[Tuple[int, str]]:
    """Extrae el primer número [0..100] en dígitos o palabras en español junto al token inicial."""
    m_digit = re.search(r"\b(\d{1,3})\b", text)
    if m_digit:
        return max(0, min(100, int(m_digit.group(1)))), m_digit.group(1)

    tokens = text.split()
    for i, tok in enumerate(tokens):
        if tok in ("cien", "ciento"):
            return 100, tok
        if tok in _TENS_WORDS:
            val = _TENS_WORDS[tok]
            if i + 2 < len(tokens) and tokens[i + 1] == "y" and tokens[i + 2] in _UNIT_WORDS:
                val += _UNIT_WORDS[tokens[i + 2]]
            return max(0, min(100, val)), tok
        if tok in _TWENTY_WORDS:
            if tok == "veinte" and i + 2 < len(tokens) and tokens[i + 1] == "y" and tokens[i + 2] in _UNIT_WORDS:
                return 20 + _UNIT_WORDS[tokens[i + 2]], tok
            return _TWENTY_WORDS[tok], tok
        if tok in _TEEN_WORDS:
            if tok == "diez" and i + 2 < len(tokens) and tokens[i + 1] == "y" and tokens[i + 2] in _UNIT_WORDS:
                return 10 + _UNIT_WORDS[tokens[i + 2]], tok
            return _TEEN_WORDS[tok], tok
        if tok in _UNIT_WORDS:
            return _UNIT_WORDS[tok], tok
        if tok == "un" and i + 1 < len(tokens) and tokens[i + 1] in ("por", "porciento"):
            return 1, tok
    return None


def parse_display_intent(
    clean: str,
    lighting_aliases: Optional[Iterable[str]] = None,
) -> Optional[DisplayIntent]:
    """Clasifica una orden verbal en español en `DisplayIntent` o `None` si no aplica."""
    norm = _normalize_text_local(clean)
    if not _passes_anti_collision(norm, lighting_aliases):
        return None

    has_brightness = bool(_BRIGHTNESS_WORD_RE.search(norm))
    has_screen = bool(_SCREEN_WORD_RE.search(norm))
    if not (has_brightness or has_screen):
        return None

    monitor, rest = _extract_monitor_selector(norm)
    if has_screen and not has_brightness and _POWER_OFF_VERB_RE.search(norm):
        return DisplayIntent(action="power-off", monitor="all")

    preset_val = _parse_preset_value(rest)
    if preset_val is not None:
        return DisplayIntent(action="set", monitor=monitor, value=preset_val)

    is_up = bool(_UP_VERB_RE.search(rest))
    is_down = bool(_DOWN_VERB_RE.search(rest))
    is_set = bool(_SET_VERB_RE.search(rest))
    is_get = bool(_GET_CUE_RE.search(rest))
    parsed_num = _parse_spanish_number(rest)

    if is_get and parsed_num is None and not is_up and not is_down and not is_set and has_brightness:
        return DisplayIntent(action="get", monitor=monitor)

    if parsed_num is not None:
        num_val, first_tok = parsed_num
        has_target_prep = bool(re.search(rf"\b(?:a|al|hasta(?:\s+el)?)\s+{re.escape(first_tok)}\b", rest))
        if (is_up or is_down) and not has_target_prep:
            delta = num_val if is_up else -num_val
            if delta == 0:
                return DisplayIntent(action="set", monitor=monitor, value=0)
            return DisplayIntent(action="adjust", monitor=monitor, delta=max(-100, min(100, delta)))
        if is_set or has_brightness or has_target_prep or re.search(rf"\ben\s+{re.escape(first_tok)}\b", rest):
            return DisplayIntent(action="set", monitor=monitor, value=num_val)
        return None

    if is_up and has_brightness:
        return DisplayIntent(action="adjust", monitor=monitor, delta=DEFAULT_ADJUST_DELTA)
    if is_down and (has_brightness or _ATTENUATE_DOWN_RE.search(rest)):
        return DisplayIntent(action="adjust", monitor=monitor, delta=-DEFAULT_ADJUST_DELTA)
    return None


def _build_result(
    result_cls: Optional[Type[Any]],
    *,
    voz: str,
    texto_orbe: str,
    action: str,
) -> Any:
    if result_cls is None:
        from fast_path_router import FastPathResult
        result_cls = FastPathResult
    return result_cls(voz=voz, texto_orbe=texto_orbe, modulo_izquierdo=None, espera_respuesta=False, action=action)


def _run_power_off_safe(backend: Any, delay: float, repo_root: str) -> None:
    try:
        res = backend.handle_power_off(delay=delay)
        if not isinstance(res, dict) or not res.get("executed", res.get("status") == "ok"):
            log_akai_message("FastPathDisplay", "WARNING", f"power-off no ejecutado: {res}", repo_root=repo_root)
    except Exception as exc:
        log_akai_message("FastPathDisplay", "ERROR", f"Error en power-off: {exc}", repo_root=repo_root)


def _format_common_error(
    intent: DisplayIntent, res: Dict[str, Any], result_cls: Optional[Type[Any]], status: str
) -> Optional[Any]:
    if status == "unsupported":
        return _build_result(
            result_cls, voz="Ninguna de las pantallas seleccionadas es compatible con control de brillo.",
            texto_orbe="Brillo no compatible", action=f"display:{intent.action}:unsupported",
        )
    if status == "error" and res.get("available_monitors") is not None:
        avail = res.get("available_monitors") or []
        cnt = len(avail)
        voz = (
            f"No encontré el monitor {intent.monitor}. Tienes {cnt} pantalla{'s' if cnt != 1 else ''} disponible{'s' if cnt != 1 else ''}."
            if cnt else "No detecté monitores disponibles."
        )
        return _build_result(result_cls, voz=voz, texto_orbe="Monitor no encontrado", action=f"display:{intent.action}:error")
    return None


def _format_set_adjust_result(
    intent: DisplayIntent, res: Dict[str, Any], result_cls: Optional[Type[Any]], repo_root: str
) -> Any:
    status = str(res.get("status") or "error")
    updated: List[Dict[str, Any]] = list(res.get("updated") or [])
    if status in ("ok", "partial") and updated:
        levels = {int(m.get("brightness", 0)) for m in updated}
        if len(levels) == 1:
            pct = next(iter(levels))
            if intent.monitor != "all":
                voz = f"Listo, brillo del monitor {intent.monitor} ajustado al {pct}%."
            elif status == "partial":
                voz = f"Listo, brillo de las pantallas compatibles ajustado al {pct}%."
            else:
                voz = f"Listo, brillo ajustado al {pct}%."
            orbe = f"Brillo al {pct}%"
        else:
            parts = [f"monitor {m.get('index')} al {int(m.get('brightness', 0))}%" for m in updated]
            prefix = "Listo, brillo de las pantallas compatibles: " if status == "partial" else "Listo, brillo ajustado: "
            voz, orbe = prefix + ", ".join(parts) + ".", "Brillo ajustado"
        return _build_result(result_cls, voz=voz, texto_orbe=orbe, action=f"display:{intent.action}")

    common_err = _format_common_error(intent, res, result_cls, status)
    if common_err is not None:
        return common_err
    log_akai_message("FastPathDisplay", "WARNING", f"Fallo ajustando brillo ({intent.action}): {res}", repo_root=repo_root)
    return _build_result(result_cls, voz="No pude ajustar el brillo de las pantallas en este momento.", texto_orbe="Error de brillo", action=f"display:{intent.action}:error")


def _format_get_result(
    intent: DisplayIntent, res: Dict[str, Any], result_cls: Optional[Type[Any]], repo_root: str
) -> Any:
    status = str(res.get("status") or "error")
    if status == "ok":
        monitors = [m for m in (res.get("monitors") or []) if m.get("supported")]
        if not monitors:
            status = "unsupported"
        elif len(monitors) == 1:
            pct, idx = int(monitors[0].get("brightness", 0)), monitors[0].get("index", 1)
            voz = f"El monitor {idx} está al {pct}% de brillo." if intent.monitor != "all" else f"El brillo actual está al {pct}%."
            return _build_result(result_cls, voz=voz, texto_orbe=f"Brillo: {pct}%", action="display:get")
        else:
            parts = [f"monitor {m.get('index')} al {int(m.get('brightness', 0))}%" for m in monitors]
            orbe = " • ".join(f"M{m.get('index')}: {int(m.get('brightness', 0))}%" for m in monitors)[:60]
            return _build_result(result_cls, voz="Brillo actual: " + ", ".join(parts) + ".", texto_orbe=orbe, action="display:get")

    common_err = _format_common_error(intent, res, result_cls, status)
    if common_err is not None:
        return common_err
    log_akai_message("FastPathDisplay", "WARNING", f"Fallo consultando brillo: {res}", repo_root=repo_root)
    return _build_result(result_cls, voz="No pude consultar el brillo de las pantallas.", texto_orbe="Error de brillo", action="display:get:error")


def evaluate_display_command(
    clean: str,
    *,
    lighting_aliases: Optional[Iterable[str]] = None,
    display_backend: Any = None,
    repo_root: Optional[str] = None,
    async_power_off: bool = True,
    power_off_delay: float = DEFAULT_POWER_OFF_DELAY,
    result_cls: Optional[Type[Any]] = None,
) -> Any:
    """Evalúa un comando verbal de pantallas/brillo y ejecuta la acción vía `display_control.py`."""
    intent = parse_display_intent(clean, lighting_aliases=lighting_aliases)
    if intent is None:
        return None
    resolved_root = resolve_repo_root(repo_root)
    backend = display_backend if display_backend is not None else _load_display_control_module(resolved_root)
    if backend is None:
        return _build_result(
            result_cls, voz="No pude acceder al controlador de pantallas en este momento.",
            texto_orbe="Controlador no disponible", action=f"display:{intent.action}:error",
        )
    if intent.action == "power-off":
        if async_power_off:
            threading.Thread(target=_run_power_off_safe, args=(backend, power_off_delay, resolved_root), daemon=True).start()
        else:
            _run_power_off_safe(backend, power_off_delay, resolved_root)
        return _build_result(result_cls, voz="Listo, apagando las pantallas.", texto_orbe="Apagando pantallas", action="display:power-off")
    try:
        if intent.action == "get":
            return _format_get_result(intent, backend.handle_list_or_get("get", intent.monitor) or {}, result_cls, resolved_root)
        res = backend.handle_set_or_adjust(intent.action, intent.monitor, intent.value, intent.delta)
        return _format_set_adjust_result(intent, res or {}, result_cls, resolved_root)
    except Exception as exc:
        log_akai_message("FastPathDisplay", "ERROR", f"Excepción en display ({intent.action}): {exc}", repo_root=resolved_root)
        return _build_result(
            result_cls, voz="No pude controlar el brillo de las pantallas en este momento.",
            texto_orbe="Error de pantallas", action=f"display:{intent.action}:error",
        )


def execute_display_routine_step(
    step: Dict[str, Any],
    *,
    display_backend: Any = None,
    repo_root: Optional[str] = None,
    async_power_off: bool = True,
) -> Tuple[bool, Optional[str]]:
    """Ejecuta de forma segura y tolerante a fallos un paso `type == 'display'` de una rutina."""
    resolved_root = resolve_repo_root(repo_root)
    backend = display_backend if display_backend is not None else _load_display_control_module(resolved_root)
    if backend is None:
        reason = "Controlador de pantallas no disponible"
        log_akai_message("FastPathDisplay", "ERROR", reason, repo_root=resolved_root)
        return False, reason

    action = str(step.get("action") or "").strip().lower()
    monitor = str(step.get("monitor") or "all").strip() or "all"
    try:
        if action == "power-off":
            delay = float(step.get("delay", DEFAULT_POWER_OFF_DELAY))
            if async_power_off:
                threading.Thread(target=_run_power_off_safe, args=(backend, delay, resolved_root), daemon=True).start()
                return True, None
            res = backend.handle_power_off(delay=delay)
            if isinstance(res, dict) and (res.get("executed") or res.get("status") == "ok"):
                return True, None
            reason = str((res or {}).get("message") or "No se pudo apagar las pantallas")
            log_akai_message("FastPathDisplay", "WARNING", reason, repo_root=resolved_root)
            return False, reason

        if action in ("set", "adjust"):
            value = step.get("value") if action == "set" else None
            delta = step.get("delta") if action == "adjust" else None
            res = backend.handle_set_or_adjust(action, monitor, value, delta)
            status = str((res or {}).get("status") or "error")
            if status in ("ok", "partial") and (res or {}).get("updated"):
                if status == "partial":
                    log_akai_message("FastPathDisplay", "WARNING", f"Paso display parcial: {(res or {}).get('message')}", repo_root=resolved_root)
                return True, None
            reason = str((res or {}).get("message") or f"Fallo en paso display ({status})")
            log_akai_message("FastPathDisplay", "WARNING", reason, repo_root=resolved_root)
            return False, reason

        return False, f"Acción display no soportada: '{action}'"
    except Exception as exc:
        reason = f"Error ejecutando paso display ({action}): {exc}"
        log_akai_message("FastPathDisplay", "ERROR", reason, repo_root=resolved_root)
        return False, reason
