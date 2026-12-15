import os
import sys
import ctypes
from ctypes import wintypes
import uuid
import threading
import logging
from typing import Any, Dict, List, Optional, Set, Tuple
import pyaudio
import numpy as np
import speech_recognition as sr
from openwakeword.model import Model

logger = logging.getLogger("AudioEngine")

_E_CAPTURE = 1
_DEVICE_STATE_ACTIVE = 1
_CLSCTX_ALL = 23
_AUDIO_SESSION_STATE_ACTIVE = 1
_COINIT_MULTITHREADED = 0
_RPC_E_CHANGED_MODE = -2147417850
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class _COM_GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def from_uuid(cls, uuid_str: str) -> "_COM_GUID":
        parsed = uuid.UUID(uuid_str)
        return cls(
            parsed.time_low,
            parsed.time_mid,
            parsed.time_hi_version,
            (ctypes.c_ubyte * 8)(*parsed.bytes[8:]),
        )


if sys.platform == "win32":
    _CLSID_MM_DEVICE_ENUMERATOR = _COM_GUID.from_uuid("BCDE0395-E52F-467C-8E3D-C4579291692E")
    _IID_IMM_DEVICE_ENUMERATOR = _COM_GUID.from_uuid("A95664D2-9614-4F35-A746-DE8DB63617E6")
    _IID_IAUDIO_SESSION_MANAGER2 = _COM_GUID.from_uuid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F")
    _IID_IAUDIO_SESSION_CONTROL2 = _COM_GUID.from_uuid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D")
else:
    _CLSID_MM_DEVICE_ENUMERATOR = None
    _IID_IMM_DEVICE_ENUMERATOR = None
    _IID_IAUDIO_SESSION_MANAGER2 = None
    _IID_IAUDIO_SESSION_CONTROL2 = None


def _com_vtable_call(ptr: ctypes.c_void_p, index: int, restype: Any, *argtypes: Any):
    vtable = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    fn_type = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)
    return fn_type(vtable[index])


def _com_release(ptr: Optional[ctypes.c_void_p]) -> None:
    if ptr and getattr(ptr, "value", None):
        try:
            _com_vtable_call(ptr, 2, wintypes.ULONG)(ptr)
        except Exception:
            pass


def _get_process_image_path(pid: int) -> str:
    if pid <= 0 or sys.platform != "win32":
        return ""
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, wintypes.DWORD(pid))
    if not handle:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(512)
        size = wintypes.DWORD(512)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return buf.value
        return ""
    except Exception:
        return ""
    finally:
        try:
            kernel32.CloseHandle(handle)
        except Exception:
            pass


def _extract_friendly_app_name(raw_name: str) -> str:
    """Extrae un nombre legible de aplicación desde una ruta ejecutable o identificador de sesión."""
    if not isinstance(raw_name, str):
        return ""
    cleaned = raw_name.strip()
    if not cleaned:
        return ""
    if "#" in cleaned:
        parts = [p for p in cleaned.split("#") if p]
        base = parts[-1] if parts else cleaned
    else:
        base = cleaned
    if "/" in base or "\\" in base:
        base = os.path.basename(base.rstrip("\\/"))
    if base.lower().endswith(".exe"):
        base = base[:-4]
    return base or cleaned


def detect_external_mic_in_use(
    exclusions: Optional[List[str]] = None,
    self_pids: Optional[Set[int]] = None,
) -> Tuple[bool, str]:
    """
    Inspecciona en tiempo real los endpoints de captura activos mediante Windows Core Audio API
    (IMMDeviceEnumerator -> IAudioSessionManager2 -> IAudioSessionControl2) sin dependencias externas.
    Detecta cualquier sesión externa con AudioSessionStateActive (1) excluyendo el PID de Akai.
    """
    if sys.platform != "win32":
        return False, ""

    excluded_pids: Set[int] = {os.getpid()} if self_pids is None else {int(p) for p in self_pids if isinstance(p, int)}

    norm_exclusions: Set[str] = set()
    norm_exclusion_paths: Set[str] = set()
    if exclusions:
        for item in exclusions:
            if isinstance(item, str):
                cleaned = item.strip()
                if cleaned:
                    norm_exclusions.add(cleaned.lower())
                    if "\\" in cleaned or "/" in cleaned:
                        norm_exclusion_paths.add(os.path.normcase(os.path.normpath(cleaned)))

    def _is_excluded(raw_name: str, friendly_name: str, normalized_path: str = "") -> bool:
        if not norm_exclusions and not norm_exclusion_paths:
            return False
        if friendly_name and friendly_name.lower() in norm_exclusions:
            return True
        if raw_name and raw_name.strip().lower() in norm_exclusions:
            return True
        if normalized_path:
            if normalized_path in norm_exclusion_paths:
                return True
            base = os.path.basename(normalized_path).lower()
            if base in norm_exclusions or (base.endswith(".exe") and base[:-4] in norm_exclusions):
                return True
        return False

    ole32 = ctypes.windll.ole32
    coinit_hr = ole32.CoInitializeEx(None, _COINIT_MULTITHREADED)
    should_uninit = coinit_hr in (0, 1)
    if coinit_hr not in (0, 1, _RPC_E_CHANGED_MODE):
        return False, ""

    p_enum = ctypes.c_void_p()
    p_col = ctypes.c_void_p()
    try:
        hr = ole32.CoCreateInstance(
            ctypes.byref(_CLSID_MM_DEVICE_ENUMERATOR),
            None,
            1,
            ctypes.byref(_IID_IMM_DEVICE_ENUMERATOR),
            ctypes.byref(p_enum),
        )
        if hr != 0 or not p_enum.value:
            return False, ""

        hr = _com_vtable_call(
            p_enum,
            3,
            ctypes.HRESULT,
            ctypes.c_int,
            wintypes.DWORD,
            ctypes.POINTER(ctypes.c_void_p),
        )(p_enum, _E_CAPTURE, _DEVICE_STATE_ACTIVE, ctypes.byref(p_col))
        if hr != 0 or not p_col.value:
            return False, ""

        dev_count = wintypes.UINT(0)
        hr = _com_vtable_call(p_col, 3, ctypes.HRESULT, ctypes.POINTER(wintypes.UINT))(
            p_col, ctypes.byref(dev_count)
        )
        if hr != 0:
            return False, ""

        for dev_idx in range(dev_count.value):
            p_dev = ctypes.c_void_p()
            p_mgr = ctypes.c_void_p()
            p_se = ctypes.c_void_p()
            try:
                hr = _com_vtable_call(
                    p_col, 4, ctypes.HRESULT, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p)
                )(p_col, dev_idx, ctypes.byref(p_dev))
                if hr != 0 or not p_dev.value:
                    continue

                hr = _com_vtable_call(
                    p_dev,
                    3,
                    ctypes.HRESULT,
                    ctypes.POINTER(_COM_GUID),
                    wintypes.DWORD,
                    ctypes.c_void_p,
                    ctypes.POINTER(ctypes.c_void_p),
                )(p_dev, ctypes.byref(_IID_IAUDIO_SESSION_MANAGER2), _CLSCTX_ALL, None, ctypes.byref(p_mgr))
                if hr != 0 or not p_mgr.value:
                    continue

                hr = _com_vtable_call(
                    p_mgr, 5, ctypes.HRESULT, ctypes.POINTER(ctypes.c_void_p)
                )(p_mgr, ctypes.byref(p_se))
                if hr != 0 or not p_se.value:
                    continue

                sess_count = ctypes.c_int(0)
                hr = _com_vtable_call(p_se, 3, ctypes.HRESULT, ctypes.POINTER(ctypes.c_int))(
                    p_se, ctypes.byref(sess_count)
                )
                if hr != 0:
                    continue

                for sess_idx in range(sess_count.value):
                    p_sc = ctypes.c_void_p()
                    p_sc2 = ctypes.c_void_p()
                    try:
                        hr = _com_vtable_call(
                            p_se, 4, ctypes.HRESULT, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)
                        )(p_se, sess_idx, ctypes.byref(p_sc))
                        if hr != 0 or not p_sc.value:
                            continue

                        state = ctypes.c_int(-1)
                        hr = _com_vtable_call(p_sc, 3, ctypes.HRESULT, ctypes.POINTER(ctypes.c_int))(
                            p_sc, ctypes.byref(state)
                        )
                        if hr != 0 or state.value != _AUDIO_SESSION_STATE_ACTIVE:
                            continue

                        hr = _com_vtable_call(
                            p_sc,
                            0,
                            ctypes.HRESULT,
                            ctypes.POINTER(_COM_GUID),
                            ctypes.POINTER(ctypes.c_void_p),
                        )(p_sc, ctypes.byref(_IID_IAUDIO_SESSION_CONTROL2), ctypes.byref(p_sc2))
                        if hr != 0 or not p_sc2.value:
                            continue

                        pid = wintypes.DWORD(0)
                        hr = _com_vtable_call(p_sc2, 14, ctypes.HRESULT, ctypes.POINTER(wintypes.DWORD))(
                            p_sc2, ctypes.byref(pid)
                        )
                        if hr != 0 or pid.value <= 0 or pid.value in excluded_pids:
                            continue

                        is_sys = _com_vtable_call(p_sc2, 15, ctypes.HRESULT)(p_sc2)
                        if is_sys == 0:  # S_OK -> sesión de sonidos del sistema
                            continue

                        img_path = _get_process_image_path(int(pid.value))
                        norm_path = os.path.normcase(os.path.normpath(img_path)) if img_path else ""
                        friendly = _extract_friendly_app_name(img_path)

                        if not friendly:
                            disp_ptr = ctypes.c_wchar_p()
                            try:
                                hr_disp = _com_vtable_call(
                                    p_sc, 4, ctypes.HRESULT, ctypes.POINTER(ctypes.c_wchar_p)
                                )(p_sc, ctypes.byref(disp_ptr))
                                if hr_disp == 0 and disp_ptr.value:
                                    friendly = _extract_friendly_app_name(disp_ptr.value)
                            finally:
                                if getattr(disp_ptr, "value", None):
                                    ole32.CoTaskMemFree(disp_ptr)

                        if not friendly:
                            friendly = f"App (PID {pid.value})"

                        if _is_excluded(img_path or friendly, friendly, norm_path):
                            continue

                        return True, friendly
                    finally:
                        _com_release(p_sc2)
                        _com_release(p_sc)
            finally:
                _com_release(p_se)
                _com_release(p_mgr)
                _com_release(p_dev)
    except Exception:
        return False, ""
    finally:
        _com_release(p_col)
        _com_release(p_enum)
        if should_uninit:
            try:
                ole32.CoUninitialize()
            except Exception:
                pass

    return False, ""


class AudioEngine:
    def __init__(
        self,
        on_wake_word_callback,
        on_command_callback,
        on_timeout_callback=None,
        on_processing_callback=None,
        on_fallback_status=None,
        threshold: float = 0.55,
        max_dictation_segments: int = 15,
        phrase_time_limit: float = 45.0,
        on_dictation_cue_callback=None,
        on_dictation_state_callback=None,
        mic_in_use_lock_enabled: bool = True,
        mic_in_use_lock_exclusions: Optional[List[str]] = None,
        on_mic_lock_change_callback=None,
        mic_poll_interval: float = 1.5,
    ):
        self.on_wake_word = on_wake_word_callback
        self.on_command = on_command_callback
        self.on_timeout = on_timeout_callback
        self.on_processing = on_processing_callback
        self.on_fallback_status = on_fallback_status
        self.on_dictation_cue = on_dictation_cue_callback
        self.on_dictation_state = on_dictation_state_callback
        self.on_mic_lock_change = on_mic_lock_change_callback
        self._is_listening = False
        self._thread = None
        self._mic_monitor_thread = None
        self.threshold = threshold
        self.max_dictation_segments = (
            max_dictation_segments
            if isinstance(max_dictation_segments, int)
            and not isinstance(max_dictation_segments, bool)
            and max_dictation_segments >= 0
            else 15
        )
        self.phrase_time_limit = (
            float(phrase_time_limit)
            if isinstance(phrase_time_limit, (int, float))
            and not isinstance(phrase_time_limit, bool)
            and phrase_time_limit > 1.0
            else 45.0
        )
        self._mic_poll_interval = (
            float(mic_poll_interval)
            if isinstance(mic_poll_interval, (int, float))
            and not isinstance(mic_poll_interval, bool)
            and mic_poll_interval >= 0.2
            else 1.5
        )
        self.is_fallback_mode = False
        self.fallback_reason = ""
        self.active_model_name = "oye_akai"
        self.is_processing_locked = False  # Candado de inmunidad de Wake Word (Spec 018)
        self._abort_listen = threading.Event()
        self._trigger_mic_event = threading.Event()
        self._is_recording = False
        self._active_source = None
        self._mic_lock_state_lock = threading.Lock()
        self._mic_lock_enabled = bool(mic_in_use_lock_enabled)
        self._mic_lock_exclusions = self._sanitize_exclusions(mic_in_use_lock_exclusions)
        self._self_mic_pids: Set[int] = {os.getpid()}
        self.is_mic_in_use_locked = False
        self.mic_lock_app_name = ""
        self._external_mic_in_use = False
        self._external_mic_app = ""
        self._mic_lock_wakeup = threading.Event()
        self._mic_state_wakeup = threading.Event()

    def abort_recording(self):
        """
        Cancela instantáneamente (<10 ms) la captura de micrófono y purga buffers de voz.
        Detiene el stream activo de PyAudio para desbloquear r.listen() al instante.
        """
        self._abort_listen.set()
        self.is_processing_locked = False
        if self._active_source and hasattr(self._active_source, 'stream') and self._active_source.stream:
            try:
                # Detener el stream de audio activo para forzar salida inmediata de r.listen
                if hasattr(self._active_source.stream, 'pyaudio_stream') and self._active_source.stream.pyaudio_stream:
                    self._active_source.stream.pyaudio_stream.stop_stream()
                elif hasattr(self._active_source.stream, 'stop_stream'):
                    self._active_source.stream.stop_stream()
            except Exception:
                pass
        print("[AudioEngine] Captura de micrófono abortada instantáneamente y buffers purgados.")

    def _load_wakeword_model(self):
        models_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "models"))
        custom_model = os.path.join(models_dir, 'oye_akai.onnx')

        if os.path.exists(custom_model) and os.path.getsize(custom_model) > 1024:
            loaded_custom = None
            for attempt in range(2):
                try:
                    print(f"[AudioEngine] Cargando modelo personalizado: {custom_model}")
                    loaded_custom = Model(wakeword_models=[custom_model], inference_framework='onnx')
                    break
                except Exception as e:
                    if attempt == 0:
                        print(f"[AudioEngine] Modelos base de OpenWakeWord ausentes o error inicial ({e}). Descargando modelos base...")
                        try:
                            from openwakeword.utils import download_models
                            download_models(model_names=['alexa'])
                            continue
                        except Exception as dl_err:
                            print(f"[AudioEngine] Advertencia: No se pudieron descargar modelos base ({dl_err}).")
                    print(f"[AudioEngine] Advertencia: Error inicializando oye_akai.onnx ({e}). Activando fallback silencioso...")
                    break
            if loaded_custom is not None:
                self.is_fallback_mode = False
                self.fallback_reason = ""
                self.active_model_name = "oye_akai"
                self.threshold = 0.55
                if self.on_fallback_status:
                    try:
                        self.on_fallback_status(False, "")
                    except Exception:
                        pass
                return loaded_custom

        # Fallback defensivo transparente
        print("[AudioEngine] Modo Fallback: Cargando modelo base predeterminado ('alexa')...")
        from openwakeword.utils import download_models
        download_models()
        model = Model(wakeword_models=['alexa'], inference_framework='onnx')
        self.is_fallback_mode = True
        self.fallback_reason = "Modo Fallback [Alexa] - models/oye_akai.onnx ausente o corrupto"
        self.active_model_name = "alexa"
        self.threshold = 0.82
        if self.on_fallback_status:
            self.on_fallback_status(True, self.fallback_reason)
        return model
        
    @staticmethod
    def _sanitize_exclusions(exclusions: Optional[List[str]]) -> List[str]:
        if not isinstance(exclusions, list):
            return []
        cleaned: List[str] = []
        seen: Set[str] = set()
        for item in exclusions:
            if isinstance(item, str):
                trimmed = item.strip()
                if trimmed and trimmed.lower() not in seen:
                    seen.add(trimmed.lower())
                    cleaned.append(trimmed)
        return cleaned

    def set_mic_in_use_lock_enabled(self, enabled: bool) -> Dict[str, Any]:
        """Activa o desactiva en caliente el candado automático de micrófono."""
        target = bool(enabled)
        with self._mic_lock_state_lock:
            self._mic_lock_enabled = target
            if not target:
                self._external_mic_in_use = False
                self._external_mic_app = ""
        self._mic_lock_wakeup.set()
        self._mic_state_wakeup.set()
        return self.get_mic_lock_state()

    def set_mic_in_use_lock_exclusions(self, exclusions: Optional[List[str]]) -> Dict[str, Any]:
        """Actualiza en caliente la lista de exclusiones del candado de micrófono."""
        cleaned = self._sanitize_exclusions(exclusions)
        with self._mic_lock_state_lock:
            self._mic_lock_exclusions = cleaned
        self._mic_lock_wakeup.set()
        self._mic_state_wakeup.set()
        return self.get_mic_lock_state()

    def get_mic_lock_state(self) -> Dict[str, Any]:
        """Retorna una instantánea thread-safe del estado actual del candado de micrófono."""
        with self._mic_lock_state_lock:
            return {
                "enabled": bool(self._mic_lock_enabled),
                "locked": bool(self.is_mic_in_use_locked),
                "app_name": str(self.mic_lock_app_name or ""),
                "exclusions": list(self._mic_lock_exclusions),
            }

    def _should_pause_wakeword(self) -> bool:
        with self._mic_lock_state_lock:
            enabled = self._mic_lock_enabled
            external_in_use = self._external_mic_in_use
        return bool(
            enabled
            and external_in_use
            and not self.is_processing_locked
            and not self._is_recording
        )

    def _emit_mic_lock_change(self, locked: bool, app_name: str) -> None:
        if not self.on_mic_lock_change:
            return
        try:
            self.on_mic_lock_change(bool(locked), str(app_name or ""))
        except Exception as exc:
            logger.warning(f"[AudioEngine] Error en callback on_mic_lock_change: {exc}")

    def _mic_monitor_loop(self) -> None:
        """Hilo demonio de bajo consumo que monitorea el uso externo del micrófono en Windows."""
        while self._is_listening:
            with self._mic_lock_state_lock:
                enabled = self._mic_lock_enabled
                exclusions = list(self._mic_lock_exclusions)
                self_pids = set(self._self_mic_pids)

            if not enabled:
                changed = False
                with self._mic_lock_state_lock:
                    if self._external_mic_in_use or self._external_mic_app:
                        self._external_mic_in_use = False
                        self._external_mic_app = ""
                        changed = True
                if changed:
                    self._mic_state_wakeup.set()
                self._mic_lock_wakeup.wait(timeout=1.0)
                self._mic_lock_wakeup.clear()
                continue

            in_use, app_name = detect_external_mic_in_use(
                exclusions=exclusions,
                self_pids=self_pids,
            )

            changed = False
            with self._mic_lock_state_lock:
                if self._mic_lock_enabled:
                    target_app = app_name if in_use else ""
                    if in_use != self._external_mic_in_use or target_app != self._external_mic_app:
                        self._external_mic_in_use = in_use
                        self._external_mic_app = target_app
                        changed = True

            if changed:
                self._mic_state_wakeup.set()

            self._mic_lock_wakeup.wait(timeout=self._mic_poll_interval)
            self._mic_lock_wakeup.clear()

    def _open_wakeword_stream(self) -> Tuple[Optional[pyaudio.PyAudio], Any]:
        """Abre PyAudio y el stream de captura de 16kHz exclusivamente desde el hilo de escucha."""
        audio = None
        stream = None
        try:
            audio = pyaudio.PyAudio()
            stream = audio.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=16000,
                input=True,
                frames_per_buffer=1280,
            )
            return audio, stream
        except Exception as exc:
            logger.warning(f"[AudioEngine] Error abriendo stream de Wake Word: {exc}")
            print(f"[AudioEngine] Error abriendo stream de Wake Word: {exc}")
            self._close_wakeword_stream(audio, stream)
            return None, None

    @staticmethod
    def _close_wakeword_stream(audio: Optional[pyaudio.PyAudio], stream: Any) -> Tuple[None, None]:
        """Detiene, cierra el stream y termina PyAudio de forma segura en el mismo hilo."""
        if stream is not None:
            try:
                stream.stop_stream()
            except Exception:
                pass
            try:
                stream.close()
            except Exception:
                pass
        if audio is not None:
            try:
                audio.terminate()
            except Exception:
                pass
        return None, None

    def start(self):
        self._is_listening = True
        self._mic_lock_wakeup.clear()
        self._mic_state_wakeup.clear()
        with self._mic_lock_state_lock:
            enabled = self._mic_lock_enabled
            exclusions = list(self._mic_lock_exclusions)
            self_pids = set(self._self_mic_pids)
        if enabled:
            in_use, app_name = detect_external_mic_in_use(
                exclusions=exclusions,
                self_pids=self_pids,
            )
            with self._mic_lock_state_lock:
                self._external_mic_in_use = in_use
                self._external_mic_app = app_name if in_use else ""
        self._mic_monitor_thread = threading.Thread(target=self._mic_monitor_loop, daemon=True)
        self._mic_monitor_thread.start()
        self._thread = threading.Thread(target=self._listen_loop, daemon=True)
        self._thread.start()
        print(f"[AudioEngine] Motor OpenWakeWord iniciado ({self.active_model_name}) con consumo ~0% CPU.")

    def stop(self):
        self._is_listening = False
        self._mic_lock_wakeup.set()
        self._mic_state_wakeup.set()
        self.abort_recording()
        if self._mic_monitor_thread:
            self._mic_monitor_thread.join(timeout=2.0)
        if self._thread:
            self._thread.join(timeout=2.0)
            
    @staticmethod
    def _compute_audio_duration(audio_data) -> float:
        """Calcula la duración efectiva en segundos de un AudioData a partir de su buffer PCM."""
        if audio_data is None:
            return 0.0
        frame_data = getattr(audio_data, "frame_data", None)
        sample_rate = getattr(audio_data, "sample_rate", 0)
        sample_width = getattr(audio_data, "sample_width", 0)
        if not frame_data or not sample_rate or not sample_width or sample_rate <= 0 or sample_width <= 0:
            return 0.0
        try:
            return len(frame_data) / float(sample_rate * sample_width)
        except Exception:
            return 0.0

    def _capture_and_transcribe_batch(self, r: sr.Recognizer, segment_idx: int, calibrate: bool):
        """
        Captura un lote de hasta `phrase_time_limit` segundos, cierra `sr.Microphone()` al concluir
        la escucha (antes de transcribir o reproducir avisos) y retorna `(status, text_or_none, duration)`.
        """
        audio = None
        duration = 0.0
        try:
            try:
                with sr.Microphone() as source:
                    self._active_source = source
                    if calibrate:
                        # Calibración rápida (300ms) del ambiente acústico actual solo en el primer intento
                        r.adjust_for_ambient_noise(source, duration=0.3)
                        if self._abort_listen.is_set():
                            return "aborted", None, 0.0
                        # Piso seguro de 600.0 RMS y 1.35x sobre el ambiente actual
                        r.energy_threshold = max(600.0, r.energy_threshold * 1.35)
                        print(f"[AudioEngine] Umbral VAD activo: {r.energy_threshold:.1f} RMS (espera 10s activada)...")

                    # 10s de espera si no dice nada; captura por lote hasta phrase_time_limit (45s)
                    audio = r.listen(source, timeout=10, phrase_time_limit=self.phrase_time_limit)
            except sr.WaitTimeoutError:
                if self._abort_listen.is_set():
                    return "aborted", None, 0.0
                return "timeout", None, 0.0
            except Exception as ex:
                if self._abort_listen.is_set():
                    return "aborted", None, 0.0
                print(f"[AudioEngine] Excepción de micrófono (lote {segment_idx}): {ex}")
                logger.warning(f"[AudioEngine] Excepción de micrófono (lote {segment_idx}): {ex}")
                return "mic_error", None, 0.0
            finally:
                self._active_source = None

            if self._abort_listen.is_set():
                print("[AudioEngine] Captura abortada: buffer de audio descartado.")
                return "aborted", None, 0.0

            duration = self._compute_audio_duration(audio)
            hit_limit = duration >= (self.phrase_time_limit - 0.5)
            can_continue = self.max_dictation_segments == 0 or segment_idx < self.max_dictation_segments

            print(f"[AudioEngine] Audio capturado (lote {segment_idx}, {duration:.2f}s), transcribiendo...")
            if hit_limit and can_continue:
                if self.on_dictation_cue:
                    self.on_dictation_cue("dictation_pause", segment_idx, False, False)
                if self.on_dictation_state:
                    self.on_dictation_state("processing", segment_idx)
                elif self.on_processing:
                    self.on_processing()
            elif segment_idx >= 2:
                if self.on_dictation_state:
                    self.on_dictation_state("processing", segment_idx)
                elif self.on_processing:
                    self.on_processing()
            else:
                if self.on_processing:
                    self.on_processing()

            if self._abort_listen.is_set():
                print("[AudioEngine] Transcripción abortada: cancelando llamada STT.")
                return "aborted", None, duration

            try:
                # Usamos Google Web Speech API (gratuito, sin key)
                texto = r.recognize_google(audio, language="es-ES")
            except sr.UnknownValueError:
                if self._abort_listen.is_set():
                    return "aborted", None, duration
                print(f"[AudioEngine] No se pudo entender el audio (lote {segment_idx}).")
                return "stt_error", None, duration
            except Exception as e:
                if self._abort_listen.is_set():
                    return "aborted", None, duration
                print(f"[AudioEngine] Interrupción o error de transcripción (lote {segment_idx}): {e}")
                logger.warning(f"[AudioEngine] Interrupción o error de transcripción (lote {segment_idx}): {e}")
                return "stt_error", None, duration

            if self._abort_listen.is_set():
                return "aborted", None, duration

            clean_texto = (texto or "").strip()
            if not clean_texto:
                print(f"[AudioEngine] Transcripción vacía recibida (lote {segment_idx}).")
                return "stt_error", None, duration

            return "ok", clean_texto, duration
        finally:
            # Liberación inmediata de bytes crudos en RAM (RF-3)
            audio = None

    def _record_and_transcribe(self):
        self._abort_listen.clear()
        r = sr.Recognizer()

        # Parámetros calibrados de VAD para captura ágil de palabras cortas y relatos (HF-008, HF-011):
        # 1. pause_threshold = 4.0: Permite pausas reflexivas naturales de 4 segundos tras hablar antes de procesar el audio.
        # 2. phrase_threshold = 0.25: Permite capturar palabras cortas de una sola palabra (ej. "descansa", "ciérrate")
        #    sin descartarlas ni confundirse con ruidos transitorios.
        # 3. non_speaking_duration = 0.5: Margen de pre-roll y post-roll para capturar fonemas íntegros.
        # 4. dynamic_energy_threshold = False: Evita que el siseo de fondo relaje el umbral dinámico (causa de cuelgues de 45s).
        r.pause_threshold = 4.0
        r.phrase_threshold = 0.25
        r.non_speaking_duration = 0.5
        r.dynamic_energy_threshold = False

        print("[AudioEngine] Escuchando comando del usuario...")
        dictation_segments = []
        segment_idx = 1
        retry_used_for_current = False
        calibrated = False
        close_reason = "silence"

        try:
            while True:
                if self._abort_listen.is_set():
                    dictation_segments.clear()
                    return None

                status, texto, duration = self._capture_and_transcribe_batch(
                    r,
                    segment_idx=segment_idx,
                    calibrate=(not calibrated),
                )
                calibrated = True

                if status == "aborted" or self._abort_listen.is_set():
                    dictation_segments.clear()
                    return None

                if status == "ok" and texto:
                    dictation_segments.append(texto)
                    hit_limit = duration >= (self.phrase_time_limit - 0.5)
                    if not hit_limit:
                        close_reason = "silence"
                        break
                    if self.max_dictation_segments > 0 and len(dictation_segments) >= self.max_dictation_segments:
                        close_reason = "max_limit"
                        break

                    if self.on_dictation_cue:
                        self.on_dictation_cue("dictation_resume", segment_idx, True, True)
                    if self._abort_listen.is_set():
                        dictation_segments.clear()
                        return None

                    segment_idx += 1
                    retry_used_for_current = False
                    if self.on_dictation_state:
                        self.on_dictation_state("listening", segment_idx)
                    continue

                if status == "timeout":
                    if dictation_segments:
                        print(
                            f"[AudioEngine] Timeout en lote {segment_idx}: consolidando "
                            f"{len(dictation_segments)} segmento(s) previos."
                        )
                        close_reason = "timeout"
                        break
                    print("[AudioEngine] Timeout: No se escuchó nada (10s expirados).")
                    if self.on_timeout:
                        self.on_timeout()
                    return None

                if status == "stt_error":
                    if dictation_segments:
                        if not retry_used_for_current:
                            retry_used_for_current = True
                            if self.on_dictation_cue:
                                self.on_dictation_cue("dictation_retry", segment_idx, True, True)
                            if self._abort_listen.is_set():
                                dictation_segments.clear()
                                return None
                            if self.on_dictation_state:
                                self.on_dictation_state("listening_retry", segment_idx)
                            continue
                        print(
                            f"[AudioEngine] Fallo STT repetido en lote {segment_idx}: consolidando "
                            f"{len(dictation_segments)} segmento(s) previos."
                        )
                        close_reason = "stt_fallback"
                        break
                    if self.on_timeout:
                        self.on_timeout()
                    return None

                # status == "mic_error"
                if dictation_segments:
                    print(
                        f"[AudioEngine] Error de micrófono en lote {segment_idx}: consolidando "
                        f"{len(dictation_segments)} segmento(s) previos."
                    )
                    close_reason = "stt_fallback"
                    break
                if self.on_timeout:
                    self.on_timeout()
                return None

            if self._abort_listen.is_set() or not dictation_segments:
                dictation_segments.clear()
                return None

            seg_count = len(dictation_segments)
            consolidated = " ".join(seg for seg in dictation_segments if seg).strip()
            dictation_segments.clear()
            if not consolidated:
                return None

            if seg_count >= 2:
                logger.info(
                    f"[AudioEngine] Dictado continuo consolidado: {seg_count} lotes | "
                    f"{len(consolidated)} chars | motivo={close_reason}"
                )
                print(
                    f"[AudioEngine] Dictado continuo consolidado ({seg_count} lotes, "
                    f"{len(consolidated)} chars, motivo={close_reason})."
                )
            else:
                print(f"[AudioEngine] Usuario dijo: '{consolidated}'")

            return consolidated
        except Exception as exc:
            dictation_segments.clear()
            if not self._abort_listen.is_set():
                print(f"[AudioEngine] Error inesperado en dictado: {exc}")
                logger.warning(f"[AudioEngine] Error inesperado en dictado: {exc}")
                if self.on_timeout:
                    self.on_timeout()
            return None
        finally:
            dictation_segments.clear()
            self._active_source = None

    def trigger_auto_mic(self):
        """Dispara la captura directa de comando sincronizada en el hilo de audio principal (cero colisiones Win32/PortAudio)."""
        if getattr(self, "_is_recording", False):
            return
        self.is_processing_locked = True
        self._trigger_mic_event.set()
        self._mic_state_wakeup.set()

    def _execute_recording_cycle(self, stream, model):
        """Ejecuta de forma secuencial y segura el ciclo de grabación y transcripción liberando el stream de OpenWakeWord."""
        if stream is not None:
            try:
                stream.stop_stream()
            except Exception:
                pass

        self._is_recording = True
        comando = None
        try:
            comando = self._record_and_transcribe()
            if comando and not self._abort_listen.is_set():
                self.on_command(comando)
        finally:
            self._is_recording = False
            if not comando or self._abort_listen.is_set():
                self.is_processing_locked = False

        # Reanudar la escucha del Wake Word únicamente si el stream sigue abierto y no debe pausarse
        if stream is not None and not self._should_pause_wakeword():
            try:
                model.reset()
                stream.start_stream()
                # Descartar audio acumulado durante la transcripción o síntesis
                while stream.get_read_available() > 0:
                    stream.read(stream.get_read_available(), exception_on_overflow=False)
            except Exception:
                pass
            print(f"[AudioEngine] Escuchando Wake Word ('{self.active_model_name}', umbral {self.threshold:.2f})...")

    def _listen_loop(self):
        audio = None
        stream = None
        try:
            model = self._load_wakeword_model()
            print(f"[AudioEngine] Escuchando Wake Word ('{self.active_model_name}', umbral {self.threshold:.2f})...")

            while self._is_listening:
                self._mic_state_wakeup.clear()

                if self._trigger_mic_event.is_set():
                    self._trigger_mic_event.clear()
                    print("[AudioEngine] Activación manual de micrófono solicitada.")
                    intercepted = bool(self.on_wake_word())
                    if intercepted:
                        continue
                    self._execute_recording_cycle(stream, model)
                    continue

                should_pause = self._should_pause_wakeword()
                with self._mic_lock_state_lock:
                    lock_enabled = self._mic_lock_enabled
                    ext_in_use = self._external_mic_in_use
                    current_app = self._external_mic_app

                if should_pause:
                    if stream is not None or audio is not None:
                        audio, stream = self._close_wakeword_stream(audio, stream)
                    if not self.is_mic_in_use_locked or self.mic_lock_app_name != current_app:
                        self.is_mic_in_use_locked = True
                        self.mic_lock_app_name = current_app
                        self._emit_mic_lock_change(True, current_app)
                    self._mic_state_wakeup.wait(timeout=0.2)
                    continue

                # Si estaba pausado (stream is None) durante un turno manual (--wake), mantener cerrado hasta liberar o terminar
                if stream is None and lock_enabled and ext_in_use:
                    self._mic_state_wakeup.wait(timeout=0.2)
                    continue

                if stream is None:
                    audio, stream = self._open_wakeword_stream()
                    if stream is None:
                        self._mic_state_wakeup.wait(timeout=0.5)
                        continue
                    try:
                        model.reset()
                    except Exception:
                        pass
                    if self.is_mic_in_use_locked:
                        self.is_mic_in_use_locked = False
                        self.mic_lock_app_name = ""
                        self._emit_mic_lock_change(False, "")
                elif self.is_mic_in_use_locked and not lock_enabled:
                    self.is_mic_in_use_locked = False
                    self.mic_lock_app_name = ""
                    self._emit_mic_lock_change(False, "")

                try:
                    data = stream.read(1280, exception_on_overflow=False)
                except Exception as read_err:
                    if not self._is_listening:
                        break
                    logger.warning(f"[AudioEngine] Error leyendo stream de Wake Word ({read_err}); reiniciando stream...")
                    audio, stream = self._close_wakeword_stream(audio, stream)
                    self._mic_state_wakeup.wait(timeout=0.3)
                    continue

                audio_data = np.frombuffer(data, dtype=np.int16)

                prediction = model.predict(audio_data)

                for mdl, score in prediction.items():
                    if score >= self.threshold:
                        if self.is_processing_locked:
                            try:
                                model.reset()
                            except Exception:
                                pass
                            msg = f"[AudioEngine] Wake Word detectado ({mdl}: {score:.2f}) descartado (is_processing_locked=True)."
                            print(msg)
                            logger.info(msg)
                            break

                        print(f"[AudioEngine] ¡Wake Word detectado! ({mdl}: {score:.2f} >= {self.threshold:.2f})")
                        intercepted = bool(self.on_wake_word())
                        if intercepted:
                            try:
                                model.reset()
                            except Exception:
                                pass
                            break
                        self._execute_recording_cycle(stream, model)
                        break

        except Exception as e:
            print(f"[AudioEngine] Error crítico: {e}")
        finally:
            audio, stream = self._close_wakeword_stream(audio, stream)
