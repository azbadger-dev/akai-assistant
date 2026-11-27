# Tasks — Spec 007: Antigravity Brain Core

**Estado:** Cerrado y Aprobado  
**Fecha:** 2026-10-15  
**Spec:** `specs/007-antigravity-brain-core/spec.md`  
**Plan:** `specs/007-antigravity-brain-core/plan.md`  

---

## Fase 1: Estructura de Herramientas y Preparación del Entorno

- [x] **T1: Organización del Directorio `tools/` y Everything CLI (`tools/es.exe`)**
  - Crear la carpeta `tools/` en la raíz del proyecto si no existe.
  - Copiar o mover `es.exe` desde la raíz a `tools/es.exe`, asegurando que mantenga permisos de ejecución.
  - Validar mediante comando manual en consola que `.\tools\es.exe -n 1` responde correctamente.

- [x] **T2: Verificación y Normalización de `long_term_memory.json`**
  - Validar la integridad de `long_term_memory.json` en la raíz del proyecto.
  - Implementar un mecanismo de respaldo automático (`long_term_memory.json.bak`) al arrancar el backend para prevenir pérdidas accidentales de memoria.

---

## Fase 2: Módulo Demonio `AntigravityDaemon` (`src/backend/antigravity_daemon.py`)

- [x] **T3: Creación de la Estructura Base de `AntigravityDaemon`**
  - Crear el archivo `src/backend/antigravity_daemon.py` con tipado estático estricto.
  - Definir la clase `AntigravityDaemon` con atributos para proceso, callbacks de streaming, directorio de trabajo y logger local.
  - Implementar el método `async def start(self)` para lanzar el subproceso `agy.exe` con los flags `--input-format stream-json --output-format stream-json --dangerously-skip-permissions`.
  - Configurar las tuberías asíncronas estándar (`stdin`, `stdout`, `stderr`) con codificación UTF-8.

- [x] **T4: Construcción del System Prompt Dinámico (Identidad, LTM, Papelera RF-10 y Contrato de 4 Campos)**
  - Implementar en `antigravity_daemon.py` el generador de contexto inicial que inyecta:
    1. **Identidad Femenina:** Akai como asistente virtual femenina ("yo soy tu asistente lista", concisa, técnica y eficiente).
    2. **Contenido Íntegro de LTM:** Inyección directa de las secciones de `long_term_memory.json` ("contexto_general", "reglas", "contexto_usuario").
    3. **Autonomía Operativa:** Directivas para invocar `.\tools\es.exe` en búsquedas de Everything y comandos nativos no interactivos de PowerShell (`-NonInteractive -NoProfile -Confirm:$false`).
    4. **Reglas de Modificación de LTM:** Capacidad para actualizar directamente `long_term_memory.json` ante órdenes de recordar u olvidar, manteniendo el aislamiento en el workspace.
    5. **Seguridad de Borrado y Papelera de Reciclaje (RF-10):** Prohibición terminante de borrado sin confirmación verbal. Si el usuario pide borrar, Akai pregunta con `espera_respuesta: true`. Tras confirmación afirmativa, envía a la Papelera de Reciclaje de Windows mediante `[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile/DeleteDirectory('$path', 'OnlyErrorDialogs', 'SendToRecycleBin')`.
    6. **Regla de Oro de la Voz y Pantalla (Contrato de 4 Campos):**
       - `voz`: Narración verbal rica y fluida para que el usuario pueda seguir jugando o programando sin mirar la pantalla.
       - `texto_orbe`: Máximo 6-8 palabras para la UI central.
       - `modulo_izquierdo`: Explicaciones estructuradas, documentación, resúmenes web, bloques de código (estilo Gemini) y tarjetas glassmorphism. Solo `null` en confirmaciones ultra breves.
       - `espera_respuesta`: `true` si requiere confirmación o interacción inmediata; `false` si vuelve a reposo.

- [x] **T5: Pipeline de Streaming NDJSON y Clasificación de Eventos en Tiempo Real**
  - Implementar `async def send_instruction(self, user_text: str, on_stream_callback: Callable[[str], None]) -> dict`.
  - Escribir la solicitud del usuario en formato NDJSON a `stdin`.
  - Leer en bucle asíncrono las líneas emitidas por `stdout`:
    - Eventos de razonamiento (`thought`): despachar indicador `[Pensando...]`.
    - Eventos de herramienta (`tool_call`):
      - Si invoca `es.exe`: despachar `[Consultando Everything...]`.
      - Si invoca `powershell`: despachar `[Ejecutando PowerShell...]`.
      - Si invoca `web_search`: despachar `[Investigando en la web...]`.
  - Acumular la respuesta final y despachar eventos a la UI con latencia < 50ms.

- [x] **T6: Parser Resiliente y Sanitizador de Salida**
  - Implementar `_sanitize_and_parse_response(self, raw_output: str) -> dict`.
  - Extraer bloques JSON de cadenas formateadas con markdown o texto envolvente.
  - Garantizar que si el demonio emite texto plano no estructurado o JSON roto, se envuelva de forma segura en los 4 campos por defecto para que PyWebView y el TTS nunca reciban estructuras nulas.

---

## Fase 3: Frontend y Visualización de Streaming (`app.js` y `styles.css`)

- [x] **T7: Función de Streaming en Vivo en la UI (`window.setStreamingStatus`)**
  - En `src/frontend/app.js`, implementar `window.setStreamingStatus(label)` para actualizar reactivamente `document.getElementById('akai-status')` con los indicadores en tiempo real (`[Pensando...]`, `[Consultando Everything...]`, etc.).
  - Asegurar que la actualización no bloquee el orbe visual ni degrade la tasa de fotogramas (60 FPS estables).

- [x] **T8: Encapsulación de `left-panel`, Scrollbar Personalizada y Renderizado Enriquecido**
  - En `src/frontend/index.html` y `styles.css`, encapsular `#left-module` dentro del contenedor padre `#left-panel` con clase `glass-panel` y `border-radius: 24px`.
  - Diseñar la scrollbar personalizada en CSS (`::-webkit-scrollbar`) con ancho de 6px, track transparente, thumb de platino sutil (`rgba(229, 228, 226, 0.2)`) y hover `#D60B0B`, despegada del borde exterior sin cortar las esquinas redondeadas.
  - Actualizar `parse_markdown_to_html` en `core.py` para formatear párrafos enriquecidos, código inline, enlaces, citas y tarjetas con estilo Obsidian/Glassmorphism.

- [x] **T9: Feedback Visual de Recuperación y Estado Rojo Sutil (`#D60B0B`)**
  - Añadir soporte en CSS y JS para un estado sutil de recuperación/advertencia cuando el demonio esté restableciéndose tras un fallo inesperado.

---

## Fase 4: Integración en el Backend Central (`src/backend/core.py`)

- [x] **T10: Reemplazo de `LlmClient` por `AntigravityDaemon`**
  - En `src/backend/core.py`, instanciar y arrancar `AntigravityDaemon` al inicializar la aplicación.
  - Redirigir el flujo de comandos de voz y texto hacia `daemon.send_instruction(...)`.
  - Conectar el callback de streaming de eventos con `window.evaluate_js(f"window.setStreamingStatus('{status_text}');")`.

- [x] **T11: Enrutamiento del Contrato de 4 Campos hacia UI y Motor de Audio**
  - Al recibir la respuesta final estructurada de 4 campos:
    - Enviar `voz` al sintetizador de audio (`edge-tts` / `pygame.mixer`) asegurando narraciones ricas y fluidas.
    - Actualizar `texto_orbe` en la UI central.
    - Si `modulo_izquierdo` no es `null`, invocar `setSplitView(...)`; si es `null`, mantener la vista limpia y centrada.
    - Si `espera_respuesta` es `true`, reactivar el micrófono para respuesta inmediata sin requerir la wake word.

---

## Fase 5: Ciclo de Vida, Prevención de Zombis y Tolerancia a Fallos (RF-8 y RF-9)

- [x] **T12: Cierre Ordenado y Eliminación de Procesos Huérfanos en Windows**
  - Implementar en `antigravity_daemon.py` el método `async def stop(self)` con terminación en cascada mediante `taskkill /F /T /PID` para liquidar cualquier proceso hijo (`powershell.exe`, `conhost.exe`).
  - Conectar el cierre con el evento de destrucción de la ventana de PyWebView y la señal de salida de Python.

- [x] **T13: Recuperación en Caliente con Aviso Verbal Suave (RF-9)**
  - Implementar el manejador de caídas inesperadas en `antigravity_daemon.py`:
    - Capturar excepciones y registrarlas en `logs/akai.log`.
    - Reiniciar el proceso demonio en segundo plano sin cerrar la aplicación gráfica.
    - Emitir mediante TTS la locución suave: *"Tuve una pequeña interrupción en mi núcleo; ya me restablecí, ¿puedes repetirme la instrucción?"*.
    - Evitar terminantemente cualquier popup o cuadro de diálogo nativo de Windows.

---

## Fase 6: Verificación Manual y Cierre de la Especificación

- [x] **T14: Verificación Zero-Bloatware y Uso de Recursos**
  - Ejecutar la aplicación completa y comprobar en el Administrador de Tareas que en reposo la CPU se mantiene en ~0% y la GPU RTX 2060 no es utilizada para inferencia.
  - Verificado: 0 procesos zombi en reposo, GPU al 0% VRAM para inferencia.

- [x] **T15: Validación E2E de Casos de Uso y Checklist de QA**
  - Ejecutar de forma secuencial todos los ítems de `testing-checklist.md` (Everything CLI, tareas de PowerShell, streaming continuo, actualización de LTM y recuperación de fallos).
  - Documentar resultados y proceder al cierre formal de la spec.
  - Verificado y aprobado tras pruebas de campo en vivo con el usuario. Nota para la siguiente spec: resolver advertencia al abrir archivos desde el SO (`Start-Process`).
