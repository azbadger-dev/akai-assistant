# Hotfix HF-014: Eliminación de Seraphina de la Cascada de Contingencia Vocal (Vivienne -> Catalina -> Dalia)

- **Estado:** VERIFICADO
- **Fecha:** 2026-11-22
- **Archivos Afectados:** `src/backend/instant_ack.py`, `src/backend/core.py`
- **Área:** Backend / Audio / TTS

## 1. Síntoma o Requisito Express
Ante caídas intermitentes de Microsoft Edge-TTS con la voz principal `fr-FR-VivienneMultilingualNeural`, el sistema conmutaba al Respaldo 1 (`de-DE-SeraphinaMultilingualNeural`), introduciendo un cambio de timbre y fonología multilingüe no deseado frente a las voces hispanohablantes de contingencia. Por decisión del usuario, se retira a Seraphina de forma definitiva para que ante cualquier contingencia Akai pase directamente a voces en español (`Catalina` y `Dalia`).

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:** `VOICE_CASCADE` en `src/backend/instant_ack.py` incluía a `de-DE-SeraphinaMultilingualNeural` como primer nivel de respaldo, acompañado de una excepción de idioma (`en-US`) en el parche SSML `ensure_edge_tts_patched()`.
- **Intervención:**
  1. En `src/backend/instant_ack.py`:
     - Eliminar `("de-DE-SeraphinaMultilingualNeural", "Seraphina (Respaldo 1)")` de `VOICE_CASCADE`, promoviendo `es-CL-CatalinaNeural` a **Respaldo 1** y `es-MX-DaliaNeural` a **Respaldo 2**.
     - Eliminar la bifurcación especial `if "Seraphina" in tc.voice: lang = "en-US"` dentro de `_patched_mkssml()` en `ensure_edge_tts_patched()`, unificando todas las voces bajo `detect_speech_language(raw_text)`.
     - Actualizar el docstring de `synthesize_ack_audio()` reflejando la cascada de 3 niveles (`Vivienne -> Catalina -> Dalia`).
  2. En `src/backend/core.py`:
     - Actualizar el docstring de `synthesize_speech_bytes()` para reflejar la jerarquía oficial vigente (`Vivienne -> Catalina -> Dalia`), heredando automáticamente `VOICE_CASCADE` desde `instant_ack.py`.

## 3. Tareas Atómicas
- [x] T1: Retirar a Seraphina de `VOICE_CASCADE` y simplificar `_patched_mkssml()` en `src/backend/instant_ack.py`.
- [x] T2: Sincronizar la documentación interna de `synthesize_speech_bytes()` en `src/backend/core.py`.
- [x] T3: Ejecutar validación de sintaxis, importación real de `VOICE_CASCADE` y generación SSML en español e inglés.
- [x] T4: Actualizar `MEMORY.md` y renumerar el backlog de hotfixes en `docs/roadmap.md`.

## 4. Harness de Auditoría (QA Checklist)
- [x] Verificación estática (`ast.parse` / compilación) sin errores en `src/backend/instant_ack.py` y `src/backend/core.py`.
- [x] Comprobación en runtime de `VOICE_CASCADE` con exactamente 3 voces (`Vivienne -> Catalina -> Dalia`) y ausencia total de `Seraphina`.
- [x] Verificación de `edge_tts.communicate.mkssml` generando `xml:lang='es-ES'` para español y `xml:lang='en-US'` para inglés sin excepciones.
- [x] Cero excepciones nuevas en `logs/akai.log` y cero archivos temporales residuales.
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (~0% CPU en reposo, 0 MB VRAM).
