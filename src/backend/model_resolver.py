"""
Resolución Dinámica de Modelos Gemini y Validación de Preset Custom (Spec 040).

Módulo puro desacoplado de `core.py` (0 dependencias externas): parseo TSV de `agy models`,
exclusión de `orchestrator` y proveedores no-Gemini, caché atómica 24h con fallback seguro,
refresco daemon no bloqueante, roles automáticos, validación `Avanzado >= Base`, migración
retrocompatible de IDs legacy y etiquetas dinámicas de UI.
"""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import subprocess
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from akai_logger import log_akai_message
from bootstrap import load_config, resolve_repo_root, update_config_atomic

CACHE_SCHEMA_VERSION: int = 1
CACHE_TTL_SECONDS: float = 86400.0
DEFAULT_FETCH_TIMEOUT: float = 15.0
CREATE_NO_WINDOW: int = 0x08000000

EFFORT_ORDER: Dict[str, int] = {"none": 0, "low": 1, "medium": 2, "high": 3, "xhigh": 4, "max": 5}
_KNOWN_EFFORTS_RE = re.compile(r"-(none|low|medium|high|xhigh|max)$", re.IGNORECASE)
_LABEL_EFFORT_RE = re.compile(r"\s*\(([^)]+)\)\s*$")
_VERSION_PREFIX_RE = re.compile(r"^\d+(?:\.\d+)?-")
_SLUG_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")

# Familias consideradas legacy al elegir automáticamente `base` si existe reemplazo vigente.
_LEGACY_BASE_FAMILY_KEYS: Tuple[str, ...] = ("hydrogen",)

_CACHE_LOCK = threading.Lock()
_REFRESH_LOCK = threading.Lock()
_refresh_in_flight: bool = False


def _fmt_effort(effort: str) -> str:
    low = str(effort or "").strip().lower()
    return "XHigh" if low == "xhigh" else (low.capitalize() if low else "")


def _make_family(key: str, prefix: str, short: str, rank: int, efforts: Tuple[str, ...]) -> Dict[str, Any]:
    display = f"Gemini {short}"
    return {
        "family_key": key,
        "display_name": display,
        "short_name": short,
        "badge": short.upper(),
        "power_rank": rank,
        "efforts": [{"effort": e, "id": f"{prefix}-{e}", "label": f"{display} ({_fmt_effort(e)})"} for e in efforts],
    }


_STATIC_EMERGENCY_FAMILIES: List[Dict[str, Any]] = [
    _make_family("neon", "gemini-4-neon", "Neon", 3, ("low", "medium", "high", "xhigh")),
    _make_family("carbon", "gemini-4-carbon", "Carbon", 2, ("low", "medium", "high")),
    _make_family("helium", "gemini-helium", "Helium", 1, ("low", "medium", "high", "xhigh")),
    _make_family("hydrogen", "gemini-4-hydrogen", "Hydrogen", 0, ("low", "medium", "high", "xhigh")),
]


def _effort_rank(effort: Optional[str]) -> int:
    return EFFORT_ORDER.get(str(effort or "").strip().lower(), 99)


def _cache_path(repo_root: Optional[str] = None) -> str:
    return os.path.join(resolve_repo_root(repo_root), "src", "akai_brain", "models_cache.json")


def _emergency_catalog() -> Dict[str, Any]:
    return {
        "schema_version": CACHE_SCHEMA_VERSION,
        "fetched_at": 0.0,
        "source": "emergency_fallback",
        "families": copy.deepcopy(_STATIC_EMERGENCY_FAMILIES),
    }


def _sanitize_families(raw_families: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw_families, list):
        return []
    cleaned: List[Dict[str, Any]] = []
    seen_keys: set[str] = set()
    for fam in raw_families:
        if not isinstance(fam, dict):
            continue
        fam_key = str(fam.get("family_key") or "").strip().lower()
        display_name = str(fam.get("display_name") or "").strip()
        short_name = str(fam.get("short_name") or "").strip()
        raw_efforts = fam.get("efforts")
        if not fam_key or fam_key in seen_keys or not display_name or not short_name or not isinstance(raw_efforts, list):
            continue
        efforts: List[Dict[str, str]] = []
        seen_ids: set[str] = set()
        for eff in raw_efforts:
            if not isinstance(eff, dict):
                continue
            eid = str(eff.get("id") or "").strip()
            ef_name = str(eff.get("effort") or "").strip().lower()
            elabel = str(eff.get("label") or "").strip()
            if not eid or eid in seen_ids or ef_name not in EFFORT_ORDER:
                continue
            seen_ids.add(eid)
            efforts.append({"effort": ef_name, "id": eid, "label": elabel or f"{display_name} ({_fmt_effort(ef_name)})"})
        if not efforts:
            continue
        efforts.sort(key=lambda item: _effort_rank(item["effort"]))
        rank_raw = fam.get("power_rank")
        cleaned.append({
            "family_key": fam_key,
            "display_name": display_name,
            "short_name": short_name,
            "badge": str(fam.get("badge") or short_name.upper()).strip().upper(),
            "power_rank": int(rank_raw) if isinstance(rank_raw, (int, float)) else 0,
            "efforts": efforts,
        })
        seen_keys.add(fam_key)
    cleaned.sort(key=lambda item: item["power_rank"], reverse=True)
    return cleaned


def parse_agy_models_output(raw_text: str) -> List[Dict[str, Any]]:
    """
    Parsea la salida TSV de `agy models` (`id\\tDisplay Label`).
    Excluye `orchestrator` y proveedores no-Gemini, no asume `gemini-4-` y preserva orden.
    """
    if not raw_text or not isinstance(raw_text, str):
        return []
    family_order: List[str] = []
    buckets: Dict[str, Dict[str, Any]] = {}

    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line or "\t" not in line:
            continue
        model_id, display_label = (p.strip() for p in line.split("\t", 1))
        if not model_id or not display_label:
            continue
        id_low, label_low = model_id.lower(), display_label.lower()
        if not id_low.startswith("gemini-") or "orchestrator" in id_low or "orchestrator" in label_low:
            continue

        effort, base_id = "", model_id
        m_id_eff = _KNOWN_EFFORTS_RE.search(model_id)
        if m_id_eff:
            effort, base_id = m_id_eff.group(1).lower(), model_id[:m_id_eff.start()]

        display_name = display_label
        m_lbl_eff = _LABEL_EFFORT_RE.search(display_label)
        if m_lbl_eff:
            label_eff = m_lbl_eff.group(1).strip().lower()
            display_name = display_label[:m_lbl_eff.start()].strip()
            if not effort and label_eff in EFFORT_ORDER:
                effort = label_eff
        if effort not in EFFORT_ORDER:
            continue

        short_name = re.sub(r"^gemini\s+", "", display_name, flags=re.IGNORECASE).strip()
        if not short_name:
            short_name = _VERSION_PREFIX_RE.sub("", base_id[7:]).strip("-").replace("-", " ").title()
        display_name = display_name or f"Gemini {short_name}"

        raw_slug = _SLUG_NON_ALNUM_RE.sub("-", short_name.lower()).strip("-") or _SLUG_NON_ALNUM_RE.sub(
            "-", _VERSION_PREFIX_RE.sub("", base_id[7:]).lower()
        ).strip("-")
        base_prefix_key = base_id.lower()
        family_key = raw_slug
        if family_key in buckets and buckets[family_key]["_prefix"] != base_prefix_key:
            family_key = _SLUG_NON_ALNUM_RE.sub("-", base_id[7:].lower()).strip("-")

        if family_key not in buckets:
            family_order.append(family_key)
            buckets[family_key] = {
                "_prefix": base_prefix_key, "family_key": family_key, "display_name": display_name,
                "short_name": short_name, "badge": short_name.upper(), "efforts_by_name": {},
            }
        buckets[family_key]["efforts_by_name"].setdefault(
            effort, {"effort": effort, "id": model_id, "label": display_label}
        )

    total = len(family_order)
    return [
        {
            "family_key": buckets[k]["family_key"],
            "display_name": buckets[k]["display_name"],
            "short_name": buckets[k]["short_name"],
            "badge": buckets[k]["badge"],
            "power_rank": total - 1 - idx,
            "efforts": sorted(buckets[k]["efforts_by_name"].values(), key=lambda e: _effort_rank(e["effort"])),
        }
        for idx, k in enumerate(family_order)
    ]


def _resolve_agy_bin() -> Optional[str]:
    try:
        from agy_auth_session import resolve_agy_bin_live
        found = resolve_agy_bin_live()
        if found:
            return found
    except Exception:
        pass
    for name in ("agy", "agy.exe"):
        found = shutil.which(name)
        if found:
            return found
    for raw_path in (
        r"%LOCALAPPDATA%\Programs\antigravity-cli\agy.exe",
        r"%LOCALAPPDATA%\Programs\Antigravity\agy.exe",
        r"%LOCALAPPDATA%\agy\agy.exe",
        r"%USERPROFILE%\.local\bin\agy.exe",
        r"%ProgramFiles%\Antigravity\agy.exe",
    ):
        expanded = os.path.expandvars(raw_path)
        if expanded and os.path.isfile(expanded):
            return expanded
    return None


def _write_json_atomic(target_path: str, payload: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    tmp_path = f"{target_path}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8", newline="\r\n") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, target_path)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def load_catalog_cache(repo_root: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Carga y valida `src/akai_brain/models_cache.json`. Retorna `None` si falta o es inválido."""
    path = _cache_path(repo_root)
    if not os.path.exists(path):
        return None
    try:
        with _CACHE_LOCK:
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
        if not isinstance(raw, dict) or raw.get("schema_version") != CACHE_SCHEMA_VERSION:
            return None
        families = _sanitize_families(raw.get("families"))
        if not families:
            return None
        fetched = raw.get("fetched_at", 0.0)
        return {
            "schema_version": CACHE_SCHEMA_VERSION,
            "fetched_at": float(fetched) if isinstance(fetched, (int, float)) else 0.0,
            "source": str(raw.get("source") or "agy_models"),
            "families": families,
        }
    except Exception:
        return None


def save_catalog_cache(
    families: List[Dict[str, Any]],
    repo_root: Optional[str] = None,
    source: str = "agy_models",
    fetched_at: Optional[float] = None,
) -> Optional[Dict[str, Any]]:
    cleaned = _sanitize_families(families)
    if not cleaned:
        return None
    payload = {
        "schema_version": CACHE_SCHEMA_VERSION,
        "fetched_at": float(time.time() if fetched_at is None else fetched_at),
        "source": str(source or "agy_models"),
        "families": cleaned,
    }
    try:
        with _CACHE_LOCK:
            _write_json_atomic(_cache_path(repo_root), payload)
        return payload
    except Exception as exc:
        log_akai_message("ModelResolver", "ERROR", f"Error guardando caché de modelos: {exc}", repo_root=repo_root)
        return None


def is_cache_fresh(
    catalog: Optional[Dict[str, Any]],
    now: Optional[float] = None,
    ttl_seconds: float = CACHE_TTL_SECONDS,
) -> bool:
    if not isinstance(catalog, dict) or catalog.get("source") == "emergency_fallback":
        return False
    fetched = catalog.get("fetched_at")
    if not isinstance(fetched, (int, float)) or fetched <= 0:
        return False
    age = float(time.time() if now is None else now) - float(fetched)
    return 0.0 <= age < float(ttl_seconds)


def get_models_catalog(repo_root: Optional[str] = None) -> Dict[str, Any]:
    """Retorna el catálogo desde caché local o fallback de emergencia (0 bloqueo de red)."""
    cached = load_catalog_cache(repo_root)
    return cached if cached is not None else _emergency_catalog()


def fetch_models_catalog(timeout: float = DEFAULT_FETCH_TIMEOUT) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
    """Ejecuta `agy models` silenciosamente (`DEVNULL`, `CREATE_NO_WINDOW`)."""
    agy_bin = _resolve_agy_bin()
    if not agy_bin:
        return None, "No se encontró el ejecutable 'agy' en el sistema."
    try:
        proc = subprocess.run(
            [agy_bin, "models"], stdin=subprocess.DEVNULL, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=max(2.0, float(timeout)), creationflags=CREATE_NO_WINDOW,
        )
    except subprocess.TimeoutExpired:
        return None, "Tiempo de espera agotado al consultar 'agy models'."
    except FileNotFoundError:
        return None, "No se encontró el ejecutable 'agy' en el sistema."
    except Exception as exc:
        return None, f"Error ejecutando 'agy models': {exc}"

    if proc.returncode != 0:
        return None, f"'agy models' terminó con código {proc.returncode}: {(proc.stderr or proc.stdout or '').strip()[:180]}"
    families = parse_agy_models_output(proc.stdout or "")
    return (families, None) if families else (None, "La salida de 'agy models' no contiene familias Gemini válidas.")


def refresh_models_catalog_now(
    repo_root: Optional[str] = None,
    timeout: float = DEFAULT_FETCH_TIMEOUT,
) -> Dict[str, Any]:
    """Refresca síncronamente desde `agy models` con fallback a `stale_cache` o emergencia."""
    resolved = resolve_repo_root(repo_root)
    families, err = fetch_models_catalog(timeout=timeout)
    if families:
        saved = save_catalog_cache(families, repo_root=resolved, source="agy_models")
        if saved is not None:
            log_akai_message("ModelResolver", "INFO", f"Catálogo actualizado ({len(saved['families'])} familias Gemini).", repo_root=resolved)
            return {"ok": True, "updated": True, "source": "agy_models", "catalog": saved, "error": None}
        err = "No se pudo guardar el archivo de caché local."

    if err:
        log_akai_message("ModelResolver", "WARNING", f"Refresco de modelos fallido: {err}", repo_root=resolved)
    stale = load_catalog_cache(resolved)
    if stale is not None:
        return {"ok": False, "updated": False, "source": "stale_cache", "catalog": stale, "error": err or "Se conservó la caché previa."}
    return {"ok": False, "updated": False, "source": "emergency_fallback", "catalog": _emergency_catalog(), "error": err or "Fallback de emergencia activo."}


def schedule_background_refresh(
    repo_root: Optional[str] = None,
    on_updated: Optional[Callable[[Dict[str, Any]], None]] = None,
    ttl_seconds: float = CACHE_TTL_SECONDS,
    force: bool = False,
) -> bool:
    """Programa un refresco daemon no bloqueante si la caché falta o superó el TTL."""
    global _refresh_in_flight
    resolved = resolve_repo_root(repo_root)
    if not force and is_cache_fresh(load_catalog_cache(resolved), ttl_seconds=ttl_seconds):
        return False
    with _REFRESH_LOCK:
        if _refresh_in_flight:
            return False
        _refresh_in_flight = True

    def _worker() -> None:
        global _refresh_in_flight
        try:
            res = refresh_models_catalog_now(repo_root=resolved)
            if res.get("updated") and callable(on_updated):
                try:
                    on_updated(res["catalog"])
                except Exception as cb_exc:
                    log_akai_message("ModelResolver", "WARNING", f"Callback post-refresco falló: {cb_exc}", repo_root=resolved)
        finally:
            with _REFRESH_LOCK:
                _refresh_in_flight = False

    threading.Thread(target=_worker, name="AkaiModelCatalogRefresh", daemon=True).start()
    return True


def _get_families_desc(catalog: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    cleaned = _sanitize_families(catalog.get("families") if isinstance(catalog, dict) else None)
    return cleaned if cleaned else copy.deepcopy(_STATIC_EMERGENCY_FAMILIES)


def resolve_auto_roles(catalog: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Resuelve `(base_family, advanced_family)`:
    - `advanced`: primera familia Gemini elegible (`power_rank` máximo).
    - `base`: familia ligera vigente no-flagship y no-legacy (p. ej. Helium sobre Hydrogen).
    """
    families_desc = _get_families_desc(catalog)
    adv_family = families_desc[0]
    if len(families_desc) == 1:
        return adv_family, adv_family
    non_flagship = families_desc[1:]
    preferred = [f for f in non_flagship if f["family_key"] not in _LEGACY_BASE_FAMILY_KEYS]
    return (preferred[-1] if preferred else non_flagship[-1]), adv_family


def pick_effort(family: Dict[str, Any], preferred_effort: str = "low") -> Dict[str, str]:
    efforts = sorted(family["efforts"], key=lambda e: _effort_rank(e["effort"]))
    pref = str(preferred_effort or "low").strip().lower()
    for item in efforts:
        if item["effort"] == pref:
            return item
    pref_rank = _effort_rank(pref)
    prefer_lower = pref_rank <= _effort_rank("low")
    return min(efforts, key=lambda e: (abs(_effort_rank(e["effort"]) - pref_rank), _effort_rank(e["effort"]) if prefer_lower else -_effort_rank(e["effort"])))


def find_model_entry(catalog: Optional[Dict[str, Any]], model_id: Optional[str]) -> Optional[Dict[str, Any]]:
    target = str(model_id or "").strip().lower()
    if not target:
        return None
    for fam in _get_families_desc(catalog):
        for eff in fam["efforts"]:
            if eff["id"].lower() == target:
                return {
                    "id": eff["id"], "label": eff["label"], "effort": eff["effort"],
                    "effort_rank": _effort_rank(eff["effort"]), "family_key": fam["family_key"],
                    "display_name": fam["display_name"], "short_name": fam["short_name"],
                    "badge": fam["badge"], "power_rank": fam["power_rank"],
                }
    return None


def _pub(entry: Optional[Dict[str, Any]]) -> Optional[Dict[str, str]]:
    if not entry:
        return None
    return {k: entry[k] for k in ("id", "family_key", "short_name", "effort", "label")}


def validate_custom_selection(
    catalog: Optional[Dict[str, Any]],
    base_model_id: Optional[str],
    advanced_model_id: Optional[str],
) -> Dict[str, Any]:
    """Valida jerarquía `Avanzado >= Base` comparando `(power_rank, effort_rank)`."""
    base_e = find_model_entry(catalog, base_model_id)
    adv_e = find_model_entry(catalog, advanced_model_id)
    if not base_e or not adv_e:
        return {
            "ok": False, "relation": "invalid_model", "warning": None,
            "error": "Al menos uno de los modelos elegidos no existe en el catálogo actual.",
            "base": _pub(base_e), "advanced": _pub(adv_e),
        }
    b_score = (int(base_e["power_rank"]), int(base_e["effort_rank"]))
    a_score = (int(adv_e["power_rank"]), int(adv_e["effort_rank"]))
    if a_score > b_score:
        return {"ok": True, "relation": "greater", "warning": None, "error": None, "base": _pub(base_e), "advanced": _pub(adv_e)}
    if a_score == b_score:
        return {
            "ok": True, "relation": "equal", "error": None, "base": _pub(base_e), "advanced": _pub(adv_e),
            "warning": "Base y Avanzado usan exactamente el mismo modelo y esfuerzo. Es válido, pero no habrá escalamiento en turnos complejos.",
        }
    return {
        "ok": False, "relation": "lower", "warning": None, "base": _pub(base_e), "advanced": _pub(adv_e),
        "error": f"El modelo Avanzado ({adv_e['short_name']} {_fmt_effort(adv_e['effort'])}) no puede ser inferior al Base ({base_e['short_name']} {_fmt_effort(base_e['effort'])}).",
    }


def default_custom_models(catalog: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    base_fam, adv_fam = resolve_auto_roles(catalog)
    b, a = pick_effort(base_fam, "high"), pick_effort(adv_fam, "high")
    return {"base_model": b["id"], "base_effort": b["effort"], "advanced_model": a["id"], "advanced_effort": a["effort"], "enable_lighting_mcp": False}


def validate_custom_models_payload(
    raw_custom: Any,
    catalog: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any]]:
    if not isinstance(raw_custom, dict):
        return None, {"ok": False, "relation": "invalid_model", "warning": None, "error": "Falta la configuración de modelos personalizados.", "base": None, "advanced": None}
    validation = validate_custom_selection(catalog, str(raw_custom.get("base_model") or "").strip(), str(raw_custom.get("advanced_model") or "").strip())
    if not validation["ok"]:
        return None, validation
    return {
        "base_model": validation["base"]["id"], "base_effort": validation["base"]["effort"],
        "advanced_model": validation["advanced"]["id"], "advanced_effort": validation["advanced"]["effort"],
        "enable_lighting_mcp": bool(raw_custom.get("enable_lighting_mcp", False)), "user_selected": True,
    }, validation


def _extract_effort_hint(model_id: str, effort_field: str, fallback: str) -> str:
    ef = effort_field.strip().lower()
    if ef in EFFORT_ORDER:
        return ef
    m = _KNOWN_EFFORTS_RE.search(model_id.strip())
    return m.group(1).lower() if m else fallback


def migrate_legacy_model_config(repo_root: Optional[str] = None, catalog: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Migra silenciosamente IDs legacy/retirados en `config.json["custom_models"]` sin perder `consumption_preset`."""
    resolved = resolve_repo_root(repo_root)
    active_cat = catalog if isinstance(catalog, dict) else get_models_catalog(resolved)
    cfg = load_config(repo_root=resolved)
    raw_custom = cfg.get("custom_models") if isinstance(cfg, dict) else None
    if not isinstance(raw_custom, dict):
        return {"ok": True, "migrated": False, "custom_models": None}

    base_fam, adv_fam = resolve_auto_roles(active_cat)
    user_selected = bool(raw_custom.get("user_selected", False))

    def _fix(mid: Any, eff: Any, fam: Dict[str, Any], default_eff: str) -> Tuple[Dict[str, str], bool]:
        hint = _extract_effort_hint(str(mid or ""), str(eff or ""), default_eff)
        entry = find_model_entry(active_cat, str(mid or ""))
        if entry is not None:
            if entry["family_key"] in _LEGACY_BASE_FAMILY_KEYS and fam["family_key"] not in _LEGACY_BASE_FAMILY_KEYS and not user_selected:
                pick = pick_effort(fam, hint)
                return {"id": pick["id"], "effort": pick["effort"]}, True
            return {"id": entry["id"], "effort": entry["effort"]}, False
        pick = pick_effort(fam, hint)
        return {"id": pick["id"], "effort": pick["effort"]}, True

    new_base, ch_b = _fix(raw_custom.get("base_model"), raw_custom.get("base_effort"), base_fam, "low")
    new_adv, ch_a = _fix(raw_custom.get("advanced_model"), raw_custom.get("advanced_effort"), adv_fam, "high")
    changed = ch_b or ch_a

    if not validate_custom_selection(active_cat, new_base["id"], new_adv["id"])["ok"]:
        pick = pick_effort(adv_fam, "high")
        new_adv = {"id": pick["id"], "effort": pick["effort"]}
        if not validate_custom_selection(active_cat, new_base["id"], new_adv["id"])["ok"]:
            new_adv = dict(new_base)
        changed = True

    updated: Dict[str, Any] = {
        "base_model": new_base["id"], "base_effort": new_base["effort"],
        "advanced_model": new_adv["id"], "advanced_effort": new_adv["effort"],
        "enable_lighting_mcp": bool(raw_custom.get("enable_lighting_mcp", False)),
    }
    if user_selected and not changed:
        updated["user_selected"] = True
    if changed:
        update_config_atomic({"custom_models": updated}, repo_root=resolved)
        log_akai_message("ModelResolver", "INFO", f"custom_models migrado: {updated['base_model']} / {updated['advanced_model']}.", repo_root=resolved)
    return {"ok": True, "migrated": changed, "custom_models": updated}


def resolve_custom_effective_models(
    catalog: Optional[Dict[str, Any]] = None,
    custom_models: Optional[Dict[str, Any]] = None,
    repo_root: Optional[str] = None,
) -> Dict[str, Any]:
    active_cat = catalog if isinstance(catalog, dict) else get_models_catalog(repo_root)
    raw = custom_models
    if raw is None:
        cfg = load_config(repo_root=resolve_repo_root(repo_root))
        raw = cfg.get("custom_models") if isinstance(cfg, dict) else None
    if not isinstance(raw, dict):
        return default_custom_models(active_cat)
    b_e = find_model_entry(active_cat, str(raw.get("base_model") or ""))
    a_e = find_model_entry(active_cat, str(raw.get("advanced_model") or ""))
    if b_e and a_e and validate_custom_selection(active_cat, b_e["id"], a_e["id"])["ok"]:
        return {
            "base_model": b_e["id"], "base_effort": b_e["effort"],
            "advanced_model": a_e["id"], "advanced_effort": a_e["effort"],
            "enable_lighting_mcp": bool(raw.get("enable_lighting_mcp", False)),
        }
    base_fam, adv_fam = resolve_auto_roles(active_cat)
    b_pick = pick_effort(base_fam, _extract_effort_hint(str(raw.get("base_model") or ""), str(raw.get("base_effort") or ""), "high"))
    a_pick = pick_effort(adv_fam, _extract_effort_hint(str(raw.get("advanced_model") or ""), str(raw.get("advanced_effort") or ""), "high"))
    if not validate_custom_selection(active_cat, b_pick["id"], a_pick["id"])["ok"]:
        b_pick, a_pick = pick_effort(base_fam, "low"), pick_effort(base_fam, "high")
    return {
        "base_model": b_pick["id"], "base_effort": b_pick["effort"],
        "advanced_model": a_pick["id"], "advanced_effort": a_pick["effort"],
        "enable_lighting_mcp": bool(raw.get("enable_lighting_mcp", False)),
    }


def resolve_preset_profiles(
    preset: str,
    catalog: Optional[Dict[str, Any]] = None,
    custom_models: Optional[Dict[str, Any]] = None,
    repo_root: Optional[str] = None,
) -> Dict[str, Tuple[str, str]]:
    active_cat = catalog if isinstance(catalog, dict) else get_models_catalog(repo_root)
    norm = str(preset or "efficient").strip().lower()
    base_fam, adv_fam = resolve_auto_roles(active_cat)
    if norm == "maximum":
        low, high = pick_effort(base_fam, "high"), pick_effort(adv_fam, "high")
        return {"LOW": (low["id"], low["effort"]), "HIGH": (high["id"], high["effort"])}
    if norm == "custom":
        eff = resolve_custom_effective_models(active_cat, custom_models, repo_root=repo_root)
        return {"LOW": (eff["base_model"], eff["base_effort"]), "HIGH": (eff["advanced_model"], eff["advanced_effort"])}
    low, high = pick_effort(base_fam, "low"), pick_effort(base_fam, "high")
    return {"LOW": (low["id"], low["effort"]), "HIGH": (high["id"], high["effort"])}


def _short_pair(entry: Optional[Dict[str, Any]], fallback: str) -> str:
    return f"{entry['short_name']} {_fmt_effort(entry['effort'])}".strip() if entry else fallback


def build_preset_summaries(
    catalog: Optional[Dict[str, Any]] = None,
    custom_models: Optional[Dict[str, Any]] = None,
    repo_root: Optional[str] = None,
) -> Dict[str, Dict[str, Any]]:
    active_cat = catalog if isinstance(catalog, dict) else get_models_catalog(repo_root)
    ep = resolve_preset_profiles("efficient", active_cat, repo_root=repo_root)
    mp = resolve_preset_profiles("maximum", active_cat, repo_root=repo_root)
    ce = resolve_custom_effective_models(active_cat, custom_models, repo_root=repo_root)
    el = _short_pair(find_model_entry(active_cat, ep["LOW"][0]), ep["LOW"][0])
    eh = _short_pair(find_model_entry(active_cat, ep["HIGH"][0]), ep["HIGH"][0])
    ml = _short_pair(find_model_entry(active_cat, mp["LOW"][0]), mp["LOW"][0])
    mh = _short_pair(find_model_entry(active_cat, mp["HIGH"][0]), mp["HIGH"][0])
    cl = _short_pair(find_model_entry(active_cat, ce["base_model"]), ce["base_model"])
    ch = _short_pair(find_model_entry(active_cat, ce["advanced_model"]), ce["advanced_model"])
    mcp_note = "MCP de iluminación activo" if ce["enable_lighting_mcp"] else "MCP de iluminación apagado"
    return {
        "efficient": {"title": "Eficiente", "low_label": el, "high_label": eh, "tooltip": f"Modo ahorro de tokens ({el} / {eh})", "desc": f"Usa {el} como base y {eh} en consultas complejas, con MCPs opcionales apagados para ahorrar cuota."},
        "maximum": {"title": "Máximo", "low_label": ml, "high_label": mh, "tooltip": f"Modo inteligencia máxima ({ml} / {mh})", "desc": f"Usa {ml} como base y {mh} en análisis profundo, con herramientas completas de iluminación MCP activas."},
        "custom": {"title": "Custom", "low_label": cl, "high_label": ch, "tooltip": f"Configuración personalizada ({cl} / {ch})", "desc": f"Base: {cl} · Avanzado: {ch} · {mcp_note}."},
    }


def build_ui_model_labels(
    preset: str = "efficient",
    catalog: Optional[Dict[str, Any]] = None,
    custom_models: Optional[Dict[str, Any]] = None,
    repo_root: Optional[str] = None,
) -> Dict[str, Any]:
    active_cat = catalog if isinstance(catalog, dict) else get_models_catalog(repo_root)
    norm = str(preset or "efficient").strip().lower()
    if norm not in ("efficient", "maximum", "custom"):
        norm = "efficient"
    profiles = resolve_preset_profiles(norm, active_cat, custom_models, repo_root=repo_root)
    low_id, high_id = profiles["LOW"][0], profiles["HIGH"][0]
    low_e, high_e = find_model_entry(active_cat, low_id), find_model_entry(active_cat, high_id)
    low_fam = low_e["short_name"] if low_e else "Base"
    high_fam = high_e["short_name"] if high_e else "Avanzado"
    summaries = build_preset_summaries(active_cat, custom_models, repo_root=repo_root)
    enable_mcp = False if norm == "efficient" else True if norm == "maximum" else bool(resolve_custom_effective_models(active_cat, custom_models, repo_root=repo_root)["enable_lighting_mcp"])
    return {
        "title": summaries[norm]["title"],
        "low_label": _short_pair(low_e, low_id),
        "high_label": _short_pair(high_e, high_id),
        "low_model": low_id,
        "high_model": high_id,
        "low_family": low_fam,
        "high_family": high_fam,
        "advanced_badge": high_e["badge"] if high_e else high_fam.upper(),
        "profile_low": f"Base · {low_fam}",
        "profile_high": f"Avanzado · {high_fam}",
        "efficient_desc": summaries["efficient"]["desc"],
        "maximum_desc": summaries["maximum"]["desc"],
        "custom_desc": summaries["custom"]["desc"],
        "enable_lighting_mcp": enable_mcp,
        "preset_tooltips": {k: v["tooltip"] for k, v in summaries.items()},
    }
