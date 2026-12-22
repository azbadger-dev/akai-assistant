"""
Banco Pre-Cacheado de Instant ACKs y Avisos de Dictado en RAM (< 20 ms) — Spec 018 / Spec 026.

Mantiene un catálogo cerrado de 24 audios pre-sintetizados con la voz neuronal oficial de
Catalina (es-CL-CatalinaNeural, xml:lang='es-ES') precargados en memoria RAM
como cadenas Base64 (< 1.0 MB total). Despacha acuses instantáneos y avisos de transición
de dictado continuo a la UI en < 20 ms.
"""

import asyncio
import base64
import logging
import os
import random
import re
import unicodedata
from typing import Dict, List, Optional, Tuple

import edge_tts
import edge_tts.communicate

# Configuración de Logging
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
logs_dir = os.path.join(project_root, "logs")
os.makedirs(logs_dir, exist_ok=True)
log_file = os.path.join(logs_dir, "akai.log")

logger = logging.getLogger("CachedAcks")
if not logger.handlers:
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    formatter = logging.Formatter("[%(asctime)s] [%(name)s] [%(levelname)s] %(message)s")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.setLevel(logging.INFO)

ACKS_DIR = os.path.join(project_root, "assets", "cached_acks")

# Catálogo oficial cerrado de 24 frases (15 ACKs de intención + 9 avisos de dictado continuo)
ACK_INTENT_CATEGORIES: Tuple[str, ...] = ("general", "search", "reasoning")
DICTATION_CUE_CATEGORIES: Tuple[str, ...] = ("dictation_pause", "dictation_resume", "dictation_retry")

ACK_CATALOG: Dict[str, List[str]] = {
    "general": [
        "Comprendido, analizando tu petición.",
        "Entendido, déjame revisar eso.",
        "Enseguida, procesando la solicitud.",
        "De acuerdo, trabajando en ello.",
        "Listo, dame un instante para evaluarlo.",
    ],
    "search": [
        "Buscando los archivos en el equipo.",
        "Rastreando documentos en el disco.",
        "Localizando los elementos solicitados.",
        "Explorando el sistema de archivos.",
        "Consultando las rutas del sistema.",
    ],
    "reasoning": [
        "Iniciando análisis profundo con razonamiento extendido.",
        "Elevando nivel analítico para procesar la instrucción.",
        "Razonando el problema a fondo, dame unos momentos.",
        "Activando modo de análisis exhaustivo.",
        "Estructurando cadena de razonamiento avanzado.",
    ],
    "dictation_pause": [
        "Un segundo, proceso esta parte para que sigas.",
        "Dame un momento, guardo esto y continuamos.",
        "Pausa un instante, proceso este bloque y seguimos.",
    ],
    "dictation_resume": [
        "Listo, continúa.",
        "Listo, sigue.",
        "Te escucho, continúa.",
    ],
    "dictation_retry": [
        "No alcancé a captar esa parte, continúa.",
        "Disculpa, no entendí ese bloque, puedes repetirlo.",
        "Se cortó esa última parte, continúa por favor.",
    ],
}

SEARCH_KEYWORDS = {
    "busca", "buscar", "buscame", "encuentra", "encontrar", "donde esta",
    "archivo", "archivos", "carpeta", "carpetas", "documento", "documentos",
    "pdf", "txt", "docx", "xlsx", "rastrea", "rastrear", "localiza", "localizar", "explora", "explorar"
}

REASONING_KEYWORDS = {
    "razona", "razonamiento", "pensamiento extendido", "analisis profundo",
    "piensa bien", "analiza a fondo", "deep focus", "modo analitico"
}


def _ensure_edge_tts_patched() -> None:
    """Asegura que mkssml fuerce xml:lang='es-ES' para entonación nativa en español."""
    try:
        def _patched_mkssml(tc: edge_tts.communicate.TTSConfig, escaped_text) -> str:
            raw_text = escaped_text.decode("utf-8") if isinstance(escaped_text, bytes) else escaped_text
            return (
                f"<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='es-ES'>"
                f"<voice name='{tc.voice}'>"
                f"<prosody pitch='{tc.pitch}' rate='{tc.rate}' volume='{tc.volume}'>"
                f"{raw_text}"
                "</prosody>"
                "</voice>"
                "</speak>"
            )

        edge_tts.communicate.mkssml = _patched_mkssml
    except Exception as e:
        logger.warning(f"[CachedAcks] No se pudo parchar mkssml: {e}")


async def _synthesize_ack_file(text: str, output_path: str) -> bool:
    """Sintetiza una frase con Catalina y la guarda en disco como archivo MP3."""
    _ensure_edge_tts_patched()
    voice = "es-CL-CatalinaNeural"
    try:
        communicate = edge_tts.Communicate(
            text,
            voice=voice,
            pitch="+0Hz",
            rate="+5%",
            volume="+0%",
            connect_timeout=8,
            receive_timeout=15,
        )
        buffer = bytearray()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                buffer.extend(chunk["data"])

        if len(buffer) > 0:
            with open(output_path, "wb") as f:
                f.write(buffer)
            return True
    except Exception as e:
        logger.error(f"[CachedAcks] Error sintetizando '{text}': {e}")
    return False


class CachedAcksManager:
    """Gestor de banco de acuses y avisos de dictado precargados en memoria RAM."""

    def __init__(self, acks_dir: str = ACKS_DIR):
        self.acks_dir = acks_dir
        os.makedirs(self.acks_dir, exist_ok=True)
        # Diccionario en RAM: {categoria: [(texto, b64_audio), ...]}
        self._ram_bank: Dict[str, List[Tuple[str, str]]] = {cat: [] for cat in ACK_CATALOG}
        self._expected_total: int = sum(len(phrases) for phrases in ACK_CATALOG.values())
        self._is_loaded = False

    def get_file_path(self, category: str, index: int) -> str:
        return os.path.join(self.acks_dir, f"{category}_{index}.mp3")

    async def ensure_catalog_synthesized(self) -> None:
        """Verifica la existencia de los archivos del catálogo en disco y sintetiza los faltantes."""
        for cat, phrases in ACK_CATALOG.items():
            for idx, phrase in enumerate(phrases):
                file_path = self.get_file_path(cat, idx)
                if not os.path.exists(file_path) or os.path.getsize(file_path) < 100:
                    logger.info(f"[CachedAcks] Pre-sintetizando '{phrase}' -> {os.path.basename(file_path)}")
                    success = await _synthesize_ack_file(phrase, file_path)
                    if not success:
                        logger.error(f"[CachedAcks] Fallo al sintetizar {file_path}")

    def load_to_ram(self) -> None:
        """Carga los archivos MP3 del catálogo en memoria RAM como cadenas Base64 (< 5 ms)."""
        total_bytes = 0
        loaded_count = 0
        expected_total = sum(len(phrases) for phrases in ACK_CATALOG.values())
        self._expected_total = expected_total

        for cat, phrases in ACK_CATALOG.items():
            self._ram_bank[cat] = []
            for idx, phrase in enumerate(phrases):
                file_path = self.get_file_path(cat, idx)
                if os.path.exists(file_path) and os.path.getsize(file_path) > 100:
                    try:
                        with open(file_path, "rb") as f:
                            raw_bytes = f.read()
                        total_bytes += len(raw_bytes)
                        b64_str = base64.b64encode(raw_bytes).decode("ascii")
                        self._ram_bank[cat].append((phrase, b64_str))
                        loaded_count += 1
                    except Exception as e:
                        logger.warning(f"[CachedAcks] Error cargando {file_path} a RAM: {e}")

        self._is_loaded = (loaded_count == expected_total)
        logger.info(
            f"[CachedAcks] Precargados {loaded_count}/{expected_total} acuses en RAM "
            f"({total_bytes / 1024:.1f} KB reales, huella < 1.0 MB)."
        )

    def select_ack(self, text: str, is_reasoning_high: bool = False) -> Tuple[str, str]:
        """
        Selecciona reactivamente en < 0.1 ms un acuse en RAM según la intención.
        Solo elige entre las categorías de intención ('general', 'search', 'reasoning').
        Retorna (texto_acuse, b64_audio).
        """
        # Clasificador léxico de intención (< 0.05 ms)
        norm_text = unicodedata.normalize("NFKD", text).encode("ASCII", "ignore").decode("utf-8").lower()

        if is_reasoning_high or any(k in norm_text for k in REASONING_KEYWORDS):
            category = "reasoning"
        elif any(k in norm_text for k in SEARCH_KEYWORDS):
            category = "search"
        else:
            category = "general"

        if category not in ACK_INTENT_CATEGORIES:
            category = "general"

        available = self._ram_bank.get(category, [])
        if not available:
            # Fallback estricto a categoría general
            available = self._ram_bank.get("general", [])

        if available:
            return random.choice(available)

        # Si aún no se hubiese cargado o estuviese vacío
        fallback_phrase = ACK_CATALOG[category][0]
        return fallback_phrase, ""

    def select_dictation_cue(self, cue_type: str) -> Tuple[str, str]:
        """
        Selecciona en < 0.1 ms un aviso vocal de dictado continuo en RAM.
        Categorías soportadas: 'dictation_pause', 'dictation_resume', 'dictation_retry'.
        Retorna (texto_aviso, b64_audio) o (fallback_phrase, '') si aún no está en disco.
        """
        category = cue_type if cue_type in DICTATION_CUE_CATEGORIES else "dictation_pause"
        available = self._ram_bank.get(category, [])
        if available:
            return random.choice(available)

        fallback_phrase = ACK_CATALOG[category][0]
        return fallback_phrase, ""
