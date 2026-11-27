# Plan Técnico 008 — Reestructuración Modular de Interfaz y Visualizador Audio-Reactivo 3D

## 1. Resumen y Enfoque Arquitectónico

Este plan técnico implementa la **Spec 008**, transformando la interfaz de Akai desde una capa monolítica a pantalla completa hacia una **arquitectura desacoplada de doble ventana Always-On-Top no bloqueante** (Dock Compacto en esquina inferior derecha y Ventana Grande Desplegada flotante) con un **visualizador 3D icosaédrico con deformación procedural Simplex reactivo única y exclusivamente a la voz sintetizada de Akai**.

El diseño respeta estrictamente los principios innegociables de la Constitución del proyecto y las directivas de `frontend-design`:
- **Zero-Bloatware:** ~0% de CPU en reposo mediante detención total del loop de renderizado Three.js (`requestAnimationFrame`) y suspensión de análisis de audio en modo Standby (0 FPS).
- **No Bloqueante:** Ventanas acotadas a las dimensiones físicas de los módulos visibles, situadas exactamente sobre el área de trabajo de Windows calculada dinámicamente mediante la API nativa de Win32 (`SPI_GETWORKAREA`). Fuera de los módulos, el usuario tiene acceso irrestricto y libre de clics a todo su escritorio y aplicaciones.
- **Reactividad Acústica Aislada:** El visualizador WebGL se conecta directamente al flujo de audio de la voz de Akai decodificado en el frontend vía `AudioContext` + `AnalyserNode` con la política `--autoplay-policy=no-user-gesture-required` en WebView2. Ni el micrófono ni los sonidos del sistema interfieren con la esfera.
- **Estética Smoked Glassmorphism Carmesí:** Vidrio ahumado oscuro semi-transparente (`rgba(8, 4, 6, 0.80)` a `rgba(12, 5, 8, 0.85)` con `backdrop-filter: blur(18px)`), viñetas de contraste interno, bordes carmesí estructurados (`1px solid rgba(255, 60, 60, 0.22)`) y sombras de resplandor sutil.

---

## 2. Mapa de Archivos y Responsabilidades

```
specs/008-modular-ui-restructure/
├── spec.md                   # Requisitos de usuario y criterios de aceptación (aprobada)
├── plan.md                   # Este documento (arquitectura y diseño técnico)
├── tasks.md                  # Desglose de tareas atómicas (máx. 10 tareas)
└── testing-checklist.md      # Planilla de verificación para QA

src/backend/
├── core.py                   # Coordinación de ventanas PyWebView, cálculo Win32 SPI_GETWORKAREA,
│                             # gestión de TTS en frontend (Base64) y control de ciclo de vida.
├── antigravity_daemon.py     # Prompt de sistema ajustado con restricción de 60 caracteres en texto_orbe.
└── audio_engine.py           # Detección de Wake Word, control de auto-mic y escucha pasiva.

src/frontend/
├── index.html                # Ventana del Dock Compacto (grilla 2x2: visualizador 3D, estado, previsualizador)
├── styles.css                # Sistema de tokens Smoked Glassmorphism, layout de grilla y animaciones
├── app.js                    # Controlador del Dock Compacto, puente pywebview.api, audio player
├── visualizer.js             # Módulo Three.js 3D (esfera icosaédrica, Simplex 3D, bloom, máquina cromática)
├── expanded.html             # Ventana Grande Desplegada (~860×520 px, tirador • • •, botón ↘)
├── expanded.css              # Estilos específicos de la Ventana Grande y barras de scroll estilizadas
└── expanded.js               # Controlador de la Ventana Grande, render Markdown y resize/drag Win32
```

---

## 3. Arquitectura de Ventanas No Bloqueante (RF-1 a RF-18)

### 3.1. Diagnóstico del Problema en WebView2 / PyWebView
En Windows, cuando se inicializa una ventana PyWebView con `transparent=True` y `fullscreen=True`, el runtime WebView2 crea una ventana Win32 (`HWND`) que ocupa toda la superficie del monitor. Aunque el CSS defina fondos transparentes o `pointer-events: none`, el gestor de ventanas de Windows (DWM) intercepta los mensajes de ratón (`WM_LBUTTONDOWN`, `WM_MOUSEMOVE`), bloqueando los clics del usuario en sus aplicaciones subyacentes.

### 3.2. Solución: Arquitectura de Doble Ventana Acotada
Se implementan dos ventanas PyWebView nativas independientes y coordinadas por el backend:

```mermaid
graph TD
    subgraph WindowsDesktop [Escritorio del Usuario / Multi-Monitor]
        subgraph Subyacente [Aplicaciones del Usuario (Juegos, IDE, Browser)]
            ClickArea["Clics Libres y Directos (Sin Interferencia de Akai)"]
        end

        subgraph DockWindow [Dock Window - Esquina Inferior Derecha]
            direction TB
            subgraph ColIzq [Previsualizador Izquierdo]
                PrevBox["~260×307 px (mask-image fade out + Botón ↖)"]
            end
            subgraph ColDer [Columna Derecha Fija]
                VisBox["Visualizador 3D (~210×210 px)"]
                StatusBox["Estado / Texto Orbe (~210×85 px, máx 60 cars)"]
            end
        end

        subgraph ExpandedWindow [Expanded Window - Flotante Desacoplada]
            ExpBox["Ventana Grande Desplegada (~860×520 px)
            [↘] Botón Colapso | [• • •] Tirador Win32 | Bordes Resize
            Markdown Completo, Código Gemini, Scrollbar Carmesí"]
        end
    end

    BackendCore["src/backend/core.py (Win32 SPI_GETWORKAREA + PyWebView API)"] -->|Coordina Visibilidad / Dimensiones| DockWindow
    BackendCore -->|Coordina Visibilidad / Memoria de Sesión| ExpandedWindow
```

1. **`dock_window` (Dock Compacto en Esquina Inferior Derecha, RF-1 a RF-11):**
   - Propiedades: `frameless=True`, `on_top=True`, `transparent=True`, `easy_drag=False`.
   - Dimensiones de la ventana física:
     - **Modo Columna Derecha Solo:** Ancho: `242 px`, Alto: `339 px` (ajustado a los módulos de 210×210 px + 12 px gap + 210×85 px + márgenes de sombra).
     - **Modo Previsualizador Activo:** Ancho: `514 px`, Alto: `339 px` (añade el panel izquierdo de 260 px + 12 px gap).
   - Posicionamiento dinámico mediante Win32 `SystemParametersInfoW(SPI_GETWORKAREA, ...)`:
     ```python
     def get_dock_coordinates(has_left_module: bool):
         left, top, right, bottom = get_work_area()
         margin = 16
         width = 514 if has_left_module else 242
         height = 339
         x = right - width - margin
         y = bottom - height - margin
         return x, y, width, height
     ```
   - Al no existir ninguna ventana física cubriendo el resto del escritorio, el **RF-2 se garantiza al 100% de forma nativa**: todo clic fuera de las coordenadas del dock llega directo al sistema operativo.

2. **`expanded_window` (Ventana Grande Desplegada, RF-12 a RF-19):**
   - Propiedades: `frameless=True`, `on_top=True`, `transparent=True`, `easy_drag=False`.
   - Tamaño inicial: `width = 860`, `height = 520`.
   - Posición inicial: Desplazada a la izquierda de la columna derecha del dock compacto sin solaparse con él `(right - 860 - 242 - 28, bottom - 520 - 24)`.
   - Estado inicial: `hidden=True`.
   - Al presionar `↖` en el Previsualizador Izquierdo:
     - `dock_window` colapsa su ancho al tamaño de solo columna derecha y oculta el previsualizador compacto.
     - `expanded_window` se muestra con `expanded_window.show()`.
   - Al presionar `↘` en la Ventana Grande:
     - El backend captura la última posición y dimensiones `(x, y, w, h)` registradas en la memoria de la sesión activa (RF-17).
     - `expanded_window.hide()`.
     - `dock_window` restaura la visualización del Previsualizador Izquierdo y redimensiona su ventana física a `514 px` de ancho.

3. **Mecanismo de Arrastre Exclusivo (`• • •`, RF-15) y Redimensionamiento por Bordes (RF-16):**
   - El tirador de tres puntos (`• • •`) captura el evento `mousedown` en `expanded.js` y notifica a Python vía:
     `window.pywebview.api.start_drag_expanded()`.
   - En Python, se localiza el `HWND` de la ventana grande y se delega el arrastre directamente al subsistema Win32 nativo mediante mensajes no cliente:
     ```python
     import ctypes
     from ctypes import wintypes

     def start_window_drag(hwnd):
         ctypes.windll.user32.ReleaseCapture()
         WM_NCLBUTTONDOWN = 0x00A1
         HTCAPTION = 0x0002
         ctypes.windll.user32.SendMessageW(hwnd, WM_NCLBUTTONDOWN, HTCAPTION, 0)
     ```
     Esto garantiza un arrastre nativo a la tasa de refresco del monitor (144 Hz / 240 Hz) con cero parpadeo y sin depender de eventos `mousemove` simulados en JavaScript.
   - Para el redimensionamiento por bordes (RF-16), se definen zonas perimetrales CSS de 6 px (`.resize-handle-n`, `.resize-handle-e`, `.resize-handle-se`, etc.). Al hacer `mousedown` en un borde, se invoca a Python pasando la dirección (`HTLEFT`, `HTRIGHT`, `HTTOP`, `HTBOTTOM`, etc.), ejecutando `SendMessageW(hwnd, WM_NCLBUTTONDOWN, hit_code, 0)`.

---

## 4. Visualizador 3D y Audio-Reactividad Exclusiva a la Voz de Akai (RF-20 a RF-26)

### 4.1. Configuración de WebView2 y Web Audio API
Para posibilitar la reproducción programática de audio y su análisis con `AudioContext` sin requerir interacción manual del usuario en PyWebView, se configura la variable de entorno antes de instanciar `webview.start()`:
```python
os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = "--autoplay-policy=no-user-gesture-required"
```

### 4.2. Flujo de Datos Asíncrono de Voz y Deformación
```mermaid
sequenceDiagram
    participant LLM as AntigravityDaemon
    participant Py as Backend (core.py)
    participant TTS as Edge-TTS
    participant UI as Dock Frontend (app.js + visualizer.js)

    LLM->>Py: JSON {"voz": "...", "texto_orbe": "...", "modulo_izquierdo": "..."}
    Py->>TTS: Generar MP3 en memoria / tempfile
    TTS-->>Py: Bytes MP3
    Py->>UI: evaluate_js(playAkaiVoice(b64Audio, textoOrbe, moduloIzquierdo))
    Note over UI: UI decodifica b64 en Blob URL<br/>Conecta HTMLAudioElement a AnalyserNode<br/>visualizer.setState('SPEAKING')
    loop Cada Frame de Animación (60 FPS)
        UI->>UI: AnalyserNode.getByteFrequencyData()<br/>Calcula bass y mid con Noise Gate<br/>Aplica Ruido Simplex 3D a la Esfera Icosaédrica<br/>Modula brillo de crestas con volumen
    end
    UI-->>Py: api.on_tts_finished() (audio terminó)
    Note over UI: visualizer.setState('WAITING' o 'LISTENING')<br/>Esfera regresa suavemente a redondez lisa (lerp)
```

1. **Aislamiento Acústico Estricto (RF-26):**
   - El visualizador **NO** utiliza `navigator.mediaDevices.getUserMedia()` ni el micrófono de la PC.
   - Se alimenta **únicamente** del nodo `audioCtx.createMediaElementSource(audioElement)` conectado a `analyser`.
   - Por tanto, la música de Spotify, videos de YouTube o el ruido ambiente capturado por el micrófono de Windows tienen **0% de impacto** sobre la esfera.

2. **Soporte de Barge-in y Cancelación:**
   - Si el usuario interrumpe a Akai diciendo "Oye Akai" o un comando de reposo mientras ella está hablando, Python ejecuta inmediatamente:
     `dock_window.evaluate_js("window.stopAkaiVoice();")`
   - Esto pausa el elemento `<audio>`, desconecta las fuentes y resetea la esfera a redondez normal de inmediato.

### 4.3. Máquina de Estados Cromática y Cinemática de Three.js

| Estado UI | Forma Esférica | Rotación ($Y$) | Polo Norte ($Y+$) | Polo Sur ($Y-$) | Partículas | Bloom / Brillo | Bucle Render |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`STANDBY`** | Regular | Pausada | N/A | N/A | Inactivas | 0 | **0 FPS** (Cancelado) |
| **`WAITING`** (Espera Wake Word) | 100% Lisa (amplitud = 0) | Lenta (`+0.0025`) | `rgb(255, 255, 255)` | `rgb(235, 215, 220)` | Platino suave | Suave (`0.9`) | 60 FPS Activo |
| **`LISTENING`** (Escuchando...) | 100% Lisa (amplitud = 0) | Suave (`+0.0035`) | `rgb(255, 200, 200)` | `rgb(255, 0, 0)` | Rojo carmesí | Medio (`1.3`) | 60 FPS Activo |
| **`THINKING`** (Procesando / Tools) | 100% Lisa (amplitud = 0) | Rápida (`+0.0150`) | `rgb(255, 180, 180)` | `rgb(255, 10, 10)` | Rojo intenso | Pulso oscilante (`1.4` a `2.1`) | 60 FPS Activo |
| **`SPEAKING`** (Voz de Akai) | **Deformación Simplex 3D** | Moderada (`+0.0040`) | `rgb(255, 200, 200)` | `rgb(255, 0, 0)` | Rojo carmesí | Dinámico en crestas (`0.85` a `2.0`) | 60 FPS Activo |

- Las transiciones de color entre estados se ejecutan mediante `colorTop.lerp(targetTop, 0.08)` y `colorBottom.lerp(targetBottom, 0.08)` en cada frame, garantizando cambios orgánicos y sin cortes bruscos.

---

## 5. Diseño de Interfaz y Tokens Smoked Glassmorphism (RNF-2)

### 5.1. Sistema de Tokens Visuales

```css
:root {
  /* Paleta Base Smoked Obsidian & Crimson */
  --bg-smoked-glass: rgba(8, 4, 6, 0.82);
  --bg-smoked-glass-elevated: rgba(12, 5, 8, 0.88);
  --border-crimson-subtle: 1px solid rgba(255, 60, 60, 0.22);
  --border-crimson-hover: 1px solid rgba(255, 80, 80, 0.45);
  --glow-crimson-subtle: 0 0 25px rgba(255, 20, 20, 0.12);
  --shadow-deep: 0 10px 30px rgba(0, 0, 0, 0.7);

  /* Tipografía y Jerarquía */
  --font-family-base: 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif;
  --font-family-mono: 'JetBrains Mono', 'Consolas', monospace;
  --text-platinum: #E5E4E2;
  --text-pure-white: #FFFFFF;
  --text-muted: rgba(229, 228, 226, 0.65);

  /* Curvas de Aceleración y Tiempos */
  --ease-smooth: cubic-bezier(0.16, 1, 0.3, 1);
  --transition-fast: 250ms var(--ease-smooth);
  --transition-normal: 350ms var(--ease-smooth);
}
```

### 5.2. Geometría y Estructura del Dock Compacto (RF-5 a RF-11)
El dock compacto se estructura como un contenedor CSS Grid de 2 columnas:
- **Columna Izquierda (`#preview-module`, RF-9 a RF-11):**
  - Dimensiones: `width: 260px; height: 307px; min-width: 260px; min-height: 307px;`
  - Comportamiento: Solo se renderiza si `modulo_izquierdo` contiene datos válidos.
  - Recorte estricto: `overflow: hidden;` sin scrollbars.
  - Efecto de desvanecimiento gradual:
    ```css
    mask-image: linear-gradient(to bottom, black 72%, transparent 100%),
                linear-gradient(to right, black 85%, transparent 100%);
    -webkit-mask-composite: source-in;
    mask-composite: intersect;
    ```
  - Botón de expansión en esquina superior izquierda: icono `↖` estilizado en vidrio ahumado con micro-interacción al hover.
- **Columna Derecha (Fija, RF-6 a RF-8):**
  - Fila 1: `#visualizer-module` con `width: 210px; height: 210px;` conteniendo el lienzo WebGL transparente de Three.js.
  - Fila 2: `#status-module` con `width: 210px; height: 85px;` fijado rígidamente con `margin-top: 12px;` y `word-wrap: break-word;`.

### 5.3. Contrato Estricto de 60 Caracteres en `texto_orbe` (RF-7, RF-8)
1. **Actualización en Prompt de Sistema (`src/backend/antigravity_daemon.py`):**
   ```python
   "texto_orbe": "Resumen ultracorto para el módulo de estado (ESTRICTAMENTE MÁXIMO 60 CARACTERES, de 6 a 10 palabras). Nunca excedas este límite bajo ninguna circunstancia.",
   ```
2. **Truncamiento Defensivo en Backend (`core.py`):**
   ```python
   texto_orbe = response.get("texto_orbe", "").strip()
   if len(texto_orbe) > 60:
       texto_orbe = texto_orbe[:57].rstrip() + "..."
   ```
3. **Truncamiento Defensivo en Frontend (`app.js`):**
   ```javascript
   function updateOrbText(text) {
     const safeText = (text || "").trim();
     const finalText = safeText.length > 60 ? safeText.substring(0, 57).trim() + "..." : safeText;
     statusTextEl.textContent = finalText;
   }
   ```

---

## 6. Ventana Grande Desplegada y Memoria Espacial de Sesión (RF-12 a RF-19)

### 6.1. Especificación del Layout de `expanded.html`
- **Encabezado Minimalista Superior Izquierdo (RF-14):**
  - Botón de colapso `↘` (`.btn-collapse`): restaura la UI al modo compacto.
  - Tirador de arrastre `• • •` (`.drag-handle`): área de agarre identificada por tres puntos con cursor `grab` / `grabbing`.
  - Sin barra de título de Windows, bordes nativos ni botones de minimizar/cerrar tradicionales.
- **Cuerpo Central de Lectura (RF-13):**
  - Contenedor con `overflow-y: auto` estilizado con barra de desplazamiento translúcida carmesí.
  - Renderizado completo de Markdown: bloques de código con cabecera de lenguaje, listas estilo tarjetas numeradas (`[1]`, `[2]`), citas y enlaces.
- **Bordes de Redimensionamiento (RF-16):**
  - Bordes invisibles de 6 px alrededor de la ventana para redimensionar con el cursor del ratón.

### 6.2. Memoria Espacial en Sesión Activa (RF-17, RF-18)
En `src/backend/core.py`, se mantiene un diccionario de sesión en memoria:
```python
session_expanded_state = {
    "x": None,
    "y": None,
    "width": 860,
    "height": 520,
    "has_custom_geometry": False
}
```
- Al colapsar la ventana (`↘`), Python consulta la posición y dimensiones actuales de `expanded_window` (`window.x`, `window.y`, `window.width`, `window.height`) y actualiza `session_expanded_state`.
- Al volver a expandir (`↖`) durante la misma sesión, se restaura la ventana en dichas coordenadas.
- Al reiniciar el proceso de Akai, el estado vuelve al valor predeterminado (`width=860, height=520`, centrada/anclada por defecto).

### 6.3. Manejo de Nuevas Consultas y Persistencia de Contenido (RF-19)
- Si una nueva respuesta trae `modulo_izquierdo` válido: se actualiza en caliente el contenido HTML (en la Ventana Grande si está abierta, o en el Previsualizador Compacto si se está en modo dock) sin cerrar la ventana ni alterar su posición y tamaño actuales.
- Si una nueva respuesta trae `modulo_izquierdo: null` (respuesta puramente hablada): tanto la Ventana Grande como el Previsualizador Compacto permanecen intactos mostrando el contenido estructurado de la consulta anterior sin cerrarse ni quedar en blanco.
- El contenido previo (`current_left_module_html`) se conserva en memoria durante toda la sesión activa y solo se reinicia a `null` (limpiando el previsualizador con `clearSplitView()`) cuando el usuario envía explícitamente a Akai a modo Standby (`standby_completed()`).

---

## 7. Ciclo de Vida, Animaciones de Standby y Cierre de Emergencia (RF-27 a RF-31)

1. **Arranque en Standby (RF-27):**
   - Ambas ventanas (`dock_window` y `expanded_window`) se instancian con `hidden=True`.
   - El bucle Three.js no se ejecuta (`requestAnimationFrame` inactivo).
   - Consumo de CPU: ~0%.
2. **Animación de Emergencia (RF-28):**
   - Al activarse el Wake Word, el backend llama a `dock_window.show()`.
   - Se inyecta la clase CSS `.dock-emerge` con `transform: translateY(100%)` a `translateY(0)` en 300 ms con curva cubic-bezier.
   - Se activa el bucle `animate()` del Three.js.
3. **Persistencia Always-On-Top tras responder (RF-29):**
   - La ventana NO se oculta automáticamente. Permanece en reposo pasivo (`WAITING`, color blanco platino) sobre el reloj hasta nueva orden.
4. **Comandos Verbales de Standby (RF-30):**
   - Al detectar `"stand by"`, `"descansa"`, `"modo de espera"`, `"ocúltate"`, `"salir"`:
   - Se aplica la animación CSS de colapso `.dock-collapse` (`transform: translateY(100%)`, `opacity: 0`).
   - Tras 350 ms, se cancela el loop de animación de Three.js y el backend oculta ambas ventanas (`hide()`).
5. **Cierre de Emergencia con Escape (RF-31):**
   - Un listener global `window.addEventListener('keydown', e => { if (e.key === 'Escape') window.pywebview.api.close_all(); })` cierra ordenadamente los procesos en cascada (`os._exit(0)` tras parar subprocesos).

---

## 8. Análisis de Alternativas Descartadas

1. **Alternativa Descartada: Ventana Única a Pantalla Completa con CSS `pointer-events: none`:**
   - *Razón de descarte:* En Windows WebView2, la ventana Win32 de PyWebView a pantalla completa bloquea físicamente los clics del ratón en el escritorio, incluso con `pointer-events: none;` en los elementos vacíos. Exigiría inyectar `SetWindowsHookEx` o subclasear `WM_NCHITTEST` en C/C++, lo cual introduce fragilidad e inestabilidad con los controladores gráficos.
   - *Ventaja del enfoque seleccionado:* Dos ventanas nativas de tamaño exacto eliminan el problema de raíz sin ningún tipo de hook intrusivo.
2. **Alternativa Descartada: Reproducción TTS en Python vía `pygame.mixer` y paso de espectro por WebSocket/IPC:**
   - *Razón de descarte:* Pasar arreglos de FFT a 60 Hz desde Python a JavaScript mediante `evaluate_js` satura el hilo IPC de PyWebView, genera latencia acústica/visual y eleva el uso de CPU.
   - *Ventaja del enfoque seleccionado:* Pasar el audio Base64 una sola vez y dejar que el Web Audio API nativo del navegador extraiga los armónicos por hardware a 60 FPS con 0% de sobrecarga IPC.
3. **Alternativa Descartada: Migración a Electron o Tauri:**
   - *Razón de descarte:* Violación estricta de la regla innegociable de la Constitución (Zero-Bloatware). PyWebView con WebView2 ya está presente de forma nativa en Windows 10/11 y no añade gigabytes de dependencias.

---

## 9. Matriz de Cobertura de Requisitos

| Componente Técnico | Requisitos Funcionales Cubiertos | Requisitos No Funcionales |
| :--- | :--- | :--- |
| **Doble Ventana PyWebView & Win32 API** | RF-1, RF-2, RF-3, RF-4, RF-12, RF-14, RF-15, RF-16, RF-17, RF-18, RF-27, RF-29, RF-31 | RNF-1, RNF-4 |
| **Dock Compacto & Smoked Glassmorphism** | RF-5, RF-6, RF-7, RF-8, RF-9, RF-10, RF-11 | RNF-2, RNF-3, RNF-5 |
| **Ventana Grande Flotante & Markdown** | RF-12, RF-13, RF-14, RF-15, RF-16, RF-17, RF-18, RF-19 | RNF-2, RNF-3 |
| **Visualizador 3D Three.js & Web Audio** | RF-20, RF-21, RF-22, RF-23, RF-24, RF-25, RF-26 | RNF-1, RNF-3, RNF-4 |
| **Ciclo de Vida, Barge-In & Standby** | RF-27, RF-28, RF-29, RF-30, RF-31 | RNF-1, RNF-3 |
| **Prompt Daemon & Contrato 60 Cars** | RF-7, RF-8 | RNF-5 |
