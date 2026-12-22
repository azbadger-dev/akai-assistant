# Plan — Spec 001 Fuzzy Search MVP

## Archivos y Responsabilidades
1. **`src/backend/core.py`**
   - **Responsabilidad:** Inicializar PyWebView, crear el puente IPC (Inter-Process Communication), e inicializar el loop de `asyncio` para el motor de audio y Everything.
   - **Cubre:** RF-1, RF-2, RNF-3.
2. **`src/backend/audio_engine.py`** (Nuevo)
   - **Responsabilidad:** Integrar Picovoice Porcupine para la detección de "Oye Akai" en un hilo secundario/asíncrono. Capturar el comando de voz posterior al wake word.
   - **Cubre:** RF-1, RF-2, RNF-1.
3. **`src/backend/llm_client.py`**
   - **Responsabilidad:** Conectar con Groq/Gemini usando la API key de `config.json`. Enviar la transcripción y recibir un objeto JSON estructurado con los parámetros de búsqueda.
   - **Cubre:** RF-3.
4. **`src/backend/search_engine.py`**
   - **Responsabilidad:** Envolver la llamada a la interfaz de línea de comandos de Everything (`es.exe` o SDK) ejecutando una consulta asíncrona usando los parámetros del LLM.
   - **Cubre:** RF-4, RF-6.
5. **`src/frontend/app.js`, `index.html`, `styles.css`**
   - **Responsabilidad:** Renderizar la UI Glassmorphism de escucha pasiva y mostrar los resultados.
   - **Cubre:** RF-5, RNF-2.

## Conexión Python-PyWebView y Manejo de Procesos
- El backend (`core.py`) expondrá una clase `Api` a PyWebView.
- La UI será un visualizador pasivo. Cuando Porcupine detecta "Oye Akai", Python llama a un método de JS para activar la animación de escucha.
- Al obtener resultados de Everything, Python inyecta los datos al DOM llamando a otra función JS.
- Si todo falla silenciosamente, Python llama a una función JS de "Reset" o cierra la ventana. (Cubre RF-7).

## Decisiones justificadas
- **Alternativa Descartada:** Usar SpeechRecognition estándar para el wake word. **Razón:** Consume mucha CPU en reposo (bucle activo). Picovoice Porcupine está altamente optimizado para esto.
- **Alternativa Descartada:** Que el frontend haga fetch a la API del LLM. **Razón:** Regla estricta de `web-ui-bridge`: el frontend es tonto, toda la lógica y secretos residen en Python.

## Estrategia de Validación Manual (Zero-bloatware)
1. Ejecutar `python src/backend/core.py`.
2. Verificar el Administrador de Tareas: el proceso de Python debe consumir < 1% CPU en reposo.
3. Decir "Oye Akai". Confirmar que la UI reacciona (cambio de estado).
4. Decir un comando de prueba ("Busca la imagen logo en mis documentos"). Confirmar que se lanza una petición al LLM, luego a Everything, y el resultado aparece en la UI.
5. Simular desconexión de internet y verificar que el error se registra en consola pero la app no sufre *crash* ni bloquea al usuario.
