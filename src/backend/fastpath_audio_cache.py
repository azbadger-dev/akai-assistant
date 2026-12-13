"""
Gestor Determinista de Caché MP3 para Fast-Path y Rutinas (Spec 032).

Módulo puro (0 imports de UI/PyWebView/Mutex Win32):
- Pre-sintetiza audios de confirmación en `assets/cached_fastpath/` con `edge_tts`
  (`es-CL-CatalinaNeural` -> fallback `es-MX-DaliaNeural`, `xml:lang='es-ES'`).
- Escritura atómica (`.tmp` + `os.replace`) y validación estricta anti path-traversal.
- Política de cuota LRU estricta (`MAX_CACHE_FILES = 50`, `MAX_CACHE_BYTES = 10 MB`).
- Actualización de uso (`touch_cached_audio`) y fallback silencioso (`None`) ante fallos de red/timeout.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import logging
import os
import re
import threading
from typing import List, Optional, Tuple
import unicodedata

import edge_tts
import edge_tts.communicate

from fastpath_config import is_safe_cache_filename


_DEFAULT_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_PATCH_LOCK = threading.Lock()
_CACHE_LOCK = threading.Lock()
_LOGGER = logging.getLogger("FastPathAudioCache")

MAX_CACHE_FILES: int = 50
MAX_CACHE_BYTES: int = 10 * 1024 * 1024  # 10 MB
MIN_VALID_AUDIO_BYTES: int = 100
VOICE_CASCADE: Tuple[str, ...] = ("es-CL-CatalinaNeural", "es-MX-DaliaNeural")


def _ensure_edge_tts_patched() -> None:
    """Asegura que mkssml fuerce `xml:lang='es-ES'` para entonación nativa en español."""
    with _PATCH_LOCK:
        try:
            current_fn = getattr(edge_tts.communicate, "mkssml", None)
            if getattr(current_fn, "_akai_es_es_patched", False):
                return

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

            setattr(_patched_mkssml, "_akai_es_es_patched", True)
            edge_tts.communicate.mkssml = _patched_mkssml
        except Exception as exc:
            _LOGGER.warning(f"[FastPathAudioCache] No se pudo parchar mkssml: {exc}")


def build_cache_filename(prefix: str, key: str) -> str:
    """Construye un nombre de archivo `.mp3` seguro y determinista a partir de prefijo y clave."""
    clean_prefix = re.sub(r"[^a-z0-9_]+", "", (prefix or "fp").lower()) or "fp"
    norm_key = unicodedata.normalize("NFKD", str(key or "")).encode("ASCII", "ignore").decode("utf-8").lower()
    slug = re.sub(r"[^a-z0-9]+", "_", norm_key).strip("_") or "entry"
    return f"{clean_prefix}_{slug[:80]}.mp3"


class FastPathAudioCache:
    """Administra archivos MP3 pre-sintetizados en `assets/cached_fastpath/` con cuota LRU."""

    def __init__(
        self,
        cache_dir: Optional[str] = None,
        repo_root: Optional[str] = None,
        max_files: int = MAX_CACHE_FILES,
        max_bytes: int = MAX_CACHE_BYTES,
    ):
        resolved_root = os.path.abspath(repo_root) if repo_root else _DEFAULT_REPO_ROOT
        if cache_dir:
            self.cache_dir = os.path.abspath(cache_dir)
        else:
            self.cache_dir = os.path.join(resolved_root, "assets", "cached_fastpath")
        self.max_files = max(1, int(max_files))
        self.max_bytes = max(1024, int(max_bytes))

    def _safe_join(self, filename: Optional[str]) -> Optional[str]:
        if not is_safe_cache_filename(filename):
            return None
        assert filename is not None
        base_dir = os.path.abspath(self.cache_dir)
        candidate = os.path.abspath(os.path.join(base_dir, filename))
        try:
            if os.path.commonpath([base_dir, candidate]) != base_dir:
                return None
        except ValueError:
            return None
        if candidate == base_dir:
            return None
        return candidate

    def resolve_valid_audio_path(self, cached_audio: Optional[str]) -> Optional[str]:
        """Retorna la ruta absoluta si `cached_audio` es seguro, existe y supera `MIN_VALID_AUDIO_BYTES`."""
        target = self._safe_join(cached_audio)
        if not target:
            return None
        try:
            if os.path.isfile(target) and os.path.getsize(target) > MIN_VALID_AUDIO_BYTES:
                return target
        except OSError:
            return None
        return None

    def touch_cached_audio(self, filename_or_path: Optional[str]) -> None:
        """Actualiza `mtime` del archivo cacheado para mantener orden LRU."""
        if not filename_or_path:
            return
        fname = os.path.basename(filename_or_path) if os.path.isabs(filename_or_path) else filename_or_path
        target = self._safe_join(fname)
        if not target or not os.path.isfile(target):
            return
        try:
            os.utime(target, None)
        except OSError:
            pass

    def remove_cached_audio(self, filename: Optional[str]) -> bool:
        """Elimina un archivo `.mp3` dentro de `cache_dir` bloqueando path traversal."""
        target = self._safe_join(filename)
        if not target:
            return False
        with _CACHE_LOCK:
            if os.path.isfile(target):
                try:
                    os.remove(target)
                    return True
                except OSError:
                    return False
        return False

    def enforce_lru_quota(self) -> List[str]:
        """Evicta los archivos `.mp3` menos usados recientemente si exceden `max_files` o `max_bytes`."""
        removed: List[str] = []
        if not os.path.isdir(self.cache_dir):
            return removed

        with _CACHE_LOCK:
            entries: List[Tuple[int, int, str, str]] = []
            total_bytes = 0
            try:
                for fname in os.listdir(self.cache_dir):
                    if not fname.lower().endswith(".mp3"):
                        continue
                    fpath = os.path.join(self.cache_dir, fname)
                    if not os.path.isfile(fpath):
                        continue
                    try:
                        st = os.stat(fpath)
                        entries.append((st.st_mtime_ns, st.st_size, fname, fpath))
                        total_bytes += st.st_size
                    except OSError:
                        continue
            except OSError:
                return removed

            # Ordenar del más antiguo (menor mtime_ns) al más reciente
            entries.sort(key=lambda item: (item[0], item[2]))

            idx = 0
            remaining_files = len(entries)
            while idx < len(entries) and (remaining_files > self.max_files or total_bytes > self.max_bytes):
                _, fsize, fname, fpath = entries[idx]
                idx += 1
                try:
                    os.remove(fpath)
                    removed.append(fname)
                    remaining_files -= 1
                    total_bytes -= fsize
                except OSError:
                    pass

        return removed

    async def _synthesize_bytes(self, phrase: str, voice: str, timeout_s: float) -> bytes:
        _ensure_edge_tts_patched()
        communicate = edge_tts.Communicate(
            phrase,
            voice=voice,
            pitch="+0Hz",
            rate="+0%",
            volume="+0%",
            connect_timeout=max(2, min(8, int(timeout_s))),
            receive_timeout=max(3, int(timeout_s)),
        )
        buffer = bytearray()

        async def _collect() -> bytes:
            async for chunk in communicate.stream():
                if chunk.get("type") == "audio":
                    buffer.extend(chunk.get("data", b""))
            return bytes(buffer)

        return await asyncio.wait_for(_collect(), timeout=timeout_s)

    async def synthesize_and_cache_async(
        self,
        phrase: str,
        target_filename: str,
        timeout_s: float = 12.0,
    ) -> Optional[str]:
        """Pre-sintetiza `phrase` en `target_filename` de forma atómica; retorna nombre o `None` en fallo."""
        clean_phrase = (phrase or "").strip()
        target_path = self._safe_join(target_filename)
        if not clean_phrase or not target_path:
            return None

        os.makedirs(self.cache_dir, exist_ok=True)
        audio_bytes = b""

        for voice in VOICE_CASCADE:
            try:
                audio_bytes = await self._synthesize_bytes(clean_phrase, voice, timeout_s=timeout_s)
                if len(audio_bytes) > MIN_VALID_AUDIO_BYTES:
                    break
            except Exception as exc:
                _LOGGER.warning(f"[FastPathAudioCache] Fallo TTS con {voice}: {exc}")
                audio_bytes = b""

        if len(audio_bytes) <= MIN_VALID_AUDIO_BYTES:
            return None

        tmp_path = f"{target_path}.{os.getpid()}.{threading.get_ident()}.tmp"
        replaced = False
        try:
            with _CACHE_LOCK:
                with open(tmp_path, "wb") as f:
                    f.write(audio_bytes)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp_path, target_path)
                replaced = True
        except Exception as exc:
            _LOGGER.warning(f"[FastPathAudioCache] Error escribiendo caché MP3 '{target_filename}': {exc}")
            return None
        finally:
            if not replaced and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

        self.touch_cached_audio(target_filename)
        self.enforce_lru_quota()
        return target_filename

    def synthesize_and_cache(
        self,
        phrase: str,
        target_filename: str,
        timeout_s: float = 12.0,
    ) -> Optional[str]:
        """Wrapper síncrono seguro (detecta event loop activo y evita bloqueos)."""
        try:
            asyncio.get_running_loop()
            in_running_loop = True
        except RuntimeError:
            in_running_loop = False

        if not in_running_loop:
            try:
                return asyncio.run(
                    self.synthesize_and_cache_async(phrase, target_filename, timeout_s=timeout_s)
                )
            except Exception as exc:
                _LOGGER.warning(f"[FastPathAudioCache] Error en synthesize_and_cache: {exc}")
                return None

        def _runner() -> Optional[str]:
            return asyncio.run(
                self.synthesize_and_cache_async(phrase, target_filename, timeout_s=timeout_s)
            )

        with ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(_runner)
            try:
                return fut.result(timeout=timeout_s + 2.0)
            except Exception as exc:
                _LOGGER.warning(f"[FastPathAudioCache] Timeout/error en hilo TTS: {exc}")
                return None
