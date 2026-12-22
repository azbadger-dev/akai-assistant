# Spec 029 — Rediseño Estético Integral (*Flat Matte Dark Surface Elevation*), Orbe Rojo Puro y Animaciones GPU Cero-Parpadeo

Estado: aprobada para arquitectura (Grill-Me Secundario validado)

## 1. Resumen Ejecutivo, Motivación y Contexto
La interfaz visual actual de Akai OS Assistant arrastra tres fricciones de calidad y cohesión visual que degradan la experiencia diaria en escritorio Windows multi-monitor (60–165 Hz):

1. **Estética borgoña/salmón desalineada del escritorio:** El lenguaje visual *Smoked Glass* actual tiñe superficies con tonos vino/borgoña (`rgba(24, 10, 16, ...)`) y emplea bordes, textos de acento y gradientes del Orbe 3D en tonos rosados/salmón (`#FFAAAA`, `#FF6666`, `rgb(255, 210, 210)`), chocando con una estética sobria de escritorio monocromático minimalista. Además, el modo **Razonamiento Avanzado / Deep Focus** (`.dock-deep-focus` / `Neon High`) aplica un fondo `#020102` con resplandores pesados (`0 0 24px`) y bordes neón gruesos de apariencia anticuada y agresiva.
2. **Parpadeo y saltos geométricos en transiciones de ventana:** Al mostrar/ocultar `#preview-module`, desplegar `#settings-module` (`⚙`) o conmutar entre el **Dock Compacto** y el **Mini-Widget (`88×88 px`)**, las reconfiguraciones secuenciales de geometría y transparencia de ventana provocan reasignaciones visibles del *swap-chain* de WebView2, generando parpadeos, teletransportes y desplazamientos momentáneos de `#visualizer-module` hacia la barra de tareas.
3. **Truncamiento en `#status-module`:** La altura actual de `85 px` en `#status-module` limita la lectura cómoda de mensajes de estado de hasta 3 líneas, ocasionando recortes horizontales prematuros o falta de holgura vertical.

El objetivo de la **Spec 029** es reemplazar integralmente el sistema de diseño visual por **Flat Matte Dark Surface Elevation** (superficies mate en gris neutro/grafito con translucidez sutil `~86–90%`, bordes *hairline* nítidos y regla estricta de **Rojo Puro** reservado para estados activos), modernizar el modo **Deep Focus (`Neon High`)**, refinar el **Orbe 3D** a blanco/platino en reposo y espectro rojo puro en actividad, ampliar `#status-module` a `~98–106 px` para **3 líneas completas**, y garantizar **transiciones 100% libres de parpadeo aceleradas por GPU (60–165 Hz)** en los 6 momentos críticos del ciclo de vida visual. Todo ello preservando intacto el principio *Zero-Bloatware* (`0` dependencias nuevas, `~0%` CPU en reposo) y alineando la documentación normativa del proyecto.

---

## 2. Alcance, Exclusiones y Elementos Preservados

### 2.1. En Alcance (Spec 029)
- **Sistema de Diseño Unificado (*Flat Matte Dark Surface Elevation*):** Nueva paleta, tokens CSS, elevación tonal mate, bordes *hairline* neutros y jerarquía tipográfica unificada en todas las vistas PyWebView:
  - Dock Compacto (`#right-column`: `#visualizer-module` + `#status-module`).
  - Previsualizador Izquierdo (`#preview-module`).
  - Panel Modular de Configuración `⚙` (`#settings-module`, Páginas 1 y 2).
  - Mini-Widget flotante (`88×88 px`).
  - Ventana Expandida (`expanded_window`: pestañas **Contenido**, **Consola** y **Tokens**).
- **Rediseño de Modo Deep Focus / Razonamiento Avanzado (`.dock-deep-focus`, `Neon High`):** Tratamiento arquitectónico oscuro limpio con señal nítida en rojo puro y sin halos neón difusos ni estética `#020102` + `0 0 24px`.
- **Refinación Cromática del Orbe 3D (`visualizer.js`):** Blanco/platino puro en `WAITING`; rojo puro saturado en estados activos, erradicando tintes salmón/rosados.
- **Ampliación de `#status-module`:** Altura exacta de `102 px` (`+17 px` frente a `85 px`, manteniendo ancho `210 px` intacto), estirando `#preview-module` y `#right-column` en `+17 px` (`307 px` → `324 px`, y `531 px` → `548 px` con `⚙` abierto) para mantener alineación exacta de bordes y soporte real para hasta **3 líneas completas** con salto automático y transición vertical suave.
- **Animaciones GPU Cero-Parpadeo (60–165 Hz):** Corrección de causa raíz en cambios de geometría de ventana + física *spring* táctil en las 6 transiciones del ciclo de vida y micro-interacciones internas, con soporte a `prefers-reduced-motion`.
- **Alineación Documental:** Actualización de `docs/constitution.md` (Sección 4) y `.agents/skills/web-ui-bridge/SKILL.md` al nuevo sistema oficial de diseño.
- **Protocolo Obligatorio de QA Visual Autónomo:** Inspección en vivo mediante capturas de pantalla temporales en escritorio real sobre ventanas PyWebView activas (con eliminación obligatoria al cierre).

### 2.2. Fuera de Alcance (Diferido a Spec 030 — Roadmap §10.1)
- Parser nativo de tablas GFM en `parse_markdown_to_html` (`src/backend/core.py`).
- Integración local offline de `KaTeX` (`$...$` / `$$...$$`).
- Bloques enriquecidos / callouts (`[!NOTE]`, `[!TIP]`, `[!WARNING]`, `[!IMPORTANT]`), cabeceras de lenguaje y botón de copiado en bloques de código.
- Levantamiento de restricciones Markdown/LaTeX en `src/akai_brain/AGENTS.md`.

### 2.3. Intacto y Preservado (No Regresión)
- `src/backend/tray_manager.py`: System Tray 100% intacto (`git diff` vacío).
- `requirements.txt`: `0` dependencias nuevas de Python o JavaScript; prohibido importar librerías externas de animación o CSS/JS.
- Contratos IPC vigentes de `pywebview.api` y flujos funcionales existentes: paginación de ajustes (`⚙`), slider de volumen, botón **Repetir audio**, **Consola en vivo**, pestaña **Tokens**, auto-pausa de micrófono y multimedia (Specs 027 y 028), memoria espacial multi-monitor (`config.json`) y *snap* magnético del Mini-Widget (`88×88 px`).

---

## 3. Usuarios, Historias de Usuario y Definiciones

### 3.1. Perfil de Usuario
- **Usuario principal de escritorio Windows (setup multi-monitor, 60–165 Hz):** Utiliza a Akai como asistente de escritorio minimalista junto a widgets monocromáticos oscuros y exige fluidez visual nativa de alto refresco sin parpadeos, sin colores estridentes en reposo y con legibilidad inmediata de estados y respuestas.

### 3.2. Historias de Usuario
- **HU-1 (Cohesión estética de escritorio):** Como usuario de escritorio minimalista, quiero que los paneles de Akai usen superficies gris/grafito mate con translucidez neutra sutil y bordes nítidos, permaneciendo en monocromático limpio durante el reposo y reservando el rojo puro exclusivamente para los estados activos.
- **HU-2 (Deep Focus moderno y sobrio):** Como usuario en modo de razonamiento avanzado (`Neon High`), quiero distinguir claramente que Akai está en Deep Focus mediante un acabado obsidiana mate elegante y un acento rojo puro definido, sin resplandores neón agresivos ni sensación visual anticuada.
- **HU-3 (Lectura sin cortes en estado):** Como usuario mirando el módulo de estado de Akai, quiero leer mensajes de hasta 3 líneas completas sin cortes horizontales en la primera línea ni desbordamientos, con transiciones suaves al actualizarse el texto.
- **HU-4 (Transiciones sin parpadeo ni saltos):** Como usuario en monitores de alta frecuencia (hasta 165 Hz), quiero que al despertar Akai, abrir el previsualizador izquierdo, desplegar `⚙`, minimizar al Mini-Widget `88×88 px` o expandir la ventana grande, todo ocurra con física *spring* fluida en GPU sin parpadeos ni saltos hacia la barra de tareas.
- **HU-5 (Coherencia del Orbe 3D):** Como usuario observando el Orbe 3D en el Dock y el Mini-Widget, quiero verlo en blanco/platino puro al esperar y en rojo puro saturado al escuchar, pensar o hablar, sin destellos rosados ni salmón.

### 3.3. Definiciones
- **Flat Matte Dark Surface Elevation:** Sistema visual basado en capas mate en gris/grafito neutro con translucidez sutil (`~86–90%` opacidad), diferenciación jerárquica por escalones tonales discretos y bordes *hairline* neutros (`1px`), libre de tintes vino/borgoña o rosados.
- **Regla del Rojo Puro:** Restricción cromática que prohíbe tonos salmón/rosados (`#FFAAAA`, `#FF6666`, etc.) y confina el uso de rojo saturado puro (`#D60B0B` / `#E11D2E` / `#9E0808`) a indicadores de actividad, Orbe 3D activo, slider de volumen, switches/estados encendidos y acentos interactivos.
- **Física *Spring* Táctil en GPU:** Curvas de aceleración/desaceleración basadas exclusivamente en propiedades compuestas en GPU (`transform` y `opacity`), diseñadas para sentirse inmediatas, elásticas y libres de rebotes artificiales exagerados a 60–165 Hz.
- **Cambio Geométrico Atómico Invisible:** Secuencia de transición en la que la reconfiguración de dimensiones/posición de la ventana nativa ocurre únicamente mientras el contenido visual está oculto/contraído al final de un *fade-out*, evitando exponer frames intermedios o parpadeos del *swap-chain* al usuario.

---

## 4. Requisitos Funcionales (RF)

### RF-1: Sistema de Diseño Oficial (*Flat Matte Dark Surface Elevation*)
1. **Erradicación del tema anterior:** EL SISTEMA debe eliminar por completo los fondos *Smoked Glass* borgoña/vino (`rgba(24, 10, 16, ...)`) y cualquier tinte rosado/salmón en fondos, bordes, sombras, textos y controles (`rgba(255, 60, 60, 0.26)`, `#FFAAAA`, `#FF6666`, `#FF7777`, `#FF8888`). **Excepción única aprobada:** conservar `#FF7A8A` exclusivamente como color de severidad media/precaución en la pestaña **Tokens** (Spec 023).
2. **Superficies mate neutras:** TODAS las superficies base de Akai (Dock Compacto, Previsualizador Izquierdo, Panel `⚙`, Mini-Widget y Ventana Expandida) deben emplear capas mate en gris neutro/grafito oscuro con translucidez sutil (`~86–90%` de opacidad) y cero tinte cromático cálido/vino.
3. **Jerarquía por elevación tonal y bordes *hairline*:** LA INTERFAZ debe distinguir contenedores primarios, tarjetas internas, bloques de consola/código y controles elevados mediante escalones tonales discretos de grafito/gris combinados con bordes *hairline* neutros y nítidos (`1px solid rgba(255, 255, 255, 0.10–0.14)`).
4. **Regla del Rojo Puro:**
   - MIENTRAS Akai se encuentre en estado de reposo/espera (`WAITING` / `STANDBY`), la interfaz debe mantenerse en monocromático limpio (grafito, grises neutros, blanco y platino).
   - CUANDO Akai entre en un estado activo (`LISTENING`, `THINKING`, `SPEAKING`, `DEEP_FOCUS`), o el usuario interactúe con controles activos (relleno del slider de volumen, switches encendidos, estados de foco/hover activos, holding de auto-pausa o botones de acción), EL SISTEMA debe aplicar exclusivamente la gama de **rojo puro saturado** (`#D60B0B`, `#E11D2E`, `#9E0808`) sin derivaciones salmón ni rosadas.
5. **Cohesión transversal entre vistas:** EL SISTEMA debe compartir un sistema unificado de tokens de diseño CSS (colores de superficie, bordes, tipografía, radios, elevaciones y acentos) entre el Dock Compacto (`index.html`/`styles.css`), el Mini-Widget y la Ventana Expandida (`expanded.html`/`expanded.css`, incluyendo pestañas **Contenido**, **Consola** y **Tokens**).

### RF-2: Rediseño Integral del Modo Razonamiento Avanzado / Deep Focus (`Neon High`)
1. **Sustitución de la estética anterior:** EL SISTEMA debe eliminar de `.dock-deep-focus` (y sus equivalentes en Mini-Widget y Ventana Expandida) el fondo `#020102`, los halos difusos pesados (`0 0 24px`) y los bordes neón gruesos.
2. **Acabado arquitectónico moderno:** CUANDO el perfil de razonamiento avanzado (`Neon High` / Deep Focus) esté activo, EL SISTEMA debe aplicar:
   - Superficie obsidiana mate más profunda (`94%` de opacidad neutra) respecto a la superficie estándar (`~88%`).
   - Riel superior fino en rojo puro (`2px`, `#D60B0B` / `#E11D2E`) combinado con borde *hairline* neutro limpio, sin resplandor difuso invasivo ni halos `0 0 24px`.
   - Píldora discreta **`NEON`** en la cabecera de estado (`#status-module` / cabecera de ventana expandida / indicador de perfil) para señalizar inequívocamente el modo activo.
3. **Paridad entre vistas:** EL ESTADO visual Deep Focus debe reflejarse de forma coherente y simultánea en el Dock Compacto, el Previsualizador Izquierdo, el Mini-Widget (`88×88 px`) y la Ventana Expandida.

### RF-3: Refinación Cromática del Orbe 3D (`src/frontend/visualizer.js`)
1. **Estado de reposo (`WAITING`):** MIENTRAS Akai esté en reposo o espera pasiva, el Orbe 3D debe renderizarse en espectro blanco/platino puro y limpio.
2. **Estados activos (`LISTENING`, `THINKING`, `SPEAKING`, `DEEP_FOCUS`):** CUANDO Akai pase a cualquier estado activo, el Orbe 3D debe interpolar suavemente (*Lerp*) hacia una paleta de **rojo puro y saturado** (`#E11D2E` / `#D60B0B` / `#8A0606`), eliminando por completo los gradientes superiores rosados o salmón (`rgb(255,210,210)`, `rgb(255,140,140)`, `rgb(255,180,180)`).
3. **Preservación de dinámica del Mini-Widget:** LA REFACTORIZACIÓN cromática debe conservar intactas la suavidad de interpolación *Lerp* y la animación geométrica/reactiva actual del Mini-Widget (`88×88 px`).

### RF-4: Ampliación y Legibilidad de `#status-module` (3 Líneas Completas)
1. **Geometría recalculada sin saltos:** EL SISTEMA debe fijar la altura de `#status-module` en **`102 px` exactos** (`+17 px` respecto a `85 px`), manteniendo el ancho oficial de `210 px` y estirando en `+17 px` tanto `#preview-module` (`307 px` → `324 px`) como `#right-column` (`307 px` → `324 px` sin ajustes; `531 px` → `548 px` con ajustes abiertos; `DOCK_BASE_HEIGHT`: `339 px` → `356 px`) para conservar alineación matemática exacta de bordes con `0 px` de salto.
2. **Soporte de 3 líneas sin truncamiento horizontal:** `#status-module` debe mostrar una cabecera compacta de estado acompañada de un área de texto capaz de alojar hasta **3 líneas completas con salto automático de línea** (`-webkit-line-clamp: 3` o equivalente nativo limpio), garantizando ausencia total de cortes horizontales en la línea 1 y ausencia de desbordamiento vertical fuera del módulo.
3. **Transición textual suave:** CUANDO cambie el texto de estado en `#status-module`, la actualización debe presentarse mediante una transición vertical ascendente suave y legible, sin parpadeos bruscos.

### RF-5: Animaciones Cero-Parpadeo en GPU para las 6 Transiciones Críticas y Micro-Interacciones
EL SISTEMA debe ejecutar todas las transiciones visuales mediante propiedades aceleradas por GPU (`transform`, `opacity`) a 60–165 Hz, con un **ritmo pausado/cinemático (`~320–380 ms`)** y física *spring* táctil sutil para las transiciones mayores de ventana/panel, resolviendo la reconfiguración de geometría/transparencia de ventana para erradicar el parpadeo de *swap-chain* de WebView2 y cualquier aparición momentánea del visualizador en la barra de tareas:

1. **Transición 1 — Wake / Standby:**
   - AL despertar desde reposo hacia el escritorio o regresar a Standby, el Dock debe entrar/salir con física *spring* táctil moderna (micro-escala/compresión combinada con desplazamiento vertical natural desde/hacia el borde inferior), reemplazando la traslación plana actual.
2. **Transición 2 — Aparición y Ocultación de `#preview-module` Izquierdo:**
   - AL abrir o cerrar `#preview-module`, el panel debe emerger/replegarse orgánicamente desde detrás de la columna derecha con **cero parpadeo de ventana** y **cero desplazamiento horizontal o vertical** de `#visualizer-module` y `#status-module`.
3. **Transición 3 — Expandir / Colapsar (`#preview-module` ↔ `expanded_window`):**
   - AL expandir hacia la Ventana Grande o colapsar de vuelta al Dock, la transición debe coordinar el cierre/ocultación y la apertura de `expanded_window` (opacidad + micro-escalado sutil tipo modal nativo) sin parpadeos del Dock ni apariciones en seco.
4. **Transición 4 — Panel `#settings-module` (`⚙`):**
   - AL pulsar `⚙` para abrir o cerrar el panel modular superior, `#settings-module` debe desplegarse suavemente emergiendo desde el borde superior de `#visualizer-module` (y retraerse limpiamente hacia él) con **cero parpadeo** y **cero salto de `#visualizer-module` hacia la barra de tareas**.
5. **Transición 5 — Minimizar a Mini-Widget (`88×88 px`) y Maximizar al Dock Oficial:**
   - AL conmutar entre Dock Compacto y Mini-Widget (`88×88 px`), EL SISTEMA debe ejecutar una coreografía estricta en 2 tiempos: **(a)** compresión + *fade-out* en origen → **(b)** cambio geométrico atómico invisible de la ventana → **(c)** *spring-in* en destino, garantizando ausencia total de parpadeo o teletransporte visible en cualquiera de los 3 monitores del usuario, y manteniendo arrastre y *snap* magnético fluidos a alta frecuencia.
6. **Transición 6 — Micro-interacciones Internas:**
   - EL SISTEMA debe aplicar respuesta táctil-visual coherente y rápida (`140–200 ms`) en botones (`✕`, `—`, `⚙`, `⛶`), interruptores/switches, paginación de ajustes (`Página 1 ↔ Página 2`), actualización de mensajes/respuestas y entrada escalonada (*staggered entrance*) de tarjetas de resultados.
7. **Accesibilidad de movimiento:** CUANDO el sistema operativo o entorno tenga activo `prefers-reduced-motion: reduce`, EL SISTEMA debe reducir o suprimir desplazamientos/escalados manteniendo transiciones de opacidad limpias y funcionales.

### RF-6: Alineación Documental y Verificación Visual Autónoma en Vivo
1. **Actualización normativa de diseño:** EL SISTEMA (como parte de esta spec) debe actualizar `docs/constitution.md` (Sección 4: *Sistema de Diseño UI/UX*) y `.agents/skills/web-ui-bridge/SKILL.md` para documentar oficialmente *Flat Matte Dark Surface Elevation*, la regla del Rojo Puro, los tokens de Deep Focus y las reglas de animación cero-parpadeo.
2. **Protocolo QA Visual Autónomo en Escritorio Real:** ANTES de dar por completada la spec, la validación debe ejercitar ventanas PyWebView reales en el escritorio capturando pantallas temporales (almacenadas en `scratch/` o `%TEMP%` y **eliminadas obligatoriamente al finalizar**) cubriendo como mínimo:
   - Dock Compacto en reposo (`WAITING`), estados activos (`LISTENING`, `THINKING`, `SPEAKING`) y Deep Focus (`Neon High`).
   - `#status-module` con textos cortos de 1 línea y textos largos de 3 líneas completas.
   - `#preview-module` desplegado con tarjetas y texto Markdown.
   - `#settings-module` (`⚙`) desplegado en Página 1 y Página 2.
   - Mini-Widget (`88×88 px`) en modo estándar y Deep Focus.
   - Ventana Expandida (`expanded_window`) en las 3 pestañas (**Contenido**, **Consola**, **Tokens**) y en Deep Focus.

---

## 5. Requisitos No Funcionales (RNF)

- **RNF-1 (Zero-Bloatware y CPU ~0% en reposo):** Prohibido añadir librerías CSS, JS o paquetes Python en `requirements.txt`. Las animaciones deben ejecutarse exclusivamente con CSS3 nativo (`transform`, `opacity`, curvas Bézier) y `requestAnimationFrame` en el Orbe existente, sin bucles activos ni consumo de CPU apreciable cuando Akai está en `STANDBY`/`WAITING`.
- **RNF-2 (Fluidez en Alta Frecuencia 60–165 Hz):** Las animaciones CSS de interfaz deben evitar animar propiedades que fuercen *layout reflow* o *paint* repetido (`width`, `height`, `top`, `left`, `box-shadow` masivo por frame) durante las transiciones críticas, operando en el hilo compositor GPU de WebView2.
- **RNF-3 (Cero Regresión en Archivos y Contratos Protegidos):** `src/backend/tray_manager.py` y `requirements.txt` deben permanecer sin modificaciones (`git diff` vacío). Los endpoints IPC de `pywebview.api`, el sistema de paginación `⚙`, los controles Specs 027/028 y la memoria multi-monitor deben operar sin regresiones.
- **RNF-4 (Tolerancia a Fallos Silenciosa):** Cualquier error puntual al invocar APIs Win32/WebView2 durante transiciones geométricas o cambios de estado debe registrarse en `logs/akai.log` y degradar con seguridad al estado visible válido, sin mostrar diálogos de error ni dejar ventanas bloqueadas o invisibles.
- **RNF-5 (Higiene del Repositorio):** Toda captura de pantalla o artefacto de prueba generado durante el QA visual autónomo debe residir únicamente en ubicaciones temporales (`scratch/` o `%TEMP%`) y ser eliminado antes del cierre de la spec.

---

## 6. Casos de Uso, Casos Límite y Tolerancia a Fallos

- **CU-1 (Despertar, hablar y volver a reposo):** El usuario dice *"Oye Akai"* → el Dock emerge desde el borde inferior con *spring* táctil → `#status-module` muestra el estado con transición suave de hasta 3 líneas → el Orbe 3D transiciona suavemente de blanco/platino a rojo puro → al terminar vuelve a blanco/platino y superficie monocromática limpia en espera.
- **CU-2 (Apertura de `⚙` con `#preview-module` abierto o cerrado):** El usuario pulsa `⚙` → `#settings-module` emerge suavemente desde el borde superior de `#visualizer-module` sin que el visualizador salte hacia la barra de tareas ni parpadee el fondo de la ventana.
- **CL-1 (Texto de estado máximo en 3 líneas):** Si el backend envía un mensaje de estado extenso (ej. ruta larga o explicación detallada en `THINKING`/`SPEAKING`), `#status-module` ajusta automáticamente hasta 3 líneas legibles dentro de `~98–106 px` sin truncar la línea 1 ni invadir `#visualizer-module`.
- **CL-2 (Cambio rápido de modo/estado durante animación en curso):** Si el usuario pulsa minimizar (`—`) mientras `#settings-module` o `#preview-module` está a mitad de transición, o llega un evento `Wake`/`Standby` consecutivo rápido, la máquina de estados cancela/resuelve limpiamente la animación anterior sin dejar la ventana atascada en opacidad `0` ni con dimensiones desfasadas.
- **CL-3 (Multi-monitor con distintos DPI / escalado):** Al minimizar a Mini-Widget `88×88 px` o restaurar el Dock en cualquiera de los 3 monitores configurados (con distintos factores de escala o posiciones), la coreografía en 2 tiempos mantiene la posición esperada y el *snap* magnético sin teletransportes visuales ni pérdida de foco.
- **CL-4 (Fallback ante fallo en reconfiguración de transparencia/Win32):** Si una llamada Win32 falla transitoriamente durante un cambio geométrico, Akai registra la advertencia en `logs/akai.log` y garantiza que la ventana quede visible e interactuable en su tamaño destino.
- **CL-5 (Deep Focus sobre fondos claros y oscuros del escritorio):** Tanto sobre un fondo de pantalla claro como sobre ventanas oscuras, las superficies mate (`~86–90%` estándar / `~93–95%` Deep Focus) mantienen contraste legible del texto blanco/platino y nítida visibilidad de los acentos en rojo puro.

---

## 7. Criterios de Aceptación

1. **Verificación Base SDD:** `tools/qa_baseline.py --all --strict-tray --strict-reqs` pasa al 100% tras finalizar todos los cambios.
2. **Auditoría Visual de Sistema de Diseño (Capturas Temporales):** Mediante capturas en PyWebView real se verifica visualmente:
   - Ausencia total de tintes borgoña/vino y tonos salmón/rosados en todas las vistas (Dock, Previsualizador, `⚙`, Mini-Widget y Ventana Expandida).
   - Superficies mate neutras en reposo y rojo puro exclusivamente en estados/elementos activos.
   - Modo Deep Focus (`Neon High`) con superficie obsidiana mate limpia, señal nítida en rojo puro y sin halos `0 0 24px`.
   - Orbe 3D en blanco/platino en `WAITING` y rojo puro saturado en estados activos.
   - `#status-module` (`~98–106 px`) renderizando correctamente mensajes de 1, 2 y 3 líneas completas sin cortes horizontales ni desbordamientos.
3. **Verificación en Movimiento (Usuario + QA en Vivo):** Las 6 transiciones críticas (Wake/Standby, `#preview-module`, Expandir/Colapsar, `#settings-module` `⚙`, Mini-Widget `88×88 px` ↔ Dock y micro-interacciones) operan en PyWebView real sin parpadeos de *swap-chain*, sin saltos de `#visualizer-module` a la barra de tareas y con fluidez táctil en monitores de alta frecuencia (60–165 Hz).
4. **Alineación Documental y Limpieza:** `docs/constitution.md` (§4) y `.agents/skills/web-ui-bridge/SKILL.md` reflejan fielmente el nuevo sistema de diseño; todas las capturas temporales han sido eliminadas del disco.

---

## 8. Trazabilidad de Archivos Previstos

| Área | Archivos Impactados (Previstos) | Propósito Principal |
| :--- | :--- | :--- |
| **Backend / Ventanas** | `src/backend/core.py` | Corrección de causa raíz en transiciones de geometría/transparencia sin parpadeo (`set_dock_geometry_mode`, coreografía 2 tiempos Mini-Widget/Settings/Preview). |
| **Frontend Dock** | `src/frontend/index.html`, `src/frontend/styles.css`, `src/frontend/app.js` | Sistema de tokens *Flat Matte Dark Surface Elevation*, `#status-module` 3 líneas (`~98–106 px`), Deep Focus moderno y las 6 transiciones GPU. |
| **Orbe 3D** | `src/frontend/visualizer.js` | Refinación cromática blanco/platino (reposo) y rojo puro (activos), eliminando tonos salmón/rosados. |
| **Ventana Expandida** | `src/frontend/expanded.html`, `src/frontend/expanded.css`, `src/frontend/expanded.js` | Cohesión total de tokens mate neutros, pestañas Contenido/Consola/Tokens, Deep Focus y animación de entrada/cierre suave. |
| **Documentación** | `docs/constitution.md`, `.agents/skills/web-ui-bridge/SKILL.md` | Actualización de la Sección 4 (*Sistema de Diseño*) y guía técnica UI Bridge. |
| **Protegidos (Sin Cambios)** | `src/backend/tray_manager.py`, `requirements.txt` | Verificación estricta de `git diff` vacío. |

---

## 9. Decisiones Cerradas en Grill-Me Secundario
1. **Altura exacta de `#status-module`:** **`102 px` exactos** (`+17 px`), estirando `#preview-module` y `#right-column` (`307 px` → `324 px`; `531 px` → `548 px` con `⚙` abierto; `DOCK_BASE_HEIGHT` `339 px` → `356 px`) para preservar alineación exacta de bordes.
2. **Niveles de opacidad neutra:** `~86–90%` (referencia `~88%`) en paneles estándar y **`94%`** de obsidiana mate neutra en Deep Focus (`Neon High`).
3. **Firma visual de `Neon High` / Deep Focus:** Riel superior fino en rojo puro (`2px`) + borde *hairline* neutro + píldora discreta **`NEON`** en la cabecera de estado (sin halos neón ni `#020102`).
4. **Excepción cromática única en Tokens:** Se conserva `#FF7A8A` exclusivamente para la severidad media en la pestaña **Tokens** (Spec 023); se erradica por completo todo rosado/salmón del resto de la UI y del Orbe 3D.
5. **Ritmo de animaciones y normativa:** Ritmo pausado/cinemático (`~320–380 ms`) con física *spring* sutil en transiciones mayores y autorización explícita confirmada para actualizar `docs/constitution.md` (§4) y `.agents/skills/web-ui-bridge/SKILL.md`.
