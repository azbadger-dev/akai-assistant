# Plan de Implementación: Spec 006-bug-fixes

## Arquitectura y Flujo de Cambios

La solución para los 4 requerimientos principales se distribuirá a lo largo del frontend nativo (PyWebView / HTML-CSS) y el backend en Python, manteniendo estrictamente el principio "Zero-Bloatware" (sin librerías externas).

### 1. RF1: Sincronización UI-Motor de Audio (Solución de "Congelamiento")
- **Problema:** Tras ejecutar una acción y reproducir TTS, la UI se queda congelada en el estado "Listando..." (o similar). Esto ocurre en `src/backend/core.py` porque la función `idle_later()` es lanzada como una tarea en background `asyncio.create_task()` justo antes de que la función `execute_action()` termine su ejecución, provocando que el bucle de eventos (`asyncio.run`) finalice y la tarea sea cancelada silenciosamente.
- **Solución:**
  - Archivo: `src/backend/core.py` (dentro de `execute_action`).
  - Acción: Eliminar la encapsulación de `asyncio.create_task(idle_later())` y su corrutina. Simplemente hacer un `await asyncio.sleep(2)` y posteriormente invocar `webview.windows[0].evaluate_js("window.setIdle();")` de forma lineal. Esto mantendrá vivo el hilo lo necesario para restaurar la interfaz.

### 2. RF2: Rutas Raíz (Alucinación de Permisos)
- **Problema:** El LLM en ocasiones rechaza peticiones sobre directorios raíz (`C:\`, `D:\`) alegando que "no tiene acceso" y categorizándolas en `chat` en lugar de invocar una acción del sistema operativo.
- **Solución:**
  - Archivo: `src/backend/llm_client.py` (`parse_command` y `generate_chat_response`).
  - Acción: Modificar el _System Prompt_ de `parse_command` para añadir una regla explícita: *"Si el usuario consulta el contenido de una unidad de disco raíz (ej. 'unidad D', 'disco C'), la acción debe ser 'listar' con la ruta formateada correctamente como 'D:\\' o 'C:\\'."* y ajustar el prompt en `generate_chat_response` para que acepte responder con base a unidades de disco.

### 3. RF3: Parseo de Comandos por Índice (Ordinales y Cardinales)
- **Problema:** Cuando el usuario dice "abre el 2" o "abre el tercer archivo", el LLM no extrae correctamente el índice, derivando el comando a `chat`.
- **Solución:**
  - Archivo: `src/backend/llm_client.py` (`parse_command`).
  - Acción: Reforzar el _System Prompt_ en la sección de "REGLAS DE INFERENCIA DE ACCIONES/RUTAS": *"Identifica referencias numéricas cardinales (ej. 'el 3', 'archivo 10') u ordinales (ej. 'tercera carpeta', 'primera') y conviértelas a un `target_index` entero restando 1 (ya que el índice interno empieza en 0)."*

### 4. RF4 y RF5: Visualización de Tarjetas (Cards) con Indicador Numérico
- **Problema:** Las listas generadas por la acción de "listar" o "search" se renderizan como texto plano en una etiqueta `<ol>`. Carecen de diseño visual atómico y números de referencia claros.
- **Solución:**
  - Archivos: `src/backend/core.py` (función anidada `parse_md`), y `src/frontend/styles.css`.
  - Backend: Modificar el intérprete básico de Markdown en `core.py`. En lugar de traducir listas a `ol`/`li`, se inyectarán estructuras CSS de cuadrícula. Cuando se detecte una lista ordenada `m_ol`, se abrirá un `<div class="cards-container">`. Cada elemento se renderizará como `<div class="card"><div class="card-index">{index}</div><div class="card-content">{texto}</div></div>`.
  - Frontend: Se definirán las clases `.cards-container` (usando `display: grid`), `.card` (glassmorphism, bordes translúcidos con estado hover en `#D60B0B`), `.card-index` (círculo rojo absoluto en la esquina superior) en `styles.css`.

## Resumen de Archivos Afectados
1. `src/backend/core.py`
2. `src/backend/llm_client.py`
3. `src/frontend/styles.css`
