import asyncio
import base64
import logging
import os
import re
from typing import Optional, Union
import dotenv

import groq
import edge_tts
import edge_tts.communicate

from user_profile import get_user_profile

# Cargar variables de entorno desde .env
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
env_path = os.path.join(project_root, '.env')
if os.path.exists(env_path):
    dotenv.load_dotenv(env_path)

# Asegurar existencia de carpeta de logs
logs_dir = os.path.join(project_root, 'logs')
os.makedirs(logs_dir, exist_ok=True)
log_file = os.path.join(logs_dir, 'akai.log')

# Logger ligero para acuse inmediato
logger = logging.getLogger("InstantAck")
if not logger.handlers:
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    formatter = logging.Formatter('[%(asctime)s] [%(name)s] [%(levelname)s] %(message)s')
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.setLevel(logging.INFO)

def sanitize_ack_orb_text(text: str, max_chars: int = 60) -> str:
    """
    Truncamiento defensivo para el orbe de estado (≤ 60 caracteres) con elipsis (RF-5, RNF-5).
    """
    if not text:
        return ""
    clean = re.sub(r'[\r\n\t]+', ' ', str(text)).strip()
    clean = clean.strip('"\'`')
    if len(clean) > max_chars:
        return clean[:max_chars - 3].rstrip() + "..."
    return clean

# ==============================================================================
# HF-013: DETECCIÓN DINÁMICA DE IDIOMA Y PARCHE SSML (ESPAÑOL PRIMERO / SPANGLISH)
# ==============================================================================
SPANISH_CHARS_RE = re.compile(r"[áéíóúüñ¿¡]", re.IGNORECASE)

SPANISH_WORDS = {
    "el", "la", "los", "las", "un", "una", "unos", "unas", "del", "al", "por",
    "para", "con", "como", "pero", "este", "esta", "estos", "estas", "esto",
    "ese", "esa", "esos", "esas", "eso", "aquel", "aquella", "aquellos", "aquellas",
    "que", "qué", "cuando", "cuándo", "donde", "dónde", "quien", "quién", "quienes",
    "cual", "cuál", "cuales", "cuáles", "como", "cómo", "mas", "más", "muy",
    "mucho", "muchos", "mucha", "muchas", "poco", "pocos", "poca", "pocas",
    "todo", "todos", "toda", "todas", "nada", "nadie", "nunca", "siempre",
    "también", "tampoco", "está", "están", "estaba", "estaban", "estamos", "estoy",
    "es", "son", "era", "eran", "fue", "fueron", "será", "sería", "sido", "siendo",
    "hay", "había", "hubo", "habrá", "hacer", "hace", "hacen", "hizo", "hicieron",
    "hice", "hago", "tener", "tengo", "tienes", "tiene", "tenemos", "tienen",
    "decir", "dice", "dicen", "dijo", "dijeron", "ir", "voy", "vas", "va", "vamos",
    "van", "fui", "fuimos", "hola", "adiós", "gracias", "bueno", "buenos", "buenas",
    "listo", "claro", "seguro", "entendido", "aquí", "acá", "allí", "allá", "ahora",
    "ya", "después", "antes", "entonces", "tu", "tus", "mi", "mis", "su", "sus",
    "nuestro", "nuestra", "nuestros", "nuestras", "yo", "tú", "él", "ella", "ellos",
    "ellas", "nosotros", "usted", "ustedes", "te", "se", "nos", "me", "le", "les",
    "lo", "la", "los", "las", "o", "u", "e", "y", "ni", "si", "sí", "porque",
    "sino", "aunque", "bien", "sin", "sobre", "tras", "durante", "hasta", "hacia"
}

ENGLISH_WORDS = {
    "the", "is", "are", "was", "were", "been", "being", "have", "has", "had",
    "having", "do", "does", "did", "doing", "will", "would", "shall", "should",
    "can", "could", "may", "might", "must", "i", "you", "he", "she", "it",
    "we", "they", "them", "their", "theirs", "themselves", "him", "his",
    "himself", "her", "hers", "herself", "its", "itself", "my", "myself", "mine",
    "our", "ours", "ourselves", "your", "yours", "yourself", "yourselves",
    "this", "that", "these", "those", "which", "who", "whom", "whose", "what",
    "whatever", "when", "where", "why", "how", "and", "but", "because",
    "although", "since", "unless", "while", "whereas", "of", "at", "by", "for",
    "with", "about", "against", "between", "into", "through", "during", "before",
    "after", "above", "below", "from", "up", "down", "in", "out", "on", "off",
    "over", "under", "again", "further", "then", "once", "here", "there", "all",
    "any", "both", "each", "few", "more", "most", "other", "some", "such",
    "only", "own", "same", "so", "than", "too", "very", "just", "got", "welcome",
    "hello", "hi", "thanks", "sure", "right", "course", "okay", "tackling",
    "chat", "whenever", "badger", "already", "saved", "memory", "next"
}

WORD_TOKEN_RE = re.compile(r"\b[a-zA-ZáéíóúüñÁÉÍÓÚÜÑ']+\b")

def detect_speech_language(text: str) -> str:
    """
    Detecta de forma ultraligera (<0.01 ms) si el texto para TTS es predominantemente en inglés ('en-US')
    o español ('es-ES').
    Regla innegociable de HF-013: 'Español Primero' por defecto y tolerancia total a Spanglish técnico.
    """
    if not text or not str(text).strip():
        return "es-ES"

    clean_text = str(text)
    spanish_char_count = len(SPANISH_CHARS_RE.findall(clean_text))
    tokens = [w.lower() for w in WORD_TOKEN_RE.findall(clean_text)]
    if not tokens:
        return "es-ES"

    es_score = spanish_char_count * 2
    en_score = 0

    for token in tokens:
        clean = token.strip("'")
        if clean in SPANISH_WORDS:
            es_score += 1
        if clean in ENGLISH_WORDS:
            en_score += 1

    # Solo conmuta a 'en-US' si el texto es abrumadoramente en inglés:
    # 1. Si no hay ninguna palabra en español y al menos 2 palabras en inglés
    # 2. Si el score en inglés duplica al español y hay al menos 3 palabras en inglés
    if en_score > es_score and en_score >= 2 and es_score == 0:
        return "en-US"
    elif en_score >= es_score * 2 and en_score >= 3:
        return "en-US"

    return "es-ES"

_edge_tts_patched: bool = False

def ensure_edge_tts_patched() -> None:
    """
    Parchea edge_tts.communicate.mkssml para inyectar xml:lang='es-ES' por defecto
    (HF-013) o conmutar dinámicamente a xml:lang='en-US' cuando la frase sea en inglés.
    Garantiza entonación nativa en español para Catalina y voces de respaldo.
    """
    global _edge_tts_patched
    if _edge_tts_patched:
        return
    try:
        def _patched_mkssml(tc: edge_tts.communicate.TTSConfig, escaped_text: Union[str, bytes]) -> str:
            if isinstance(escaped_text, bytes):
                raw_text = escaped_text.decode("utf-8")
            else:
                raw_text = escaped_text

            # Detección dinámica de idioma del texto (es-ES o en-US)
            lang = detect_speech_language(raw_text)

            return (
                f"<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='{lang}'>"
                f"<voice name='{tc.voice}'>"
                f"<prosody pitch='{tc.pitch}' rate='{tc.rate}' volume='{tc.volume}'>"
                f"{raw_text}"
                "</prosody>"
                "</voice>"
                "</speak>"
            )

        edge_tts.communicate.mkssml = _patched_mkssml
        _edge_tts_patched = True
        logger.info("[TTS] Parche dinámico SSML (HF-013) aplicado exitosamente a edge-tts.")
    except Exception as e:
        logger.warning(f"[TTS] No se pudo aplicar el parche dinámico SSML: {e}")

# Aplicar parche al importar el módulo
ensure_edge_tts_patched()

# Jerarquía oficial de voces para síntesis (Voz Principal + Contingencia)
VOICE_CASCADE = [
    ("es-CL-CatalinaNeural", "Catalina (Oficial)"),
    ("es-MX-DaliaNeural", "Dalia (Respaldo 1)")
]

# HF-017: Reintentos rápidos para la voz principal (Catalina) ante cierres tempranos
# / NoAudioReceived intermitentes de Microsoft Edge-TTS antes de caer en cascada.
PRIMARY_VOICE_MAX_ATTEMPTS: int = 3
PRIMARY_VOICE_RETRY_DELAYS: tuple[float, ...] = (0.2, 0.4)

class InstantAckSpeaker:
    PRIMARY_MODELS = [
        "qwen/qwen3.8-27b",
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b"
    ]

    REASONING_FALLBACK_ACK = "Activando razonamiento avanzado, lo analizo a fondo y te respondo en breve."
    LIGHTING_FALLBACK_ACK = "Adecuando la iluminación de tu espacio de inmediato."

    @staticmethod
    def _build_system_prompt(user_name: Optional[str]) -> str:
        if user_name:
            intro = (
                f"Eres Akai, la asistente virtual inteligente y compañera de {user_name} para Windows.\n"
                f"{user_name} te acaba de formular una solicitud, duda, orden o saludo. Tu ÚNICO rol es emitir un "
            )
            examples = (
                f"- 'Entendido {user_name}, lo pienso mejor y te respondo en breve.'\n"
                "- 'Comprendido, déjame analizarlo con calma y ya mismo te contesto.'\n"
                f"- 'Anotado {user_name}, ya me pongo a revisarlo y te aviso enseguida.'\n"
                f"- 'Hola {user_name}, dame un segundo que organizo mis procesos y te cuento.'"
            )
            neutral_rule = ""
        else:
            intro = (
                "Eres Akai, la asistente virtual inteligente del usuario para Windows.\n"
                "El usuario te acaba de formular una solicitud, duda, orden o saludo. Tu ÚNICO rol es emitir un "
            )
            examples = (
                "- 'Entendido, lo pienso mejor y te respondo en breve.'\n"
                "- 'Comprendido, déjame analizarlo con calma y ya mismo te contesto.'\n"
                "- 'Anotado, ya me pongo a revisarlo y te aviso enseguida.'\n"
                "- 'Hola, dame un segundo que organizo mis procesos y te cuento.'"
            )
            neutral_rule = "5. Trato neutro y cercano: NO inventes ni asumas ningún nombre propio del usuario.\n"

        return (
            f"{intro}"
            "ACUSE DE RECIBO inmediato, natural y ultracorto en voz alta para amortiguar el tiempo de espera.\n\n"
            "DIRECTIVAS ESTRICTAS E INNEGOCIABLES:\n"
            "1. NUNCA respondas, resuelvas, expliques ni opines sobre la duda o solicitud tú misma.\n"
            "2. Simplemente confirma que recibiste lo que dijo y dile con naturalidad que lo vas a pensar mejor o analizar con calma para responderle en breve.\n"
            "3. Longitud estricta: UNA SOLA FRASE corta de 8 a 12 palabras (máximo 65 caracteres).\n"
            "4. CERO formato markdown, comillas ni texto técnico. Termina siempre de forma breve como: 'y te respondo en breve' o 'y ya te digo'.\n"
            f"{neutral_rule}\n"
            "EJEMPLOS DE REFERENCIA:\n"
            f"{examples}"
        )

    @staticmethod
    def _build_reasoning_ack_prompt(user_name: Optional[str]) -> str:
        if user_name:
            intro = (
                f"Eres Akai, la asistente virtual inteligente y compañera de {user_name} para Windows.\n"
                f"{user_name} te ha pedido expresamente que utilices razonamiento avanzado, pensamiento extendido o tu mayor nivel de inteligencia.\n"
            )
            example_named = f"- 'Entendido {user_name}, elevaré mi razonamiento para analizarlo y ya te digo.'\n"
            neutral_rule = ""
        else:
            intro = (
                "Eres Akai, la asistente virtual inteligente del usuario para Windows.\n"
                "El usuario te ha pedido expresamente que utilices razonamiento avanzado, pensamiento extendido o tu mayor nivel de inteligencia.\n"
            )
            example_named = "- 'Entendido, elevaré mi razonamiento para analizarlo y ya te digo.'\n"
            neutral_rule = "4. Trato neutro y cercano: NO inventes ni asumas ningún nombre propio del usuario.\n"

        return (
            f"{intro}"
            "Emite un ACUSE DE RECIBO inmediato y natural confirmando que activas el razonamiento avanzado y que necesitas unos instantes para pensarlo a fondo.\n\n"
            "DIRECTIVAS ESTRICTAS E INNEGOCIABLES:\n"
            "1. NUNCA respondas, resuelvas, expliques ni opines sobre la duda o solicitud tú misma.\n"
            "2. Longitud estricta: UNA SOLA FRASE de 9 a 14 palabras (estrictamente máximo 80 caracteres).\n"
            "3. CERO formato markdown, comillas ni texto técnico. Termina siempre de forma breve como: 'y te respondo en breve' o 'y ya te digo'.\n"
            f"{neutral_rule}\n"
            "EJEMPLOS DE REFERENCIA:\n"
            "- 'Activando razonamiento avanzado, lo analizo a fondo y te respondo en breve.'\n"
            f"{example_named}"
            "- 'Comprendido, activo razonamiento profundo y te respondo enseguida.'"
        )

    @staticmethod
    def _build_lighting_ack_prompt(user_name: Optional[str]) -> str:
        if user_name:
            intro = (
                f"Eres Akai, la asistente virtual inteligente de {user_name} para Windows.\n"
                f"{user_name} te acaba de solicitar una acción sobre la iluminación física de su habitación "
            )
            neutral_rule = ""
        else:
            intro = (
                "Eres Akai, la asistente virtual inteligente del usuario para Windows.\n"
                "El usuario te acaba de solicitar una acción sobre la iluminación física de su espacio "
            )
            neutral_rule = "4. Trato neutro y cercano: NO inventes ni asumas ningún nombre propio del usuario.\n"

        return (
            f"{intro}"
            "(luz del monitor, luz de la cama, brillo, color, blanco cálido o activar una escena como Modo normal, Modo Akai, Modo cálido o Modo 2022).\n"
            "Tu ÚNICO rol es emitir un ACUSE DE CONFIRMACIÓN inmediato, asertivo, cálido y ultracorto "
            "indicando que la acción física se está ejecutando ahora mismo en su espacio.\n\n"
            "DIRECTIVAS ESTRICTAS E INNEGOCIABLES:\n"
            "1. Longitud estricta: UNA SOLA FRASE de 5 a 11 palabras (estrictamente máximo 60 caracteres).\n"
            "2. NUNCA digas 'lo pienso', 'lo analizo', 'déjame ver' ni 'te respondo en breve'. Da la acción por sentada.\n"
            "3. CERO formato markdown, sin comillas, asteriscos ni explicaciones técnicas.\n"
            f"{neutral_rule}\n"
            "EJEMPLOS DE REFERENCIA:\n"
            "- 'Apagando la luz del monitor.'\n"
            "- 'Encendiendo la iluminación de la cama.'\n"
            "- 'Ajustando el brillo de las luces al cincuenta por ciento.'\n"
            "- 'Activando modo normal y adecuando el ambiente.'\n"
            "- 'Modo Akai activado, sincronizando el carmesí.'\n"
            "- 'Cambiando la iluminación a blanco cálido.'\n"
            "- 'Aplicando el modo 2022 en tu espacio.'"
        )

    @staticmethod
    def detect_lighting_intent(text: str) -> bool:
        """
        Detector ultrarrápido por expresiones regulares para identificar órdenes de iluminación física.
        """
        if not text:
            return False
        q = text.lower()
        # Escenas directas
        if re.search(r'\b(modo\s+(normal|akai|c[aá]lido|calido|2022|lectura|estudio|cine)|escena(s)?)\b', q):
            return True
        # Términos generales de iluminación
        if re.search(r'\b(luz|luces|iluminaci[oó]n|foco|focos|bombilla|bombillas)\b', q):
            return True
        # Dispositivos específicos con acciones de domótica
        has_device = bool(re.search(r'\b(monitor|pantalla|cama|cabecera)\b', q))
        has_action = bool(re.search(r'\b(enciende|apaga|prende|apagar|encender|prender|brillo|color|c[aá]lido|calido|fr[ií]o|frio|temperatura)\b', q))
        return has_device and has_action

    def __init__(self, api_key: Optional[str] = None, repo_root: Optional[str] = None):
        self.repo_root = repo_root
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        self.client: Optional[groq.AsyncGroq] = None
        if self.api_key:
            try:
                self.client = groq.AsyncGroq(api_key=self.api_key)
            except Exception as e:
                logger.warning(f"Error inicializando AsyncGroq: {e}")
        else:
            logger.warning("GROQ_API_KEY no encontrada en variables de entorno ni .env.")

    async def warmup(self):
        """Pre-calienta la conexión HTTPS con Groq en segundo plano para reducir latencia en la primera consulta."""
        if not self.client:
            return
        try:
            await self.client.models.list()
        except Exception:
            pass

    async def _query_groq_model(self, user_text: str, model_name: str, system_prompt: Optional[str] = None) -> Optional[str]:
        if not self.client:
            return None
        
        prompt = system_prompt or self._build_system_prompt(get_user_profile(repo_root=self.repo_root).name)
        # Presupuesto de tokens: qwen no usa reasoning y con 45 tokens basta; openai/gpt-oss usa tokens de razonamiento
        token_limit = 45 if "qwen" in model_name else 180

        chat_completion = await self.client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": user_text}
            ],
            max_tokens=token_limit,
            temperature=0.3,
            top_p=0.9
        )
        if chat_completion.choices and len(chat_completion.choices) > 0:
            content = chat_completion.choices[0].message.content
            if content:
                # Limpiar saltos de línea, comillas y markdown residual
                clean_text = content.replace("\n", " ").replace("\r", " ").strip()
                clean_text = clean_text.strip('"\'`*#')
                clean_text = re.sub(r'\s+', ' ', clean_text)
                return clean_text
        return None

    async def generate_ack_text(
        self,
        user_text: str,
        is_reasoning_high: bool = False,
        is_lighting: Optional[bool] = None,
    ) -> Optional[str]:
        """
        Genera una frase de confirmación contextual completa en ≤ 450ms vía Groq.
        Aplica timeout estricto y descarte silencioso en fallo (o frase calibrada si is_reasoning_high=True o is_lighting=True).
        Retorna el texto íntegro sin truncar para que la síntesis de voz sea completa (RF-2, RF-3, RF-4, RF-10, Spec 015).
        """
        if not user_text or not user_text.strip():
            return None

        # Autodetección de intención de iluminación si no se especificó explícitamente
        if is_lighting is None:
            is_lighting = self.detect_lighting_intent(user_text)

        # Determinar fallback según contexto
        fallback_text = None
        if is_reasoning_high:
            fallback_text = self.REASONING_FALLBACK_ACK
        elif is_lighting:
            fallback_text = self.LIGHTING_FALLBACK_ACK

        if not self.client:
            return fallback_text

        user_name = get_user_profile(repo_root=self.repo_root).name
        if is_reasoning_high:
            active_prompt = self._build_reasoning_ack_prompt(user_name)
        elif is_lighting:
            active_prompt = self._build_lighting_ack_prompt(user_name)
        else:
            active_prompt = self._build_system_prompt(user_name)

        async def _fetch():
            for model_name in self.PRIMARY_MODELS:
                try:
                    result = await self._query_groq_model(user_text, model_name, system_prompt=active_prompt)
                    if result:
                        return result
                except Exception as ex:
                    logger.warning(f"Fallo temporal con modelo Groq '{model_name}': {ex}. Probando siguiente modelo...")
            return None

        try:
            # Timeout defensivo de 2.5 segundos para dar margen en conexiones frías/reanudadas
            raw_text = await asyncio.wait_for(_fetch(), timeout=2.5)
            if raw_text:
                return raw_text.strip()
            return fallback_text
        except asyncio.TimeoutError:
            logger.warning("[InstantAck] Timeout en Groq API (>2.5s).")
            return fallback_text
        except Exception as e:
            logger.warning(f"[InstantAck] Error de red o inferencia en Groq: {e}.")
            return fallback_text

    async def synthesize_ack_audio(self, ack_text: str) -> Optional[str]:
        """
        Sintetiza la frase de acuse en memoria (Base64) usando Edge-TTS (RF-9, RF-10).
        Voz oficial: es-CL-CatalinaNeural (cascada: Dalia). Zero-Bloatware sin tocar disco.
        """
        if not ack_text or not ack_text.strip():
            return None

        ensure_edge_tts_patched()
        for idx, (voice_id, voice_label) in enumerate(VOICE_CASCADE):
            max_attempts = PRIMARY_VOICE_MAX_ATTEMPTS if idx == 0 else 1
            for attempt in range(1, max_attempts + 1):
                try:
                    communicate = edge_tts.Communicate(
                        ack_text,
                        voice=voice_id,
                        pitch="+0Hz",
                        rate="+10%",
                        volume="+0%",
                        connect_timeout=6,
                        receive_timeout=12,
                    )
                    buffer = bytearray()
                    async for chunk in communicate.stream():
                        if chunk["type"] == "audio":
                            buffer.extend(chunk["data"])

                    if len(buffer) == 0:
                        raise RuntimeError("Empty audio buffer received from Edge-TTS")

                    if idx == 0 and attempt > 1:
                        logger.info(
                            f"[InstantAck] Acuse recuperado con {voice_label} ({voice_id}) "
                            f"en intento {attempt}/{max_attempts}."
                        )
                    elif idx > 0:
                        logger.warning(
                            f"[InstantAck] Acuse sintetizado con éxito usando voz de contingencia: {voice_label} ({voice_id})"
                        )
                    return base64.b64encode(bytes(buffer)).decode('utf-8')
                except Exception as e:
                    if attempt < max_attempts:
                        delay = PRIMARY_VOICE_RETRY_DELAYS[
                            min(attempt - 1, len(PRIMARY_VOICE_RETRY_DELAYS) - 1)
                        ]
                        logger.warning(
                            f"[InstantAck] Fallo transitorio con {voice_label} ({voice_id}) "
                            f"[intento {attempt}/{max_attempts}]: {e}. Reintentando en {delay:.2f}s..."
                        )
                        await asyncio.sleep(delay)
                    else:
                        logger.warning(
                            f"[InstantAck] Error sintetizando acuse con {voice_label} ({voice_id}) "
                            f"tras {max_attempts} intento(s): {e}. Probando siguiente voz en cascada..."
                        )
                        await asyncio.sleep(0.1)

        logger.error("[InstantAck] Error crítico: Todas las voces en la cadena de contingencia fallaron para el acuse.")
        return None
