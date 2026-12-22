# Plan Técnico — Spec 007: Antigravity Brain Core

**Estado:** Aprobado para Implementación  
**Fecha:** 2026-10-15  
**Autor:** Arquitecto de Software (SDD Architect)  
**Spec Asociada:** `specs/007-antigravity-brain-core/spec.md`  

---

## 1. Contexto y Filosofía de Diseño

Akai OS Assistant evoluciona de un modelo de inferencia puntual y estático de un solo turno (`llm_client.py` con Groq/Gemini) hacia un núcleo de inteligencia autónomo y continuo basado en **Antigravity (`agy.exe`)**.

### Problemas que Resuelve
1. **Razonamiento de Múltiples Pasos:** Akai ahora puede planificar, ejecutar herramientas intermedias, inspeccionar resultados del sistema operativo y auto-corregirse antes de formular la respuesta final.
2. **Autonomía Operativa Nativa en Windows:** Eliminación de controladores ad-hoc y parseadores frágiles de intents en Python. Antigravity ejecuta de forma nativa comandos de PowerShell, Everything CLI (`tools/es.exe`) y búsquedas web.
3. **Feedback en Vivo (Streaming Transparente):** Durante los segundos de razonamiento y ejecución de herramientas, PyWebView recibe y refleja en tiempo real lo que Akai está pensando y haciendo (en el campo `texto_orbe` debajo del orbe visual), eliminando la incertidumbre del usuario.

### Principios Innegociables
- **Política Zero-Bloatware:** Consumo en reposo ~0% de CPU. Las tuberías asíncronas (`stdin`/`stdout`) permanecen dormidas esperando I/O sin bucles activos.
- **Preservación Absoluta de la GPU:** Cero modelos locales (GGUF, Ollama) que compitan con la NVIDIA GeForce RTX 2060 (6 GB VRAM). Toda la inferencia se canaliza a través del endpoint en la nube de Antigravity.
- **Identidad Femenina y Aislamiento de Memoria LTM:** Personalidad concisa, técnica y femenina ("estoy lista", "configurada"). La memoria a largo plazo reside estrictamente en el archivo local `long_term_memory.json`, completamente aislado del perfil global de Antigravity.
- **Regla de Oro de la Voz vs. Pantalla (Contrato de 4 Campos):**
  - Akai **explica verbalmente con voz rica y detallada** todas las ideas, explicaciones, conceptos, resúmenes y descubrimientos en la web para que el usuario pueda seguir jugando o programando sin mirar la pantalla.
  - El panel izquierdo (`modulo_izquierdo`) se reserva **exclusivamente** para bloques de código formateados (estilo Gemini), prompts explícitos en Markdown y tarjetas Glassmorphism numeradas en base 1 (`[1]`, `[2]`, etc.). Si es una explicación o conversación general, `modulo_izquierdo` es `null`.

---

## 2. Arquitectura del Sistema y Módulos

```
                                  +------------------------------------+
                                  |         Usuario (Voz / UI)         |
                                  +-----------------+------------------+
                                                    |
                                            (Wake Word / Audio)
                                                    v
+---------------------------------------------------------------------------------------------------+
|  Python Core (src/backend/core.py)                                                                |
|                                                                                                   |
|  +------------------------+      +---------------------------+      +--------------------------+  |
|  |     AudioEngine        |      |    AntigravityDaemon      |      |      PyWebView IPC       |  |
|  |  (OpenWakeWord / Mic)  | ---> | (antigravity_daemon.py)   | ---> |  (app.js / index.html)   |  |
|  +------------------------+      +-------------+-------------+      +--------------------------+  |
|                                                |                                                  |
|                                   (NDJSON pipes stdin/stdout)                                     |
|                                                v                                                  |
|                                  +---------------------------+                                    |
|                                  |   agy.exe (Subproceso)    |                                    |
|                                  | --dangerously-skip-perm.  |                                    |
|                                  +-------------+-------------+                                    |
+------------------------------------------------|--------------------------------------------------+
                                                 |
                       +-------------------------+-------------------------+
                       |                                                   |
                       v                                                   v
          +-------------------------+                         +-------------------------+
          |  tools/es.exe           |                         |  PowerShell 5.1 / 7+    |
          |  (Voidtools Everything) |                         |  (Comandos de SO / LTM) |
          +-------------------------+                         +-------------------------+
```

### 2.1. Nuevo Módulo: `src/backend/antigravity_daemon.py`
Reemplaza la función de llamada puntual de `llm_client.py` gestionando un subproceso persistente de `agy.exe`.

- **Responsabilidades:**
  - Inicializar y supervisar el ciclo de vida del subproceso `agy.exe` con:
    ```bash
    agy.exe --input-format stream-json --output-format stream-json --dangerously-skip-permissions
    ```
  - Configurar las tuberías asíncronas estándar (`stdin=asyncio.subprocess.PIPE`, `stdout=asyncio.subprocess.PIPE`, `stderr=asyncio.subprocess.PIPE`) con codificación UTF-8 estricta.
  - Mantener la sesión viva sin reiniciar el binario en cada turno, garantizando tiempos de respuesta ultrarrápidos.
  - Inyectar el **System Prompt Dinámico** (Personalidad de Akai, reglas de género femenino, contenido estructurado de `long_term_memory.json`, reglas de uso de `tools/es.exe` y contrato estricto de 4 campos).
  - Gestionar el pipeline de lectura de eventos NDJSON en streaming y despacharlos a través de callbacks reactivos.
  - Parser resiliente y sanitizador para garantizar que toda salida final sea un diccionario estricto con los 4 campos (`voz`, `texto_orbe`, `modulo_izquierdo`, `espera_respuesta`).
  - Detección de caídas de proceso, logging en `logs/akai.log` y recuperación automática en caliente (RF-9).
  - Terminación ordenada (`stop`) eliminando cualquier subproceso huérfano en Windows (`taskkill /F /T /PID`).

### 2.2. Adaptación del Núcleo: `src/backend/core.py`
- Reemplazar las llamadas directas a `LlmClient` por la instancia de `AntigravityDaemon`.
- Conectar el callback de streaming de eventos del demonio con la API de PyWebView:
  - Cuando se emite un pensamiento o llamada a herramienta, despachar de inmediato a JavaScript mediante:
    `window.evaluate_js(f"window.setStreamingStatus('{status_text}');")`
  - La UI actualiza el texto inferior del orbe (`akai-status` / `akai-result`) en tiempo real mientras el orbe pulsa.
- Conectar el TTS (`edge-tts` / `pygame.mixer`) al campo `voz` de la respuesta estructurada final.
- Si `modulo_izquierdo` contiene código Markdown o Cards Glassmorphism (`[1]`, `[2]`), invocar `window.setSplitView(...)` con renderizado tipográfico Obsidian/Gemini.
- Si `modulo_izquierdo` es `null`, mantener la vista centrada del orbe sin abrir el panel izquierdo innecesariamente.
- En caso de fallo o reinicio del demonio, disparar la locución de aviso suave (RF-9): *"Tuve una pequeña interrupción en mi núcleo; ya me restablecí, ¿puedes repetirme la instrucción?"*.

### 2.3. Herramientas Locales: `tools/es.exe`
- Crear el directorio `tools/` en la raíz del proyecto.
- Mover/copiar el ejecutable `es.exe` de la raíz del proyecto a `tools/es.exe`.
- El demonio recibirá la ruta absoluta o relativa normalizada (`.\tools\es.exe`) en sus directivas iniciales para que la invoque vía PowerShell sin depender de variables de entorno globales del sistema.

### 2.4. Persistencia y Memoria a Largo Plazo: `long_term_memory.json`
- Se mantiene el formato JSON existente:
  ```json
  {
    "next_id": 3,
    "contexto_general": [],
    "reglas": [],
    "contexto_usuario": [ ... ]
  }
  ```
- En el arranque, `AntigravityDaemon` lee el archivo y lo inyecta como contexto estructurado del sistema.
- Cuando el usuario indique una orden de memoria ("recuerda que...", "olvida la regla 2"), Antigravity actualiza el archivo local mediante PowerShell o manipulación de archivos nativa.
- Aislamiento absoluto: no se sincroniza con perfiles de usuario globales de Antigravity ni carpetas del sistema fuera del workspace del proyecto.

### 2.5. Actualización de Interfaz: `src/frontend/app.js` y `styles.css`
- Agregar la función global `window.setStreamingStatus(label)` para reflejar estados instantáneos (`[Pensando...]`, `[Consultando Everything...]`, `[Ejecutando PowerShell...]`, `[Investigando en la web...]`) con micro-transiciones suaves sin bloquear el DOM.
- Refinar el parser de Markdown y renderizado de `modulo_izquierdo`:
  - **Bloques de Código:** Detección de bloques ` ```lang ... ``` ` renderizados en tarjetas obsidian dark con tipografía monospace (`JetBrains Mono`, `Consolas`) y padding limpio.
  - **Cards Glassmorphism:** Detección de listas numeradas `1.`, `2.`, `[1]`, `[2]` renderizadas como tarjetas interactivas independientes.
  - Manejo de color sutil de advertencia `#D60B0B` en el orbe cuando se activa la recuperación silenciosa.

---

## 3. Protocolo de Comunicación y Flujo de Datos NDJSON

### 3.1. Formato de Envío a `stdin`
Cada mensaje enviado al subproceso de Antigravity se emite como una sola línea JSON terminada en `\n`:
```json
{"role": "user", "content": "Busca el archivo de ventas en mis documentos"}
```

### 3.2. Formato de Recepción desde `stdout`
Antigravity emite eventos continuos en NDJSON. `AntigravityDaemon` escucha asíncronamente y clasifica cada paquete:

1. **Evento de Pensamiento / Razonamiento:**
   ```json
   {"type": "thought", "content": "El usuario necesita localizar un archivo. Debo usar es.exe..."}
   ```
   *Acción en Python:* Detecta el tipo y envía a UI: `window.setStreamingStatus('[Pensando...]')`.

2. **Evento de Invocación de Herramienta:**
   ```json
   {"type": "tool_call", "tool": "powershell", "command": ".\\tools\\es.exe ventas docs"}
   ```
   *Acción en Python:* Inspecciona la herramienta invocada:
   - Si contiene `es.exe` o `Everything`: `window.setStreamingStatus('[Consultando Everything...]')`.
   - Si es PowerShell genérico: `window.setStreamingStatus('[Ejecutando PowerShell...]')`.
   - Si es búsqueda web (`web_search` / `fetch`): `window.setStreamingStatus('[Investigando en la web...]')`.

3. **Evento de Finalización / Respuesta Estructurada:**
   ```json
   {
     "type": "message",
     "content": "{\"voz\": \"He encontrado tres archivos de ventas. ¿Cuál de ellos deseas abrir?\", \"texto_orbe\": \"3 archivos de ventas\", \"modulo_izquierdo\": \"### Archivos de Ventas\\n1. C:\\\\Docs\\\\ventas_2025.xlsx\\n2. C:\\\\Docs\\\\ventas_2026.xlsx\\n3. C:\\\\Docs\\\\ventas_marzo.csv\", \"espera_respuesta\": true}"
   }
   ```
   *Acción en Python:* Parsear y validar el JSON de 4 campos. Iniciar TTS y actualizar PyWebView.

### 3.3. Contrato Estricto de 4 Campos y Parser Resiliente
El System Prompt instruye rigurosamente a Antigravity para que emita exclusivamente:
```json
{
  "voz": "Texto completo, fluido y rico para TTS sin sintaxis técnica",
  "texto_orbe": "Resumen ultracorto (máx 6-8 palabras)",
  "modulo_izquierdo": "Markdown con bloques de código o cards numeradas 1-based, o null",
  "espera_respuesta": false
}
```

**Estrategia del Parser Resiliente (`_sanitize_and_parse_response`):**
1. Si el string es JSON válido directo y contiene las 4 claves, retornar.
2. Si viene contenido en bloques de código markdown (````json ... ```` o ``` ... ```), extraer la subcadena y parsear.
3. Si el JSON tiene claves faltantes, rellenar con valores por defecto seguros (`voz: ""`, `texto_orbe: ""`, `modulo_izquierdo: null`, `espera_respuesta: false`).
4. Si el contenido es texto plano libre (no JSON):
   - Limpiar el texto.
   - Asignar `voz = texto_plano`.
   - Asignar `texto_orbe = texto_plano[:40] + "..."`.
   - Asignar `modulo_izquierdo = None`.
   - Asignar `espera_respuesta = False`.
   - De esta forma, PyWebView y el TTS jamás se bloquean ni reciben `None`.

---

## 4. Gestión del Ciclo de Vida y Tolerancia a Fallos

### 4.1. Cierre Ordenado y Prevención de Procesos Zombi (RF-8)
En entornos Windows, matar un proceso padre puede dejar procesos hijos (como `conhost.exe`, `powershell.exe` o ejecutables invocados) colgados en segundo plano.
- Al cerrar PyWebView (`window.closeAkai` o destrucción de ventana en `core.py`), se invoca `await daemon.stop()`.
- La rutina de cierre ejecuta:
  1. Envía señal de finalización por `stdin` y espera hasta 1.5 segundos.
  2. Si no ha finalizado, invoca `process.terminate()`.
  3. Ejecuta de forma segura en Windows:
     ```python
     cmd = f"taskkill /F /T /PID {self.process.pid}"
     await asyncio.create_subprocess_shell(cmd)
     ```
  4. Garantiza 0 procesos zombi en el Administrador de Tareas.

### 4.2. Tolerancia a Fallos Silenciosa y Recuperación en Caliente (RF-9)
Si el subproceso `agy.exe` sufre un error imprevisto (ej. fallo de red, cierre inesperado del ejecutable o error de pipes):
1. **Captura Silenciosa:** Se captura la excepción internamente en Python.
2. **Registro Ligero:** Se registra el stack trace en `logs/akai.log` sin abrir consolas ni popups.
3. **Indicador Visual Sutil:** El orbe en PyWebView parpadea brevemente en rojo sutil `#D60B0B` o muestra el estado `[Restableciendo núcleo...]`.
4. **Reinicio en Caliente:** `AntigravityDaemon` reinicia el subproceso `agy.exe` de forma transparente.
5. **Aviso Verbal Suave:** Akai reproduce mediante TTS la frase amigable:
   *"Tuve una pequeña interrupción en mi núcleo; ya me restablecí, ¿puedes repetirme la instrucción?"*.
6. La UI queda lista para el siguiente comando sin que el usuario experimente bloqueos o congelamiento de ventana.

---

## 5. Matriz de Riesgos y Mitigaciones

| Riesgo Técnico | Impacto | Mitigación Arquitectónica |
| :--- | :--- | :--- |
| **Comando interactivo bloqueante en PowerShell** | Alto: El proceso demonio queda congelado esperando input de consola. | Todo comando de PowerShell se ejecutará con `-NonInteractive -NoProfile -Confirm:$false` y un timeout estricto a nivel de comando. |
| **Pico de CPU en reposo por tuberías abiertas** | Medio: Violación del principio Zero-Bloatware (~0% CPU). | Uso de primitivas asíncronas puras (`asyncio.StreamReader.readline()`) que suspenden la corrutina en el kernel de Windows sin bucles activos (*busy-waiting*). |
| **Sobrecarga de VRAM / Interferencia con la GPU** | Crítico: Competencia con juegos o renderizado en la RTX 2060. | No se admiten modelos locales de inferencia. Antigravity opera como cliente hacia la nube; 0 VRAM utilizada. |
| **Corrupción de `long_term_memory.json` por escritura concurrente o incompleta** | Medio: Pérdida de memoria a largo plazo. | Backup atómico previo a la modificación (`long_term_memory.json.bak`) y regeneración automática de esquema mínimo si el parseo falla. |
| **Saturación visual de `modulo_izquierdo`** | Bajo: Fatiga visual del usuario al mostrar texto conversacional en el panel lateral. | Regla de oro estricta: `modulo_izquierdo` es `null` para explicaciones/charlas y se reserva únicamente para código, prompts o tarjetas numeradas. |

---

## 6. Estrategia de Validación y Pruebas

Siguiendo la Constitución de Akai, no se utilizarán frameworks de testing automáticos pesados (`pytest`, `unittest`). La validación será **manual y de extremo a extremo (E2E)** directamente sobre la aplicación en ejecución:

1. **Verificación de Reposo:** Ejecución de `src/backend/core.py`, inspección en el Administrador de Tareas de Windows para comprobar que el proceso de Python y `agy.exe` consumen ~0% de CPU.
2. **Validación de Streaming:** Envío de una instrucción compleja por voz o consola ("Oye Akai, busca los archivos de código en mis proyectos y dime cuál es el más reciente"). Comprobar que en PyWebView se suceden en vivo los estados `[Pensando...]`, `[Consultando Everything...]` y `[Ejecutando PowerShell...]` sin congelar el orbe.
3. **Validación de Voz Rica y Exclusividad del Módulo Izquierdo:**
   - Preguntar algo conceptual ("Oye Akai, explícame la diferencia entre async y threading en Python").
   - Comprobar que Akai narra detalladamente la respuesta completa por TTS y que `modulo_izquierdo` permanece cerrado (`null`).
   - Pedir un script ("Oye Akai, dame un script de PowerShell para ver el espacio libre en mis discos").
   - Comprobar que el código se muestra con formato limpio estilo Gemini en el panel izquierdo y la voz solo resume la acción.
4. **Validación de Búsqueda y Cards 1-Based:**
   - Pedir buscar un archivo con múltiples coincidencias.
   - Comprobar la visualización de tarjetas numeradas `[1]`, `[2]`, `[3]`.
   - Seleccionar por voz: "Abre el número uno" y verificar que `Start-Process` abre el archivo.
5. **Prueba de Resiliencia ante Fallo Forzado:**
   - Durante la ejecución, terminar `agy.exe` mediante el Administrador de Tareas.
   - Verificar que no aparece ninguna ventana de error en Windows, el log registra el evento, el demonio se reinicia en caliente y Akai emite la locución suave de recuperación.
6. **Verificación de Cierre Limpio:**
   - Pulsar el botón de escape/cierre en la UI.
   - Comprobar en el Administrador de Tareas que tanto Python como `agy.exe` y cualquier subproceso de consola se cierran sin dejar procesos zombi.
