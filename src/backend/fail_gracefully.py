"""
Catálogo tipificado de errores y manejo elegante (Fail Gracefully) para Akai OS Assistant.

Provee mensajes claros en español sin tracebacks, sanitización de secretos y rutas,
clasificadores deterministas para agy/Groq/red/modelo, tarjetas de diagnóstico para
Onboarding y respuestas compatibles con el contrato de 4 campos del Dock.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from akai_logger import log_akai_message


_SECRET_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bgsk_[A-Za-z0-9_-]{8,}\b"), "[CLAVE_GROQ_OCULTA]"),
    (re.compile(r"\bAIza[A-Za-z0-9_-]{12,}\b"), "[CLAVE_GOOGLE_OCULTA]"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{10,}\b"), "[CLAVE_API_OCULTA]"),
    (re.compile(r"(Bearer\s+)[A-Za-z0-9._-]{8,}", re.IGNORECASE), r"\1[TOKEN_OCULTO]"),
    (
        re.compile(
            r"((?:GROQ_API_KEY|PICOVOICE_ACCESS_KEY|API_KEY|ACCESS_KEY|TOKEN|SECRET)\s*[:=]\s*)([^\s\"']+)",
            re.IGNORECASE,
        ),
        r"\1[OCULTO]",
    ),
)

_TRACEBACK_RE = re.compile(r"Traceback\s*\(most recent call last\):[\s\S]*", re.IGNORECASE)
_WIN_PATH_RE = re.compile(r"[A-Za-z]:\\(?:[^\\/:*?\"<>|\r\n]+\\)*[^\\/:*?\"<>|\r\n]*")
_POSIX_HOME_RE = re.compile(r"/(?:Users|home|var|tmp|opt)/[^\s\"']+")

_MODEL_NOT_ALLOWED_RE = re.compile(
    r"(?:model[\s_-]*not[\s_-]*(?:allowed|found|supported|available)"
    r"|not\s+allowed\s+for\s+(?:your|this)\s+account"
    r"|permission\s+denied\s+for\s+model"
    r"|unsupported\s+model"
    r"|invalid\s+model"
    r"|not\s+available\s+on\s+(?:your|this)\s+plan"
    r"|insufficient\s+(?:tier|plan|permission).*model"
    r"|gemini-[a-z0-9._-]+[^\n]{0,80}(?:not\s+allowed|unauthorized|forbidden|permission|403|unavailable))",
    re.IGNORECASE,
)

_QUOTA_RE = re.compile(
    r"(RESOURCE_EXHAUSTED|Individual\s+quota\s+reached|quota[\s_-]*(?:limit[\s_-]*)?(?:exhausted|exceeded)"
    r"|(?:status|code|error|http)[\s:=]*429\b|too\s+many\s+requests|Resets?\s+in\s+(?:\d+\s*[dhms])+)",
    re.IGNORECASE,
)

_AUTH_RE = re.compile(
    r"(not\s+logged\s+in|login\s+required|unauthenticated|authentication\s+(?:failed|required|error)"
    r"|auth(?:entication)?\s+expired|invalid_grant|token\s+expired|re-?authenticate"
    r"|please\s+sign\s+in|run\s+[`'\"]?agy\s+login|no\s+credentials|unauthorized|\b401\b)",
    re.IGNORECASE,
)

_NETWORK_RE = re.compile(
    r"(timed?\s*out|timeout|econnrefused|enotfound|eai_again|getaddrinfo"
    r"|name\s+or\s+service\s+not\s+known|connection\s+(?:refused|reset|aborted|error)"
    r"|network\s+is\s+unreachable|temporary\s+failure\s+in\s+name\s+resolution"
    r"|failed\s+to\s+connect|ssl\s+error|dns\s+error|offline|no\s+internet)",
    re.IGNORECASE,
)

_BINARY_MISSING_RE = re.compile(
    r"(not\s+recognized\s+as\s+an\s+internal\s+or\s+external\s+command"
    r"|no\s+such\s+file\s+or\s+directory|filenotfounderror|cannot\s+find\s+the\s+file)",
    re.IGNORECASE,
)


ERROR_CATALOG: Dict[str, Dict[str, Any]] = {
    "AGY_NOT_FOUND": {
        "code": "AGY_NOT_FOUND",
        "title": "Antigravity CLI (agy) no encontrado",
        "cause": "No se encontró el ejecutable 'agy' en el PATH del sistema.",
        "steps": [
            "Instala Google Antigravity CLI en este equipo o verifica la carpeta de instalación.",
            "Asegúrate de que la ruta de 'agy.exe' esté agregada a la variable de entorno PATH.",
            "Cierra y vuelve a abrir el asistente o pulsa Re-auditar para confirmar.",
        ],
        "actions": ["retry", "show_guide"],
        "orb_text": "Falta Antigravity CLI (agy)",
        "voice_text": (
            "No encontré Antigravity en este equipo. "
            "Verifica que esté instalado y agregado al PATH del sistema."
        ),
    },
    "GOOGLE_AUTH_REQUIRED": {
        "code": "GOOGLE_AUTH_REQUIRED",
        "title": "Sesión de Google requerida o expirada",
        "cause": "Tu cuenta de Google en Antigravity no ha iniciado sesión o la sesión caducó.",
        "steps": [
            "Pulsa 'Iniciar sesión con Google' en el asistente o ejecuta 'agy login'.",
            "Completa el acceso en tu navegador con tu cuenta de Google.",
            "Al finalizar, pulsa 'Verificar conexión' para validar con 0 tokens.",
        ],
        "actions": ["login_google", "retry"],
        "orb_text": "Sesión de Google expirada",
        "voice_text": (
            "Tu sesión de Google en Antigravity expiró o no está iniciada. "
            "Abre el asistente inicial en Configuración para volver a iniciar sesión."
        ),
    },
    "GROQ_KEY_INVALID": {
        "code": "GROQ_KEY_INVALID",
        "title": "Clave de Groq inválida o rechazada",
        "cause": "El servicio de Groq rechazó la clave ingresada (401/403 o formato incorrecto).",
        "steps": [
            "Verifica que copiaste la clave completa sin caracteres faltantes (normalmente inicia con 'gsk_').",
            "Genera una nueva API Key gratuita desde console.groq.com si fue revocada.",
            "Si prefieres continuar sin ella por ahora, borra el campo y continúa.",
        ],
        "actions": ["retry", "skip", "show_guide"],
        "orb_text": "Clave de Groq inválida",
        "voice_text": "La clave de Groq ingresada no es válida. Revísala o continúa sin ella.",
    },
    "GROQ_KEY_MISSING": {
        "code": "GROQ_KEY_MISSING",
        "title": "Groq configurado como omitido",
        "cause": "No hay una GROQ_API_KEY activa en este momento.",
        "steps": [
            "Akai funcionará normalmente, pero los acuses rápidos dinámicos en caché quedan limitados a respuestas base.",
            "Puedes agregar tu clave gratuita más adelante desde el archivo .env o reabriendo el asistente.",
        ],
        "actions": ["skip", "show_guide"],
        "orb_text": "Sin clave Groq (modo base)",
        "voice_text": "Continuamos sin clave de Groq. Algunas capacidades de acuse dinámico quedarán en modo base.",
    },
    "NETWORK_OFFLINE": {
        "code": "NETWORK_OFFLINE",
        "title": "Sin conexión a internet o servicio inalcanzable",
        "cause": "No fue posible contactar con los servidores de Google, Groq o voz en la red actual.",
        "steps": [
            "Comprueba que tu Wi-Fi o cable Ethernet tenga acceso activo a internet.",
            "Si usas VPN o firewall restrictivo, verifica que no bloquee a Python o 'agy.exe'.",
            "Tus comandos locales (apps, luces y rutinas) siguen funcionando; pulsa Reintentar al recuperar red.",
        ],
        "actions": ["retry", "skip"],
        "orb_text": "Sin conexión a internet",
        "voice_text": (
            "No tengo conexión a internet en este momento. "
            "Revisa tu red para usar la nube; tus comandos locales siguen activos."
        ),
    },
    "QUOTA_EXHAUSTED": {
        "code": "QUOTA_EXHAUSTED",
        "title": "Cuota de uso temporalmente agotada",
        "cause": "Se alcanzó el límite de solicitudes de tu cuenta en la ventana actual (HTTP 429).",
        "steps": [
            "Espera al horario de renovación indicado en la pestaña Tokens de la Consola.",
            "Si estás usando el preset Máximo, considera cambiar al preset Eficiente en Configuración.",
            "Mientras tanto, los comandos locales Fast-Path siguen disponibles sin consumir cuota.",
        ],
        "actions": ["show_guide", "skip"],
        "orb_text": "Cuota de nube agotada",
        "voice_text": (
            "Se agotó temporalmente la cuota de la nube. "
            "Mientras se renueva, tus comandos locales siguen operativos."
        ),
    },
    "MODEL_NOT_ALLOWED": {
        "code": "MODEL_NOT_ALLOWED",
        "title": "Modelo avanzado no habilitado en tu cuenta",
        "cause": "Tu cuenta actual de Antigravity no tiene acceso al modelo extendido solicitado.",
        "steps": [
            "Akai cambia automáticamente al perfil base vigente para no interrumpir tu turno.",
            "Para evitar este aviso en futuros turnos, ajusta el preset desde Configuración.",
        ],
        "actions": ["retry", "show_guide"],
        "orb_text": "Usando perfil base",
        "voice_text": (
            "Tu cuenta no tiene habilitado el modelo extendido en este momento, "
            "así que usaré el perfil base disponible."
        ),
    },
    "AGY_OUTPUT_INVALID": {
        "code": "AGY_OUTPUT_INVALID",
        "title": "Respuesta inesperada de Antigravity",
        "cause": "El proceso 'agy' devolvió un formato incompleto o se interrumpió antes de responder.",
        "steps": [
            "Pulsa 'Verificar conexión' o repite la consulta en unos segundos.",
            "Si persiste, ejecuta 'Iniciar sesión con Google' para refrescar tu sesión.",
            "El detalle técnico quedó registrado de forma segura en logs/akai.log.",
        ],
        "actions": ["retry", "login_google"],
        "orb_text": "Error temporal de Antigravity",
        "voice_text": (
            "Antigravity devolvió una respuesta incompleta. "
            "Intenta de nuevo en unos segundos o verifica tu conexión."
        ),
    },
    "ENV_WRITE_ERROR": {
        "code": "ENV_WRITE_ERROR",
        "title": "No se pudo guardar el archivo .env",
        "cause": "El archivo .env está protegido contra escritura o bloqueado por otro programa.",
        "steps": [
            "Comprueba que '.env' no tenga atributo de solo lectura ni esté abierto con bloqueo exclusivo.",
            "Asegúrate de tener permisos de escritura sobre la carpeta de Akai y reintenta.",
        ],
        "actions": ["retry", "skip"],
        "orb_text": "Error al guardar .env",
        "voice_text": "No pude escribir en el archivo de entorno por permisos del sistema.",
    },
}


def sanitize_secret_leaks(text: Optional[str]) -> str:
    """Enmascara cualquier credencial o API Key detectada en cadenas de error o logs."""
    if not text:
        return ""
    cleaned = str(text)
    for pattern, repl in _SECRET_PATTERNS:
        cleaned = pattern.sub(repl, cleaned)
    return cleaned


def strip_tracebacks_and_paths(text: Optional[str]) -> str:
    """Elimina stacktraces y rutas internas crudas del sistema para mensajes al usuario."""
    if not text:
        return ""
    cleaned = sanitize_secret_leaks(str(text))
    cleaned = _TRACEBACK_RE.sub("", cleaned)
    cleaned = _WIN_PATH_RE.sub("[ruta local]", cleaned)
    cleaned = _POSIX_HOME_RE.sub("[ruta local]", cleaned)
    lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
    return " ".join(lines)[:240]


def mask_secret_value(secret: Optional[str]) -> str:
    """Devuelve representación enmascarada segura de una API Key para UI."""
    val = (secret or "").strip()
    if not val:
        return ""
    if len(val) <= 8:
        return "••••" + val[-2:] if len(val) > 2 else "••••"
    prefix = val[:4] if val.startswith("gsk_") else val[:2]
    return f"{prefix}••••{val[-4:]}"


def classify_agy_error(
    raw_text: Optional[str],
    returncode: Optional[int] = None,
    not_found: bool = False,
    timed_out: bool = False,
) -> str:
    """Clasifica deterministamente una incidencia de agy.exe en un código del catálogo."""
    if not_found:
        return "AGY_NOT_FOUND"
    text = sanitize_secret_leaks(raw_text or "")
    if _BINARY_MISSING_RE.search(text):
        return "AGY_NOT_FOUND"
    if _MODEL_NOT_ALLOWED_RE.search(text):
        return "MODEL_NOT_ALLOWED"
    if _QUOTA_RE.search(text):
        return "QUOTA_EXHAUSTED"
    if _AUTH_RE.search(text):
        return "GOOGLE_AUTH_REQUIRED"
    if timed_out or _NETWORK_RE.search(text):
        return "NETWORK_OFFLINE"
    if returncode not in (None, 0) and not text.strip():
        return "AGY_OUTPUT_INVALID"
    return "AGY_OUTPUT_INVALID"


def classify_groq_error(
    status_code: Optional[int] = None,
    raw_error: Optional[str] = None,
    missing: bool = False,
) -> str:
    """Clasifica deterministamente errores al validar GROQ_API_KEY."""
    if missing:
        return "GROQ_KEY_MISSING"
    if status_code in (401, 403):
        return "GROQ_KEY_INVALID"
    if status_code == 429:
        return "QUOTA_EXHAUSTED"
    text = sanitize_secret_leaks(raw_error or "").lower()
    if any(tok in text for tok in ("invalid_api_key", "invalid api key", "unauthorized", "forbidden", "401", "403")):
        return "GROQ_KEY_INVALID"
    if any(tok in text for tok in ("rate_limit", "rate limit", "quota", "429")):
        return "QUOTA_EXHAUSTED"
    if status_code is None or _NETWORK_RE.search(text):
        return "NETWORK_OFFLINE"
    return "GROQ_KEY_INVALID"


def build_error_card(code: str, detail: Optional[str] = None) -> Dict[str, Any]:
    """Construye una tarjeta estructurada y libre de tracebacks para la UI de Onboarding."""
    entry = ERROR_CATALOG.get(code, ERROR_CATALOG["AGY_OUTPUT_INVALID"])
    safe_hint = strip_tracebacks_and_paths(detail)
    orb = str(entry["orb_text"])[:60]
    return {
        "code": entry["code"],
        "title": entry["title"],
        "cause": entry["cause"],
        "steps": list(entry["steps"]),
        "actions": list(entry["actions"]),
        "orb_text": orb,
        "detail_hint": safe_hint,
    }


def format_runtime_dock_payload(code: str, extra_note: str = "") -> Dict[str, Any]:
    """Construye una respuesta en español compatible con el Dock (4 campos + metadatos)."""
    entry = ERROR_CATALOG.get(code, ERROR_CATALOG["AGY_OUTPUT_INVALID"])
    steps_md = "\n".join(f"- {step}" for step in entry["steps"])
    safe_note = strip_tracebacks_and_paths(extra_note)
    note_block = f"\n\n> [!NOTE]\n> {safe_note}" if safe_note else ""

    modulo_izquierdo = (
        f"### {entry['title']}\n\n"
        f"**Causa:** {entry['cause']}\n\n"
        f"**Cómo solucionarlo:**\n{steps_md}"
        f"{note_block}"
    )
    orb = str(entry["orb_text"]).strip()[:60]
    return {
        "voz": entry["voice_text"],
        "texto_orbe": orb,
        "modulo_izquierdo": modulo_izquierdo,
        "espera_respuesta": False,
        "error_code": entry["code"],
        "fail_gracefully": True,
    }


def build_model_fallback_notice(
    voz: str,
    modulo_izquierdo: Optional[str],
    failed_label: str = "el modelo avanzado",
    base_label: str = "el perfil base",
) -> Tuple[str, Optional[str]]:
    """Agrega un aviso dinámico de degradación segura Avanzado -> Base en voz y tarjeta visual."""
    failed_clean = str(failed_label or "el modelo avanzado").strip()
    base_clean = str(base_label or "el perfil base").strip()
    base_target = f"a{base_clean[1:]}" if base_clean.lower().startswith("el ") else f"a {base_clean}"
    notice_voice = (
        f"Tu cuenta no tiene acceso a {failed_clean} en este momento, "
        f"así que lo resolví con {base_clean}."
    )
    clean_voz = (voz or "").strip()
    updated_voz = f"{notice_voice} {clean_voz}".strip() if clean_voz else notice_voice

    callout = (
        "> [!NOTE]\n"
        f"> **Cambio automático {base_target}:** Tu cuenta no habilita `{failed_clean}` ahora mismo. "
        "Puedes ajustar el preset desde **Configuración (⚙)**."
    )
    if modulo_izquierdo and str(modulo_izquierdo).strip():
        updated_mod = f"{callout}\n\n{str(modulo_izquierdo).strip()}"
    else:
        updated_mod = callout
    return updated_voz, updated_mod


def build_neon_fallback_notice(
    voz: str,
    modulo_izquierdo: Optional[str],
) -> Tuple[str, Optional[str]]:
    """Wrapper retrocompatible que delega en `build_model_fallback_notice()`."""
    return build_model_fallback_notice(
        voz,
        modulo_izquierdo,
        failed_label="el modelo avanzado",
        base_label="el perfil base",
    )


def log_technical_error(
    module_name: str,
    code: str,
    raw_detail: Optional[str],
    repo_root: Optional[str] = None,
) -> None:
    """Registra silenciosamente el detalle técnico sanitizado en `logs/akai.log`."""
    safe_detail = sanitize_secret_leaks(raw_detail or "Sin detalle adicional.")
    log_akai_message(
        module_name,
        "ERROR",
        f"[{code}] {safe_detail}",
        repo_root=repo_root,
    )
