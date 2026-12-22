# Spec 036 — Escala Proporcional Global de Interfaz (50%–175% + Auto-Ajuste por Pantalla)

**Estado:** Validada (Grill-Me Inicial completado)  
**Flujo:** `/sdd-team` (multi-subsistema: módulo puro `ui_scaling.py`, fachada IPC/Win32 en `core.py`, `tray_manager.py`, `onboarding_window.py`, `blueprints/config.blueprint.json` y frontend modular `ui_scale.js` / `ui_scale.css` en Dock + ventanas secundarias)  
**Referencia de Roadmap:** Sección 14 (`14.1`, `14.2`) de `docs/roadmap.md`  
**Principios rectores:** *Flat Matte Dark Surface Elevation*, *Zero-Bloatware*, Memoria Espacial Multi-Display, Modularidad estricta (techo *Ratchet* de `src/backend/core.py`) y Tolerancia a Fallos Silenciosa.

---

## 1. Motivación y Contexto

Actualmente la interfaz visual de A.K.A.I. (Dock Compacto, Previsualizador, Panel Modular de Configuración, Mini-Widget, Ventana Expandida / Consola y Ventana de Onboarding) opera con dimensiones fijas en píxeles lógicos (`100%` único). Esto genera fricciones claras en dos extremos reales de uso:
1. **Pantallas grandes o de alta densidad (1440p, 4K, monitores ultrawide o escalados Windows personalizados):** el Dock (`260 + 210 px` de ancho total desplegado) y las tipografías resultan excesivamente pequeños y difíciles de leer a distancia.
2. **Pantallas pequeñas, portátiles compactos o resoluciones reducidas con alto DPI de Windows:** el Dock con `#settings-module` abierto (`548 px` de altura base) o la Ventana de Onboarding (`760×620 px`) pueden acercarse demasiado o chocar contra el borde superior de la pantalla, recortando el DOM o bloqueando controles superiores.

Esta especificación introduce un sistema unificado de **Escala Proporcional Global de Interfaz** mediante niveles discretos (**50%, 75%, 100%, 125%, 150% y 175%**), combinando el motor nativo de WebView2 (`CoreWebView2Controller.ZoomFactor`) con el escalado físico de ventanas y regiones *click-through* Win32, respaldado por un **auto-ajuste resiliente por pantalla (`rcWork`)** y controles seguros con rescate rápido a `100%`.

---

## 2. Alcance y Exclusiones

### En alcance
1. **Módulo puro dedicado (`src/backend/ui_scaling.py`, `<= 850` líneas):** centralización de niveles discretos (`0.50` a `1.75`), validación/*snap*, persistencia atómica en `config.json` (`ui.scale`), cálculo de auto-ajuste por área útil del monitor (`rcWork`) con margen superior de respiro (`>= 24 px`), cálculo de escala física (`dpi_scale * effective_user_scale`) y matemática segura de regiones `SetWindowRgn`.
2. **Persistencia y Blueprint:** incorporación de `ui.scale` (`1.0` por defecto) en `config.json` y `blueprints/config.blueprint.json`.
3. **Escala global sincronizada en todas las ventanas de Akai:**
   - Dock Compacto + Previsualizador izquierdo + `#settings-module`.
   - Mini-Widget (`120×120` lienzo / `88×88` visual + radios de *snap* magnético escalados).
   - Ventana Expandida / Consola (`860×520` base por defecto + `spatial_memory`).
   - Ventana de Onboarding (`760×620` base).
4. **Nueva Página 4 (`data-page="3"`) en `#settings-module`:** fila estándar de `26 px` implementada en `src/frontend/ui_scale.js` y `src/frontend/ui_scale.css`, con icono de escala (clic rápido a `100%`), slider discreto (`50%`–`175%`, paso `25%`), badge numérico (`100%` o `<n>% · máx`) y salvaguarda anti-salto al arrastrar.
5. **Rescate rápido en Bandeja del Sistema (`src/backend/tray_manager.py`):** adición del ítem discreto `"Restablecer escala (100%)"` preservando intactos los ítems existentes.
6. **Delegación limpia en `src/backend/core.py`:** fachada IPC y aplicación de `SetBounds` / `SetWindowRgn` / `ZoomFactor` sin inflar `core.py` por encima de su techo *Ratchet*.

### Fuera de alcance
- Escala continua arbitraria o ingreso manual de porcentajes fuera de los 6 niveles discretos (`50%`–`175%`).
- Escalas independientes por ventana o por monitor almacenadas por separado (existe una única preferencia global `ui.scale`, acotada dinámicamente cuando una pantalla no admite el valor deseado).
- Eliminación o deshabilitación del nivel `50%` en producción.
- Uso de frameworks CSS/JS externos, bundlers o librerías de terceros en `requirements.txt`.

---

## 3. Usuarios e Historias de Usuario

### Perfiles de Usuario
- **U1 — Usuario en Monitor Grande o Alta Densidad:** Persona con monitor QHD/4K o vista cansada que desea ampliar proporcionalmente todo Akai (`125%`, `150%` o `175%`) manteniendo nitidez tipográfica en Markdown, KaTeX, Consola y Orbe 3D.
- **U2 — Usuario en Pantalla Pequeña o Setup Multi-Monitor Asimétrico:** Persona que alterna entre un portátil pequeño (o pantalla con DPI de Windows al `125%`/`150%`) y un monitor externo amplio, y necesita que Akai nunca choque con el techo de la pantalla pequeña ni pierda su escala grande al volver al monitor principal.
- **U3 — Desarrollador / Tester de Escalas Extremas:** Persona que prueba el comportamiento límite a `50%` o cambia de escala repetidamente y requiere una salida de rescate inmediata a `100%` aunque el slider resulte pequeño en pantalla.

### Historias de Usuario
- **HU-01:** Como **U1**, quiero ajustar la escala global de Akai entre `50%` y `175%` desde el panel de configuración (`⚙`), para leer y operar todas las ventanas al tamaño que me resulte más cómodo.
- **HU-02:** Como **U1**, quiero que al arrastrar el control de escala el Dock no cambie de tamaño debajo de mi cursor hasta que suelte o confirme, para elegir el porcentaje exacto sin saltos ni clics fallidos.
- **HU-03:** Como **U2**, quiero que si mi pantalla no tiene espacio suficiente para la escala elegida (o incluso para `100%` en una pantalla muy compacta), Akai limite automáticamente la escala efectiva dejando margen superior de respiro y me avise con `· máx`, sin borrar mi preferencia guardada para cuando use un monitor más grande.
- **HU-04:** Como **U3**, quiero poder restablecer la escala a `100%` con un clic en el icono de escala de la fila o desde el menú contextual del System Tray, para recuperar al instante el tamaño estándar si probé `50%` en una pantalla pequeña.
- **HU-05:** Como **U1 / U2**, quiero que al cambiar la escala se escalen de forma coherente el Dock, el Mini-Widget (incluyendo su imán a esquinas), la Ventana Expandida y el Onboarding sin perder clics ni recortar bordes transparentes.

---

## 4. Requerimientos Funcionales (Formato EARS)

### 4.1. Niveles Discretos, Validación y Persistencia

* **RF-01 (Niveles Discretos Permitidos):**  
  **EL SISTEMA DEBERÁ** soportar exactamente seis (6) niveles discretos de escala de interfaz: `50%` (`0.50`), `75%` (`0.75`), `100%` (`1.0`, valor por defecto), `125%` (`1.25`), `150%` (`1.50`) y `175%` (`1.75`).  
  El nivel `50%` (`0.50`) **DEBERÁ** permanecer habilitado y seleccionable en todo momento como suelo mínimo legible.

* **RF-02 (Normalización/*Snap* Determinista):**  
  **CUANDO** el sistema lea `ui.scale` desde `config.json` o reciba un valor de escala por IPC, **EL SISTEMA DEBERÁ** validarlo y ajustarlo (*snap*) al nivel discreto permitido más cercano dentro de `[0.50, 1.75]`.  
  **SI** el valor recibido es nulo, no numérico, `NaN` o infinito, **EL SISTEMA DEBERÁ** aplicar el valor seguro por defecto `1.0` (`100%`) sin lanzar excepciones no controladas.

* **RF-03 (Persistencia Atómica y Blueprint):**  
  **CUANDO** el usuario confirme un cambio o restablecimiento de escala, **EL SISTEMA DEBERÁ** persistir la escala solicitada (preferencia deseada, no la acotada por pantalla) de forma atómica en `config.json` bajo `ui.scale`.  
  `blueprints/config.blueprint.json` **DEBERÁ** declarar `"scale": 1.0` dentro del objeto `"ui"` para toda nueva instalación o hidratación automática.

### 4.2. Arquitectura Híbrida de Renderizado y Geometría Win32

* **RF-04 (Sincronización `ZoomFactor` + Geometría Física Win32):**  
  **PARA TODA** ventana visual de Akai (Dock, Mini-Widget, Ventana Expandida y Onboarding), **EL SISTEMA DEBERÁ** aplicar simultáneamente:
  1. Escalado de contenido WebView2 mediante `CoreWebView2Controller.ZoomFactor = effective_user_scale`.
  2. Escalado de dimensiones y posicionamiento físico Win32 calculado con `physical_scale = dpi_scale * effective_user_scale` (coordinado con `SetWindowPos` / `SetBounds`).

* **RF-05 (Regiones *Click-Through* Seguras con `SetWindowRgn`):**  
  **CUANDO** el Dock cambie de escala, alterne la visibilidad de `#preview-module` o abra/cierre `#settings-module`, **EL SISTEMA DEBERÁ** recalcular las regiones Win32 de `SetWindowRgn` en píxeles físicos aplicando redondeo seguro/conservador que garantice:
  1. Cero recorte visual de bordes, esquinas o botones en escalas fraccionarias (`0.75`, `1.25`, `1.50`, `1.75`) ni bajo DPIs de Windows fraccionarios (`125%`, `150%`).
  2. Preservación exacta de la transparencia *click-through* sobre el espacio vacío alrededor del Dock cuando `#preview-module` o `#settings-module` estén cerrados.

### 4.3. Auto-Ajuste Resiliente por Pantalla (`rcWork`)

* **RF-06 (Evaluación de Área Útil `rcWork` con Margen Superior de Respiro):**  
  **EL SISTEMA DEBERÁ** evaluar el área útil real (`rcWork`, excluyendo barra de tareas) del monitor activo donde se despliega la ventana y reservar un margen superior mínimo de respiro de **`24 px`** (en píxeles lógicos/físicos equivalentes según criterio de cabida segura) además de respetar los límites horizontales y de base de `rcWork`.  
  El objetivo innegociable **DEBERÁ** garantizar que el Dock con `#settings-module` desplegado, la Ventana Expandida y el Onboarding nunca peguen contra el techo de la pantalla ni sufran recorte del DOM.

* **RF-07 (Límite Automático desde el Primer Arranque y Cambios de Pantalla):**  
  **CUANDO** la escala deseada (`ui.scale`, incluso siendo `1.0` por defecto en el primer arranque) produzca una geometría que exceda el ancho útil de `rcWork` o invada el margen superior mínimo de `24 px`, **EL SISTEMA DEBERÁ** calcular y aplicar automáticamente el mayor nivel discreto permitido que quepa limpiamente dentro de `rcWork` (descendiendo por la lista discreta hasta `0.50` si fuera necesario).

* **RF-08 (Preservación de Preferencia Deseada vs. Escala Efectiva):**  
  **CUANDO** el auto-ajuste acote la escala efectiva por debajo de la preferencia guardada en `config.json` (`effective_scale < requested_scale`), **EL SISTEMA NO DEBERÁ** sobrescribir ni degradar el valor `ui.scale` almacenado en `config.json`.  
  **CUANDO** la ventana pase a operar en un monitor más amplio cuyo `rcWork` sí permita la preferencia guardada (o una mayor), **EL SISTEMA DEBERÁ** restablecer automáticamente la escala efectiva hasta el máximo permitido por el nuevo monitor sin superar `ui.scale`.

### 4.4. Alcance Global en Todas las Ventanas de Akai

* **RF-09 (Dock Compacto, Previsualizador y `#settings-module`):**  
  **EL SISTEMA DEBERÁ** escalar proporcionalmente el Dock completo (base lógica: `#preview-module` `260×324 px`, columna derecha `210×324 px` cerrada / `210×548 px` con `#settings-module` `210×212 px` abierto y sus separaciones), manteniéndolo anclado en la esquina inferior derecha (`bottom-right`) dentro del `rcWork` del monitor activo y aplicando `ZoomFactor = effective_scale`.

* **RF-10 (Mini-Widget y *Snap* Magnético Proporcional):**  
  **EL SISTEMA DEBERÁ** escalar el Mini-Widget (lienzo base `120×120 px` / núcleo visual `88×88 px`) aplicando `ZoomFactor = effective_scale` y dimensiones físicas proporcionales.  
  **CUANDO** el usuario arrastre o libere el Mini-Widget cerca de las esquinas/bordes de `rcWork`, **EL SISTEMA DEBERÁ** escalar proporcionalmente los umbrales y márgenes de *snap* magnético y mantener el widget íntegramente dentro del `rcWork` del monitor activo.

* **RF-11 (Ventana Expandida / Consola y Memoria Espacial):**  
  **EL SISTEMA DEBERÁ** escalar la geometría lógica base de la Ventana Expandida (`860×520 px` por defecto, o las dimensiones lógicas base almacenadas en `ui.spatial_memory.expanded_window`) por `effective_scale` y aplicar `ZoomFactor = effective_scale` al contenido HTML (Consola en vivo, Markdown, bloques de código, tablas, KaTeX y pestaña Tokens).  
  **SI** la geometría escalada resultante excede el `rcWork` de su monitor activo (respetando el margen de respiro), **EL SISTEMA DEBERÁ** acotar/reubicar limpiamente la ventana dentro de `rcWork` sin corromper las dimensiones lógicas base guardadas en `spatial_memory`.

* **RF-12 (Ventana de Onboarding):**  
  **CUANDO** se abra o esté abierta la Ventana de Onboarding (geometría base `760×620 px`), **EL SISTEMA DEBERÁ** aplicar la escala efectiva calculada respecto al `rcWork` de su monitor activo (respetando el margen de respiro), centrarla en dicho `rcWork` y aplicar `ZoomFactor = effective_scale`.

* **RF-13 (Sincronización en Vivo entre Ventanas Activas):**  
  **CUANDO** el usuario cambie o restablezca la escala desde Página 4 o desde el System Tray, **EL SISTEMA DEBERÁ** actualizar en vivo sin exigir reinicio todas las ventanas que se encuentren abiertas en ese momento (Dock, Mini-Widget, Ventana Expandida y Onboarding), así como sincronizar los controles visuales en `#settings-module`.

### 4.5. Control en `#settings-module` (Página 4) y Rescate Rápido Dual

* **RF-14 (Página 4 Modular en `#settings-module`):**  
  **EL SISTEMA DEBERÁ** añadir una 4.ª página (`data-page="3"`) al paginador modular de `#settings-module`, actualizando el indicador de paginación a 4 puntos (`1 de 4` .. `4 de 4`) y manteniendo intactas las Páginas 1, 2 y 3 existentes.  
  La Página 4 **DEBERÁ** incluir una fila compacta estándar de `26 px` de altura compuesta de izquierda a derecha por:
  1. Botón/icono de escala (actúa como atajo de restablecimiento rápido a `100%`).
  2. Slider discreto por saltos (`50%` a `175%`, paso `25%`).
  3. Badge numérico que muestre la escala efectiva vigente (ej. `100%`), o `<n>% · máx` cuando el auto-ajuste por pantalla limite la escala solicitada (ej. `125% · máx`).

* **RF-15 (Salvaguarda Anti-Salto al Arrastrar):**  
  **MIENTRAS** el usuario arrastra el slider de escala en Página 4 (eventos `input` continuos durante arrastre con puntero), **EL SISTEMA DEBERÁ** actualizar únicamente la previsualización numérica en el badge (ej. `150%`) y la posición del control sin ejecutar todavía el cambio de `ZoomFactor`, `SetBounds` ni `SetWindowRgn`.  
  **CUANDO** el usuario confirme la selección (evento `change`, liberación del puntero o ajuste discreto por teclado cuando no haya arrastre activo), **EL SISTEMA DEBERÁ** invocar el cambio de escala al backend y aplicar el redimensionado físico completo de forma atómica.

* **RF-16 (Rescate Rápido Dual a `100%`):**  
  **EL SISTEMA DEBERÁ** proveer dos mecanismos independientes de rescate rápido a `100%` (`1.0`):
  1. **En UI:** clic directo sobre el icono de escala de la fila en Página 4 de `#settings-module`.
  2. **En System Tray (`src/backend/tray_manager.py`):** nueva opción discreta `"Restablecer escala (100%)"` en el menú contextual nativo (clic derecho), manteniendo intactos y funcionales todos los ítems existentes (`"Desplegar Akai"`, `"Abrir consola"`, `"Reiniciar Akai"`, separador y `"Salir de Akai"`).

---

## 5. Requerimientos No Funcionales (RNF) y Reglas de Diseño UI

* **RNF-01 (Modularidad y Techo *Ratchet* Anti-Monolito):**
  - Toda lógica pura de niveles discretos, *snap*, auto-ajuste por `rcWork`, cálculo geométrico de ventanas, regiones `SetWindowRgn` y persistencia de `ui.scale` debe vivir en `src/backend/ui_scaling.py` (`<= 850` líneas).
  - `src/backend/core.py` no debe superar su techo *Ratchet* (`5020` líneas); únicamente delegará hacia `ui_scaling.py` y expondrá la fachada IPC en `AkaiApi`.
  - El frontend del control de escala debe separarse en `src/frontend/ui_scale.js` y `src/frontend/ui_scale.css` sin usar bundlers ni librerías externas.

* **RNF-02 (Estética *Flat Matte Dark Surface Elevation*):**
  - El control de Página 4 (`src/frontend/ui_scale.css`) debe respetar estrictamente las directivas visuales de `docs/constitution.md`:
    - Superficie de fila/ranura mate neutra (`rgba(12, 12, 14, 0.92)` / elevación `rgba(27, 27, 32, 0.90)`), borde hairline `1px` (`rgba(255, 255, 255, 0.12)`), cero tintes borgoña/vino ni tonos salmón/rosados.
    - Cero halos difusos o sombras cromáticas.
    - Rojo puro (`#D60B0B` / `#E11D2E`) reservado exclusivamente al thumb/progreso activo o foco/interacción activa del control; en reposo, icono y badge permanecen monocromáticos neutros (`#FFFFFF` / `#E5E4E2` / gris platino sutil).
    - El indicador `· máx` del badge debe mantenerse legible dentro de la fila de `26 px` sin provocar desbordes ni saltos de línea dentro del ancho de `210 px` de `#settings-module`.

* **RNF-03 (Cero Parpadeo y Rendimiento en Reposo):**
  - El cambio de escala debe ejecutarse sin abrir consolas ni mostrar ventanas transitorias de tamaño incorrecto; las animaciones del slider/paginador usan propiedades compuestas GPU con soporte `prefers-reduced-motion: reduce`.
  - El cálculo de escala y la suscripción del evento de bandeja deben mantener el consumo de CPU en reposo (`STANDBY`) en `~0%`.

* **RNF-04 (Tolerancia a Fallos Silenciosa):**
  - Si falla la consulta de monitor Win32 (`GetMonitorInfo` / `rcWork`), la actualización de `ZoomFactor` o el ajuste de una ventana secundaria cerrada/destruida, el sistema debe capturar la excepción, registrar el error silenciosamente en `logs/akai.log` mediante `akai_logger`, aplicar un fallback seguro (monitor primario o `1.0`) y nunca emitir cuadros de diálogo del sistema operativo.

* **RNF-05 (Zero-Bloatware y Testing Determinista):**
  - `0` dependencias nuevas en `requirements.txt`.
  - Toda lógica pura en `src/backend/ui_scaling.py` debe quedar cubierta por pruebas unitarias deterministas con `unittest` estándar.
  - La implementación completa debe aprobar `tools/qa_baseline.py --all --check-modularity`.

---

## 6. Contrato IPC, Persistencia y Geometría Global

### 6.1. Persistencia en `config.json` y `blueprints/config.blueprint.json`
```json
"ui": {
  "scale": 1.0,
  "spatial_memory": {
    "expanded_window": {
      "x": null,
      "y": null,
      "width": 860,
      "height": 520,
      "monitor": null,
      "has_custom_geometry": false
    },
    "mini_widget": {
      "x": null,
      "y": null,
      "monitor": null,
      "has_custom_position": false
    }
  }
}
```
- `ui.scale`: número flotante discreto en `{0.50, 0.75, 1.0, 1.25, 1.50, 1.75}`. Representa siempre la **escala deseada por el usuario**.
- `spatial_memory.expanded_window.width` y `height` representan dimensiones lógicas base (`1.0x`), evitando deformaciones acumulativas al alternar entre escalas.

### 6.2. Contrato IPC (`AkaiApi` en `core.py` -> `ui_scaling.py`)
1. `get_ui_scale_state() -> dict`
   - **Salida:**
     ```json
     {
       "ok": true,
       "requested_scale": 1.5,
       "effective_scale": 1.25,
       "is_clamped": true,
       "max_allowed_scale": 1.25,
       "allowed_scales": [0.5, 0.75, 1.0, 1.25, 1.5, 1.75]
     }
     ```
2. `set_ui_scale(scale: float) -> dict`
   - **Entrada:** número o cadena numérica convertible (ej. `1.25`; el contrato estándar recibe factor decimal `0.50..1.75`, ajustando valores fuera de rango al nivel permitido más cercano).
   - **Comportamiento:** hace *snap* al nivel discreto más cercano, persiste `ui.scale` de forma atómica en `config.json`, evalúa `rcWork` del monitor activo, aplica geometría + `SetWindowRgn` + `ZoomFactor` al Dock y sincroniza ventanas abiertas (Mini-Widget, Ventana Expandida, Onboarding).
   - **Salida:** mismo payload estructurado que `get_ui_scale_state()`.
3. `reset_ui_scale() -> dict`
   - **Comportamiento:** equivale atómicamente a `set_ui_scale(1.0)` y notifica a la UI del Dock (`window.setUiScaleState(...)`) cuando se invoca desde el System Tray.

### 6.3. Regla de Sincronización Backend -> Frontend
- Tras inicialización del Dock (`pywebviewready`), apertura de `#settings-module` o invocación desde el System Tray (`"Restablecer escala (100%)"`), el frontend recibe/consulta el estado para sincronizar la posición del slider (`requested_scale * 100`) y el texto del badge (`effective_scale * 100` + `" · máx"` cuando `is_clamped === true`).

---

## 7. Casos de Uso y Casos Límite (Edge Cases)

### Casos de Uso Principales
1. **CU-01 (Ampliación en Monitor Grande):** Usuario en monitor 1440p/4K abre `⚙`, navega a Página 4, arrastra el slider de `100%` a `150%`. Durante el arrastre solo cambia el badge (`100%` -> `125%` -> `150%`) sin saltos de ventana; al soltar, Dock, Previsualizador, Panel, Mini-Widget y Ventana Expandida se escalan a `1.5x` con nitidez WebView2 y `ui.scale = 1.5` se guarda en `config.json`.
2. **CU-02 (Auto-Ajuste en Pantalla Pequeña o Alto DPI):** Usuario en portátil `1366×768` (o `1920×1080` con DPI Windows `150%`) solicita `175%` (o arranca por primera vez a `100%`). El cálculo sobre `rcWork` reservando `>= 24 px` arriba determina que el máximo limpio es `125%` (o `75%` en el portátil pequeño). Akai aplica la escala efectiva máxima que cabe sin tocar el techo, guarda la preferencia deseada en `config.json` y muestra `125% · máx` en Página 4.
3. **CU-03 (Transición Multi-Monitor):** Usuario tenía `ui.scale = 1.75` guardado desde un monitor 4K, pero se había acotado a `125% · máx` en la pantalla secundaria. Al volver al monitor 4K, Akai recalcula contra el nuevo `rcWork` y vuelve automáticamente a `175%` sin intervención manual.
4. **CU-04 (Prueba a `50%` y Rescate Dual):** Usuario selecciona `50%` para pantallas compactas. El slider y los textos del Dock se reducen a `0.50x`. Para volver cómodamente a `100%`, hace clic en el icono de escala de Página 4 o hace clic derecho en el icono del System Tray y pulsa `"Restablecer escala (100%)"`. Todas las ventanas abiertas regresan inmediatamente a `100%`.

### Casos Límite (Edge Cases)
- **CL-01 (`config.json` corrupto o con `ui.scale` fuera de rango):** valores como `0.1`, `0.25`, `1.37`, `3.0`, `"abc"` o ausencia de la clave `ui.scale` -> *snap* seguro al nivel discreto más cercano en `[0.50, 1.75]` o fallback a `1.0` sin fallar el arranque.
- **CL-02 (Pantalla extremadamente pequeña donde ni `100%` ni `75%` caben con margen `24 px`):** el auto-ajuste desciende hasta `0.50` como mínimo discreto seguro sin bucle infinito y sin salir de los límites de `rcWork`.
- **CL-03 (Clic en área transparente del Dock en escalas fraccionarias o `50%`):** en `0.50`, `0.75` o `1.25` con DPIs de `125%`/`150%`, el redondeo truncado de coordenadas podía recortar `1–2 px` de borde o botón; `SetWindowRgn` debe usar redondeo seguro que incluya íntegramente los módulos visibles sin bloquear el escritorio circundante.
- **CL-04 (Ventana Expandida en monitor secundario más pequeño que el del Dock):** si el Dock está en 4K a `150%` y la Ventana Expandida se abre en un monitor secundario pequeño, la Ventana Expandida debe respetar el `rcWork` de **su** propio monitor para no desbordar ni ocultar su barra superior.
- **CL-05 (Arrastre interrumpido o pérdida de foco del slider):** si el usuario inicia arrastre sobre el slider en Página 4 y cierra `#settings-module` o suelta fuera de la ventana, el badge debe revertirse o sincronizarse con la escala real vigente sin dejar la UI desfasada ni colgar el estado de arrastre.
- **CL-06 (Múltiples clics rápidos en `"Restablecer escala (100%)"` del System Tray):** debe ser idempotente, no bloquear el hilo de `pystray` ni causar errores COM si Dock/Expandida/Onboarding están ocultos o en transición.
- **CL-07 (Ventana Expandida con `has_custom_geometry: true`):** cambiar repetidamente `100% -> 150% -> 75% -> 100%` no debe multiplicar ni deformar de forma acumulativa las dimensiones guardadas en `spatial_memory.expanded_window`.

---

## 8. Criterios de Aceptación Medibles

1. **Niveles y Persistencia Atómica:** Los 6 niveles (`0.50, 0.75, 1.0, 1.25, 1.50, 1.75`), cualquier valor anómalo se normaliza por *snap*, `ui.scale` persiste atómicamente en `config.json` y existe como `"scale": 1.0` en `blueprints/config.blueprint.json`.
2. **Arquitectura Modular y Techo *Ratchet*:** Toda la lógica pura reside en `src/backend/ui_scaling.py` (`<= 850` líneas), `src/backend/core.py` se mantiene bajo su límite *Ratchet* (`<= 5020` líneas) y el frontend usa exclusivamente `src/frontend/ui_scale.js` + `src/frontend/ui_scale.css` nativos.
3. **Cobertura Global de Ventanas:** Dock Compacto + Previsualizador + `#settings-module`, Mini-Widget (con *snap* magnético escalado), Ventana Expandida / Consola y Ventana de Onboarding aplican `ZoomFactor` y geometría física Win32 coherentes, con actualización en vivo de las ventanas abiertas.
4. **Cero Recortes en `SetWindowRgn`:** En `50%`, `75%`, `100%`, `125%` y `175%` (con `#preview-module` y `#settings-module` alternados), `100%` de los bordes y botones visibles son interactivos y el espacio transparente circundante sigue siendo *click-through*.
5. **Auto-Ajuste `rcWork` y Margen Superior:** En pantallas o DPIs donde la escala solicitada (incluido `100%` en primer arranque) supere el área útil disponible, el sistema acota automáticamente la escala efectiva preservando un margen superior `>= 24 px`, conserva intacto el `ui.scale` deseado en `config.json` y muestra `<n>% · máx` en Página 4.
6. **Página 4 y Anti-Salto:** `#settings-module` expone 4 páginas limpias; la Página 4 contiene la fila de `26 px` cumpliendo *Flat Matte Dark Surface Elevation* y *Regla del Rojo Puro*, previsualizando el porcentaje en `input` sin redimensionar la ventana hasta confirmar (`change`/soltar).
7. **Rescate Dual a `100%`:** Hacer clic en el icono de escala de Página 4 o en `"Restablecer escala (100%)"` del menú contextual del System Tray restablece todas las ventanas activas a `100%` (`1.0`) y actualiza el slider y badge, manteniendo intactos los demás ítems del Tray.
8. **QA Gate y Pruebas Unitarias:** `tools/qa_baseline.py --all --check-modularity` devuelve `VEREDICTO: PASS` con `0` dependencias nuevas en `requirements.txt` y cobertura unitaria `unittest` aprobada al `100%` sobre `ui_scaling.py` (niveles, *snap*, auto-ajuste `rcWork`, margen superior `>= 24 px`, regiones `SetWindowRgn`, cálculo por ventana y preservación de preferencia).
