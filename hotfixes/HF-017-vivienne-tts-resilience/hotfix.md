# Hotfix HF-017: Resiliencia TTS (`edge-tts 7.4.2` + Reintentos) y Promoción Oficial de Catalina (`Catalina -> Dalia`)

- **Estado:** VERIFICADO
- **Fecha:** 2026-12-03
- **Archivos Afectados:** `src/backend/instant_ack.py`, `src/backend/core.py`, `src/backend/cached_acks.py`, `tools/generar_biblioteca_voces.py`, `assets/cached_acks/*.mp3` (y actualización de `edge-tts` `7.3.1 -> 7.4.2`)
- **Área:** Backend / Audio / TTS

## 1. Síntoma o Requisito Express
La voz oficial previa (`fr-FR-VivienneMultilingualNeural`) presentó dos problemas persistentes:
1. Caídas frecuentes a `es-CL-CatalinaNeural` (`No audio was received`) observadas en `logs/akai.log`.
2. Cambio espontáneo a entonación francesa en frases cortas, números o Spanglish técnico, incluso después de estabilizar el WebSocket.

Tras audicionar en vivo la biblioteca ampliada de 28 voces oficiales de Edge-TTS (`tools/generar_biblioteca_voces.py`), el usuario decidió retirar a `Vivienne` y promover oficialmente a **`Catalina` (`es-CL-CatalinaNeural`)** como voz principal definitiva, dejando a **`Dalia` (`es-MX-DaliaNeural`)** como respaldo único (`Catalina -> Dalia`), además de regenerar los 15 acuses pre-cacheados en RAM.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:**
  1. `fr-FR-VivienneMultilingualNeural` fue retirada del catálogo público `/voices/list` de Edge Read Aloud, provocando cierres tempranos (~15–20% en primer intento con `edge-tts 7.3.1` y 0 reintentos en `VOICE_CASCADE`).
  2. Edge Read Aloud ignora `xml:lang` en `<speak>` y el header `Accept-Language` para voces `MultilingualNeural`, y rechaza etiquetas inline `<lang>`, `<s>` y `<p>` (`0` bytes). Al depender 100% del detector automático del servidor de Microsoft, `Vivienne` recaía ocasionalmente en fonología francesa sin solución posible vía SSML.
- **Intervención:**
  1. Actualizar `edge-tts` de `7.3.1` a `7.4.2` en `.venv` (recuperación ante cierres tempranos WebSocket, manteniendo compatibilidad con `mkssml`).
  2. Añadir `PRIMARY_VOICE_MAX_ATTEMPTS = 3` y `PRIMARY_VOICE_RETRY_DELAYS = (0.2, 0.4)` en `src/backend/instant_ack.py` y reutilizarlas en `src/backend/core.py` con `connect_timeout`/`receive_timeout` acotados y validación de buffer no vacío.
  3. Actualizar `VOICE_CASCADE` a `[("es-CL-CatalinaNeural", "Catalina (Oficial)"), ("es-MX-DaliaNeural", "Dalia (Respaldo 1)")]` y actualizar comentarios/docstrings en `instant_ack.py`, `core.py` y `cached_acks.py`.
  4. Ampliar `tools/generar_biblioteca_voces.py` de 18 a 28 voces oficiales GA (con muestra doble *Saludo* + *Spanglish / Corto*) y actualizar badges de estado oficial.
  5. Regenerar los `15/15` acuses MP3 en `assets/cached_acks/` con `es-CL-CatalinaNeural` (`276.2 KB` en RAM).

## 3. Tareas Atómicas
- [x] T1: Actualizar `edge-tts` a `7.4.2` y blindar `instant_ack.py` / `core.py` con 3 reintentos rápidos.
- [x] T2: Ampliar `tools/generar_biblioteca_voces.py` a 28 voces oficiales GA y validar en audición con el usuario.
- [x] T3: Promover `es-CL-CatalinaNeural` como voz oficial (`Catalina -> Dalia`) en `instant_ack.py`, `core.py` y `cached_acks.py`.
- [x] T4: Regenerar los `15/15` acuses MP3 en `assets/cached_acks/` con `Catalina` y verificar carga en RAM (`< 1.0 MB`).
- [x] T5: Ejecutar auditoría QA completa (`py_compile`, CRLF, cascada determinista, pruebas en vivo, `tools/qa_baseline.py --all`).

## 4. Harness de Auditoría (QA Checklist)
- [x] Verificación estática (`py_compile`) y preservación exacta de formato CRLF en `src/backend/instant_ack.py` (`482/482`) y `src/backend/core.py` (`3604/3604`).
- [x] Pruebas deterministas in-memory de `VOICE_CASCADE = [('es-CL-CatalinaNeural', 'Catalina (Oficial)'), ('es-MX-DaliaNeural', 'Dalia (Respaldo 1)')]`, recuperación en intento 3 con Catalina, fallback exacto a Dalia en 4º intento y retorno `None` silencioso ante fallo total.
- [x] Regeneración `15/15` MP3 en `assets/cached_acks/` con `Catalina` (`15.9 KB–23.5 KB` c/u, `276.2 KB` en RAM).
- [x] Pruebas en vivo contra Edge-TTS (`5/5` en `synthesize_speech_bytes` + `2/2` en `synthesize_ack_audio`, `10.78s`, `0` caídas a Dalia).
- [x] Regresión `tools/qa_baseline.py --all` aprobada (`compile`, `static`, `git`, `resources` → `PASS`).
- [x] Cero excepciones inesperadas en `logs/akai.log` durante las pruebas en vivo y cero procesos zombi (`pythonw.exe`).
- [x] Verificación de comando ejecutable en Git Bash.
