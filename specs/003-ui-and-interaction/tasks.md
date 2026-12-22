# Tareas de Implementación - Spec 003

## Fase 1: Ajustes Visuales (Frontend)
- [x] **T1.1**: En `src/frontend/index.html`, añadir el contenedor `<div id="left-module" class="glass-module">` y reestructurar el layout.
- [x] **T1.2**: En `src/frontend/styles.css`, crear los estilos para el layout dividido (`state-split`), la animación de desplazamiento del orbe (`transform: translateX()`) y el estilo *glassmorphism* del módulo izquierdo.
- [x] **T1.3**: En `src/frontend/styles.css`, añadir el estado `state-timeout` para cuando la escucha se agote (animación detenida o color tenue).
- [x] **T1.4**: En `src/frontend/app.js`, implementar `window.setSplitView(html)` para inyectar HTML en el módulo izquierdo y aplicar `state-split`.
- [x] **T1.5**: En `src/frontend/app.js`, implementar `window.setTimeoutFeedback()` para cambiar la UI a estado de timeout.

## Fase 2: Configuración de PyWebView y Ventana
- [x] **T2.1**: En `src/backend/core.py`, establecer `debug=False` en `webview.start()` para ocultar DevTools.
- [x] **T2.2**: En la clase `Api` de `core.py`, implementar `hide_window()` (`webview.windows[0].hide()`) y `show_window()`.
- [x] **T2.3**: Asegurar que al ejecutarse el Wake Word, se invoque `show_window()`.
- [x] **T2.4**: Actualizar `parse_command` (o el prompt en `llm_client.py`) para soportar la acción de cerrar ventana/stand-by ("stand_by"), y en `core.py` ejecutar `hide_window()`.

## Fase 3: Reformato de LLM (JSON Estricto)
- [x] **T3.1**: Modificar `generate_chat_response` en `llm_client.py` para incluir `response_format={"type": "json_object"}`.
- [x] **T3.2**: Actualizar el *System Prompt* de chat para exigir la estructura: `{"habla": "", "espera_respuesta": bool, "modulo_izquierdo": ""}` y que las listas en el módulo comiencen en 1.
- [x] **T3.3**: Añadir bloque `try-except` en el parseo del JSON devuelto por el chat, con fallback silencioso a un JSON por defecto si falla.

## Fase 4: Motor de Audio y Timeouts
- [x] **T4.1**: Modificar el constructor de `AudioEngine` para recibir `on_timeout_callback`.
- [x] **T4.2**: En `_record_and_transcribe()`, capturar `sr.WaitTimeoutError` e invocar `on_timeout_callback`.
- [x] **T4.3**: En `AudioEngine`, crear la función `trigger_auto_mic()` que grabe directamente sin requerir la Wake Word.

## Fase 5: Integración y Flujo Principal
- [x] **T5.1**: En `core.py`, implementar el pase de `on_timeout_callback` a `AudioEngine` invocando `window.setTimeoutFeedback()` en la UI.
- [x] **T5.2**: En `execute_action()` de `core.py`, parsear el JSON de `generate_chat_response`. Enviar el texto de `habla` a la UI.
- [x] **T5.3**: Instalar y/o importar la librería `markdown` en Python. Convertir `modulo_izquierdo` a HTML e inyectar usando `window.setSplitView()`.
- [x] **T5.4**: Si `espera_respuesta` es verdadero, llamar a `audio.trigger_auto_mic()` (de forma asíncrona o no bloqueante) al finalizar la acción.
