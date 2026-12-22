"""
Perfil Dinámico de Usuario y Clima Local Desacoplado (Spec 020).

Resuelve dinámicamente nombre, ubicación y pronombres desde `src/akai_brain/long_term_memory.json`
con caché en RAM validada por `(st_mtime_ns, st_size)` (< 0.1 ms en caliente), y consulta el clima
local dinámicamente mediante Open-Meteo Geocoding + Forecast API con caché persistente en `config.json`.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
import re
import threading
import unicodedata
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Set, Tuple

from bootstrap import _log_repo_message, load_config, resolve_repo_root, update_config_atomic


@dataclass(frozen=True)
class UserProfile:
    name: Optional[str] = None
    location_text: Optional[str] = None
    pronouns: Optional[str] = None


_PROFILE_CACHE_LOCK = threading.Lock()
_PROFILE_CACHE: Dict[str, Tuple[Tuple[int, int], UserProfile]] = {}

_NON_NAME_STOPWORDS: Set[str] = {
    "un", "una", "uno", "el", "la", "los", "las", "de", "del", "en",
    "muy", "persona", "desarrollador", "desarrolladora", "programador",
    "programadora", "estudiante", "ingeniero", "ingeniera", "usuario",
    "usuaria", "alguien", "nuevo", "nueva", "humano", "humana", "fan",
    "amante", "experto", "experta", "joven", "adulto", "adulta",
}

_NAME_EXPLICIT_RE = re.compile(
    r"(?:mi\s+nombre\s+es|me\s+llamo|nombre\s+del\s+usuario\s*[:=]|"
    r"el\s+usuario\s+se\s+llama|su\s+nombre\s+es|ll[aá]mame)\s+"
    r"([A-ZÁÉÍÓÚÜÑa-záéíóúüñ][A-Za-zÁÉÍÓÚÜÑáéíóúüñ'-]{1,29})",
    re.IGNORECASE,
)

# Sin re.IGNORECASE para exigir mayúscula inicial en el nombre tras "Soy/soy".
_NAME_SOY_RE = re.compile(
    r"(?:^|[.,;]\s*)(?:[Hh]ola,?\s+)?[Ss]oy\s+([A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]{1,25})(?:\s|,|\.|$)"
)

_LOCATION_EXPLICIT_RE = re.compile(
    r"(?:vivo\s+en|resido\s+en|estoy\s+en|soy\s+de|radico\s+en|"
    r"mi\s+ubicaci[oó]n\s+(?:es|:)|ubicaci[oó]n\s*[:=]|ciudad\s*[:=])\s*([^.;\n]+)",
    re.IGNORECASE,
)

_LOCATION_TITLE_RE = re.compile(r"ubicaci[oó]n|residencia|ciudad", re.IGNORECASE)
_CLAUSE_SPLIT_RE = re.compile(r"\s+(?:pero|desde)\s+|\s+y\s+(?=[a-záéíóúüñ])")

_GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
_GEO_GENERIC_WORDS: Set[str] = {
    "ciudad", "city", "de", "del", "la", "el", "las", "los",
    "provincia", "estado", "state", "region", "distrito", "municipio",
}


def _iter_ltm_entries(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    entries: List[Dict[str, Any]] = []
    for section in ("contexto_usuario", "reglas"):
        raw = data.get(section)
        if isinstance(raw, list):
            for item in raw:
                if isinstance(item, dict):
                    entries.append(item)
    return entries


def _normalize_extracted_name(raw_name: str) -> str:
    clean = raw_name.strip(" .,:;\"'")
    if clean.islower() and clean:
        return clean[0].upper() + clean[1:]
    return clean


def _is_nickname_entry(title: str, content: str) -> bool:
    combined = f"{title} {content}".lower()
    return (
        "apodo" in combined
        or "nickname" in combined
        or "en inglés" in combined
        or "en ingles" in combined
        or "en lugar de" in combined
    )


def _extract_name_from_ltm(data: Dict[str, Any]) -> Optional[str]:
    entries = _iter_ltm_entries(data)

    # Pasada 1: patrones explícitos ("Mi nombre es...", "Me llamo...")
    for entry in entries:
        title = str(entry.get("title", "")).strip()
        content = str(entry.get("content", "")).strip()
        if not content or _is_nickname_entry(title, content):
            continue
        match = _NAME_EXPLICIT_RE.search(content)
        if match:
            candidate = _normalize_extracted_name(match.group(1))
            if candidate and candidate.lower() not in _NON_NAME_STOPWORDS:
                return candidate

    # Pasada 2: patrón "Soy <NombreCapitalizado>" con guarda anti-stopword
    for entry in entries:
        title = str(entry.get("title", "")).strip()
        content = str(entry.get("content", "")).strip()
        if not content or _is_nickname_entry(title, content):
            continue
        match = _NAME_SOY_RE.search(content)
        if match:
            candidate = _normalize_extracted_name(match.group(1))
            if candidate and candidate.lower() not in _NON_NAME_STOPWORDS:
                return candidate

    # Pasada 3: fallback por título
    for entry in entries:
        title = str(entry.get("title", "")).strip()
        content = str(entry.get("content", "")).strip()
        if not content or _is_nickname_entry(title, content):
            continue
        if "nombre" in title.lower():
            tokens = re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ'-]+", content)
            if 1 <= len(tokens) <= 3:
                candidate = _normalize_extracted_name(tokens[0])
                if candidate and candidate.lower() not in _NON_NAME_STOPWORDS and candidate[0].isupper():
                    return candidate

    return None


def _extract_location_from_ltm(data: Dict[str, Any]) -> Optional[str]:
    entries = _iter_ltm_entries(data)

    for entry in entries:
        content = str(entry.get("content", "")).strip()
        if not content:
            continue
        match = _LOCATION_EXPLICIT_RE.search(content)
        if match:
            raw_loc = match.group(1).strip()
            raw_loc = _CLAUSE_SPLIT_RE.split(raw_loc, maxsplit=1)[0]
            clean_loc = raw_loc.strip(" .,:;\"'")
            if clean_loc:
                return clean_loc

    for entry in entries:
        title = str(entry.get("title", "")).strip()
        content = str(entry.get("content", "")).strip()
        if content and _LOCATION_TITLE_RE.search(title):
            if 1 <= len(content.split()) <= 6:
                clean_loc = content.strip(" .,:;\"'")
                if clean_loc:
                    return clean_loc

    return None


def _extract_pronouns_from_ltm(data: Dict[str, Any]) -> Optional[str]:
    for entry in _iter_ltm_entries(data):
        combined = f"{entry.get('title', '')} {entry.get('content', '')}".lower()
        if "pronombres masculinos" in combined or "trato masculino" in combined:
            return "masculino"
        if "pronombres femeninos" in combined or "trato femenino" in combined:
            return "femenino"
        if "pronombres neutros" in combined or "trato neutro" in combined:
            return "neutro"
    return None


def get_user_profile(
    repo_root: Optional[str] = None,
    ltm_path: Optional[str] = None,
) -> UserProfile:
    """
    Lee el perfil del usuario desde `long_term_memory.json` usando caché en RAM
    validada por `(st_mtime_ns, st_size)`. Retorna campos `None` si la LTM está vacía.
    """
    resolved_root = resolve_repo_root(repo_root)
    resolved_ltm = (
        os.path.abspath(ltm_path)
        if ltm_path
        else os.path.join(resolved_root, "src", "akai_brain", "long_term_memory.json")
    )

    try:
        st = os.stat(resolved_ltm)
    except OSError:
        return UserProfile()

    sig = (st.st_mtime_ns, st.st_size)
    with _PROFILE_CACHE_LOCK:
        cached = _PROFILE_CACHE.get(resolved_ltm)
        if cached is not None and cached[0] == sig:
            return cached[1]

    try:
        with open(resolved_ltm, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("La raíz de long_term_memory.json debe ser un objeto JSON.")
    except Exception as exc:
        _log_repo_message(resolved_root, "WARNING", f"[UserProfile] Error leyendo LTM '{resolved_ltm}': {exc}")
        return UserProfile()

    profile = UserProfile(
        name=_extract_name_from_ltm(data),
        location_text=_extract_location_from_ltm(data),
        pronouns=_extract_pronouns_from_ltm(data),
    )
    with _PROFILE_CACHE_LOCK:
        _PROFILE_CACHE[resolved_ltm] = (sig, profile)
    return profile


def clear_profile_cache() -> None:
    """Limpia la caché en RAM de perfiles de usuario (útil en diagnósticos)."""
    with _PROFILE_CACHE_LOCK:
        _PROFILE_CACHE.clear()


def _normalize_geo_tokens(text: str) -> Set[str]:
    if not text:
        return set()
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii").lower()
    return set(re.findall(r"[a-z0-9]+", ascii_text))


def _query_open_meteo_geocoding(query_text: str, count: int = 10) -> List[Dict[str, Any]]:
    params = urllib.parse.urlencode(
        {
            "name": query_text,
            "count": count,
            "language": "es",
            "format": "json",
        }
    )
    url = f"{_GEOCODING_URL}?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "AkaiAssistant/1.0"})
    with urllib.request.urlopen(req, timeout=3.0) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    results = payload.get("results")
    return results if isinstance(results, list) else []


def _geocode_location(location_text: str) -> Optional[Tuple[str, float, float]]:
    """
    Geocodifica una cadena de ubicación por segmentos de mayor especificidad a ciudad/país
    usando Open-Meteo Geocoding API (sin API keys).
    """
    segments = [seg.strip() for seg in location_text.split(",") if seg.strip()]
    if not segments:
        return None

    country_tokens = _normalize_geo_tokens(segments[-1]) if len(segments) >= 2 else set()

    for idx, seg in enumerate(segments):
        try:
            candidates = _query_open_meteo_geocoding(seg, count=10)
        except Exception:
            candidates = []

        if not candidates:
            continue

        is_last = idx == len(segments) - 1
        parent_segments = segments[idx + 1 : -1] if idx < len(segments) - 2 else []
        parent_tokens: Set[str] = set()
        for p_seg in parent_segments:
            parent_tokens |= (_normalize_geo_tokens(p_seg) - _GEO_GENERIC_WORDS)

        for item in candidates:
            lat = item.get("latitude")
            lon = item.get("longitude")
            if not (isinstance(lat, (int, float)) and isinstance(lon, (int, float))):
                continue

            if not is_last and country_tokens:
                meta = f"{item.get('country', '')} {item.get('admin1', '')} {item.get('admin2', '')}"
                if not country_tokens.issubset(_normalize_geo_tokens(meta)):
                    continue

            if parent_tokens:
                admin_meta = f"{item.get('admin1', '')} {item.get('admin2', '')} {item.get('admin3', '')}"
                if not (parent_tokens & _normalize_geo_tokens(admin_meta)):
                    continue

            raw_name = str(item.get("name") or seg).strip()
            if (
                country_tokens
                and not is_last
                and _normalize_geo_tokens(raw_name).issubset(country_tokens)
            ):
                display_city = seg
            else:
                display_city = raw_name
            return display_city, float(lat), float(lon)

    return None


def _map_weather_code_es(code: int) -> str:
    if code == 0:
        return "cielo despejado"
    if code in (1, 2):
        return "parcialmente nublado"
    if code == 3:
        return "nublado"
    if code in (45, 48):
        return "niebla dispersa"
    if code in (51, 53, 55, 56, 57):
        return "llovizna intermitente"
    if code in (61, 63, 65, 66, 67, 80, 81, 82):
        return "lluvia dispersa"
    if code in (95, 96, 99):
        return "tormenta eléctrica"
    return "clima templado"


def fetch_local_weather(
    location_text: Optional[str],
    repo_root: Optional[str] = None,
) -> Optional[Tuple[float, str, str]]:
    """
    Consulta el clima actual para `location_text` usando caché de coordenadas en `config.json`
    y las APIs públicas de Open-Meteo. Retorna `(temp_c, descripcion_es, display_city)` o `None`.
    """
    if not location_text or not str(location_text).strip():
        return None

    resolved_root = resolve_repo_root(repo_root)
    query = str(location_text).strip()

    display_city: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None

    try:
        cfg = load_config(repo_root=resolved_root)
        cache = cfg.get("weather_location_cache")
        if (
            isinstance(cache, dict)
            and cache.get("query") == query
            and isinstance(cache.get("display_city"), str)
            and isinstance(cache.get("lat"), (int, float))
            and isinstance(cache.get("lon"), (int, float))
        ):
            display_city = cache["display_city"].strip()
            lat = float(cache["lat"])
            lon = float(cache["lon"])
    except Exception:
        pass

    if lat is None or lon is None or not display_city:
        try:
            geocoded = _geocode_location(query)
        except Exception as exc:
            _log_repo_message(
                resolved_root,
                "WARNING",
                f"[UserProfile] Fallo geocodificando '{query}': {exc}",
            )
            return None

        if not geocoded:
            _log_repo_message(
                resolved_root,
                "WARNING",
                f"[UserProfile] No se encontraron coordenadas para ubicación '{query}'.",
            )
            return None

        display_city, lat, lon = geocoded
        try:
            update_config_atomic(
                {
                    "weather_location_cache": {
                        "query": query,
                        "display_city": display_city,
                        "lat": lat,
                        "lon": lon,
                    }
                },
                repo_root=resolved_root,
            )
        except Exception as cache_err:
            _log_repo_message(
                resolved_root,
                "WARNING",
                f"[UserProfile] No se pudo guardar weather_location_cache: {cache_err}",
            )

    try:
        url = (
            f"{_FORECAST_URL}?latitude={lat}&longitude={lon}"
            "&current=temperature_2m,weather_code"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "AkaiAssistant/1.0"})
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        current = data.get("current", {})
        temp = float(current.get("temperature_2m", 24.0))
        code = int(current.get("weather_code", 0))
        desc = _map_weather_code_es(code)
        return temp, desc, display_city
    except Exception as exc:
        _log_repo_message(
            resolved_root,
            "WARNING",
            f"[UserProfile] Error consultando clima Open-Meteo para '{display_city}': {exc}",
        )
        return None
