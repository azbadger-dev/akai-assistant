# Tareas: Reestructuración de Voz e Interfaz (Spec 004)

- [x] T1: Modificar `app.js` para reemplazar `window.setSplitView` con una función de Vanilla JS que analice el DOM en memoria y renderice el HTML nodo a nodo simulando escritura progresiva (Typewriter effect).
- [x] T2: Modificar `llm_client.py` para reemplazar el uso de `habla` por `voz` y requerir explícitamente `texto_orbe` y `modulo_izquierdo` en el prompt y fallback_response.
- [x] T3: Actualizar `requirements.txt` (si existe, o instalar) añadiendo `edge-tts` y `pygame`.
- [x] T4: Inicializar `pygame.mixer` en `core.py` y actualizar el callback `on_wake_word_detected` para detener la reproducción con `pygame.mixer.music.stop()` (Barge-in).
- [x] T5: Modificar `core.py` para procesar y enviar el `texto_orbe` a la interfaz UI (en vez del texto completo).
- [x] T6: Implementar lógica en `core.py` para generar el archivo MP3 mediante `edge-tts` en un proceso asíncrono, reproducirlo, esperar a que finalice, y manejar `espera_respuesta`.
- [x] T7: Limpiar y validar el sistema entero garantizando el principio Zero-Bloatware.
