# Spec 030 — Motor de Renderizado Enriquecido de Markdown Dinámico y LaTeX Offline (KaTeX)

Estado: validada en Grill-Me Secundario (lista para Fase 4 — Diseño Arquitectónico)

## 1. Resumen Ejecutivo, Motivación y Contexto
Actualmente, el renderizador Markdown del backend en `src/backend/core.py` (`parse_markdown_to_html`) opera mediante expresiones regulares ligeras que cubren únicamente elementos básicos (encabezados, negritas, cursivas, enlaces, listas simples, tarjetas `[1]`, citas simples, separadores y bloques de código estáticos sin botón de copiado). Esta limitación genera cuatro fricciones concretas en la experiencia de **Akai OS Assistant**:

1. **Colapso de tablas GFM:** Cuando el LLM responde con tablas GitHub Flavored Markdown (`| col | col |`), las filas y barras verticales colapsan en párrafos corridos ilegibles dentro del Previsualizador Izquierdo (`#preview-content`) y la Ventana Expandida (`#expanded-content`).
2. **Ausencia de bloques dinámicos enriquecidos:** No existe soporte para alertas/callouts estructurados (`[!NOTE]`, `[!TIP]`, `[!IMPORTANT]`, `[!WARNING]`, `[!CAUTION]`), listas anidadas reales ni checklists interactivos (`- [ ]` / `- [x]`), reduciendo la claridad visual de respuestas técnicas o comparativas.
3. **Bloques de código pasivos sin copiado rápido:** Los bloques ` ```lenguaje ` muestran el lenguaje de forma estática, pero carecen de botón funcional para copiar al portapapeles con confirmación visual y presentan riesgo de desbordamiento o quiebre de líneas en el ancho compacto del Dock.
4. **Falta de renderizado matemático offline (LaTeX):** Las fórmulas matemáticas (`$...$`, `$$...$$`, `\(...\)`, `\[...\]`) se muestran como texto crudo. Por esta razón, `src/akai_brain/AGENTS.md` mantiene actualmente prohibiciones temporales contra el uso de tablas GFM y notación LaTeX.

El objetivo de la **Spec 030** es dotar a Akai de un **motor de renderizado Markdown enriquecido y KaTeX 100% local/offline**, con paridad visual y funcional entre el Previsualizador Compacto (`260 px` de ancho) y la Ventana Expandida (`expanded_window`), alineado estrictamente con el sistema de diseño **Flat Matte Dark Surface Elevation** y la **Regla del Rojo Puro** (`docs/constitution.md` §4), preservando la política **Zero-Bloatware** (`0` dependencias nuevas en `requirements.txt`, `0` peticiones a CDNs externos) y levantando las restricciones temporales de tablas y LaTeX en `src/akai_brain/AGENTS.md`.

---

## 2. Alcance, Exclusiones y Elementos Preservados

### 2.1. En Alcance (Spec 030)
- **Parser GFM y Bloques Enriquecidos (`src/backend/core.py`):**
  - Soporte nativo para **tablas GFM** (`<table>`, `<thead>`, `<tbody>`, `<tr>`, `<th>`, `<td>`) con alineación de columnas y contenedor con scroll horizontal encapsulado.
  - Soporte para **callouts / alertas** (`> [!NOTE]`, `> [!TIP]`, `> [!IMPORTANT]`, `> [!WARNING]`, `> [!CAUTION]`) bajo paleta *Flat Matte Dark + Regla del Rojo Puro*.
  - Soporte para **listas anidadas** multi-nivel, **checklists** (`- [ ]` / `- [x]`), **tarjetas/badges estructurados**, **citas refinadas** y **separadores horizontales** (`<hr>`).
  - Emisión de estructura semántica para **bloques de código interactivos** (cabecera con lenguaje detectado + botón de copiado + contenedor `<pre><code>` sin quiebre artificial de palabras).
- **Motor LaTeX 100% Local y Offline (`src/frontend/libs/katex/`):**
  - Incorporación estática local de KaTeX (JS, CSS y fuentes vectoriales WOFF2) en `src/frontend/libs/katex/`, sin peticiones externas a Internet ni CDNs.
  - Renderizado automático en `#preview-content` (Dock) y `#expanded-content` (Ventana Expandida) para delimitadores `$...$`, `$$...$$`, `\(...\)` y `\[...\]`, con protección contra falsos positivos de `$` y encapsulamiento de scroll horizontal en bloques largos.
- **Interactividad y Paridad UI (Dock + Ventana Expandida):**
  - **Bloques de código interactivos estilo Gemini Web (Idea #7):** Paridad total en `#preview-content` y `#expanded-content` con botón funcional **Copiar**, feedback temporal `"Copiado"` y puente de portapapeles (`navigator.clipboard` + respaldo Win32 `CF_UNICODETEXT` vía `pywebview.api.copy_text_to_clipboard`).
  - **Checklists interactivos efímeros:** Cambio de estado visual al hacer clic en sesión activa del DOM (en memoria visual, sin persistencia en disco ni campos de texto conversacionales).
- **Directivas del Cerebro (`src/akai_brain/AGENTS.md`):**
  - Levantamiento de las prohibiciones temporales sobre tablas GFM y LaTeX, y guía concisa sobre cuándo y cómo aprovechar los nuevos formatos enriquecidos en `modulo_izquierdo`.

### 2.2. Fuera de Alcance
- Persistencia en disco o sincronización con memoria a largo plazo al marcar/desmarcar casillas de checklists.
- Edición de texto enriquecido, inputs conversacionales de texto o envío de mensajes desde la UI (`docs/constitution.md` §4).
- Integración de motores externos en la nube o carga de scripts/fuentes desde CDNs.
- Rediseño estructural de las pestañas **Consola** o **Tokens** de la Ventana Expandida, o cambios en el Orbe 3D y transiciones de ventana de Spec 029.
- Modificación del contrato JSON de 4 campos en `src/akai_brain/AGENTS.md` (`voz`, `texto_orbe`, `modulo_izquierdo`, `espera_respuesta`).

### 2.3. Intacto y Preservado (No Regresión)
- `src/backend/tray_manager.py` y `requirements.txt` intactos (`0` dependencias nuevas de Python).
- Compatibilidad retrospectiva con todos los formatos actuales de `parse_markdown_to_html` (encabezados `h1`–`h6`, negritas, cursivas, código en línea, enlaces `file:///` y HTTP(S), tarjetas numeradas `[1]`/`[2]`, listas simples, citas estándar y `<hr>`).
- Estética **Flat Matte Dark Surface Elevation**, modo **Deep Focus (`Neon High`)**, geometría de Dock de Spec 029 (`#preview-module`, `#status-module` `102 px`, `SetWindowRgn`), controles Specs 027/028 y memoria espacial multi-monitor.

---

## 3. Usuarios, Historias de Usuario y Definiciones

### 3.1. Perfil de Usuario
- **Usuario técnico y de escritorio Windows:** Consulta explicaciones técnicas, comparativas, fragmentos de código, comandos, listas de tareas y fórmulas matemáticas/científicas mediante respuestas visuales en el Previsualizador Compacto (`260 px`) y en la Ventana Expandida, exigiendo legibilidad inmediata, cero desbordamientos y estética sobria *Flat Matte Dark*.

### 3.2. Historias de Usuario
- **HU-1 (Tablas GFM legibles sin romper el Dock):** Como usuario comparando métricas, horarios o configuraciones, quiero ver las tablas Markdown bien alineadas y desplazables horizontalmente dentro de su propio contenedor sin que rompan el ancho de `260 px` del previsualizador ni se colapsen en texto plano.
- **HU-2 (Copiado rápido de código estilo Gemini Web):** Como usuario consultando comandos PowerShell, snippets Python o scripts, quiero que cada bloque de código muestre su lenguaje y un botón funcional de copiado con confirmación `"Copiado"`, tanto en el Dock compacto como en la Ventana Expandida, sin que el código parta palabras arbitrariamente.
- **HU-3 (Fórmulas matemáticas limpias y offline):** Como usuario consultando expresiones algebraicas o científicas, quiero ver fórmulas LaTeX nítidamente tipografiadas al instante y sin depender de Internet, sin que precios como `$50` o variables como `$env` se corrompan por falsos positivos.
- **HU-4 (Callouts sobrios alineados al sistema de diseño):** Como usuario leyendo advertencias, notas o pasos críticos, quiero distinguir callouts (`NOTE`, `TIP`, `IMPORTANT`, `WARNING`, `CAUTION`) dentro de la estética monocroma mate y rojo puro de Akai, sin colores chillones ajenos al escritorio.
- **HU-5 (Checklists y listas anidadas interactivas):** Como usuario revisando pasos de una guía o lista de verificación, quiero ver jerarquías anidadas claras y poder tachar/marcar temporalmente elementos de un checklist durante la sesión visual actual.
- **HU-6 (Respuesta natural del cerebro de Akai):** Como usuario conversando con Akai, quiero que el asistente utilice tablas, fórmulas LaTeX, callouts, checklists y bloques de código cuando realmente mejoren la claridad visual en `modulo_izquierdo`.

### 3.3. Definiciones
- **Scroll Horizontal Encapsulado:** Comportamiento de un contenedor individual (tabla GFM, bloque de código `<pre>` o fórmula display `$$...$$`) que absorbe su propio desbordamiento horizontal (`overflow-x: auto`) manteniendo intactos los límites externos de `#preview-content` (`260 px` de ancho efectivo del módulo) y `#expanded-content`.
- **Falso Positivo de Delimitador `$`:** Interpretación errónea de signos de dólar comunes en prosa o comandos (ej. `$50`, `$19.99`, `$env:PATH`, `entre $10 y $20`) como si delimitaran una expresión matemática LaTeX.
- **Paridad Dock / Ventana Expandida:** Equivalencia funcional y de diseño entre los elementos renderizados dentro del Previsualizador Compacto del Dock (`#preview-content`) y los mostrados en la pestaña **Contenido** de la Ventana Expandida (`#expanded-content`).
- **Estado Efímero de Checklist:** Alternancia visual del estado marcado/desmarcado de una casilla en el DOM actual que vive únicamente mientras ese contenido permanece renderizado en memoria visual, sin escribir archivos ni alterar configuraciones.

---

## 4. Requisitos Funcionales (RF)

### RF-1: Parser Nativo de Tablas GFM y Contención Horizontal
1. **Reconocimiento de tablas GFM:** CUANDO `modulo_izquierdo` contenga una tabla GitHub Flavored Markdown válida (fila de cabecera con `|`, fila separadora con guiones `---` y marcadores opcionales de alineación `:---`, `:---:`, `---:`, seguida de cero o más filas de datos), `parse_markdown_to_html` DEBE transformarla en HTML semántico (`<table>`, `<thead>`, `<tbody>`, `<tr>`, `<th>`, `<td>`) respetando la alineación declarada por columna.
2. **Contenido enriquecido en celdas:** EL SISTEMA debe permitir formato en línea dentro de las celdas (negrita, cursiva, código en línea, enlaces y delimitadores matemáticos) y respetar barras verticales escapadas (`\|`) sin dividir erróneamente columnas.
3. **Protección contra falsos positivos tabulares:** EL SISTEMA NO debe interpretar como tabla bloques de código cercados, código en línea ni párrafos aislados que contengan el carácter `|` sin una fila separadora GFM válida.
4. **Scroll horizontal encapsulado:** CADA tabla renderizada debe envolverse en un contenedor independiente con desplazamiento horizontal propio dentro de `#preview-content` (`260 px`) y `#expanded-content`, evitando que tablas anchas desborden o deformen el ancho del Dock o de la Ventana Expandida.
5. **Estética *Flat Matte Dark*:** LAS TABLAS deben emplear superficies mate neutras con elevación diferenciada para `<thead>`, bordes *hairline* sutiles y tipografía legible tanto en modo estándar como en Deep Focus (`Neon High`).

### RF-2: Bloques de Código Interactivos Estilo Gemini Web (Paridad Dock y Ventana Expandida)
1. **Estructura y cabecera:** CUANDO se renderice un bloque de código cercado (` ```lenguaje ... ``` `), EL SISTEMA debe generar un contenedor con:
   - Una cabecera superior que muestre el nombre del lenguaje detectado (o etiqueta neutra por defecto como `"código"` si no se especifica lenguaje).
   - Un botón interactivo de acción **Copiar** accesible y claramente integrado en la cabecera.
2. **Paridad total de vistas:** LA ESTRUCTURA interactiva, la estética *Flat Matte Dark*, el scroll limpio y el botón funcional de copiado deben operar de forma idéntica tanto en el Previsualizador Compacto (`#preview-content`) como en la Ventana Expandida (`#expanded-content`).
3. **Copiado al portapapeles con respaldo Web:** CUANDO el usuario haga clic en el botón **Copiar** de cualquier bloque de código, EL SISTEMA debe copiar el contenido textual íntegro y sin escapar (preservando saltos de línea e indentación originales, excluyendo la cabecera y etiquetas de UI) priorizando el puente Win32 `CF_UNICODETEXT` vía `pywebview.api.copy_text_to_clipboard` (evitando diálogos de permiso en WebView2, consistente con Spec 022) y usando `navigator.clipboard.writeText` como respaldo automático.
4. **Feedback visual temporal:** TRAS completar el copiado con éxito, el botón debe mostrar feedback temporal claro (`"Copiado"`) durante un intervalo breve y retornar automáticamente a su estado inicial sin producir saltos de diseño ni parpadeos.
5. **Formato de líneas sin quiebre destructivo:** EL CONTENIDO del código debe preservar espacios y saltos de línea (`white-space: pre`) con desplazamiento horizontal limpio dentro de su propio contenedor, quedando prohibido partir palabras o identificadores arbitrariamente (`word-break: break-all`).

### RF-3: Callouts / Alertas Temáticas (*Flat Matte Dark* + Regla del Rojo Puro)
1. **Sintaxis soportada:** CUANDO `modulo_izquierdo` incluya bloques de cita encabezados por `[!NOTE]`, `[!TIP]`, `[!IMPORTANT]`, `[!WARNING]` o `[!CAUTION]` (insensible a mayúsculas/minúsculas en la etiqueta y soportando contenido multilínea, listas o código en línea en su interior), EL SISTEMA debe renderizarlos como componentes Callout estructurados con icono/cabecera semántica diferenciada y cuerpo legible.
2. **Adherencia estricta a la paleta oficial (`docs/constitution.md` §4):**
   - **Callouts informativos (`NOTE`, `TIP`):** DEBEN utilizar exclusivamente superficie mate monocroma neutra (grafito/platino), borde *hairline* neutro e iconografía/acento monocromo limpio (prohibido usar azul, verde, morado u otros colores fuera de la paleta).
   - **Callouts de énfasis/alerta (`IMPORTANT`, `WARNING`, `CAUTION`):** DEBEN utilizar exclusivamente acentos de la gama **rojo puro / carmesí** (`#D60B0B` / `#E11D2E` / `#9E0808`) sobre superficie mate oscura (cero amarillo/naranja/arcoíris genérico), manteniendo jerarquía visual clara entre severidades mediante tratamiento de borde, cabecera o icono.
3. **Preservación de citas estándar:** LAS CITAS Markdown comunes (`> texto` sin marcador `[!TIPO]`) deben renderizarse como citas refinadas diferenciadas visualmente de los callouts y con soporte limpio para múltiples líneas continuas.

### RF-4: Listas Anidadas, Checklists Interactivos Efímeros, Tarjetas/Badges y Separadores
1. **Listas anidadas:** CUANDO el Markdown contenga listas ordenadas o no ordenadas con indentación anidada (2 o más niveles), EL SISTEMA debe preservar la jerarquía estructural HTML (`<ul>`/`<ol>` o listas compatibles con tarjetas) con sangrías compactas adecuadas al ancho de `260 px` del Dock y al ancho completo de la Ventana Expandida.
2. **Checklists visuales e interactividad efímera:**
   - CUANDO una lista incluya elementos de tarea (`- [ ] ...` o `- [x]` / `* [ ]` / `* [X]`), EL SISTEMA debe renderizar casillas estilizadas en *Flat Matte Dark* diferenciando visualmente elementos pendientes y completados.
   - AL hacer clic sobre un elemento/casilla de checklist en `#preview-content` o `#expanded-content`, EL SISTEMA debe alternar su estado marcado/desmarcado en el DOM de la sesión visual activa (estado efímero en memoria, sin persistencia en disco ni introducción de inputs de texto conversacionales).
3. **Tarjetas, badges y separadores refinados:** EL SISTEMA debe mantener y refinar visualmente las tarjetas numeradas (`[1]`, `[2]`), estilizar badges/etiquetas estructuradas discretas derivadas de los componentes existentes (cabeceras de Callouts, chips de lenguaje en bloques de código, índices de tarjetas y código en línea) sin inventar sintaxis propia no estándar, y renderizar separadores horizontales (`---`, `***`) como líneas *hairline* limpias coherentes con *Flat Matte Dark*.

### RF-5: Motor LaTeX 100% Local y Offline (`KaTeX`)
1. **Activos estáticos 100% locales:** EL SISTEMA debe alojar únicamente el bundle oficial mínimo necesario de **KaTeX** (`katex.min.js`, `auto-render.min.js`, `katex.min.css` y las fuentes tipográficas `.woff2` modernas en `src/frontend/libs/katex/fonts/`, omitiendo fuentes legacy `.woff`/`.ttf` y archivos temporales), prohibiendo cualquier petición HTTP/HTTPS a CDNs o recursos remotos en ejecución.
2. **Delimitadores y alcance de renderizado:** AL inyectar contenido HTML en `#preview-content` (Dock) o `#expanded-content` (Ventana Expandida), EL SISTEMA debe procesar y renderizar fórmulas matemáticas con los delimitadores:
   - En línea: `$...$` y `\(...\)`.
   - En bloque (display): `$$...$$` y `\[...\]`.
3. **Protección de código y prevención de falsos positivos de `$`:**
   - EL MOTOR de renderizado matemático DEBE ignorar el interior de etiquetas `<pre>` y `<code>` (incluyendo bloques de código interactivos y código en línea), asegurando que variables como `$env`, `$PATH` o expresiones como `\(x\)` dentro de código permanezcan literales.
   - EL SISTEMA NO debe interpretar importes monetarios ni ocurrencias aisladas o espaciadas impropias de `$` (ej. `"cuesta $50"`, `"entre $10 y $20"`, `"$env"`) como fórmulas LaTeX.
4. **Scroll horizontal encapsulado en fórmulas largas:** CADA bloque matemático display (`$$...$$`, `\[...\]`) cuyo ancho renderizado exceda el contenedor disponible (`260 px` en Dock o el panel en Ventana Expandida) debe contar con desplazamiento horizontal encapsulado propio sin recortar signos ni ensanchar el Dock.
5. **Degradación elegante ante errores de sintaxis:** SI una expresión LaTeX emitida por el LLM contiene errores sintácticos, KaTeX debe fallar silenciosamente sin lanzar excepciones no capturadas ni bloquear la renderización del resto del contenido, mostrando el texto de la expresión de forma legible.

### RF-6: Actualización de Directivas en `src/akai_brain/AGENTS.md`
1. **Levantamiento de restricciones:** EL SISTEMA debe eliminar en `src/akai_brain/AGENTS.md` las prohibiciones vigentes contra el uso de tablas Markdown (`| col | col |`) y notación LaTeX (`$...$`, `$$...$$`, `\frac`, etc.).
2. **Guía de uso enriquecido en `modulo_izquierdo`:** `src/akai_brain/AGENTS.md` debe documentar de forma concisa y accionable cuándo conviene emplear:
   - Tablas GFM (comparativas estructuradas, matrices breves).
   - Fórmulas KaTeX (`$...$` en línea y `$$...$$` en bloque para matemáticas, física o métricas).
   - Callouts (`> [!NOTE]`, `[!TIP]`, `[!IMPORTANT]`, `[!WARNING]`, `[!CAUTION]`).
   - Checklists (`- [ ]` / `- [x]`) y listas anidadas.
   - Bloques de código cercados con identificador de lenguaje (` ```python `, ` ```powershell `, etc.) para habilitar el copiado rápido.
3. **Inmutabilidad del contrato JSON:** EL ARCHIVO `src/akai_brain/AGENTS.md` debe mantener intacto e invariable el contrato estricto de 4 campos JSON (`voz`, `texto_orbe`, `modulo_izquierdo`, `espera_respuesta`), manteniendo la regla de que `voz` nunca contenga Markdown ni código ni LaTeX crudo.

---

## 5. Requisitos No Funcionales (RNF)

- **RNF-1 (Zero-Bloatware y Operación 100% Offline):** Prohibido añadir dependencias externas a `requirements.txt`. Todos los activos de KaTeX (JS, CSS y fuentes WOFF2) deben residir localmente en `src/frontend/libs/katex/` y operar con conectividad de red nula (`0` peticiones externas). El consumo de CPU en reposo (`STANDBY`/`WAITING`) debe mantenerse en `~0%`.
- **RNF-2 (Fidelidad Visual *Flat Matte Dark* y Deep Focus):** Tablas, callouts, checklists, citas, separadores, bloques de código y tipografía KaTeX deben respetar la paleta neutra grafito/platino y la Regla del Rojo Puro tanto en el tema estándar (`~88%` mate) como en **Deep Focus (`Neon High`, `94%` obsidiana mate)**, sin tintes borgoña, salmón ni arcoíris genérico.
- **RNF-3 (Integridad Geométrica y Cero Desbordamiento):** Ningún elemento renderizado (tablas anchas, líneas largas de código o fórmulas `$$...$$` extensas) puede ensanchar `#preview-module`, desalinear `#right-column` ni generar scroll horizontal global en `#preview-content` o `#expanded-content`.
- **RNF-4 (Seguridad HTML / Prevención de XSS):** `parse_markdown_to_html` debe seguir escapando HTML arbitrario o etiquetas `<script>` antes de construir estructuras Markdown, garantizando que el contenido generado por el LLM no ejecute código inyectado en WebView2 ni altere el texto crudo copiado al portapapeles.
- **RNF-5 (Tolerancia a Fallos Silenciosa y Cero Regresión):** Si falla el copiado vía `navigator.clipboard`, debe operar automáticamente el respaldo Win32 `pywebview.api.copy_text_to_clipboard`; si falla un fragmento LaTeX o la carga de KaTeX, la UI debe continuar renderizando el Markdown restante sin diálogos de error del SO (`logs/akai.log` si ocurre error backend). `src/backend/tray_manager.py` y `requirements.txt` deben conservar `git diff` vacío.
- **RNF-6 (Determinismo y Cobertura `unittest`):** La lógica pura de `parse_markdown_to_html` (tablas GFM, callouts, listas anidadas, checklists, código con cabecera y preservación de delimitadores matemáticos) debe ser verificable mediante pruebas unitarias deterministas con `unittest` estándar de Python (`0` dependencias externas), complementadas con verificación visual real en PyWebView.

---

## 6. Casos de Uso, Casos Límite y Tolerancia a Fallos

- **CU-1 (Respuesta mixta enriquecida en Dock y Ventana Expandida):** El usuario pide comparar algoritmos o fórmulas matemáticas. Akai emite `modulo_izquierdo` con una tabla GFM, una fórmula `$$...$$`, un callout `> [!TIP]` y un bloque ` ```python `. El Previsualizador Compacto (`260 px`) renderiza todo dentro de *Flat Matte Dark*; el usuario copia el código con un clic (ve `"Copiado"`), expande a la Ventana Grande (`expanded_window`) y observa exactamente la misma fidelidad visual, controles de copiado y fórmulas KaTeX.
- **CU-2 (Checklist en sesión):** El usuario pide pasos de verificación (`- [ ] ...`). Hace clic en dos casillas en el Dock para marcarlas visualmente como completadas mientras ejecuta la tarea; al cerrar o recibir una nueva respuesta, no queda basura persistida en disco.
- **CL-1 (Tabla ancha o ecuación larga en `260 px`):** Una tabla de 5 columnas o una ecuación extensa `$$ \sum_{i=1}^{n} ... $$` supera los `260 px` del previsualizador. Únicamente el contenedor de esa tabla o de esa ecuación muestra scroll horizontal interno; el texto circundante y los márgenes del Dock permanecen perfectamente alineados.
- **CL-2 (Falsos positivos con `$`):** Un texto contiene `"El SSD cuesta $89 y la RAM $45; revisa $env:USERPROFILE"`. El sistema renderiza el texto íntegro de forma literal sin convertir `"89 y la RAM "` en matemática cursiva.
- **CL-3 (Código con `$` o sintaxis LaTeX dentro de ` ``` ` o `` `...` ``):** Un bloque de código PowerShell/Bash o LaTeX crudo contiene `$x = 10` o `$$\frac{a}{b}$$`. KaTeX respeta `<pre>` y `<code>` y no transforma el código ni altera lo copiado por el botón **Copiar**.
- **CL-4 (Fórmula LaTeX mal formada):** El LLM emite `$\frac{1}{$` sin cerrar llaves. KaTeX captura el error internamente, muestra la expresión legible de respaldo sin romper el resto del mensaje ni arrojar errores modales en pantalla.
- **CL-5 (Portapapeles bloqueado en WebView2):** Si `navigator.clipboard.writeText` es rechazado por restricciones de contexto en WebView2, el puente `pywebview.api.copy_text_to_clipboard` escribe el texto en el portapapeles de Windows mediante `CF_UNICODETEXT` y muestra igualmente `"Copiado"`.
- **CL-6 (Inyección HTML / caracteres especiales en tabla o código):** Si un bloque de código o celda contiene `<script>alert(1)</script>` o `& < >`, el texto se escapa de manera segura para mostrarlo literalmente en pantalla y se copia como texto plano exacto `<script>alert(1)</script>` al pulsar **Copiar**.

---

## 7. Criterios de Aceptación

1. **Verificación Base SDD y Unit Tests:** `tools/qa_baseline.py --all --strict-tray --strict-reqs` pasa al 100%, y la suite específica `tests/test_markdown_parser.py` (`unittest` estándar, ejecutada mediante `./.venv/Scripts/python.exe -m unittest tests/test_markdown_parser.py`) pasa al 100% sobre `parse_markdown_to_html` (tablas GFM, callouts, checklists, listas anidadas, bloques de código con lenguaje y protección de HTML/delimitadores), dejando `tools/qa_baseline.py` intacto hasta la Sección 11.
2. **Auditoría Offline y Zero-Bloatware:** `src/frontend/libs/katex/` contiene localmente el JS, CSS y fuentes WOFF2 necesarios; una inspección estática confirma `0` referencias a CDNs externos (`cdn.jsdelivr.net`, `unpkg.com`, etc.) y `git diff` vacío en `requirements.txt` y `src/backend/tray_manager.py`.
3. **Verificación E2E en PyWebView Real (Dock `260 px` + Ventana Expandida):**
   - Tablas GFM anchas y bloques `$$...$$` largos desplazan horizontalmente dentro de su propio contenedor sin deformar ni desbordar `#preview-content` ni `#expanded-content`.
   - Bloques de código en ambas vistas muestran lenguaje detectado, botón funcional **Copiar** con feedback `"Copiado"`, copiado real verificado en portapapeles de Windows (incluyendo caracteres especiales/saltos de línea) y `white-space: pre` sin `word-break: break-all`.
   - Callouts `NOTE`/`TIP` en mate neutro y `IMPORTANT`/`WARNING`/`CAUTION` en rojo puro (`#D60B0B` / `#E11D2E` / `#9E0808`), tanto en modo estándar como en Deep Focus (`Neon High`).
   - Checklists permiten toggle visual en sesión DOM y listas anidadas mantienen sangría legible.
   - KaTeX renderiza `$...$`, `$$...$$`, `\(...\)` y `\[...\]`, ignorando código y evitando falsos positivos como `$50` o `$env`.
4. **Directivas del Cerebro:** `src/akai_brain/AGENTS.md` ya no prohíbe tablas ni LaTeX, documenta el uso adecuado de los nuevos componentes enriquecidos y conserva intacto el contrato JSON de 4 campos.
5. **Higiene:** Toda captura o script temporal de validación QA ha sido eliminado antes de cerrar la spec.

---

## 8. Trazabilidad de Archivos Previstos

| Área | Archivos Impactados (Previstos) | Propósito Principal |
| :--- | :--- | :--- |
| **Backend Parser** | `src/backend/core.py` | Extensión de `parse_markdown_to_html` (tablas GFM, callouts, listas anidadas, checklists, estructura interactiva de código) y seguridad HTML. |
| **Activos Offline KaTeX** | `src/frontend/libs/katex/` | Script KaTeX, auto-render, CSS y fuentes WOFF2 100% locales. |
| **Frontend Dock** | `src/frontend/index.html`, `src/frontend/styles.css`, `src/frontend/app.js` | Carga local de KaTeX, renderizado matemático en `#preview-content`, estilos *Flat Matte Dark*, copiado interactivo y toggle efímero de checklists. |
| **Ventana Expandida** | `src/frontend/expanded.html`, `src/frontend/expanded.css`, `src/frontend/expanded.js` | Paridad total en `#expanded-content` (KaTeX, estilos, botón Copiar, scroll encapsulado, checklists). |
| **Directivas LLM** | `src/akai_brain/AGENTS.md` | Levantamiento de restricciones de tablas/LaTeX y guía de formato enriquecido en `modulo_izquierdo`. |
| **Pruebas Unitarias** | `tests/test_markdown_parser.py` (`unittest` estándar) | Cobertura determinista del parser Markdown enriquecido (`tools/qa_baseline.py` permanece intacto hasta la Sección 11). |
| **Protegidos (Sin Cambios)** | `src/backend/tray_manager.py`, `requirements.txt` | Verificación estricta de `git diff` vacío. |

---

## 9. Decisiones Validadas en Fase 1 y Fase 3 (Grill-Me Inicial y Secundario)

1. **Flujo SDD:** `/sdd-team` (~8 archivos entre parser backend, activos locales KaTeX, Dock HTML/CSS/JS, Expanded HTML/CSS/JS y `src/akai_brain/AGENTS.md`).
2. **Contención en Previsualizador (`260 px`) y Ventana Expandida:** Tablas GFM anchas y fórmulas `$$...$$` / `\[...\]` largas deben contar con scroll horizontal encapsulado propio sin desbordar el Dock.
3. **Bloques de Código Interactivos (Idea #7):** Paridad completa Dock/Expanded con cabecera de lenguaje + botón funcional **Copiar** (feedback `"Copiado"`) priorizando Win32 `pywebview.api.copy_text_to_clipboard` (`CF_UNICODETEXT`) con respaldo `navigator.clipboard.writeText`, más `white-space: pre` sin `word-break: break-all`.
4. **Paleta de Callouts:** Estrictamente *Flat Matte Dark + Regla del Rojo Puro* (`NOTE`/`TIP` en mate neutro; `IMPORTANT`/`WARNING`/`CAUTION` con acento `#D60B0B`/`#E11D2E`/`#9E0808`, cero colores arcoíris).
5. **Checklists y Badges:** Checklists con toggle temporal en sesión del DOM al hacer clic (estado efímero sin persistencia en disco ni inputs de texto conversacionales); badges derivados de los componentes Markdown/Akai existentes sin inventar sintaxis nueva no estándar.
6. **KaTeX Offline:** Bundle mínimo oficial en `src/frontend/libs/katex/` (JS, `auto-render`, CSS y solo fuentes `.woff2` modernas, limpiando fuentes legacy y archivos temporales), soportando `$...$`, `$$...$$`, `\(...\)`, `\[...\]` y protegiendo bloques/código en línea y precios/variables con `$`.
7. **Pruebas `unittest` vs `qa_baseline.py`:** Crear `tests/test_markdown_parser.py` en Spec 030 (`python -m unittest`), dejando `tools/qa_baseline.py` intacto hasta la Sección 11.
8. **Cerebro de Akai (`src/akai_brain/AGENTS.md`):** Levantar restricciones temporales contra tablas y LaTeX, y documentar uso conciso de formatos enriquecidos manteniendo intacto el contrato JSON de 4 campos.
