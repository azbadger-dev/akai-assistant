# Lista de Tareas: Spec 006-bug-fixes

- [x] **T1: Sincronización del Estado UI**
  - [x] En `src/backend/core.py`, localizar la lógica de retorno a reposo al final de la corrutina `execute_action()` (aprox. línea 309).
  - [x] Reemplazar la creación de tarea paralela `asyncio.create_task(idle_later())` por una espera asíncrona directa `await asyncio.sleep(2)` seguida del reseteo del estado de la UI `webview.windows[0].evaluate_js(...)`.
  
- [x] **T2: Ajuste del Prompt para Parseo de Índices (RF3)**
  - [x] En `src/backend/llm_client.py` (`parse_command`), actualizar el _System Prompt_.
  - [x] Añadir explícitamente reglas para deducir `target_index` tanto de números ordinales ("tercera") como cardinales ("archivo 10") y restarles 1.
  
- [x] **T3: Ajuste del Prompt para Rutas Raíz (RF2)**
  - [x] En `src/backend/llm_client.py` (`parse_command` y `generate_chat_response`).
  - [x] Agregar la instrucción en el prompt para que el LLM comprenda que solicitudes de "unidades" o "discos" (ej. "unidad D") deben clasificarse como acción `listar` hacia la ruta raíz (ej. "D:\\").

- [x] **T4: Estilos Frontend para las Tarjetas (RF4 y RF5)**
  - [x] Abrir `src/frontend/styles.css`.
  - [x] Agregar `.cards-container` configurado como `display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 15px;`.
  - [x] Agregar `.card` y aplicar un estilo "Glassmorphism" sutil con transición en el hover.
  - [x] Agregar `.card-index` como un badge absoluto en la esquina, usando color `#D60B0B`.
  
- [x] **T5: Parseador Markdown a Tarjetas UI (RF4 y RF5)**
  - [x] En `src/backend/core.py`, localizar el parseador anidado `parse_md(text)` (aprox. línea 225).
  - [x] Modificar la lógica para que, cuando la expresión regular identifique una lista ordenada (`m_ol`), se abra un `<div class="cards-container">` en lugar de un `<ol>`.
  - [x] Generar cada línea inyectando el string: `<div class="card"><div class="card-index">{index}</div><div class="card-content">{item_text}</div></div>`.
  - [x] Asegurar que el cierre condicional de etiquetas envuelva y cierre correctamente `</div>` para la lista al finalizar.
