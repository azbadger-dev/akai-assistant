import os
import sys
import ctypes
from ctypes import wintypes
import uuid
import math
import threading
import time
import logging
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
import psutil

logger = logging.getLogger("MediaController")

DEFAULT_MEDIA_DUCK_VOLUME = 0.15
MIN_MEDIA_DUCK_VOLUME = 0.05
MAX_MEDIA_DUCK_VOLUME = 0.90

_E_RENDER = 0
_DEVICE_STATE_ACTIVE = 1
_CLSCTX_ALL = 23
_AUDIO_SESSION_STATE_ACTIVE = 1
_COINIT_MULTITHREADED = 0
_RPC_E_CHANGED_MODE = -2147417850
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

_GSMTC_STATUS_PLAYING = 4
_GSMTC_STATUS_PAUSED = 5
_GSMTC_REQ_TIMEOUT_MS = 900
_GSMTC_CMD_TIMEOUT_MS = 600

_DUCK_PEAK_THRESHOLD = 0.0002
_DUCK_MIN_VOL_THRESHOLD = 0.02
_DUCK_MANUAL_CHANGE_TOLERANCE = 0.04
_FADE_IN_STEPS = 6
_FADE_IN_STEP_SEC = 0.05

_AKAI_APP_USER_MODEL_ID = "azbadger.akai.assistant.v1"
_BUILTIN_NON_CONTENT_EXCLUSIONS: Set[str] = {
    "audiodg",
    "svchost",
    "fxsound",
    "rainmeter",
    "voicemeeter",
    "equalizerapo",
}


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
    _IID_ISIMPLE_AUDIO_VOLUME = _COM_GUID.from_uuid("87CE5498-68D6-44E5-9215-6DA47EF883D8")
    _IID_IAUDIO_METER_INFORMATION = _COM_GUID.from_uuid("C02216F6-8C67-4B5B-9D00-D008E73E0064")
else:
    _CLSID_MM_DEVICE_ENUMERATOR = None
    _IID_IMM_DEVICE_ENUMERATOR = None
    _IID_IAUDIO_SESSION_MANAGER2 = None
    _IID_IAUDIO_SESSION_CONTROL2 = None
    _IID_ISIMPLE_AUDIO_VOLUME = None
    _IID_IAUDIO_METER_INFORMATION = None


def sanitize_media_auto_pause_enabled(raw_value: Any) -> bool:
    """Valida media_auto_pause_enabled como booleano estricto (default True)."""
    if isinstance(raw_value, bool):
        return raw_value
    logger.warning(f"[MediaLock] Valor inválido para media_auto_pause_enabled ({raw_value!r}); usando True por defecto.")
    return True


def sanitize_media_duck_volume(raw_value: Any) -> float:
    """Valida y acota media_duck_volume al rango [0.05, 0.90] (default 0.15)."""
    if isinstance(raw_value, bool) or raw_value is None:
        logger.warning(f"[MediaLock] Valor inválido para media_duck_volume ({raw_value!r}); usando {DEFAULT_MEDIA_DUCK_VOLUME} por defecto.")
        return DEFAULT_MEDIA_DUCK_VOLUME
    try:
        parsed = float(raw_value)
        if not math.isfinite(parsed):
            logger.warning(f"[MediaLock] Valor no finito para media_duck_volume ({raw_value!r}); usando {DEFAULT_MEDIA_DUCK_VOLUME} por defecto.")
            return DEFAULT_MEDIA_DUCK_VOLUME
        clamped = max(MIN_MEDIA_DUCK_VOLUME, min(MAX_MEDIA_DUCK_VOLUME, parsed))
        return round(clamped, 2)
    except (TypeError, ValueError):
        logger.warning(f"[MediaLock] Tipo/valor corrupto para media_duck_volume ({raw_value!r}); usando {DEFAULT_MEDIA_DUCK_VOLUME} por defecto.")
        return DEFAULT_MEDIA_DUCK_VOLUME


def sanitize_media_exclusions(raw_value: Any) -> List[str]:
    """Valida media_exclusions como lista de cadenas limpias sin duplicados."""
    if not isinstance(raw_value, list):
        if raw_value is not None:
            logger.warning(f"[MediaLock] Valor inválido para media_exclusions ({raw_value!r}); usando [] por defecto.")
        return []
    cleaned: List[str] = []
    seen: Set[str] = set()
    for item in raw_value:
        if isinstance(item, str):
            trimmed = item.strip()
            if trimmed and trimmed.lower() not in seen:
                seen.add(trimmed.lower())
                cleaned.append(trimmed)
    return cleaned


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
        try:
            ptr.value = None
        except Exception:
            pass


def _read_session_identity(
    ole32: Any,
    p_sc: ctypes.c_void_p,
    p_sc2: ctypes.c_void_p,
    dev_idx: int,
    sess_idx: int,
    pid: int,
) -> Tuple[str, str, str]:
    """Lee `(instance_id, base_session_id, group_guid)` de Core Audio `IAudioSessionControl2`."""
    instance_id = ""
    base_sid = ""
    group_guid = ""
    for vtable_idx, attr in ((13, "inst"), (12, "base")):
        ptr = ctypes.c_wchar_p()
        try:
            hr = _com_vtable_call(p_sc2, vtable_idx, ctypes.c_long, ctypes.POINTER(ctypes.c_wchar_p))(
                p_sc2, ctypes.byref(ptr)
            )
            if hr == 0 and ptr.value:
                if attr == "inst":
                    instance_id = str(ptr.value).strip()
                else:
                    base_sid = str(ptr.value).strip()
        finally:
            if getattr(ptr, "value", None):
                ole32.CoTaskMemFree(ptr)
    try:
        grp = _COM_GUID()
        if _com_vtable_call(p_sc, 8, ctypes.c_long, ctypes.POINTER(_COM_GUID))(p_sc, ctypes.byref(grp)) == 0:
            if grp.Data1 or grp.Data2 or grp.Data3 or any(grp.Data4):
                tail = "".join(f"{b:02x}" for b in grp.Data4)
                group_guid = f"{grp.Data1:08x}-{grp.Data2:04x}-{grp.Data3:04x}-{tail[:4]}-{tail[4:]}"
    except Exception:
        pass
    if not instance_id:
        instance_id = f"pid:{pid}:dev:{dev_idx}:sess:{sess_idx}"
    return instance_id, base_sid, group_guid


def _meta_matches(meta_a: Tuple[int, int, str, str], meta_b: Tuple[int, int, str, str]) -> bool:
    """Compara `(dev_idx, pid, base_sid, group_guid)` dentro del mismo dispositivo de salida."""
    dev_a, pid_a, base_a, grp_a = meta_a
    dev_b, pid_b, base_b, grp_b = meta_b
    if dev_a != dev_b:
        return False
    if grp_a and grp_b and grp_a == grp_b:
        return True
    if base_a and base_b and base_a == base_b:
        return True
    return pid_a > 0 and pid_a == pid_b


def _set_session_volume_checked(p_sc: ctypes.c_void_p, expected_cur: float, target_vol: float) -> bool:
    """Aplica volumen en `ISimpleAudioVolume` validando cambio manual previo (`±0.04`)."""
    p_sav = ctypes.c_void_p()
    try:
        hr = _com_vtable_call(
            p_sc, 0, ctypes.c_long, ctypes.POINTER(_COM_GUID), ctypes.POINTER(ctypes.c_void_p)
        )(p_sc, ctypes.byref(_IID_ISIMPLE_AUDIO_VOLUME), ctypes.byref(p_sav))
        if hr != 0 or not p_sav.value:
            return False
        cur_vol_c = ctypes.c_float(0.0)
        if _com_vtable_call(p_sav, 4, ctypes.c_long, ctypes.POINTER(ctypes.c_float))(p_sav, ctypes.byref(cur_vol_c)) != 0:
            return False
        cur_vol = float(cur_vol_c.value)
        if abs(cur_vol - expected_cur) > _DUCK_MANUAL_CHANGE_TOLERANCE:
            logger.info(
                f"[MediaLock] Cambio manual de volumen detectado ({cur_vol:.2f} vs {expected_cur:.2f}); respetando ajuste del usuario."
            )
            return False
        clamped_target = max(0.0, min(1.0, float(target_vol)))
        return _com_vtable_call(p_sav, 3, ctypes.c_long, ctypes.c_float, ctypes.c_void_p)(
            p_sav, ctypes.c_float(clamped_target), None
        ) == 0
    finally:
        _com_release(p_sav)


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


def _extract_gsmtc_friendly_name(aumid: str) -> str:
    """Normaliza un SourceAppUserModelId de GSMTC a un nombre amigable."""
    cleaned = (aumid or "").strip()
    if not cleaned:
        return ""
    if "!" in cleaned:
        pkg_part, app_part = cleaned.split("!", 1)
        candidate = app_part.strip() or pkg_part.strip()
    else:
        candidate = cleaned
    friendly = _extract_friendly_app_name(candidate)
    if friendly.lower().startswith("microsoft.") and len(friendly) > 10:
        friendly = friendly[10:]
    return friendly or cleaned


def _build_aumid_match_tokens(aumid: str) -> Set[str]:
    """Construye tokens minúsculos para correlacionar sesiones GSMTC con sesiones Core Audio eRender."""
    tokens: Set[str] = set()
    cleaned = (aumid or "").strip().lower()
    if not cleaned:
        return tokens
    tokens.add(cleaned)
    friendly = _extract_gsmtc_friendly_name(aumid).lower()
    if friendly:
        tokens.add(friendly)
    if "!" in cleaned:
        pkg_part, app_part = cleaned.split("!", 1)
        if app_part:
            app_base = _extract_friendly_app_name(app_part).lower()
            if app_base:
                tokens.add(app_base)
            tokens.add(app_part.lower())
        if pkg_part:
            pkg_prefix = pkg_part.split("_", 1)[0].strip()
            if pkg_prefix:
                tokens.add(pkg_prefix)
    else:
        base = _extract_friendly_app_name(cleaned).lower()
        if base:
            tokens.add(base)
    if "308046b0af4a39cb" in cleaned:
        tokens.add("firefox")
    if "microsoft.zunemusic" in cleaned:
        tokens.update({"microsoft.media.player", "music.ui", "zunemusic"})
    return {t for t in tokens if len(t) >= 2}


def _get_self_process_tree_pids() -> Set[int]:
    """Retorna el PID actual de Akai y todos sus descendientes recursivos (protege msedgewebview2.exe propio)."""
    own_pid = os.getpid()
    pids: Set[int] = {own_pid}
    try:
        proc = psutil.Process(own_pid)
        for child in proc.children(recursive=True):
            try:
                pids.add(int(child.pid))
            except Exception:
                pass
    except Exception:
        pass
    return pids


class MediaController:
    """
    Controlador híbrido nativo Windows GSMTC + Core Audio eRender Ducking (Spec 028).
    Opera exclusivamente por eventos del ciclo de vida (~0% CPU en reposo, cero dependencias nuevas).
    """

    def __init__(
        self,
        enabled: bool = True,
        duck_volume: float = DEFAULT_MEDIA_DUCK_VOLUME,
        exclusions: Optional[List[str]] = None,
        on_state_changed: Optional[Callable[[bool, bool, str, str], None]] = None,
    ) -> None:
        self._lock = threading.RLock()
        self._winrt_lock = threading.Lock()

        self.enabled: bool = sanitize_media_auto_pause_enabled(enabled)
        self.duck_volume: float = sanitize_media_duck_volume(duck_volume)
        self.exclusions: List[str] = sanitize_media_exclusions(exclusions)
        self._on_state_changed = on_state_changed

        self._hold_active: bool = False
        self._hold_mode: str = "none"  # "none" | "paused" | "ducked" | "hybrid"
        self._hold_label: str = ""
        self._hold_reason: str = ""

        self._paused_gsmtc_apps: List[str] = []
        self._paused_gsmtc_labels: Dict[str, str] = {}
        self._ducked_sessions: Dict[str, Tuple[float, float, str]] = {}
        self._ducked_session_meta: Dict[str, Tuple[int, int, str, str]] = {}
        self._in_flight_fade_targets: Dict[str, Tuple[float, float]] = {}
        self._in_flight_fade_meta: Dict[str, Tuple[int, int, str, str]] = {}
        self._fade_generation: int = 0

        self._winrt_ready: bool = False
        self._winrt_failed_permanently: bool = False
        self._gsmtc_mgr_type: Any = None
        self._as_task_mgr_method: Any = None
        self._as_task_bool_method: Any = None
        self._gsmtc_mgr: Any = None

    def _compile_exclusion_matchers(self) -> Tuple[Set[str], Set[str]]:
        norm_names: Set[str] = set()
        norm_paths: Set[str] = set()
        for item in self.exclusions:
            cleaned = item.strip()
            if not cleaned:
                continue
            norm_names.add(cleaned.lower())
            if "\\" in cleaned or "/" in cleaned:
                norm_paths.add(os.path.normcase(os.path.normpath(cleaned)))
        return norm_names, norm_paths

    @staticmethod
    def _is_builtin_non_content(friendly_name: str) -> bool:
        low = (friendly_name or "").strip().lower()
        if not low:
            return False
        if low in _BUILTIN_NON_CONTENT_EXCLUSIONS:
            return True
        return low.startswith("voicemeeter") or low.startswith("equalizerapo")

    def _is_user_excluded(
        self,
        raw_name: str,
        friendly_name: str,
        normalized_path: str = "",
        extra_tokens: Optional[Set[str]] = None,
    ) -> bool:
        norm_names, norm_paths = self._compile_exclusion_matchers()
        if not norm_names and not norm_paths:
            return False
        if friendly_name and friendly_name.strip().lower() in norm_names:
            return True
        if raw_name and raw_name.strip().lower() in norm_names:
            return True
        if extra_tokens and any(tok in norm_names for tok in extra_tokens):
            return True
        if normalized_path:
            if normalized_path in norm_paths:
                return True
            base = os.path.basename(normalized_path).lower()
            if base in norm_names or (base.endswith(".exe") and base[:-4] in norm_names):
                return True
        return False

    def _init_winrt_types(self) -> bool:
        if sys.platform != "win32":
            return False
        with self._winrt_lock:
            if self._winrt_ready:
                return True
            if self._winrt_failed_permanently:
                return False
            try:
                import clr

                clr.AddReference("System.Runtime.WindowsRuntime")
                import System

                ext_type = clr.GetClrType(System.WindowsRuntimeSystemExtensions)
                as_task_op = None
                for method in ext_type.GetMethods():
                    if method.Name == "AsTask" and method.IsGenericMethod:
                        params = method.GetParameters()
                        if len(params) == 1 and "IAsyncOperation" in params[0].ParameterType.Name:
                            as_task_op = method
                            break
                mgr_type = System.Type.GetType(
                    "Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, "
                    "Windows.Media.Control, ContentType=WindowsRuntime"
                )
                if as_task_op is None or mgr_type is None:
                    self._winrt_failed_permanently = True
                    return False
                self._gsmtc_mgr_type = mgr_type
                self._as_task_mgr_method = as_task_op.MakeGenericMethod(mgr_type)
                self._as_task_bool_method = as_task_op.MakeGenericMethod(System.Boolean)
                self._winrt_ready = True
                return True
            except Exception as exc:
                logger.debug(f"[MediaLock] WinRT GSMTC no disponible en este entorno: {exc}")
                return False

    def _get_gsmtc_manager(self, force_refresh: bool = False) -> Any:
        if not self._init_winrt_types():
            return None
        with self._winrt_lock:
            if self._gsmtc_mgr is not None and not force_refresh:
                return self._gsmtc_mgr
            try:
                req_method = self._gsmtc_mgr_type.GetMethod("RequestAsync")
                op = req_method.Invoke(None, None)
                task = self._as_task_mgr_method.Invoke(None, (op,))
                if task.Wait(_GSMTC_REQ_TIMEOUT_MS) and not task.IsFaulted and not task.IsCanceled:
                    self._gsmtc_mgr = task.Result
                    return self._gsmtc_mgr
            except Exception as exc:
                logger.debug(f"[MediaLock] Error solicitando GSMTC SessionManager: {exc}")
                self._gsmtc_mgr = None
            return None

    def _await_gsmtc_bool_op(self, async_op: Any) -> bool:
        if async_op is None or self._as_task_bool_method is None:
            return False
        try:
            task = self._as_task_bool_method.Invoke(None, (async_op,))
            if task.Wait(_GSMTC_CMD_TIMEOUT_MS) and not task.IsFaulted and not task.IsCanceled:
                return bool(task.Result)
        except Exception:
            pass
        return False

    def warmup(self) -> None:
        """Precalentamiento ligero único de WinRT GSMTC en hilo daemon al iniciar Akai."""
        if sys.platform != "win32":
            return
        try:
            mgr = self._get_gsmtc_manager(force_refresh=False)
            if mgr is not None:
                logger.debug("[MediaLock] WinRT GSMTC SessionManager precalentado.")
        except Exception as exc:
            logger.debug(f"[MediaLock] Warmup GSMTC ignorado silenciosamente: {exc}")

    def _get_gsmtc_sessions_safe(self) -> Any:
        mgr = self._get_gsmtc_manager(force_refresh=False)
        if mgr is None:
            return None
        try:
            return mgr.GetSessions()
        except Exception:
            mgr = self._get_gsmtc_manager(force_refresh=True)
            if mgr is None:
                return None
            try:
                return mgr.GetSessions()
            except Exception as exc:
                logger.debug(f"[MediaLock] Error leyendo sesiones GSMTC: {exc}")
                return None

    def _pause_gsmtc_sessions(self) -> List[str]:
        """Pausa sesiones GSMTC en estado Playing (4) y retorna los AUMIDs recién pausados."""
        sessions = self._get_gsmtc_sessions_safe()
        if sessions is None:
            return []
        newly_paused: List[str] = []
        already_tracked = set(self._paused_gsmtc_apps)
        try:
            count = int(sessions.Count)
            for idx in range(count):
                try:
                    sess = sessions[idx]
                    if sess is None:
                        continue
                    aumid = str(sess.SourceAppUserModelId or "").strip()
                    if not aumid:
                        continue
                    if aumid.lower() == _AKAI_APP_USER_MODEL_ID:
                        continue
                    info = sess.GetPlaybackInfo()
                    if info is None or int(info.PlaybackStatus) != _GSMTC_STATUS_PLAYING:
                        continue
                    friendly = _extract_gsmtc_friendly_name(aumid)
                    tokens = _build_aumid_match_tokens(aumid)
                    if self._is_user_excluded(aumid, friendly, extra_tokens=tokens):
                        continue
                    if aumid in already_tracked:
                        continue
                    if self._await_gsmtc_bool_op(sess.TryPauseAsync()):
                        self._paused_gsmtc_apps.append(aumid)
                        self._paused_gsmtc_labels[aumid] = friendly or aumid
                        newly_paused.append(aumid)
                        already_tracked.add(aumid)
                except Exception as exc:
                    logger.debug(f"[MediaLock] Error pausando sesión GSMTC #{idx}: {exc}")
        except Exception as exc:
            logger.debug(f"[MediaLock] Error iterando sesiones GSMTC: {exc}")
        return newly_paused

    def _resume_gsmtc_sessions(self, target_aumids: List[str]) -> List[str]:
        """Reanuda únicamente sesiones capturadas por Akai que sigan en PlaybackStatus == Paused (5)."""
        if not target_aumids:
            return []
        sessions = self._get_gsmtc_sessions_safe()
        if sessions is None:
            return []
        target_set = set(target_aumids)
        resumed: List[str] = []
        try:
            count = int(sessions.Count)
            for idx in range(count):
                try:
                    sess = sessions[idx]
                    if sess is None:
                        continue
                    aumid = str(sess.SourceAppUserModelId or "").strip()
                    if not aumid or aumid not in target_set:
                        continue
                    info = sess.GetPlaybackInfo()
                    if info is None or int(info.PlaybackStatus) != _GSMTC_STATUS_PAUSED:
                        continue
                    if self._await_gsmtc_bool_op(sess.TryPlayAsync()):
                        resumed.append(_extract_gsmtc_friendly_name(aumid) or aumid)
                except Exception as exc:
                    logger.debug(f"[MediaLock] Error reanudando sesión GSMTC #{idx}: {exc}")
        except Exception as exc:
            logger.debug(f"[MediaLock] Error iterando sesiones GSMTC para reanudar: {exc}")
        return resumed

    @staticmethod
    def _matches_paused_gsmtc(
        paused_tokens: Set[str],
        friendly_name: str,
        img_path: str,
        session_id: str,
    ) -> bool:
        if not paused_tokens:
            return False
        friendly_low = (friendly_name or "").strip().lower()
        if friendly_low and friendly_low in paused_tokens:
            return True
        img_low = (img_path or "").lower()
        sid_low = (session_id or "").lower()
        for tok in paused_tokens:
            if len(tok) >= 4 and (tok in img_low or tok in sid_low):
                return True
        return False

    def _duck_core_audio_sessions(
        self,
        self_pids: Set[int],
        paused_gsmtc_tokens: Set[str],
        in_flight_targets: Dict[str, Tuple[float, float]],
        in_flight_meta: Optional[Dict[str, Tuple[int, int, str, str]]] = None,
    ) -> List[str]:
        """Atenúa sesiones Core Audio eRender activas externas deduplicadas por endpoint/PID/grupo."""
        if sys.platform != "win32":
            return []

        ole32 = ctypes.windll.ole32
        ole32.CoInitializeEx.restype = ctypes.c_long
        ole32.CoCreateInstance.restype = ctypes.c_long
        coinit_hr = ole32.CoInitializeEx(None, _COINIT_MULTITHREADED)
        should_uninit = coinit_hr in (0, 1)
        if coinit_hr not in (0, 1, _RPC_E_CHANGED_MODE):
            return []

        newly_ducked: List[str] = []
        seen_pids: Set[Tuple[int, int]] = set()
        seen_groups: Set[Tuple[int, str]] = set()
        for existing_sid, meta in self._ducked_session_meta.items():
            if existing_sid in self._ducked_sessions:
                d_idx, e_pid, _, e_grp = meta
                if e_pid > 0:
                    seen_pids.add((d_idx, e_pid))
                if e_grp:
                    seen_groups.add((d_idx, e_grp))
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
                return []

            hr = _com_vtable_call(
                p_enum,
                3,
                ctypes.c_long,
                ctypes.c_int,
                wintypes.DWORD,
                ctypes.POINTER(ctypes.c_void_p),
            )(p_enum, _E_RENDER, _DEVICE_STATE_ACTIVE, ctypes.byref(p_col))
            if hr != 0 or not p_col.value:
                return []

            dev_count = wintypes.UINT(0)
            hr = _com_vtable_call(p_col, 3, ctypes.c_long, ctypes.POINTER(wintypes.UINT))(
                p_col, ctypes.byref(dev_count)
            )
            if hr != 0:
                return []

            for dev_idx in range(dev_count.value):
                p_dev = ctypes.c_void_p()
                p_mgr = ctypes.c_void_p()
                p_se = ctypes.c_void_p()
                try:
                    hr = _com_vtable_call(
                        p_col, 4, ctypes.c_long, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p)
                    )(p_col, dev_idx, ctypes.byref(p_dev))
                    if hr != 0 or not p_dev.value:
                        continue

                    hr = _com_vtable_call(
                        p_dev,
                        3,
                        ctypes.c_long,
                        ctypes.POINTER(_COM_GUID),
                        wintypes.DWORD,
                        ctypes.c_void_p,
                        ctypes.POINTER(ctypes.c_void_p),
                    )(p_dev, ctypes.byref(_IID_IAUDIO_SESSION_MANAGER2), _CLSCTX_ALL, None, ctypes.byref(p_mgr))
                    if hr != 0 or not p_mgr.value:
                        continue

                    hr = _com_vtable_call(
                        p_mgr, 5, ctypes.c_long, ctypes.POINTER(ctypes.c_void_p)
                    )(p_mgr, ctypes.byref(p_se))
                    if hr != 0 or not p_se.value:
                        continue

                    sess_count = ctypes.c_int(0)
                    hr = _com_vtable_call(p_se, 3, ctypes.c_long, ctypes.POINTER(ctypes.c_int))(
                        p_se, ctypes.byref(sess_count)
                    )
                    if hr != 0:
                        continue

                    for sess_idx in range(sess_count.value):
                        p_sc = ctypes.c_void_p()
                        p_sc2 = ctypes.c_void_p()
                        p_sav = ctypes.c_void_p()
                        p_meter = ctypes.c_void_p()
                        try:
                            hr = _com_vtable_call(
                                p_se, 4, ctypes.c_long, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)
                            )(p_se, sess_idx, ctypes.byref(p_sc))
                            if hr != 0 or not p_sc.value:
                                continue

                            state = ctypes.c_int(-1)
                            hr = _com_vtable_call(p_sc, 3, ctypes.c_long, ctypes.POINTER(ctypes.c_int))(
                                p_sc, ctypes.byref(state)
                            )
                            if hr != 0 or state.value != _AUDIO_SESSION_STATE_ACTIVE:
                                continue

                            hr = _com_vtable_call(
                                p_sc,
                                0,
                                ctypes.c_long,
                                ctypes.POINTER(_COM_GUID),
                                ctypes.POINTER(ctypes.c_void_p),
                            )(p_sc, ctypes.byref(_IID_IAUDIO_SESSION_CONTROL2), ctypes.byref(p_sc2))
                            if hr != 0 or not p_sc2.value:
                                continue

                            pid = wintypes.DWORD(0)
                            hr = _com_vtable_call(p_sc2, 14, ctypes.c_long, ctypes.POINTER(wintypes.DWORD))(
                                p_sc2, ctypes.byref(pid)
                            )
                            if hr != 0 or pid.value <= 0 or int(pid.value) in self_pids:
                                continue

                            is_sys = _com_vtable_call(p_sc2, 15, ctypes.c_long)(p_sc2)
                            if is_sys == 0:
                                continue

                            session_id, base_sid, group_guid = _read_session_identity(
                                ole32, p_sc, p_sc2, dev_idx, sess_idx, int(pid.value)
                            )
                            sess_meta = (dev_idx, int(pid.value), base_sid, group_guid)

                            if (
                                session_id in self._ducked_sessions
                                or (dev_idx, int(pid.value)) in seen_pids
                                or (group_guid and (dev_idx, group_guid) in seen_groups)
                            ):
                                continue

                            img_path = _get_process_image_path(int(pid.value))
                            norm_path = os.path.normcase(os.path.normpath(img_path)) if img_path else ""
                            friendly = _extract_friendly_app_name(img_path)

                            if not friendly:
                                disp_ptr = ctypes.c_wchar_p()
                                try:
                                    hr_disp = _com_vtable_call(
                                        p_sc, 4, ctypes.c_long, ctypes.POINTER(ctypes.c_wchar_p)
                                    )(p_sc, ctypes.byref(disp_ptr))
                                    if hr_disp == 0 and disp_ptr.value:
                                        friendly = _extract_friendly_app_name(disp_ptr.value)
                                finally:
                                    if getattr(disp_ptr, "value", None):
                                        ole32.CoTaskMemFree(disp_ptr)

                            if not friendly:
                                friendly = f"App (PID {pid.value})"

                            if self._is_builtin_non_content(friendly):
                                continue
                            if self._is_user_excluded(img_path or friendly, friendly, norm_path):
                                continue
                            if self._matches_paused_gsmtc(paused_gsmtc_tokens, friendly, img_path, session_id):
                                continue

                            hr = _com_vtable_call(
                                p_sc,
                                0,
                                ctypes.c_long,
                                ctypes.POINTER(_COM_GUID),
                                ctypes.POINTER(ctypes.c_void_p),
                            )(p_sc, ctypes.byref(_IID_ISIMPLE_AUDIO_VOLUME), ctypes.byref(p_sav))
                            if hr != 0 or not p_sav.value:
                                continue

                            muted = wintypes.BOOL(False)
                            hr = _com_vtable_call(p_sav, 6, ctypes.c_long, ctypes.POINTER(wintypes.BOOL))(
                                p_sav, ctypes.byref(muted)
                            )
                            if hr != 0 or bool(muted.value):
                                continue

                            vol = ctypes.c_float(0.0)
                            hr = _com_vtable_call(p_sav, 4, ctypes.c_long, ctypes.POINTER(ctypes.c_float))(
                                p_sav, ctypes.byref(vol)
                            )
                            if hr != 0:
                                continue
                            cur_vol = float(vol.value)
                            if cur_vol <= _DUCK_MIN_VOL_THRESHOLD:
                                continue

                            hr = _com_vtable_call(
                                p_sc,
                                0,
                                ctypes.c_long,
                                ctypes.POINTER(_COM_GUID),
                                ctypes.POINTER(ctypes.c_void_p),
                            )(p_sc, ctypes.byref(_IID_IAUDIO_METER_INFORMATION), ctypes.byref(p_meter))
                            if hr != 0 or not p_meter.value:
                                continue

                            peak = ctypes.c_float(0.0)
                            hr = _com_vtable_call(p_meter, 3, ctypes.c_long, ctypes.POINTER(ctypes.c_float))(
                                p_meter, ctypes.byref(peak)
                            )
                            if hr != 0 or float(peak.value) <= _DUCK_PEAK_THRESHOLD:
                                continue

                            orig_vol = cur_vol
                            matched_flight = in_flight_targets.get(session_id)
                            if matched_flight is None and in_flight_meta:
                                for f_sid, f_meta in in_flight_meta.items():
                                    if f_sid in in_flight_targets and _meta_matches(sess_meta, f_meta):
                                        matched_flight = in_flight_targets[f_sid]
                                        break
                            if matched_flight is not None:
                                true_orig, last_fade_vol = matched_flight
                                if abs(cur_vol - last_fade_vol) <= _DUCK_MANUAL_CHANGE_TOLERANCE:
                                    orig_vol = true_orig

                            ducked_vol = round(max(0.01, min(orig_vol, orig_vol * self.duck_volume)), 4)
                            if ducked_vol >= orig_vol - 0.005:
                                continue

                            hr = _com_vtable_call(
                                p_sav, 3, ctypes.c_long, ctypes.c_float, ctypes.c_void_p
                            )(p_sav, ctypes.c_float(ducked_vol), None)
                            if hr == 0:
                                self._ducked_sessions[session_id] = (orig_vol, ducked_vol, friendly)
                                self._ducked_session_meta[session_id] = sess_meta
                                seen_pids.add((dev_idx, int(pid.value)))
                                if group_guid:
                                    seen_groups.add((dev_idx, group_guid))
                                newly_ducked.append(friendly)
                        finally:
                            _com_release(p_meter)
                            _com_release(p_sav)
                            _com_release(p_sc2)
                            _com_release(p_sc)
                finally:
                    _com_release(p_se)
                    _com_release(p_mgr)
                    _com_release(p_dev)
        except Exception as exc:
            logger.debug(f"[MediaLock] Error en ducking Core Audio eRender: {exc}")
        finally:
            _com_release(p_col)
            _com_release(p_enum)
            if should_uninit:
                try:
                    ole32.CoUninitialize()
                except Exception:
                    pass
        return newly_ducked

    @staticmethod
    def _apply_volume_updates_to_sessions(
        updates: Dict[str, Tuple[float, float]],
        fallback_meta: Optional[Dict[str, Tuple[int, int, str, str]]] = None,
    ) -> Set[str]:
        """
        Aplica `{session_id: (expected_current_vol, target_vol)}` en Core Audio eRender.
        Si un `session_id` cambió de instancia, intenta respaldo por `(dev_idx, group/base_sid/pid)`.
        """
        if sys.platform != "win32" or not updates:
            return set()

        ole32 = ctypes.windll.ole32
        ole32.CoInitializeEx.restype = ctypes.c_long
        ole32.CoCreateInstance.restype = ctypes.c_long
        coinit_hr = ole32.CoInitializeEx(None, _COINIT_MULTITHREADED)
        should_uninit = coinit_hr in (0, 1)
        if coinit_hr not in (0, 1, _RPC_E_CHANGED_MODE):
            return set()

        applied_sids: Set[str] = set()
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
                return set()

            hr = _com_vtable_call(
                p_enum, 3, ctypes.c_long, ctypes.c_int, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p)
            )(p_enum, _E_RENDER, _DEVICE_STATE_ACTIVE, ctypes.byref(p_col))
            if hr != 0 or not p_col.value:
                return set()

            dev_count = wintypes.UINT(0)
            if _com_vtable_call(p_col, 3, ctypes.c_long, ctypes.POINTER(wintypes.UINT))(p_col, ctypes.byref(dev_count)) != 0:
                return set()

            for pass_idx in (0, 1):
                if len(applied_sids) >= len(updates):
                    break
                if pass_idx == 1 and not fallback_meta:
                    break
                for dev_idx in range(dev_count.value):
                    if len(applied_sids) >= len(updates):
                        break
                    p_dev = ctypes.c_void_p()
                    p_mgr = ctypes.c_void_p()
                    p_se = ctypes.c_void_p()
                    try:
                        if _com_vtable_call(p_col, 4, ctypes.c_long, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p))(p_col, dev_idx, ctypes.byref(p_dev)) != 0 or not p_dev.value:
                            continue
                        if _com_vtable_call(p_dev, 3, ctypes.c_long, ctypes.POINTER(_COM_GUID), wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))(
                            p_dev, ctypes.byref(_IID_IAUDIO_SESSION_MANAGER2), _CLSCTX_ALL, None, ctypes.byref(p_mgr)
                        ) != 0 or not p_mgr.value:
                            continue
                        if _com_vtable_call(p_mgr, 5, ctypes.c_long, ctypes.POINTER(ctypes.c_void_p))(p_mgr, ctypes.byref(p_se)) != 0 or not p_se.value:
                            continue
                        sess_count = ctypes.c_int(0)
                        if _com_vtable_call(p_se, 3, ctypes.c_long, ctypes.POINTER(ctypes.c_int))(p_se, ctypes.byref(sess_count)) != 0:
                            continue

                        for sess_idx in range(sess_count.value):
                            p_sc = ctypes.c_void_p()
                            p_sc2 = ctypes.c_void_p()
                            try:
                                if _com_vtable_call(p_se, 4, ctypes.c_long, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))(p_se, sess_idx, ctypes.byref(p_sc)) != 0 or not p_sc.value:
                                    continue
                                if _com_vtable_call(p_sc, 0, ctypes.c_long, ctypes.POINTER(_COM_GUID), ctypes.POINTER(ctypes.c_void_p))(
                                    p_sc, ctypes.byref(_IID_IAUDIO_SESSION_CONTROL2), ctypes.byref(p_sc2)
                                ) != 0 or not p_sc2.value:
                                    continue
                                pid = wintypes.DWORD(0)
                                _com_vtable_call(p_sc2, 14, ctypes.c_long, ctypes.POINTER(wintypes.DWORD))(p_sc2, ctypes.byref(pid))
                                session_id, base_sid, group_guid = _read_session_identity(
                                    ole32, p_sc, p_sc2, dev_idx, sess_idx, int(pid.value)
                                )
                                if pass_idx == 0:
                                    if session_id in updates and session_id not in applied_sids:
                                        expected_cur, target_vol = updates[session_id]
                                        if _set_session_volume_checked(p_sc, expected_cur, target_vol):
                                            applied_sids.add(session_id)
                                else:
                                    cand_meta = (dev_idx, int(pid.value), base_sid, group_guid)
                                    for orig_sid, (expected_cur, target_vol) in updates.items():
                                        if orig_sid in applied_sids:
                                            continue
                                        orig_meta = (fallback_meta or {}).get(orig_sid)
                                        if orig_meta and _meta_matches(cand_meta, orig_meta):
                                            if _set_session_volume_checked(p_sc, expected_cur, target_vol):
                                                applied_sids.add(orig_sid)
                                                break
                            finally:
                                _com_release(p_sc2)
                                _com_release(p_sc)
                    finally:
                        _com_release(p_se)
                        _com_release(p_mgr)
                        _com_release(p_dev)
        except Exception as exc:
            logger.debug(f"[MediaLock] Error restaurando volumen Core Audio eRender: {exc}")
        finally:
            _com_release(p_col)
            _com_release(p_enum)
            if should_uninit:
                try:
                    ole32.CoUninitialize()
                except Exception:
                    pass
        return applied_sids

    def _fade_in_worker(
        self,
        ducked_snapshot: Dict[str, Tuple[float, float, str]],
        ducked_meta: Dict[str, Tuple[int, int, str, str]],
        fade_generation: int,
    ) -> None:
        expected_by_sid: Dict[str, float] = {
            sid: applied for sid, (_, applied, _) in ducked_snapshot.items()
        }
        try:
            for step in range(1, _FADE_IN_STEPS + 1):
                with self._lock:
                    if self._fade_generation != fade_generation or not expected_by_sid:
                        return
                    frac = step / float(_FADE_IN_STEPS)
                    updates: Dict[str, Tuple[float, float]] = {}
                    for sid, expected_cur in expected_by_sid.items():
                        orig_vol, applied_vol, _ = ducked_snapshot[sid]
                        target = (
                            orig_vol
                            if step == _FADE_IN_STEPS
                            else round(applied_vol + (orig_vol - applied_vol) * frac, 4)
                        )
                        updates[sid] = (expected_cur, target)

                    applied_sids = self._apply_volume_updates_to_sessions(updates, fallback_meta=ducked_meta)
                    if self._fade_generation != fade_generation:
                        return
                    if step == _FADE_IN_STEPS and len(applied_sids) < len(updates):
                        missing = [ducked_snapshot[s][2] for s in updates if s not in applied_sids]
                        logger.warning(f"[MediaLock] No se pudo restaurar volumen en fade-in final para: {missing}")
                    next_expected: Dict[str, float] = {}
                    for sid in applied_sids:
                        _, target = updates[sid]
                        orig_vol = ducked_snapshot[sid][0]
                        next_expected[sid] = target
                        self._in_flight_fade_targets[sid] = (orig_vol, target)
                    for sid in list(self._in_flight_fade_targets.keys()):
                        if sid not in next_expected:
                            self._in_flight_fade_targets.pop(sid, None)
                            self._in_flight_fade_meta.pop(sid, None)
                    expected_by_sid = next_expected

                if step < _FADE_IN_STEPS and expected_by_sid:
                    time.sleep(_FADE_IN_STEP_SEC)
        finally:
            with self._lock:
                if self._fade_generation == fade_generation:
                    self._in_flight_fade_targets.clear()
                    self._in_flight_fade_meta.clear()

    def _recompute_hold_summary_locked(self) -> None:
        has_paused = len(self._paused_gsmtc_apps) > 0
        has_ducked = len(self._ducked_sessions) > 0
        if has_paused and has_ducked:
            self._hold_mode = "hybrid"
            self._hold_active = True
        elif has_paused:
            self._hold_mode = "paused"
            self._hold_active = True
        elif has_ducked:
            self._hold_mode = "ducked"
            self._hold_active = True
        else:
            self._hold_mode = "none"
            self._hold_active = False

        labels: List[str] = []
        seen: Set[str] = set()
        for aumid in self._paused_gsmtc_apps:
            lbl = (self._paused_gsmtc_labels.get(aumid) or _extract_gsmtc_friendly_name(aumid)).strip()
            if lbl and lbl.lower() not in seen:
                seen.add(lbl.lower())
                labels.append(lbl)
        for _, _, lbl in self._ducked_sessions.values():
            clean_lbl = (lbl or "").strip()
            if clean_lbl and clean_lbl.lower() not in seen:
                seen.add(clean_lbl.lower())
                labels.append(clean_lbl)

        if len(labels) <= 2:
            self._hold_label = ", ".join(labels)
        else:
            self._hold_label = f"{labels[0]}, {labels[1]} (+{len(labels) - 2})"

    def _emit_state_changed(self, snapshot: Dict[str, Any]) -> None:
        cb = self._on_state_changed
        if cb:
            try:
                cb(
                    bool(snapshot["enabled"]),
                    bool(snapshot["active"]),
                    str(snapshot["mode"]),
                    str(snapshot["app"]),
                )
            except Exception as exc:
                logger.debug(f"[MediaLock] Error en callback on_state_changed: {exc}")

    def get_state_snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "enabled": bool(self.enabled),
                "active": bool(self.enabled and self._hold_active),
                "mode": str(self._hold_mode if (self.enabled and self._hold_active) else "none"),
                "app": str(self._hold_label if (self.enabled and self._hold_active) else ""),
            }

    def set_enabled(self, enabled: Any) -> Dict[str, Any]:
        clean_enabled = sanitize_media_auto_pause_enabled(enabled)
        need_release = False
        snapshot_to_emit: Optional[Dict[str, Any]] = None
        with self._lock:
            changed = (self.enabled != clean_enabled)
            self.enabled = clean_enabled
            if not clean_enabled and (
                self._hold_active
                or self._paused_gsmtc_apps
                or self._ducked_sessions
                or self._in_flight_fade_targets
            ):
                need_release = True
            elif changed:
                snapshot_to_emit = self.get_state_snapshot()

        if need_release:
            self.release_hold("disabled_by_user", immediate=True)
            return self.get_state_snapshot()

        if snapshot_to_emit is not None:
            self._emit_state_changed(snapshot_to_emit)
        return self.get_state_snapshot()

    def acquire_hold(self, reason: str = "") -> Dict[str, Any]:
        """
        Pausa sesiones GSMTC activas y atenúa sesiones Core Audio eRender no pausadas.
        Idempotente: si ya hay retención activa, conserva inventario/volúmenes base y solo captura sesiones nuevas.
        """
        snapshot_to_emit: Optional[Dict[str, Any]] = None
        with self._lock:
            if not self.enabled or sys.platform != "win32":
                return self.get_state_snapshot()

            prev_snapshot = self.get_state_snapshot()
            self._fade_generation += 1
            in_flight_snapshot = dict(self._in_flight_fade_targets)
            in_flight_meta = dict(self._in_flight_fade_meta)
            self._in_flight_fade_targets.clear()
            self._in_flight_fade_meta.clear()
            self._hold_reason = reason or self._hold_reason

            newly_paused = self._pause_gsmtc_sessions()
            if newly_paused:
                # Breve respiro de 25ms para drenaje de buffer antes de muestrear picos Core Audio
                time.sleep(0.025)

            paused_tokens: Set[str] = set()
            for aumid in self._paused_gsmtc_apps:
                paused_tokens.update(_build_aumid_match_tokens(aumid))

            self_pids = _get_self_process_tree_pids()
            newly_ducked = self._duck_core_audio_sessions(
                self_pids=self_pids,
                paused_gsmtc_tokens=paused_tokens,
                in_flight_targets=in_flight_snapshot,
                in_flight_meta=in_flight_meta,
            )

            self._recompute_hold_summary_locked()
            cur_snapshot = self.get_state_snapshot()

            if newly_paused or newly_ducked:
                paused_names = [self._paused_gsmtc_labels.get(a, a) for a in newly_paused]
                logger.info(
                    f"[MediaLock] Retención activa ({reason or 'hold'}): "
                    f"GSMTC_pausados={paused_names or '[]'} | ducked={newly_ducked or '[]'} | "
                    f"modo={cur_snapshot['mode']}"
                )
            if cur_snapshot != prev_snapshot:
                snapshot_to_emit = cur_snapshot

        if snapshot_to_emit is not None:
            self._emit_state_changed(snapshot_to_emit)
        return self.get_state_snapshot()

    def release_hold(self, reason: str = "", immediate: bool = False) -> Dict[str, Any]:
        """
        Libera de forma idempotente toda retención multimedia activa:
        - Reanuda vía GSMTC únicamente sesiones pausadas por Akai que sigan en estado Paused (5).
        - Restaura volumen Core Audio eRender con fade-in ~300 ms (o inmediato en shutdown/disable).
        """
        snapshot_to_emit: Optional[Dict[str, Any]] = None
        paused_apps: List[str] = []
        ducked_snapshot: Dict[str, Tuple[float, float, str]] = {}
        ducked_meta: Dict[str, Tuple[int, int, str, str]] = {}
        in_flight_snapshot: Dict[str, Tuple[float, float]] = {}
        in_flight_meta: Dict[str, Tuple[int, int, str, str]] = {}
        fade_gen = 0

        with self._lock:
            prev_snapshot = self.get_state_snapshot()
            paused_apps = list(self._paused_gsmtc_apps)
            ducked_snapshot = dict(self._ducked_sessions)
            ducked_meta = dict(self._ducked_session_meta)
            in_flight_snapshot = dict(self._in_flight_fade_targets)
            in_flight_meta = dict(self._in_flight_fade_meta)

            self._paused_gsmtc_apps.clear()
            self._paused_gsmtc_labels.clear()
            self._ducked_sessions.clear()
            self._ducked_session_meta.clear()
            self._hold_active = False
            self._hold_mode = "none"
            self._hold_label = ""
            self._hold_reason = reason or ""

            if immediate or ducked_snapshot:
                self._fade_generation += 1
                fade_gen = self._fade_generation
                self._in_flight_fade_targets.clear()
                self._in_flight_fade_meta.clear()

            if ducked_snapshot and not immediate:
                for sid, (orig_vol, applied_vol, _) in ducked_snapshot.items():
                    self._in_flight_fade_targets[sid] = (orig_vol, applied_vol)
                    if sid in ducked_meta:
                        self._in_flight_fade_meta[sid] = ducked_meta[sid]

            cur_snapshot = self.get_state_snapshot()
            if cur_snapshot != prev_snapshot:
                snapshot_to_emit = cur_snapshot

        resumed_names: List[str] = []
        if paused_apps and sys.platform == "win32":
            resumed_names = self._resume_gsmtc_sessions(paused_apps)

        if (ducked_snapshot or (immediate and in_flight_snapshot)) and sys.platform == "win32":
            if immediate:
                updates = {
                    sid: (applied_vol, orig_vol)
                    for sid, (orig_vol, applied_vol, _) in ducked_snapshot.items()
                }
                for sid, (orig_vol, last_fade_vol) in in_flight_snapshot.items():
                    if sid not in updates:
                        updates[sid] = (last_fade_vol, orig_vol)
                combined_meta = {**in_flight_meta, **ducked_meta}
                applied = self._apply_volume_updates_to_sessions(updates, fallback_meta=combined_meta)
                if len(applied) < len(updates):
                    logger.warning(f"[MediaLock] Restauración inmediata incompleta ({len(applied)}/{len(updates)}).")
            else:
                threading.Thread(
                    target=self._fade_in_worker,
                    args=(ducked_snapshot, ducked_meta, fade_gen),
                    daemon=True,
                ).start()

        if paused_apps or ducked_snapshot:
            ducked_names = [lbl for _, _, lbl in ducked_snapshot.values()]
            logger.info(
                f"[MediaLock] Retención liberada ({reason or 'release'}): "
                f"GSMTC_reanudados={resumed_names or '[]'} | ducked_restaurados={ducked_names or '[]'}"
            )

        if snapshot_to_emit is not None:
            self._emit_state_changed(snapshot_to_emit)
        return self.get_state_snapshot()
