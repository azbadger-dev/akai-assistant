"""
Fast-Path Router Local Determinista Modular (< 150 ms) — Spec 018 / Spec 032.

Clasificador léxico de alta velocidad (< 5 ms de CPU) que intercepta órdenes mecánicas
(rutinas declarativas multi-paso, lanzamiento de apps con homófonos y búsqueda difusa,
domótica TCP 5577 dinámica y métricas inmediatas de fecha, hora, clima y hardware)
consumiendo exclusivamente configuración externa desde `FastPathConfigManager`
(`src/akai_brain/fast_path_config.json`) sin datos personales hardcodeados.
"""

from dataclasses import dataclass
import difflib
import json
import logging
import os
import re
import socket
import subprocess
import threading
import time
import unicodedata
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

import psutil

from bootstrap import resolve_repo_root
from fastpath_audio_cache import FastPathAudioCache
from fastpath_config import FastPathCompiledConfig, FastPathConfigManager
from fastpath_display import evaluate_display_command
from routine_executor import RoutineExecutor
from user_profile import fetch_local_weather, get_user_profile

# Configuración de Logging silenciosa
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
logger = logging.getLogger("FastPathRouter")
if not logger.handlers:
    try:
        logs_dir = os.path.join(project_root, "logs")
        os.makedirs(logs_dir, exist_ok=True)
        log_file = os.path.join(logs_dir, "akai.log")
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        formatter = logging.Formatter("[%(asctime)s] [%(name)s] [%(levelname)s] %(message)s")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except Exception:
        pass
    logger.setLevel(logging.INFO)


@dataclass
class FastPathResult:
    voz: str
    texto_orbe: str
    modulo_izquierdo: Optional[str] = None
    espera_respuesta: bool = False
    action: Optional[str] = None
    cached_audio_path: Optional[str] = None


# ==============================================================================
# UTILIDADES DE TEXTO Y NÚMEROS A PALABRAS EN ESPAÑOL
# ==============================================================================

def normalize_text(text: str) -> str:
    """Normaliza texto con Unicode NFKD, sin tildes, minúsculas forzadas y sin puntuación (< 0.1 ms)."""
    if not text:
        return ""
    text = text.strip().lower()
    norm = unicodedata.normalize("NFKD", text).encode("ASCII", "ignore").decode("utf-8")
    return " ".join(re.sub(r"[^\w\s]", "", norm).split())


TRUNCATED_CLARIFY_ACTIONS: Set[str] = {
    "clarify_app",
    "clarify_scene",
    "clarify_power_on",
    "clarify_power_off",
    "clarify_ambiguous_pon",
}

INVALID_APP_QUERIES: Set[str] = {
    "el", "la", "los", "las", "mi", "un", "una", "unos", "unas",
    "modo", "por favor", "porfa", "akai", "oye", "oye akai"
}

CLARIFICATION_CANCEL_PHRASES: Set[str] = {
    "nada", "nada mas", "ya nada",
    "cancela", "cancelar", "cancelalo", "cancelala",
    "olvidalo", "olvidala", "olvidate",
    "no importa",
    "dejalo", "dejala", "dejalo asi", "dejalo ahi",
    "ya no", "no",
    "ninguna", "ninguno", "ni uno", "ni una",
    "no nada", "no cancela", "no cancelar", "no dejalo", "no olvidalo",
    "no quiero", "no quiero nada", "no quiero abrir nada"
}

_COLLECTIVE_LIGHT_REPLIES: Set[str] = {
    "todas", "todo", "ambas", "las dos", "todas las luces",
    "ambas luces", "las luces", "la luz", "luces", "luz"
}

_SHUTDOWN_TARGET_REPLIES: Set[str] = {
    "computadora", "la computadora", "mi computadora",
    "computador", "el computador", "mi computador",
    "pc", "la pc", "el pc", "mi pc",
    "equipo", "el equipo", "mi equipo",
    "sistema", "el sistema", "mi sistema",
}

_PON_VERBS: Set[str] = {"pon", "poner", "ponme"}

_EDGE_FILLER_START_RE = re.compile(r"^(?:oye\s+akai|akai|por\s+favor|porfa)\b\s*")
_EDGE_FILLER_END_RE = re.compile(r"\s*\b(?:oye\s+akai|akai|por\s+favor|porfa)$")

_COURTESY_START_RE = re.compile(r"^(?:muchas\s+gracias|gracias|por\s+favor|porfa|oye\s+akai)\b\s*")
_COURTESY_END_RE = re.compile(r"\s*\b(?:muchas\s+gracias|gracias|por\s+favor|porfa)$")
_LEADING_AKAI_WITH_PAYLOAD_RE = re.compile(r"^akai\s+(?=\S)")

_RAW_COURTESY_START_RE = re.compile(
    r"^(?:muchas\s+gracias|gracias|por\s+favor|porfa|oye\s+akai)\b[\s,]*",
    re.IGNORECASE,
)
_RAW_LEADING_AKAI_RE = re.compile(r"^akai[\s,]+(?=\S)", re.IGNORECASE)
_RAW_COURTESY_END_RE = re.compile(
    r"[\s,]*\b(?:muchas\s+gracias|gracias|por\s+favor|porfa)[.!?]*$",
    re.IGNORECASE,
)

_LEADING_DISCOURSE_RE = re.compile(r"^(?:oye\s+akai|bueno|mejor|no)\b\s*")
_LEADING_DISCOURSE_AKAI_RE = re.compile(r"^akai\s+(?=\S)")
_RAW_LEADING_DISCOURSE_RE = re.compile(r"^(?:oye\s+akai|bueno|mejor|no)\b[\s,]*", re.IGNORECASE)
_TRAILING_AKAI_VOCATIVE_RE = re.compile(r"\s+(?:oye\s+)?akai$")
_AUTONOMOUS_MODAL_PREFIX_RE = re.compile(
    r"^(?:quiero|quisiera|necesito|puedes|podrias|me\s+puedes|me\s+podrias)\s+"
)

DANGLING_LIGHT_PREP_RE = re.compile(r"\b(?:luz|luces)\s+(?:de|del|de\s+la|de\s+los|de\s+las)\s*$")
_CONVERSATIONAL_GUARD_RE = re.compile(
    r"^(?:(?:oye\s+akai|akai)\s+)?(?:explicame|explica|por\s+que|como\s+se|como\s+funciona|que\s+es|que\s+son|cuando\s+|dime\s+como|dime\s+por\s+que|sabes\s+como)\b"
)

_LIGHT_OFF_VERB_RE = re.compile(r"\b(?:apaga|apagar|apagame)\b")
_LIGHT_ON_VERB_RE = re.compile(r"\b(?:enciende|encender|enciendeme|prende|prender)\b")
_LIGHT_OFF_PLURAL_EXACT_RE = re.compile(r"\b(?:apagalas|apagarlas)\b")
_LIGHT_ON_PLURAL_EXACT_RE = re.compile(r"\b(?:enciendelas|encenderlas|prendelas)\b")
_COLLECTIVE_TARGET_RE = re.compile(r"\b(?:luces|luz|todo|todas|ambas)\b")

_ROUTINE_VERB_PREFIX_RE = re.compile(
    r"^(?:ejecuta|ejecutar|inicia|iniciar|activa|activar|activame|pon|poner|ponme|abre|abrir|abreme|lanza|lanzar)\s+"
    r"(?:(?:la\s+)?rutina\s+(?:de\s+)?|el\s+|la\s+|mi\s+)?(.+)$"
)

_APP_LAUNCH_RE = re.compile(
    r"^(abre|abrir|abreme|pon|poner|ponme|inicia|iniciar|lanza|lanzar|ejecuta|ejecutar|a ver|muestrame|muestra|quiero ver)\s+(?:el\s+|la\s+|los\s+|las\s+|mi\s+)?(.+)$"
)

_TRUNCATED_APP_RE = re.compile(
    r"^(?:abre|abrir|abreme|inicia|iniciar|lanza|lanzar|ejecuta|ejecutar)(?:\s+(?:el|la|los|las|mi|un|una|unos|unas))?$"
)
_TRUNCATED_SCENE_RE = re.compile(
    r"^(?:(?:pon|poner|ponme|activa|activar|activame|cambia|cambiar)\s+(?:el\s+)?modo|(?:cambia|cambiar)\s+(?:a|al)\s+modo|(?:pon|poner|ponme|cambia|cambiar)\s+(?:las\s+luces|la\s+luz)\s+(?:en|a|al)(?:\s+(?:el\s+)?modo)?)$"
)
_TRUNCATED_POWER_ON_RE = re.compile(
    r"^(?:enciende|encender|enciendeme|prende|prender)(?:\s+(?:el|la|las|los)|\s+(?:la\s+luz|las\s+luces)\s+(?:de|del|de\s+la|de\s+los|de\s+las))?$"
)
_TRUNCATED_POWER_OFF_RE = re.compile(
    r"^(?:apaga|apagar|apagame)(?:\s+(?:el|la|las|los)|\s+(?:la\s+luz|las\s+luces)\s+(?:de|del|de\s+la|de\s+los|de\s+las))?$"
)
_TRUNCATED_AMBIGUOUS_PON_RE = re.compile(
    r"^(?:pon|poner|ponme)(?:\s+(?:el|la|los|las))?$"
)

_AUTONOMOUS_LIGHTING_RE = re.compile(
    r"\b(?:apaga|apagar|apagame|apagalas|apagarlas|enciende|encender|enciendeme|enciendelas|encenderlas|prende|prender|prendelas|pon|poner|ponme|activa|activar|activame|cambia|cambiar)\b"
    r"|\bmodo\s+\w+|\blas\s+luces\b|\bla\s+luz\b"
)
_TOPIC_INTERROGATIVE_START_RE = re.compile(
    r"^(?:que|como|cual|cuales|quien|quienes|donde|cuando|por\s+que|cuanto|cuanta|cuantos|cuantas|hay\s+)\b"
)
_TOPIC_REQUEST_VERB_START_RE = re.compile(
    r"^(?:oye\s+|explica|explicame|dime|cuentame|ayuda|ayudame|busca|buscame|investiga|analiza|crea|haz|escribe|resume|traduce|calcula|recuerda|guarda|elimina|borra|ensename|cierra|cerrar|minimiza|maximiza|sube|baja|silencia|pausa|reanuda|deten|reinicia|suspende|hablame|sabes|podrias|puedes)\b"
    r"|^(?:quiero|quisiera|necesito)\s+(?:saber|que|ayuda|preguntar|consultar|entender|aprender|hablar|crear|hacer|buscar|abrir|poner|encender|apagar|cerrar|ver|explicar|decir|probar)\b"
    r"|^(?:tengo|me\s+das|me\s+puedes|me\s+podrias|me\s+ayudas|sabes\s+si)\b"
)
_TOPIC_CLAUSE_RE = re.compile(
    r"\b(?:es\s+(?:un|una|el|la)|que\s+es|son\s+(?:los|las)|funciona|significa|sirve\s+para|se\s+hace|una\s+duda\s+sobre|una\s+pregunta\s+sobre|ayuda\s+con)\b"
)


def _strip_edge_fillers(clean: str) -> str:
    """Remueve iterativamente en los extremos vocativo ('oye akai'/'akai') y cortesías ('por favor'/'porfa')."""
    res = " ".join((clean or "").split())
    while res:
        updated = _EDGE_FILLER_START_RE.sub("", res).strip()
        updated = _EDGE_FILLER_END_RE.sub("", updated).strip()
        if updated == res:
            break
        res = updated
    return res


def _strip_courtesies_only(clean: str) -> str:
    """
    Remueve cortesías en los extremos y el vocativo inicial ('oye akai' o 'akai ' seguido de palabras),
    preservando 'akai' cuando es el núcleo de la respuesta (ej. 'Akai' o 'modo Akai' para escenas).
    """
    res = " ".join((clean or "").split())
    while res:
        updated = _COURTESY_START_RE.sub("", res).strip()
        updated = _LEADING_AKAI_WITH_PAYLOAD_RE.sub("", updated).strip()
        updated = _COURTESY_END_RE.sub("", updated).strip()
        if updated == res:
            break
        res = updated
    return res


def _strip_courtesies_preserve_case(text: str) -> str:
    """Remueve cortesías y vocativo inicial preservando mayúsculas y acentos para escalado al Deep Brain."""
    res = " ".join((text or "").strip().split()).strip(",;. ")
    while res:
        updated = _RAW_COURTESY_START_RE.sub("", res).strip(",;. ")
        updated = _RAW_LEADING_AKAI_RE.sub("", updated).strip(",;. ")
        updated = _RAW_COURTESY_END_RE.sub("", updated).strip(",;. ")
        if updated == res:
            break
        res = updated
    return res


def _strip_leading_discourse_prefix(clean: str) -> str:
    """Remueve marcadores conversacionales iniciales ('no ', 'mejor ', 'bueno ', 'oye akai ')."""
    res = " ".join((clean or "").split())
    while res:
        updated = _LEADING_DISCOURSE_RE.sub("", res).strip()
        updated = _LEADING_DISCOURSE_AKAI_RE.sub("", updated).strip()
        if updated == res:
            break
        res = updated
    return res


def _strip_discourse_and_courtesies_clean(clean: str) -> str:
    """Limpia marcadores de duda iniciales y cortesías preservando 'akai' cuando es núcleo."""
    res = " ".join((clean or "").split())
    while res:
        updated = _strip_courtesies_only(res)
        updated = _strip_leading_discourse_prefix(updated)
        if updated == res:
            break
        res = updated
    return res


def _strip_discourse_and_courtesies_preserve_case(text: str) -> str:
    """Limpia marcadores de duda y cortesías preservando mayúsculas/acentos para escalado."""
    res = " ".join((text or "").strip().split()).strip(",;. ")
    while res:
        updated = _RAW_COURTESY_START_RE.sub("", res).strip(",;. ")
        updated = _RAW_LEADING_AKAI_RE.sub("", updated).strip(",;. ")
        updated = _RAW_LEADING_DISCOURSE_RE.sub("", updated).strip(",;. ")
        updated = _RAW_COURTESY_END_RE.sub("", updated).strip(",;. ")
        if updated == res:
            break
        res = updated
    return res


def _strip_autonomous_modal_prefix(clean: str) -> str:
    """Extrae el comando núcleo tras fórmulas corteses ('quiero abrir...', 'puedes poner...')."""
    res = " ".join((clean or "").split())
    updated = _AUTONOMOUS_MODAL_PREFIX_RE.sub("", res).strip()
    return updated


NUMBERS_0_TO_29 = [
    "cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve",
    "diez", "once", "doce", "trece", "catorce", "quince", "dieciseis", "diecisiete", "dieciocho", "diecinueve",
    "veinte", "veintiuno", "veintidos", "veintitres", "veinticuatro", "veinticinco", "veintiseis", "veintisiete", "veintiocho", "veintinueve"
]

TENS = {
    30: "treinta", 40: "cuarenta", 50: "cincuenta",
    60: "sesenta", 70: "setenta", 80: "ochenta", 90: "noventa"
}

HUNDREDS = {
    100: "cien", 200: "doscientos", 300: "trescientos", 400: "cuatrocientos",
    500: "quinientos", 600: "seiscientos", 700: "setecientos", 800: "ochocientos", 900: "novecientos"
}


def number_to_spanish_words(n: int, apocope: bool = False) -> str:
    """Convierte un entero entre 0 y 999 a palabras en español neutro sin tildes para TTS limpio."""
    if n < 0:
        return f"menos {number_to_spanish_words(abs(n), apocope=apocope)}"
    if n == 1 and apocope:
        return "un"
    if n == 21 and apocope:
        return "veintiun"
    if n < 30:
        return NUMBERS_0_TO_29[n]
    if n < 100:
        ten = (n // 10) * 10
        unit = n % 10
        if unit == 0:
            return TENS[ten]
        if unit == 1 and apocope:
            return f"{TENS[ten]} y un"
        return f"{TENS[ten]} y {NUMBERS_0_TO_29[unit]}"
    if n == 100:
        return "cien"
    if n < 200:
        return f"ciento {number_to_spanish_words(n - 100, apocope=apocope)}"
    if n < 1000:
        hundred = (n // 100) * 100
        rem = n % 100
        if rem == 0:
            return HUNDREDS[hundred]
        return f"{HUNDREDS[hundred]} {number_to_spanish_words(rem, apocope=apocope)}"
    return str(n)


# ==============================================================================
# DOMINIO 1: MOTOR DE APERTURA DE APPS EN 3 CAPAS (CONFIGURACIÓN DINÁMICA)
# ==============================================================================

_UNIVERSAL_SYSTEM_APPS: Dict[str, str] = {
    "Notepad": "notepad.exe",
    "Calculator": "calc.exe",
    "Paint": "mspaint.exe",
    "Task Manager": "taskmgr.exe",
    "Explorer": "explorer.exe",
}


class StartMenuAppIndexer:
    """Indexador y caché en memoria RAM de accesos directos del Menú Inicio (< 150 KB)."""

    def __init__(self, cache_ttl_seconds: float = 86400.0):
        self.cache_ttl_seconds = cache_ttl_seconds
        self._cache: Dict[str, str] = {}
        self._last_index_time: float = 0.0
        self._lock = threading.Lock()
        self.refresh_index()

    def refresh_index(self, force: bool = False) -> None:
        now = time.time()
        with self._lock:
            if not force and self._cache and (now - self._last_index_time < self.cache_ttl_seconds):
                return

            new_cache: Dict[str, str] = {}
            directories = [
                os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs"),
                os.path.expandvars(r"%ALLUSERSPROFILE%\Microsoft\Windows\Start Menu\Programs"),
                os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), r"Microsoft\Windows\Start Menu\Programs"),
            ]

            valid_exts = {".lnk", ".url"}

            for base_dir in directories:
                if not os.path.exists(base_dir):
                    continue
                try:
                    for root, _, files in os.walk(base_dir):
                        for file in files:
                            name, ext = os.path.splitext(file)
                            if ext.lower() in valid_exts:
                                clean_name = normalize_text(name)
                                if clean_name and clean_name not in new_cache:
                                    new_cache[clean_name] = os.path.join(root, file)
                except Exception as e:
                    logger.warning(f"[AppIndexer] Error explorando {base_dir}: {e}")

            self._cache = new_cache
            self._last_index_time = now
            logger.info(f"[AppIndexer] Indexados {len(self._cache)} accesos directos en RAM (< 150 KB).")

    def get_shortcuts(self) -> Dict[str, str]:
        if time.time() - self._last_index_time > self.cache_ttl_seconds:
            self.refresh_index()
        return self._cache

    def find_target_for_canonical(
        self,
        canonical_name: str,
        config_snapshot: Optional[FastPathCompiledConfig] = None,
    ) -> Optional[str]:
        """Resuelve la ruta física o AppID para una app canónica usando config externa + Menú Inicio."""
        native_apps = (
            config_snapshot.native_system_apps
            if config_snapshot is not None
            else _UNIVERSAL_SYSTEM_APPS
        )
        if canonical_name in native_apps:
            return native_apps[canonical_name]

        custom_apps = config_snapshot.custom_apps if config_snapshot is not None else {}
        custom_fallback_target: Optional[str] = None
        if canonical_name in custom_apps:
            c_def = custom_apps[canonical_name]
            raw_target = str(c_def.get("target", "") or "").strip()
            launch_type = str(c_def.get("launch_type", "path") or "path").strip()
            expanded_target = os.path.expandvars(raw_target)
            if launch_type in ("uwp", "uri") and expanded_target:
                return expanded_target
            if expanded_target and os.path.exists(expanded_target):
                return expanded_target
            if expanded_target:
                custom_fallback_target = expanded_target

        shortcuts = self.get_shortcuts()

        # Búsqueda directa por nombre normalizado en accesos directos del Menú Inicio
        norm_canonical = normalize_text(canonical_name)
        if norm_canonical in shortcuts:
            return shortcuts[norm_canonical]

        for s_name, s_path in shortcuts.items():
            if norm_canonical and (norm_canonical in s_name or s_name in norm_canonical):
                return s_path

        if custom_fallback_target:
            return custom_fallback_target

        # Rutas de reserva universales para aplicaciones estándar de Windows
        if canonical_name == "PowerShell":
            ps_lnk = os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Windows PowerShell\Windows PowerShell.lnk")
            if os.path.exists(ps_lnk):
                return ps_lnk
            return "powershell.exe"
        elif canonical_name == "Spotify":
            spotify_exe = os.path.expandvars(r"%APPDATA%\Spotify\Spotify.exe")
            if os.path.exists(spotify_exe):
                return spotify_exe
            return "spotify:"
        elif canonical_name == "Discord":
            discord_lnk = os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Discord Inc\Discord.lnk")
            if os.path.exists(discord_lnk):
                return discord_lnk
            discord_exe = os.path.expandvars(r"%LOCALAPPDATA%\Discord\Update.exe")
            if os.path.exists(discord_exe):
                return discord_exe
        elif canonical_name == "Code":
            for code_path in [
                os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe"),
                r"C:\Program Files\Microsoft VS Code\Code.exe",
            ]:
                if os.path.exists(code_path):
                    return code_path
        elif canonical_name == "Chrome":
            for chrome_path in [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            ]:
                if os.path.exists(chrome_path):
                    return chrome_path

        return None

    def launch_app(self, target_path: str) -> bool:
        """Ejecuta la app desacoplada en el escritorio interactivo WinSta0\\Default (< 35 ms)."""
        try:
            logger.info(f"[AppIndexer] Lanzando aplicación: {target_path}")
            if target_path.startswith("shell:AppsFolder"):
                subprocess.Popen(
                    ["explorer.exe", target_path],
                    creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
                )
                return True
            if target_path.lower().endswith(".exe") and "powershell" in target_path.lower():
                subprocess.Popen(
                    ["powershell.exe"],
                    creationflags=subprocess.CREATE_NEW_CONSOLE | subprocess.CREATE_NEW_PROCESS_GROUP
                )
                return True
            os.startfile(target_path)
            return True
        except Exception:
            try:
                subprocess.Popen(
                    ["explorer.exe", target_path],
                    creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
                )
                return True
            except Exception as ex:
                logger.error(f"[AppIndexer] Error lanzando {target_path}: {ex}")
                return False


# ==============================================================================
# DOMINIO 2: DOMÓTICA LOCAL DIRECTA MAGIC HOME (TCP 5577)
# ==============================================================================

CMD_POWER_ON = bytes([0x71, 0x23, 0x0F, 0xA3])
CMD_POWER_OFF = bytes([0x71, 0x24, 0x0F, 0xA4])


class DeviceManager:
    """Gestor de dispositivos físicos Magic Home con recarga en caliente por mtime (< 0.05 ms)."""

    def __init__(self, devices_file_path: Optional[str] = None):
        if not devices_file_path:
            self.devices_path = os.path.join(project_root, "src", "akai_brain", "lighting_devices.json")
        else:
            self.devices_path = devices_file_path
        self._last_mtime: float = -1.0
        self._devices: Dict[str, dict] = {}
        self._lock = threading.Lock()
        self.reload_if_changed()

    def reload_if_changed(self) -> bool:
        if not os.path.exists(self.devices_path):
            with self._lock:
                self._devices = {}
                self._last_mtime = -1.0
            return False
        try:
            mtime = os.path.getmtime(self.devices_path)
            if mtime != self._last_mtime:
                with self._lock:
                    with open(self.devices_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    raw_devices = data.get("devices", {}) if isinstance(data, dict) else {}
                    self._devices = dict(raw_devices) if isinstance(raw_devices, dict) else {}
                    self._last_mtime = mtime
                    logger.info(
                        f"[DeviceManager] Recargados {len(self._devices)} dispositivos desde {self.devices_path}"
                    )
                return True
        except Exception as e:
            logger.warning(f"[DeviceManager] Error recargando dispositivos: {e}")
            with self._lock:
                self._devices = {}
        return False

    def get_devices(self) -> Dict[str, dict]:
        self.reload_if_changed()
        with self._lock:
            return dict(self._devices)

    def has_devices(self) -> bool:
        return bool(self.get_devices())


def build_rgb_packet(r: int, g: int, b: int) -> bytes:
    """Construye paquete binario LEDENET 8-byte oficial para Controller RGB&W (0x04 / HF-LPB100)."""
    r = max(0, min(255, r))
    g = max(0, min(255, g))
    b = max(0, min(255, b))
    checksum = (0x41 + r + g + b + 0x00 + 0x00 + 0x0F) & 0xFF
    return bytes([0x41, r, g, b, 0x00, 0x00, 0x0F, checksum])


def build_warm_white_packet(brightness: int) -> bytes:
    """Construye paquete binario LEDENET 8-byte oficial para blanco cálido en Controller RGB&W."""
    brightness = max(0, min(100, brightness))
    w = int(round(brightness * 2.55))
    w = max(0, min(255, w))
    checksum = (0x41 + 0x00 + 0x00 + 0x00 + w + 0x00 + 0x0F) & 0xFF
    return bytes([0x41, 0x00, 0x00, 0x00, w, 0x00, 0x0F, checksum])


def send_raw_magic_home_packet(ip: str, port: int, packet: bytes, timeout: float = 1.0) -> bool:
    """Envía un paquete binario TCP crudo con cierre limpio (< 25 ms)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(timeout)
        s.connect((ip, port))
        s.sendall(packet)
        try:
            s.shutdown(socket.SHUT_WR)
        except Exception:
            pass
        s.close()
        return True
    except Exception as e:
        logger.warning(f"[MagicHome] Error enviando paquete a {ip}:{port}: {e}")
        return False


def send_magic_home_async(
    devices_map: Dict[str, dict],
    target_keys: List[str],
    packet: bytes,
) -> None:
    """Despacha paquetes a los dispositivos configurados en un hilo en segundo plano para no bloquear."""
    if not devices_map or not target_keys:
        return

    def _worker():
        for dev_key in target_keys:
            conf = devices_map.get(dev_key)
            if isinstance(conf, dict) and conf.get("ip"):
                ip = str(conf["ip"])
                port = int(conf.get("port", 5577))
                send_raw_magic_home_packet(ip, port, packet)

    threading.Thread(target=_worker, daemon=True).start()


# ==============================================================================
# DOMINIO 2 (EXT): RECARGA EN CALIENTE DE ESCENAS (lighting_scenes.json)
# ==============================================================================

class SceneManager:
    """Gestor de escenas de iluminación con recarga automática en caliente monitoreando mtime (< 0.05 ms)."""

    def __init__(self, scenes_file_path: Optional[str] = None):
        if not scenes_file_path:
            self.scenes_path = os.path.join(project_root, "src", "akai_brain", "lighting_scenes.json")
        else:
            self.scenes_path = scenes_file_path
        self._last_mtime: float = -1.0
        self._scenes: Dict[str, dict] = {}
        self._lock = threading.Lock()
        self.reload_if_changed()

    def reload_if_changed(self) -> bool:
        if not os.path.exists(self.scenes_path):
            with self._lock:
                self._scenes = {}
                self._last_mtime = -1.0
            return False
        try:
            mtime = os.path.getmtime(self.scenes_path)
            if mtime != self._last_mtime:
                with self._lock:
                    with open(self.scenes_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    raw_scenes = data.get("scenes", {}) if isinstance(data, dict) else {}
                    self._scenes = dict(raw_scenes) if isinstance(raw_scenes, dict) else {}
                    self._last_mtime = mtime
                    logger.info(f"[SceneManager] Recargadas {len(self._scenes)} escenas en caliente desde {self.scenes_path}")
                return True
        except Exception as e:
            logger.warning(f"[SceneManager] Error recargando escenas: {e}")
        return False

    def get_scenes(self) -> Dict[str, dict]:
        self.reload_if_changed()
        with self._lock:
            return dict(self._scenes)

    def apply_scene_async(self, scene_key: str, device_manager: Optional[DeviceManager] = None) -> bool:
        self.reload_if_changed()
        with self._lock:
            if scene_key not in self._scenes:
                return False
            scene_data = dict(self._scenes[scene_key])

        devices_map = device_manager.get_devices() if device_manager else {}
        if not devices_map:
            return False

        actions = scene_data.get("actions", {})
        if not isinstance(actions, dict) or not any(
            isinstance(devices_map.get(dev_key), dict) and devices_map[dev_key].get("ip")
            for dev_key in actions
        ):
            return False

        def _worker():
            for dev_key, dev_action in actions.items():
                conf = devices_map.get(dev_key)
                if not isinstance(conf, dict) or not conf.get("ip"):
                    continue
                ip = str(conf["ip"])
                port = int(conf.get("port", 5577))
                power = dev_action.get("power", True)
                if not power:
                    send_raw_magic_home_packet(ip, port, CMD_POWER_OFF)
                    continue

                mode = dev_action.get("mode", "colour")
                if mode == "colour":
                    rgb = dev_action.get("rgb", [255, 255, 255])
                    brightness = dev_action.get("brightness", 100)
                    factor = max(0, min(100, brightness)) / 100.0
                    r = int(round(rgb[0] * factor))
                    g = int(round(rgb[1] * factor))
                    b = int(round(rgb[2] * factor))
                    send_raw_magic_home_packet(ip, port, build_rgb_packet(r, g, b))
                elif mode == "white":
                    brightness = dev_action.get("brightness", 100)
                    send_raw_magic_home_packet(ip, port, build_warm_white_packet(brightness))

        threading.Thread(target=_worker, daemon=True).start()
        return True


# ==============================================================================
# DOMINIO 3: CONSULTAS RÁPIDAS DE CONTEXTO Y SISTEMA
# ==============================================================================

LOCAL_QUERY_MODIFIERS: Set[str] = {
    "punto", "este", "momento", "la", "el", "los", "las", "un", "una", "unos", "unas",
    "mi", "tu", "su", "nuestro", "nuestra", "aqui", "aca",
    "manana", "tarde", "noche", "madrugada", "mediodia", "hoy", "favor",
    "que", "cual", "cuanto", "donde", "esta", "estos", "estas", "ese", "esa", "tiempo"
}


def is_scheduling_query(text: str) -> bool:
    """Detecta si la consulta pregunta por un horario de evento o cita ('a qué hora...', 'para qué hora...')."""
    return bool(re.search(r"\b(?:a|para)\s+que\s+hora\b", text))


def has_foreign_location_or_target(
    text: str,
    local_location_text: Optional[str] = None,
) -> bool:
    """Detecta si la consulta incluye un destino foráneo o específico ('en Rumania', 'en España', 'de Tokio')."""
    dynamic_local_tokens: Set[str] = set()
    if local_location_text:
        for tok in normalize_text(local_location_text).split():
            if len(tok) >= 2:
                dynamic_local_tokens.add(tok)

    matches = re.findall(r"\b(?:en|de|para)\s+([a-záéíóúñ]+)", text)
    for m in matches:
        if m not in LOCAL_QUERY_MODIFIERS and m not in dynamic_local_tokens:
            return True
    return False


DAYS_ES = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
DAYS_ES_DISPLAY = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MONTHS_ES = [
    "", "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"
]
MONTHS_ES_DISPLAY = [
    "", "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"
]


def get_current_time_natural() -> FastPathResult:
    now = datetime.now()
    hour = now.hour
    minute = now.minute

    hour_12 = 12 if hour % 12 == 0 else hour % 12

    if 0 <= hour < 6:
        period = "de la madrugada"
    elif 6 <= hour < 12:
        period = "de la manana"
    elif hour == 12:
        period = "del mediodia"
    elif 13 <= hour < 20:
        period = "de la tarde"
    else:
        period = "de la noche"

    hour_words = {
        1: "la una", 2: "las dos", 3: "las tres", 4: "las cuatro",
        5: "las cinco", 6: "las seis", 7: "las siete", 8: "las ocho",
        9: "las nueve", 10: "las diez", 11: "las once", 12: "las doce"
    }

    prefix = "Es" if hour_12 == 1 else "Son"

    if minute == 0:
        if hour == 12:
            voz = "Son las doce del mediodía."
        elif hour == 0:
            voz = "Son las doce de la noche."
        else:
            voz = f"{prefix} {hour_words[hour_12]} en punto {period}."
    elif minute == 15:
        voz = f"{prefix} {hour_words[hour_12]} y cuarto {period}."
    elif minute == 30:
        voz = f"{prefix} {hour_words[hour_12]} y media {period}."
    elif minute == 45:
        voz = f"{prefix} {hour_words[hour_12]} y cuarenta y cinco {period}."
    else:
        min_words = number_to_spanish_words(minute)
        voz = f"{prefix} {hour_words[hour_12]} y {min_words} {period}."

    voz = voz.replace("manana", "mañana").replace("mediodia", "mediodía")
    texto_orbe = now.strftime("%I:%M %p").lstrip("0")

    return FastPathResult(voz=voz, texto_orbe=texto_orbe)


def get_current_date_natural() -> FastPathResult:
    now = datetime.now()
    day_name = DAYS_ES_DISPLAY[now.weekday()]
    month_name = MONTHS_ES_DISPLAY[now.month]
    day_num_words = number_to_spanish_words(now.day)

    voz = f"Hoy es {day_name.lower()}, {day_num_words} de {month_name}."
    texto_orbe = f"{day_name}, {now.day} de {month_name}"

    return FastPathResult(voz=voz, texto_orbe=texto_orbe)


def get_weather_fast(repo_root: Optional[str] = None) -> FastPathResult:
    resolved_root = resolve_repo_root(repo_root)
    profile = get_user_profile(repo_root=resolved_root)
    if not profile.location_text:
        return FastPathResult(
            voz=(
                "Aún no tengo tu ubicación configurada para consultar el clima local. "
                "¿En qué ciudad te encuentras para recordarla?"
            ),
            texto_orbe="Ubicación no configurada",
            modulo_izquierdo=None,
            espera_respuesta=True,
            action="weather_location_missing",
        )

    weather_info = fetch_local_weather(profile.location_text, repo_root=resolved_root)
    if weather_info is None:
        return FastPathResult(
            voz="No pude consultar el clima en este momento. Intenta de nuevo en unos instantes.",
            texto_orbe="Clima no disponible",
            modulo_izquierdo=None,
            espera_respuesta=False,
            action="weather_unavailable",
        )

    temp, desc, display_city = weather_info
    temp_round = int(round(temp))
    temp_words = number_to_spanish_words(temp_round)
    voz = f"Actualmente en {display_city} tenemos {temp_words} grados con {desc}."
    texto_orbe = f"{temp_round}°C • {desc.capitalize()}"
    if len(texto_orbe) > 60:
        texto_orbe = texto_orbe[:57].rstrip() + "..."
    return FastPathResult(voz=voz, texto_orbe=texto_orbe)


_LAST_DETECTED_GPU_NAME: Optional[str] = None


def _simplify_gpu_name(raw_name: str) -> Optional[str]:
    clean = " ".join((raw_name or "").strip().split())
    if not clean:
        return None
    for prefix in ("NVIDIA GeForce ", "NVIDIA ", "AMD Radeon ", "Intel "):
        if clean.lower().startswith(prefix.lower()):
            clean = clean[len(prefix):].strip()
            break
    return clean or None


def _fetch_gpu_telemetry() -> Tuple[Optional[int], Optional[int]]:
    """Consulta dinámica de GPU NVIDIA (< 80 ms). Retorna (utilizacion_pct, temp_c) o (None, None)."""
    global _LAST_DETECTED_GPU_NAME
    try:
        flags = 0x08000000  # CREATE_NO_WINDOW
        res = subprocess.run(
            ["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu,name", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=0.35,
            creationflags=flags
        )
        if res.returncode == 0 and res.stdout.strip():
            first_line = res.stdout.strip().splitlines()[0]
            parts = [p.strip() for p in first_line.split(",")]
            if len(parts) >= 2:
                gpu_util = int(float(parts[0]))
                gpu_temp = int(float(parts[1]))
                if len(parts) >= 3:
                    _LAST_DETECTED_GPU_NAME = _simplify_gpu_name(parts[2])
                return gpu_util, gpu_temp
    except Exception as e:
        logger.debug(f"[FastPath] GPU telemetry no disponible: {e}")
    _LAST_DETECTED_GPU_NAME = None
    return None, None


def _fetch_disks_telemetry() -> List[Tuple[str, int]]:
    """Obtiene particiones fijas con espacio libre en GB. Retorna lista de (letra, free_gb)."""
    disks: List[Tuple[str, int]] = []
    seen = set()
    try:
        for p in psutil.disk_partitions(all=False):
            if "fixed" in p.opts or not p.opts:
                try:
                    usage = psutil.disk_usage(p.mountpoint)
                    free_gb = int(usage.free / (1024 ** 3))
                    drive_letter = p.mountpoint.replace(":\\", "").replace(":", "").replace("/", "").strip().upper()
                    if drive_letter and drive_letter not in seen:
                        seen.add(drive_letter)
                        disks.append((drive_letter, free_gb))
                except Exception:
                    pass
    except Exception as e:
        logger.debug(f"[FastPath] Disks telemetry no disponible: {e}")
    return disks


def get_pc_telemetry_fast() -> FastPathResult:
    # 1. CPU
    cpu = int(round(psutil.cpu_percent(interval=None)))
    cpu_words = number_to_spanish_words(cpu)

    # 2. Memoria RAM
    vmem = psutil.virtual_memory()
    ram_used_gb = round(vmem.used / (1024 ** 3), 1)
    ram_pct = int(round(vmem.percent))

    whole_gb = int(ram_used_gb)
    dec_gb = int(round((ram_used_gb - whole_gb) * 10))
    if dec_gb == 0:
        ram_gb_words = number_to_spanish_words(whole_gb, apocope=True)
    else:
        ram_gb_words = f"{number_to_spanish_words(whole_gb)} punto {number_to_spanish_words(dec_gb)}"
    ram_pct_words = number_to_spanish_words(ram_pct)

    # 3. Tarjeta Gráfica (dinámica vía nvidia-smi si hay GPU)
    gpu_util, gpu_temp = _fetch_gpu_telemetry()
    gpu_clause: Optional[str] = None
    if gpu_util is not None:
        gpu_u_words = number_to_spanish_words(gpu_util)
        gpu_label = f"gráfica {_LAST_DETECTED_GPU_NAME}" if _LAST_DETECTED_GPU_NAME else "tarjeta gráfica"
        if gpu_temp is not None:
            gpu_t_words = number_to_spanish_words(gpu_temp)
            gpu_clause = f"{gpu_label} al {gpu_u_words} por ciento y {gpu_t_words} grados"
        else:
            gpu_clause = f"{gpu_label} al {gpu_u_words} por ciento"

    # 4. Almacenamiento (SSD / Discos)
    disks = _fetch_disks_telemetry()
    disks_clause: Optional[str] = None
    if disks:
        disk_phrases = []
        for letter, free_gb in disks:
            gb_word = "gigabyte libre" if free_gb == 1 else "gigabytes libres"
            disk_phrases.append(f"disco {letter} con {number_to_spanish_words(free_gb, apocope=True)} {gb_word}")

        if len(disk_phrases) == 1:
            disks_clause = disk_phrases[0]
        elif len(disk_phrases) == 2:
            disks_clause = f"{disk_phrases[0]} y {disk_phrases[1]}"
        else:
            disks_clause = f"{', '.join(disk_phrases[:-1])} y {disk_phrases[-1]}"

    # Construcción de locución vocal para Vivienne
    clauses = [
        f"{cpu_words} por ciento de procesador",
        f"{ram_gb_words} gigabytes de memoria en uso al {ram_pct_words} por ciento",
    ]
    if gpu_clause:
        clauses.append(gpu_clause)
    if disks_clause:
        clauses.append(disks_clause)

    if len(clauses) > 1:
        if disks_clause and len(disks) > 1:
            voz = f"El sistema opera con {', '.join(clauses[:-1])}, además de {clauses[-1]}."
        else:
            voz = f"El sistema opera con {', '.join(clauses[:-1])}, y {clauses[-1]}."
    else:
        voz = f"El sistema opera con {clauses[0]}."

    # Resumen ultracorto para el orbe (estrictamente <= 60 caracteres)
    orbe_parts = [f"CPU: {cpu}%", f"RAM: {ram_used_gb}GB"]
    if gpu_util is not None:
        orbe_parts.append(f"GPU: {gpu_util}%")
    for letter, free_gb in disks:
        orbe_parts.append(f"{letter}: {free_gb}GB")

    texto_orbe = " • ".join(orbe_parts)
    while len(texto_orbe) > 60 and len(orbe_parts) > 2:
        orbe_parts.pop()
        texto_orbe = " • ".join(orbe_parts)

    if len(texto_orbe) > 60:
        texto_orbe = texto_orbe[:60]

    return FastPathResult(voz=voz, texto_orbe=texto_orbe)


# ==============================================================================
# CLASE PRINCIPAL: FAST-PATH ROUTER
# ==============================================================================

class FastPathRouter:
    """
    Router local determinista (< 150 ms de latencia total).
    Intercepta intenciones mecánicas y retorna un FastPathResult o None para fallback a Deep Brain.
    """

    def __init__(self, repo_root: Optional[str] = None):
        self.repo_root = resolve_repo_root(repo_root)
        scenes_path = os.path.join(self.repo_root, "src", "akai_brain", "lighting_scenes.json")
        devices_path = os.path.join(self.repo_root, "src", "akai_brain", "lighting_devices.json")
        self.config_manager = FastPathConfigManager(repo_root=self.repo_root)
        self.audio_cache = FastPathAudioCache(repo_root=self.repo_root)
        self.routine_executor = RoutineExecutor(repo_root=self.repo_root)
        self.app_indexer = StartMenuAppIndexer()
        self.scene_manager = SceneManager(scenes_file_path=scenes_path)
        self.device_manager = DeviceManager(devices_file_path=devices_path)
        logger.info("[FastPathRouter] Inicializado con configuración externa modular y motor de rutinas.")

    def _get_name_suffix(self) -> str:
        name = get_user_profile(repo_root=self.repo_root).name
        return f", {name}" if name else ""

    @staticmethod
    def _build_no_lighting_devices_result() -> FastPathResult:
        return FastPathResult(
            voz=(
                "Aún no tienes luces configuradas en tu archivo de dispositivos. "
                "Puedes añadirlas en lighting_devices.json cuando quieras."
            ),
            texto_orbe="Sin luces configuradas",
            modulo_izquierdo=None,
            espera_respuesta=False,
            action="no_lighting_devices",
        )

    def evaluate_and_execute(self, text: str, allow_truncated: bool = True) -> Optional[FastPathResult]:
        t0 = time.perf_counter()
        self.config_manager.reload_if_changed()
        snap = self.config_manager.get_snapshot()
        clean = normalize_text(text)

        # Regla RF-13: Exclusión estricta de 'silencio'
        if not clean or "silencio" in clean:
            return None

        # ----------------------------------------------------------------------
        # 0. EVALUAR RUTINAS DINÁMICAS (Precedencia Absoluta sobre Apps y Luces)
        # ----------------------------------------------------------------------
        if snap.enabled_modules.get("routines", True):
            routine_result = self._evaluate_routines(clean, snap)
            if routine_result:
                latency_ms = (time.perf_counter() - t0) * 1000.0
                logger.info(
                    f"[FastPathRouter] Coincidencia en Rutina ({latency_ms:.2f} ms): {routine_result.texto_orbe}"
                )
                return routine_result

        # ----------------------------------------------------------------------
        # 1. EVALUAR APAGADO SEGURO DEL EQUIPO (Shutdown con Doble Confirmación)
        # ----------------------------------------------------------------------
        shutdown_result = self._evaluate_shutdown(clean)
        if shutdown_result:
            latency_ms = (time.perf_counter() - t0) * 1000.0
            logger.info(f"[FastPathRouter] Coincidencia en Apagado de Sistema ({latency_ms:.2f} ms): {shutdown_result.texto_orbe}")
            return shutdown_result

        # ----------------------------------------------------------------------
        # 2. EVALUAR CONSULTAS RÁPIDAS (Hora, Fecha, Clima, Telemetría)
        # ----------------------------------------------------------------------
        quick_query_result = self._evaluate_quick_queries(clean, snap)
        if quick_query_result:
            latency_ms = (time.perf_counter() - t0) * 1000.0
            logger.info(f"[FastPathRouter] Coincidencia en Consulta Rápida ({latency_ms:.2f} ms): {quick_query_result.texto_orbe}")
            return quick_query_result

        # 2.5. CONTROL DE PANTALLAS Y BRILLO (Spec 034)
        if snap.enabled_modules.get("display", True):
            display_result = evaluate_display_command(
                clean, lighting_aliases=self._get_lighting_aliases(snap),
                repo_root=self.repo_root, result_cls=FastPathResult,
            )
            if display_result:
                latency_ms = (time.perf_counter() - t0) * 1000.0
                logger.info(f"[FastPathRouter] Coincidencia en Pantallas ({latency_ms:.2f} ms): {display_result.texto_orbe}")
                return display_result

        # ----------------------------------------------------------------------
        # 3. EVALUAR DOMÓTICA DIRECTA MAGIC HOME Y ESCENAS
        # ----------------------------------------------------------------------
        if snap.enabled_modules.get("lighting", True):
            lighting_result = self._evaluate_lighting(clean, snap)
            if lighting_result:
                latency_ms = (time.perf_counter() - t0) * 1000.0
                logger.info(f"[FastPathRouter] Coincidencia en Domótica ({latency_ms:.2f} ms): {lighting_result.texto_orbe}")
                return lighting_result

        # ----------------------------------------------------------------------
        # 4. EVALUAR APERTURA DE APLICACIONES (Motor de 3 Capas)
        # ----------------------------------------------------------------------
        if snap.enabled_modules.get("apps", True):
            app_result = self._evaluate_app_launch(clean, snap=snap)
            if app_result:
                latency_ms = (time.perf_counter() - t0) * 1000.0
                logger.info(f"[FastPathRouter] Coincidencia en App Launch ({latency_ms:.2f} ms): {app_result.texto_orbe}")
                return app_result

        # ----------------------------------------------------------------------
        # 5. EVALUAR COMANDOS MECÁNICOS TRUNCADOS (Spec 019 HF-016)
        # ----------------------------------------------------------------------
        if allow_truncated:
            truncated_result = self._evaluate_truncated_command(clean, snap=snap)
            if truncated_result:
                latency_ms = (time.perf_counter() - t0) * 1000.0
                logger.info(
                    f"[FastPathRouter] Comando truncado interceptado ({latency_ms:.2f} ms): "
                    f"action={truncated_result.action} | orbe='{truncated_result.texto_orbe}'"
                )
                return truncated_result

        # Fallback transparente a Deep Brain (< 5 ms de CPU transcurridos)
        return None

    def _evaluate_routines(
        self,
        clean: str,
        snap: FastPathCompiledConfig,
    ) -> Optional[FastPathResult]:
        """Evalúa disparadores declarativos de rutinas con precedencia absoluta."""
        if not clean or not snap.routine_trigger_map or _CONVERSATIONAL_GUARD_RE.search(clean):
            return None

        stripped = _strip_edge_fillers(clean)
        if not stripped:
            return None

        candidates = [stripped]
        m = _ROUTINE_VERB_PREFIX_RE.match(stripped)
        if m:
            tail = _strip_edge_fillers(m.group(1).strip())
            if tail:
                candidates.append(tail)

        matched_routine_id: Optional[str] = None
        for cand in candidates:
            if cand in snap.routine_trigger_map:
                matched_routine_id = snap.routine_trigger_map[cand]
                break

        if not matched_routine_id:
            return None

        routine_def = snap.routines.get(matched_routine_id)
        if not isinstance(routine_def, dict) or not routine_def.get("enabled", True):
            return None

        summary = self.routine_executor.execute_routine(
            routine_id=matched_routine_id,
            routine_def=routine_def,
            app_indexer=self.app_indexer,
            scene_manager=self.scene_manager,
            device_manager=self.device_manager,
            config_snapshot=snap,
        )

        base_voice = str(routine_def.get("voice_phrase") or f"Listo, ejecutando {summary.name}.").strip()
        if summary.immediate_failed == 0:
            texto_orbe = f"Rutina: {summary.name}"[:60]
            cached_path = self.audio_cache.resolve_valid_audio_path(routine_def.get("cached_audio"))
            return FastPathResult(
                voz=base_voice,
                texto_orbe=texto_orbe,
                action=f"routine:{matched_routine_id}",
                cached_audio_path=cached_path,
            )

        # Fallo parcial o total: nunca usar MP3 cacheado estático y reflejar en voz/orbe
        if summary.immediate_ok > 0 or summary.has_async_tail:
            voz = f"{base_voice} Algunos pasos no estuvieron disponibles y se omitieron."
            texto_orbe = f"Rutina parcial: {summary.name}"[:60]
        else:
            voz = f"No pude completar los pasos de {summary.name}; revisa el registro para más detalles."
            texto_orbe = f"Fallo rutina: {summary.name}"[:60]

        return FastPathResult(
            voz=voz,
            texto_orbe=texto_orbe,
            action=f"routine:{matched_routine_id}:partial",
            cached_audio_path=None,
        )

    def _evaluate_shutdown(self, clean: str) -> Optional[FastPathResult]:
        """Detecta intenciones verbales claras para apagar el equipo y solicita confirmación."""
        if re.search(r"\b(?:no|nunca|evita)\b", clean):
            return None

        shutdown_patterns = [
            "apaga la computadora", "apagar la computadora",
            "apaga mi computadora", "apagar mi computadora",
            "apaga el computador", "apagar el computador",
            "apaga mi computador", "apagar mi computador",
            "apaga la pc", "apagar la pc",
            "apaga mi pc", "apagar mi pc",
            "apaga el pc", "apagar el pc",
            "apaga el equipo", "apagar el equipo",
            "apaga mi equipo", "apagar mi equipo",
            "apaga el sistema", "apagar el sistema",
            "apaga mi sistema", "apagar mi sistema",
        ]
        if any(p in clean for p in shutdown_patterns):
            return FastPathResult(
                voz="¿Estás seguro de que deseas apagar la computadora?",
                texto_orbe="¿Apagar equipo?",
                espera_respuesta=True,
                action="prompt_shutdown"
            )
        return None

    def _evaluate_quick_queries(
        self,
        clean: str,
        snap: Optional[FastPathCompiledConfig] = None,
    ) -> Optional[FastPathResult]:
        if snap is None:
            snap = self.config_manager.get_snapshot()
        clean_strip = clean.strip()
        local_location = get_user_profile(repo_root=self.repo_root).location_text

        if snap.enabled_modules.get("datetime", True):
            # 1. Hora local (excluye consultas de agendamiento como 'a qué hora...' y destinos foráneos 'en Rumania')
            if not is_scheduling_query(clean_strip):
                time_patterns = ["que hora es", "dime la hora", "que hora tienes", "hora actual", "me dices la hora"]
                if any(p in clean_strip for p in time_patterns) or clean_strip in ["la hora", "la hora por favor"]:
                    if not has_foreign_location_or_target(clean_strip, local_location_text=local_location):
                        return get_current_time_natural()

            # 2. Fecha local (excluye eventos futuros/históricos 'qué día cae Navidad', 'qué fecha fue...')
            if not any(w in clean_strip for w in ["cae", "fue", "sera", "nacio", "cumpleanos", "navidad"]):
                if not has_foreign_location_or_target(clean_strip, local_location_text=local_location):
                    date_patterns = ["que dia es hoy", "que fecha es hoy", "dime la fecha", "la fecha actual", "fecha de hoy", "en que dia estamos"]
                    if any(p in clean_strip for p in date_patterns) or clean_strip in ["la fecha", "que dia es", "cual es la fecha", "dime la fecha por favor", "que dia es por favor"]:
                        return get_current_date_natural()

        # 3. Clima local (excluye ciudades foráneas 'el clima en Tokio', 'clima de Bogotá')
        if snap.enabled_modules.get("weather", True):
            weather_patterns = ["como esta el clima", "cual es el clima actual", "como esta el tiempo", "clima actual", "dime el clima"]
            if any(p in clean_strip for p in weather_patterns) or clean_strip in ["el clima", "el tiempo", "el clima por favor"]:
                if not has_foreign_location_or_target(clean_strip, local_location_text=local_location):
                    return get_weather_fast(repo_root=self.repo_root)

        # 4. Telemetría PC
        if snap.enabled_modules.get("telemetry", True):
            if any(p in clean_strip for p in [
                "telemetria", "como esta el sistema", "uso de ram", "estado del pc", "estado de la pc", "recursos del pc",
                "recursos de la pc", "recursos del sistema", "uso de cpu", "uso de la cpu", "uso de gpu",
                "como estan los recursos", "estado del sistema", "rendimiento del sistema", "rendimiento del pc",
                "rendimiento de la pc", "como esta la pc", "como esta el pc", "espacio en disco", "espacio de disco"
            ]):
                return get_pc_telemetry_fast()

        return None

    def _build_lighting_alias_map(
        self,
        snap: FastPathCompiledConfig,
        devices_map: Dict[str, dict],
    ) -> Dict[str, Set[str]]:
        """Combina llaves/nombres reales de `lighting_devices.json` con `lighting.device_aliases`."""
        alias_map: Dict[str, Set[str]] = {}
        for dev_key, dev_conf in devices_map.items():
            aliases: Set[str] = set()
            norm_k = normalize_text(dev_key)
            if norm_k:
                aliases.add(norm_k)
            if isinstance(dev_conf, dict) and dev_conf.get("name"):
                norm_name = normalize_text(str(dev_conf["name"]))
                if norm_name:
                    aliases.add(norm_name)
            alias_map[dev_key] = aliases

        for dev_key, cfg_aliases in snap.device_aliases.items():
            target_set = alias_map.setdefault(dev_key, set())
            norm_k = normalize_text(dev_key)
            if norm_k:
                target_set.add(norm_k)
            for a in cfg_aliases:
                na = normalize_text(a)
                if na:
                    target_set.add(na)

        return alias_map

    def _get_lighting_aliases(self, snap: FastPathCompiledConfig) -> Set[str]:
        devices_map = self.device_manager.get_devices()
        alias_map = self._build_lighting_alias_map(snap, devices_map)
        return {alias for aliases in alias_map.values() for alias in aliases}

    def _match_lighting_targets(
        self,
        stripped: str,
        snap: FastPathCompiledConfig,
        devices_map: Dict[str, dict],
    ) -> List[str]:
        alias_map = self._build_lighting_alias_map(snap, devices_map)
        matches: List[Tuple[int, str]] = []
        seen_keys: Set[str] = set()

        for dev_key, aliases in alias_map.items():
            best_len = 0
            for alias in aliases:
                if alias and re.search(rf"\b{re.escape(alias)}\b", stripped):
                    if len(alias) > best_len:
                        best_len = len(alias)
            if best_len > 0 and dev_key not in seen_keys:
                seen_keys.add(dev_key)
                matches.append((best_len, dev_key))

        matches.sort(key=lambda item: (-item[0], item[1]))
        return [dev_key for _, dev_key in matches]

    def _is_autonomous_lighting_command(
        self,
        probe: str,
        snap: FastPathCompiledConfig,
    ) -> bool:
        if _AUTONOMOUS_LIGHTING_RE.search(probe):
            return True
        devices_map = self.device_manager.get_devices()
        alias_map = self._build_lighting_alias_map(snap, devices_map)
        for aliases in alias_map.values():
            for alias in aliases:
                if alias and re.search(rf"\b{re.escape(alias)}\b", probe):
                    return True
        return False

    def _evaluate_lighting_scenes(
        self,
        clean: str,
        snap: Optional[FastPathCompiledConfig] = None,
    ) -> Optional[FastPathResult]:
        if snap is None:
            snap = self.config_manager.get_snapshot()
        if not clean or _CONVERSATIONAL_GUARD_RE.search(clean):
            return None
        scenes = self.scene_manager.get_scenes()
        for s_key, s_data in scenes.items():
            s_name = s_data.get("name", s_key)
            norm_key = normalize_text(s_key).replace("_", " ")
            norm_name = normalize_text(s_name)

            if (norm_key and re.search(rf"\b{re.escape(norm_key)}\b", clean)) or (
                norm_name and re.search(rf"\b{re.escape(norm_name)}\b", clean)
            ):
                if not self.device_manager.has_devices():
                    return self._build_no_lighting_devices_result()
                applied = self.scene_manager.apply_scene_async(s_key, device_manager=self.device_manager)
                if not applied:
                    return FastPathResult(
                        voz="Ninguna de las luces de esa escena está configurada en tus dispositivos.",
                        texto_orbe="Luces no configuradas",
                        modulo_izquierdo=None,
                        espera_respuesta=False,
                        action="no_matching_lighting_devices",
                    )
                voz = snap.scene_voice_phrases.get(
                    s_key,
                    f"Listo, activando el {s_name.lower()} en la habitación.",
                )
                return FastPathResult(voz=voz, texto_orbe=s_name)
        return None

    def _evaluate_lighting_power(
        self,
        clean: str,
        snap: Optional[FastPathCompiledConfig] = None,
    ) -> Optional[FastPathResult]:
        if snap is None:
            snap = self.config_manager.get_snapshot()
        if not clean or _CONVERSATIONAL_GUARD_RE.search(clean):
            return None

        stripped = _strip_edge_fillers(clean)
        if not stripped:
            return None

        # Guarda 2.1b: preposición colgante de luz ("apaga la luz del", "enciende las luces de la")
        if DANGLING_LIGHT_PREP_RE.search(stripped):
            return None

        is_off = bool(_LIGHT_OFF_VERB_RE.search(stripped))
        is_on = bool(_LIGHT_ON_VERB_RE.search(stripped))
        is_off_plural = bool(_LIGHT_OFF_PLURAL_EXACT_RE.search(stripped))
        is_on_plural = bool(_LIGHT_ON_PLURAL_EXACT_RE.search(stripped))

        if not (is_off or is_on or is_off_plural or is_on_plural):
            return None

        devices_map = self.device_manager.get_devices()
        matched_targets = self._match_lighting_targets(stripped, snap, devices_map)
        has_collective = bool(_COLLECTIVE_TARGET_RE.search(stripped))

        # 2.2. Dispositivo(s) específico(s) resuelto(s) dinámicamente
        if matched_targets and (is_off or is_on):
            if not devices_map:
                return self._build_no_lighting_devices_result()

            if len(matched_targets) == 1:
                dev_key = matched_targets[0]
                phrase_cfg = snap.device_phrases.get(dev_key, {})
                prep_custom = phrase_cfg.get("prep", "")
                if dev_key not in devices_map:
                    missing_voz = phrase_cfg.get("missing") or (
                        f"No encontré la luz {prep_custom} en tu archivo de dispositivos."
                        if prep_custom
                        else f"No encontré la luz {dev_key} en tu archivo de dispositivos."
                    )
                    return FastPathResult(
                        voz=missing_voz,
                        texto_orbe="Luz no configurada",
                        modulo_izquierdo=None,
                        espera_respuesta=False,
                        action="lighting_device_missing",
                    )
                dev_name = str(devices_map[dev_key].get("name") or dev_key).strip()
                label_lower = dev_name.lower()
                label_title = dev_name[:1].upper() + dev_name[1:] if dev_name else dev_key.capitalize()
                prep_phrase = prep_custom or f"de {label_lower}"
                if is_off:
                    orbe_off = phrase_cfg.get("off") or f"{label_title} apagada"
                    send_magic_home_async(devices_map, [dev_key], CMD_POWER_OFF)
                    return FastPathResult(
                        voz=f"Listo, apagando la luz {prep_phrase}.",
                        texto_orbe=orbe_off,
                    )
                orbe_on = phrase_cfg.get("on") or f"{label_title} encendida"
                send_magic_home_async(devices_map, [dev_key], CMD_POWER_ON)
                return FastPathResult(
                    voz=f"Listo, encendiendo la luz {prep_phrase}.",
                    texto_orbe=orbe_on,
                )

            valid_keys = [k for k in matched_targets if k in devices_map]
            if not valid_keys:
                return FastPathResult(
                    voz="No encontré esas luces en tu archivo de dispositivos.",
                    texto_orbe="Luz no configurada",
                    modulo_izquierdo=None,
                    espera_respuesta=False,
                    action="lighting_device_missing",
                )
            if is_off:
                send_magic_home_async(devices_map, valid_keys, CMD_POWER_OFF)
                return FastPathResult(voz="Listo, apagando las luces indicadas.", texto_orbe="Luces apagadas")
            send_magic_home_async(devices_map, valid_keys, CMD_POWER_ON)
            return FastPathResult(voz="Listo, encendiendo las luces indicadas.", texto_orbe="Luces encendidas")

        # 2.3. Órdenes colectivas de iluminación
        if (is_off and has_collective) or is_off_plural:
            if not devices_map:
                return self._build_no_lighting_devices_result()
            send_magic_home_async(devices_map, list(devices_map.keys()), CMD_POWER_OFF)
            return FastPathResult(voz="Listo, apagando todas las luces de la habitación.", texto_orbe="Luces apagadas")

        if (is_on and has_collective) or is_on_plural:
            if not devices_map:
                return self._build_no_lighting_devices_result()
            send_magic_home_async(devices_map, list(devices_map.keys()), CMD_POWER_ON)
            return FastPathResult(voz="Listo, encendiendo las luces de la habitación.", texto_orbe="Luces encendidas")

        return None

    def _evaluate_lighting(
        self,
        clean: str,
        snap: Optional[FastPathCompiledConfig] = None,
    ) -> Optional[FastPathResult]:
        if snap is None:
            snap = self.config_manager.get_snapshot()
        if _CONVERSATIONAL_GUARD_RE.search(clean):
            return None
        scene_res = self._evaluate_lighting_scenes(clean, snap=snap)
        if scene_res:
            return scene_res
        return self._evaluate_lighting_power(clean, snap=snap)

    def _build_app_launch_result(
        self,
        canonical: str,
        snap: FastPathCompiledConfig,
    ) -> FastPathResult:
        voz = snap.voice_phrases.get(canonical, f"Listo, abriendo {canonical} para ti.")
        cached_path: Optional[str] = None
        custom_entry = snap.custom_apps.get(canonical)
        if isinstance(custom_entry, dict):
            custom_voz = str(custom_entry.get("voice_phrase", "") or "").strip()
            if custom_voz:
                voz = custom_voz
            cached_path = self.audio_cache.resolve_valid_audio_path(custom_entry.get("cached_audio"))
        return FastPathResult(
            voz=voz,
            texto_orbe=f"Abriendo {canonical}",
            cached_audio_path=cached_path,
        )

    def _evaluate_app_launch(
        self,
        clean: str,
        require_verb: bool = False,
        snap: Optional[FastPathCompiledConfig] = None,
    ) -> Optional[FastPathResult]:
        if snap is None:
            snap = self.config_manager.get_snapshot()
        stripped = _strip_edge_fillers(clean)
        if not stripped:
            return None

        homophones = snap.homophones

        # 3.1. Coincidencia directa si la frase entera es el nombre o alias de una app
        if not require_verb and stripped in homophones:
            canonical = homophones[stripped]
            target = self.app_indexer.find_target_for_canonical(canonical, config_snapshot=snap)
            if target:
                self.app_indexer.launch_app(target)
                return self._build_app_launch_result(canonical, snap)

        # 3.2. Patrón verbal flexible de lanzamiento
        m = _APP_LAUNCH_RE.match(stripped)
        if not m:
            return None

        verb = m.group(1).strip()
        app_query = _strip_edge_fillers(m.group(2).strip())

        # Guarda estricta (RF-12): nunca evaluar artículos sueltos, 'modo' ni muletillas en difflib
        if not app_query or app_query in INVALID_APP_QUERIES:
            return None
        if verb in _PON_VERBS and (app_query == "modo" or app_query.startswith("modo ")):
            return None

        # Capa 1: Diccionario canónico de homófonos y alias STT
        if app_query in homophones:
            canonical = homophones[app_query]
            target = self.app_indexer.find_target_for_canonical(canonical, config_snapshot=snap)
            if target:
                self.app_indexer.launch_app(target)
                return self._build_app_launch_result(canonical, snap)

        # Capa 2: Búsqueda difusa ligera (difflib >= 0.82)
        # 2a. Comparar contra homófonos canónicos conocidos
        best_homophone: Optional[str] = None
        best_homophone_ratio: float = 0.0
        for h_key in homophones.keys():
            ratio = difflib.SequenceMatcher(None, app_query, h_key).ratio()
            if ratio > best_homophone_ratio:
                best_homophone_ratio = ratio
                best_homophone = h_key

        if best_homophone_ratio >= 0.82 and best_homophone:
            canonical = homophones[best_homophone]
            target = self.app_indexer.find_target_for_canonical(canonical, config_snapshot=snap)
            if target:
                self.app_indexer.launch_app(target)
                return self._build_app_launch_result(canonical, snap)

        # 2b. Comparar contra accesos directos indexados del Menú Inicio
        shortcuts = self.app_indexer.get_shortcuts()
        best_match_name: Optional[str] = None
        best_match_ratio: float = 0.0

        for s_name in shortcuts.keys():
            ratio = difflib.SequenceMatcher(None, app_query, s_name).ratio()
            if ratio > best_match_ratio:
                best_match_ratio = ratio
                best_match_name = s_name

        if best_match_ratio >= 0.82 and best_match_name:
            target_path = shortcuts[best_match_name]
            self.app_indexer.launch_app(target_path)
            display_title = os.path.splitext(os.path.basename(target_path))[0]
            voz = snap.voice_phrases.get(display_title, f"Listo, abriendo {display_title} para ti.")
            return FastPathResult(voz=voz, texto_orbe=f"Abriendo {display_title}")

        # Capa 3: Fallback transparente a Deep Brain si ratio < 0.82
        return None

    def _evaluate_truncated_command(
        self,
        clean: str,
        snap: Optional[FastPathCompiledConfig] = None,
    ) -> Optional[FastPathResult]:
        """Detecta determinísticamente (< 0.5 ms CPU) las familias de órdenes mecánicas truncadas."""
        if not clean or "silencio" in clean:
            return None
        if snap is None:
            snap = self.config_manager.get_snapshot()

        core_phrase = _strip_edge_fillers(clean)
        if not core_phrase:
            return None

        suffix = self._get_name_suffix()
        apps_enabled = snap.enabled_modules.get("apps", True)
        lighting_enabled = snap.enabled_modules.get("lighting", True)
        display_enabled = snap.enabled_modules.get("display", True)

        if apps_enabled and _TRUNCATED_APP_RE.match(core_phrase):
            return FastPathResult(
                voz=f"¿Qué aplicación quieres que abra{suffix}?",
                texto_orbe="¿Qué app abro?",
                modulo_izquierdo=None,
                espera_respuesta=True,
                action="clarify_app",
            )

        if lighting_enabled and _TRUNCATED_SCENE_RE.match(core_phrase):
            return FastPathResult(
                voz=f"¿Qué modo de luz quieres poner{suffix}?",
                texto_orbe="¿Qué modo pongo?",
                modulo_izquierdo=None,
                espera_respuesta=True,
                action="clarify_scene",
            )

        if lighting_enabled and _TRUNCATED_POWER_ON_RE.match(core_phrase):
            return FastPathResult(
                voz=f"¿Qué luz quieres que encienda{suffix}?",
                texto_orbe="¿Qué enciendo?",
                modulo_izquierdo=None,
                espera_respuesta=True,
                action="clarify_power_on",
            )

        if (lighting_enabled or display_enabled) and _TRUNCATED_POWER_OFF_RE.match(core_phrase):
            return FastPathResult(
                voz=f"¿Qué quieres que apague{suffix}?",
                texto_orbe="¿Qué apago?",
                modulo_izquierdo=None,
                espera_respuesta=True,
                action="clarify_power_off",
            )

        if (apps_enabled or lighting_enabled) and _TRUNCATED_AMBIGUOUS_PON_RE.match(core_phrase):
            return FastPathResult(
                voz=f"¿Qué modo o aplicación quieres que ponga{suffix}?",
                texto_orbe="¿Qué modo o app?",
                modulo_izquierdo=None,
                espera_respuesta=True,
                action="clarify_ambiguous_pon",
            )

        return None

    def is_clarification_cancellation(self, reply_text: str) -> bool:
        """Determina si la respuesta cancela explícitamente una aclaración pendiente."""
        clean = normalize_text(reply_text)
        if not clean:
            return False
        stripped = _strip_courtesies_only(clean)
        if stripped.startswith("mejor "):
            stripped = stripped[6:].strip()
        cancel_candidates = [stripped]
        without_trailing_akai = _TRAILING_AKAI_VOCATIVE_RE.sub("", stripped).strip()
        if without_trailing_akai and without_trailing_akai != stripped:
            cancel_candidates.append(_strip_courtesies_only(without_trailing_akai))
        for cand in cancel_candidates:
            if cand in CLARIFICATION_CANCEL_PHRASES:
                return True
            if cand.startswith("no mejor "):
                tail = cand[9:].strip()
                if tail in CLARIFICATION_CANCEL_PHRASES:
                    return True
        return False

    def build_cancellation_result(self) -> FastPathResult:
        """Construye la confirmación cálida local ante cancelación de aclaración."""
        return FastPathResult(
            voz="De acuerdo, cancelado.",
            texto_orbe="Cancelado",
            modulo_izquierdo=None,
            espera_respuesta=False,
            action="clarification_cancelled",
        )

    def _build_aborted_clarification_result(self) -> FastPathResult:
        suffix = self._get_name_suffix()
        return FastPathResult(
            voz=f"No alcancé a captar qué necesitabas{suffix}. Dime de nuevo cuando quieras.",
            texto_orbe="Orden incompleta",
            modulo_izquierdo=None,
            espera_respuesta=False,
            action="clarification_aborted",
        )

    @staticmethod
    def _is_independent_topic_change(candidate: str, raw_reply: str) -> bool:
        if "?" in (raw_reply or ""):
            return True
        if not candidate:
            return False
        if _TOPIC_INTERROGATIVE_START_RE.match(candidate):
            return True
        if _TOPIC_REQUEST_VERB_START_RE.match(candidate):
            return True
        if _TOPIC_CLAUSE_RE.search(candidate):
            return True
        return False

    def _resolve_scene_from_reply(
        self,
        target_clean: str,
        snap: Optional[FastPathCompiledConfig] = None,
    ) -> Optional[FastPathResult]:
        if snap is None:
            snap = self.config_manager.get_snapshot()
        probes: List[str] = []
        if target_clean.startswith("el modo "):
            probes.append(f"pon {target_clean}")
        elif target_clean.startswith("modo "):
            probes.append(f"pon el {target_clean}")
        else:
            probes.append(f"pon el modo {target_clean}")
            if target_clean.startswith(("el ", "la ")):
                stripped_art = target_clean.split(" ", 1)[1].strip()
                if stripped_art:
                    probes.append(f"pon el modo {stripped_art}")
        probes.append(target_clean)

        for probe in probes:
            res = self._evaluate_lighting_scenes(probe, snap=snap)
            if res:
                return res
        return None

    def resolve_clarification(
        self,
        pending_intent: str,
        reply_text: str,
    ) -> Tuple[Optional[FastPathResult], Optional[str]]:
        """
        Resuelve el segundo turno tras una re-pregunta mecánica aplicando estrictamente
        la jerarquía: Cancelación -> Orden autónoma/Cambio de tema -> Guarda anti-bucle ->
        Evaluación acotada al dominio -> Escalado contextual a Deep Brain.
        """
        self.config_manager.reload_if_changed()
        snap = self.config_manager.get_snapshot()
        clean_reply = normalize_text(reply_text)

        # Paso 1: Cancelación verbal explícita
        if self.is_clarification_cancellation(reply_text):
            return self.build_cancellation_result(), None

        # Paso 2: Orden autónoma completa o cambio de tema conversacional
        candidate = _strip_leading_discourse_prefix(clean_reply)
        if candidate:
            autonomous_probes: List[str] = [candidate]
            modal_stripped = _strip_autonomous_modal_prefix(candidate)
            if modal_stripped and modal_stripped != candidate:
                autonomous_probes.append(modal_stripped)

            for probe in autonomous_probes:
                if snap.enabled_modules.get("routines", True):
                    routine_res = self._evaluate_routines(probe, snap)
                    if routine_res:
                        return routine_res, None

                shutdown_res = self._evaluate_shutdown(probe)
                if shutdown_res:
                    return shutdown_res, None

                quick_res = self._evaluate_quick_queries(probe, snap=snap)
                if quick_res:
                    return quick_res, None

                if snap.enabled_modules.get("display", True):
                    disp_res = evaluate_display_command(
                        probe, lighting_aliases=self._get_lighting_aliases(snap),
                        repo_root=self.repo_root, result_cls=FastPathResult,
                    )
                    if disp_res:
                        return disp_res, None

                if snap.enabled_modules.get("lighting", True) and self._is_autonomous_lighting_command(probe, snap):
                    light_res = self._evaluate_lighting(probe, snap=snap)
                    if light_res:
                        return light_res, None

                if snap.enabled_modules.get("apps", True):
                    app_res = self._evaluate_app_launch(probe, require_verb=True, snap=snap)
                    if app_res:
                        return app_res, None

            # 2b. Cambio de tema conversacional hacia Deep Brain
            if self._is_independent_topic_change(candidate, reply_text):
                return None, reply_text.strip()

        # Paso 3: Guarda anti-bucle (estricto 1 solo reintento; nunca emite clarify_*)
        target_for_check = _strip_discourse_and_courtesies_clean(clean_reply)
        if not target_for_check or target_for_check == "silencio":
            return self._build_aborted_clarification_result(), None

        allow_akai_target = pending_intent in {"clarify_scene", "clarify_ambiguous_pon"}
        if target_for_check in INVALID_APP_QUERIES and not (allow_akai_target and target_for_check == "akai"):
            return self._build_aborted_clarification_result(), None

        if (
            self._evaluate_truncated_command(clean_reply, snap=snap) is not None
            or (candidate and self._evaluate_truncated_command(candidate, snap=snap) is not None)
            or self._evaluate_truncated_command(target_for_check, snap=snap) is not None
        ):
            return self._build_aborted_clarification_result(), None

        # Paso 4: Evaluación acotada al dominio de pending_intent y reconstrucción contextual
        target_clean = target_for_check
        raw_target = _strip_discourse_and_courtesies_preserve_case(reply_text) or target_clean

        if pending_intent == "clarify_app":
            if snap.enabled_modules.get("apps", True):
                res = self._evaluate_app_launch(f"abre {target_clean}", require_verb=False, snap=snap)
                if res:
                    return res, None
            return None, f"abre {raw_target}"

        if pending_intent == "clarify_scene":
            if snap.enabled_modules.get("lighting", True):
                res = self._resolve_scene_from_reply(target_clean, snap=snap)
                if res:
                    return res, None
            raw_lower = raw_target.lower()
            if raw_lower.startswith("el modo "):
                return None, f"pon {raw_target}"
            if raw_lower.startswith("modo "):
                return None, f"pon el {raw_target}"
            return None, f"pon el modo {raw_target}"

        if pending_intent == "clarify_power_on":
            if snap.enabled_modules.get("lighting", True):
                if target_clean in _COLLECTIVE_LIGHT_REPLIES:
                    if not self.device_manager.has_devices():
                        return self._build_no_lighting_devices_result(), None
                    devices_map = self.device_manager.get_devices()
                    send_magic_home_async(devices_map, list(devices_map.keys()), CMD_POWER_ON)
                    return FastPathResult(voz="Listo, encendiendo las luces de la habitación.", texto_orbe="Luces encendidas"), None
                res = self._evaluate_lighting_power(f"enciende {target_clean}", snap=snap)
                if res:
                    return res, None
            return None, f"enciende {raw_target}"

        if pending_intent == "clarify_power_off":
            if target_clean in _SHUTDOWN_TARGET_REPLIES:
                shutdown_res = self._evaluate_shutdown("apaga la computadora")
                if shutdown_res:
                    return shutdown_res, None
            if snap.enabled_modules.get("display", True) and re.search(r"\b(?:pantalla|pantallas|monitor|monitores|display|displays)\b", target_clean):
                disp_res = evaluate_display_command(
                    f"apaga {target_clean}", lighting_aliases=self._get_lighting_aliases(snap),
                    repo_root=self.repo_root, result_cls=FastPathResult,
                )
                if disp_res:
                    return disp_res, None
            if snap.enabled_modules.get("lighting", True):
                if target_clean in _COLLECTIVE_LIGHT_REPLIES:
                    if not self.device_manager.has_devices():
                        return self._build_no_lighting_devices_result(), None
                    devices_map = self.device_manager.get_devices()
                    send_magic_home_async(devices_map, list(devices_map.keys()), CMD_POWER_OFF)
                    return FastPathResult(voz="Listo, apagando todas las luces de la habitación.", texto_orbe="Luces apagadas"), None
                res = self._evaluate_lighting_power(f"apaga {target_clean}", snap=snap)
                if res:
                    return res, None
            return None, f"apaga {raw_target}"

        if pending_intent == "clarify_ambiguous_pon":
            if snap.enabled_modules.get("lighting", True):
                scene_res = self._resolve_scene_from_reply(target_clean, snap=snap)
                if scene_res:
                    return scene_res, None
            if snap.enabled_modules.get("apps", True) and not target_clean.startswith(("modo ", "el modo ")):
                app_res = self._evaluate_app_launch(f"abre {target_clean}", require_verb=False, snap=snap)
                if app_res:
                    return app_res, None
            return None, f"pon {raw_target}"

        return None, raw_target or reply_text.strip()
