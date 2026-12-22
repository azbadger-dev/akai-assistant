# Plan Técnico 012 — Transparencia Real del Visualizador, Ajuste de Brillo, Modo Mini-Visualizador Low-Poly y Voz Vivienne Multilingual

## 1. Resumen y Enfoque Arquitectónico

El presente plan técnico establece el diseño de software e integración para cumplir los cuatro pilares de la **Spec 012**, alineándose estrictamente con la Constitución del proyecto Akai OS Assistant (`docs/constitution.md`) y la directiva **Zero-Bloatware**:

1. **Transparencia Real Smoked-Glass en WebGL / Three.js (`visualizer.js`):** Corrección del canal alfa en el pase de composición de `UnrealBloomPass` y reducción de opacidad del material del núcleo esférico (`coreMaterial`), eliminando el bloque negro opaco forzado y logrando que `#visualizer-module` comparta la misma translucidez `.smoked-glass` que `#preview-module` y `#status-module`.
2. **Control Balanceado de Brillo (*Bloom*) y Nitidez Carmesí (`visualizer.js`):** Atenuación calibrada de los coeficientes de bloom y exposición, erradicando el quemado blanquecino en picos de voz y preservando la nitidez de la malla geodésica y el viraje dinámico al rojo carmesí puro (`#D60B0B`).
3. **Nueva Identidad Vocal Femenina Oficial (`instant_ack.py` y `core.py`):** Configuración unificada de Microsoft Edge-TTS con la voz `fr-FR-VivienneMultilingualNeural` (`rate="+0%"`, `pitch="+0Hz"`) tanto para el acuse instantáneo de baja latencia como para la respuesta analítica de Gemini, respaldada por un mecanismo de tolerancia a fallos silenciosa hacia `es-ES-ElviraNeural`.
4. **Botón de Minimizar (`—`) y Modo Mini-Visualizador Low-Poly (88 × 88 px) con Arrastre y Acumulación:** Arquitectura unificada dentro de la ventana existente `dock_window` que evita la sobrecarga de una tercera ventana WebView2, permitiendo alternar en caliente entre el Dock normal y un orbe holográfico compacto de baja poligonización sin cortar la locución, con arrastre fluido Win32 a ~120 Hz, acumulación de respuestas en segundo plano y retorno determinista a la posición oficial sobre el reloj de Windows.

```mermaid
graph TD
    subgraph DockWindow ["dock_window (PyWebView2 - Instancia Única Unificada)"]
        subgraph DOM ["Layout DOM (index.html + styles.css)"]
            PrevMod["#preview-module (.smoked-glass)"]
            StatMod["#status-module (.smoked-glass)"]
            VizMod["#visualizer-module (.smoked-glass)"]
            BtnMin["#btn-minimize-dock (—)"]
            BtnClose["#btn-close-dock (✕)"]
            DragMini["#mini-drag-handle (• • •)"]
        end

        subgraph ThreeScene ["Motor Three.js (visualizer.js)"]
            IcoGeo["IcosahedronGeometry (Detail: 20 Normal / 3 Low-Poly)"]
            CoreMat["coreMaterial (opacity: 0.22 Smoked)"]
            CompPass["UnrealBloomPass (Fragment Shader Alpha Patch)"]
            WebAudio["MediaElementSourceNode + AnalyserNode (Audio Reactivo)"]
        end
    end

    subgraph BackendPy ["Backend Python (core.py + instant_ack.py)"]
        Win32Pos["SetWindowPos + GetCursorPos (Arrastre 120Hz & Posición Oficial)"]
        TTS["Edge-TTS (fr-FR-VivienneMultilingualNeural)"]
        TrackA["Track A: Instant Ack (Groq + Vivienne)"]
        TrackB["Track B: Deep Brain (Gemini + Vivienne + Acumulación BG)"]
    end

    DOM <--> ThreeScene
    BackendPy -->|IPC pywebview.api| DOM
    BackendPy -->|Base64 Audio In-Memory| WebAudio
```

---

## 2. Mapa de Archivos y Responsabilidades

| Archivo | Responsabilidad Arquitectónica en la Spec 012 |
| :--- | :--- |
| `specs/012-visualizer-transparency-mini-mode-and-voice/spec.md` | Especificación funcional y de requisitos aprobada. |
| `specs/012-visualizer-transparency-mini-mode-and-voice/plan.md` | Este documento de diseño técnico y contratos de interfaces. |
| `specs/012-visualizer-transparency-mini-mode-and-voice/tasks.md` | Desglose atómico y secuencial de tareas de desarrollo. |
| `specs/012-visualizer-transparency-mini-mode-and-voice/testing-checklist.md` | Planilla de verificación para testing manual exhaustivo de QA. |
| `src/frontend/visualizer.js` | **Pilar 1, 2 y 4:** Parche de shader en `bloomPass.compositeMaterial`, ajuste de opacidad de `coreMaterial`, atenuación de curvas de bloom y brillo de vértices, y método en caliente `setMiniMode(isMini)` para conmutar geometría (normal/low-poly), partículas y dimensiones del canvas sin interrumpir el AudioContext. |
| `src/frontend/index.html` | **Pilar 4:** Inserción del botón `#btn-minimize-dock` (`—`) junto a `#btn-close-dock` (`✕`), e incorporación del tirador de arrastre `#mini-drag-handle` (`• • •`) dentro de `#visualizer-module`. |
| `src/frontend/styles.css` | **Pilar 1 y 4:** Estilos del botón de minimizar, clase `.mini-mode` en `#dock-container` (88 × 88 px, ocultamiento de paneles laterales, adaptación del contenedor del visualizador y display del tirador de arrastre). |
| `src/frontend/app.js` | **Pilar 4:** Delegación de eventos de clic en `#btn-minimize-dock`, arrastre con `#mini-drag-handle` hacia `pywebview.api.start_drag_mini()`, y clic en cuerpo para `restore_from_mini()`. Controladores `window.enterMiniMode()` y `window.exitMiniMode()`. |
| `src/backend/instant_ack.py` | **Pilar 3:** Reemplazo de la voz de acuse a `fr-FR-VivienneMultilingualNeural` (`rate="+0%"`, `pitch="+0Hz"`, `volume="+0%"`) manteniendo fallback a `es-ES-ElviraNeural`. |
| `src/backend/core.py` | **Pilar 3 y 4:** Reemplazo de voz en `generate_tts` y `announce_fallback_voice` a `fr-FR-VivienneMultilingualNeural`. Implementación de métodos en `AkaiApi`: `minimize_to_mini()`, `start_drag_mini()`, `restore_from_mini()`. Lógica de acumulación en segundo plano durante `run_track_b_deep_brain` y persistencia de estado minimizado ante comandos verbales de Standby (`RF-15b`). |

---

## 3. Pilar 1: Transparencia Real Smoked-Glass en WebGL / Three.js

### 3.1. Causa Raíz de la Opacidad en Three.js 0.160.0
En Three.js 0.160.0, el pase de post-procesado `UnrealBloomPass` efectúa el blur jerárquico a través de múltiples RenderTargets y finalmente combina el resplandor con la escena base mediante su material interno `compositeMaterial`.
El fragment shader por defecto de `compositeMaterial` ejecuta:
```glsl
// UnrealBloomPass.js (Three.js standard)
gl_FragColor = opacity * (bloomFactors[0] * vec4(texture2D(blurTexture1, vUv)...) + ...);
gl_FragColor.a = 1.0; // <-- Sobrescribe el canal alfa incondicionalmente a 1.0
```
Cuando el pase compone sobre el buffer de pantalla del `<canvas>`, cualquier píxel vacío de la escena 3D que originalmente tenía `(0.0, 0.0, 0.0, 0.0)` se convierte en `(0.0, 0.0, 0.0, 1.0)` (negro 100% opaco).
Sumado a esto, `coreMaterial` en `visualizer.js` tenía configurado:
```javascript
this.coreMaterial = new THREE.MeshBasicMaterial({
  color: 0x0a0305,
  transparent: true,
  opacity: 0.88, // <-- Bloquea la translucidez hacia el fondo
  ...
});
```

### 3.2. Solución e Inyección del Parche de Shader
1. **Preservación de Alfa en `compositeMaterial`:**
   En `initScene()`, inmediatamente después de instanciar `this.bloomPass = new UnrealBloomPass(...)`, se intercepta el shader de fragmentos de `this.bloomPass.compositeMaterial`:
   ```javascript
   // Parche de canal alfa proporcional a la luminancia del bloom
   const origShader = this.bloomPass.compositeMaterial.fragmentShader;
   this.bloomPass.compositeMaterial.fragmentShader = origShader.replace(
     'gl_FragColor = opacity * (',
     'vec4 bloomColor = opacity * ('
   ).replace(
     'gl_FragColor.a = 1.0;',
     'float bloomAlpha = clamp(max(bloomColor.r, max(bloomColor.g, bloomColor.b)), 0.0, 1.0);\n' +
     'gl_FragColor = vec4(bloomColor.rgb, bloomAlpha);'
   );
   this.bloomPass.compositeMaterial.transparent = true;
   ```
2. **Ajuste de Clear Color y RenderPass:**
   - Asegurar `renderer.setClearColor(0x000000, 0)`.
   - Asegurar `renderPass.clearColor = new THREE.Color(0, 0, 0)` y `renderPass.clearAlpha = 0`.
   - `renderer.domElement.style.background = 'transparent'`.
3. **Atenuación de Opacidad en `coreMaterial`:**
   - Reducir `opacity: 0.88` a `opacity: 0.22`.
   - De este modo, el núcleo interior actúa como un tinte de cristal ahumado muy sutil (`0x0a0305`), dejando traslucir limpiamente el fondo `.smoked-glass` del contenedor y los iconos del escritorio de Windows.

---

## 4. Pilar 2: Reducción Suave de Brillo (Bloom) y Fidelidad Cromática Carmesí

### 4.1. Calibración de Parámetros de Iluminación y Shaders
Para erradicar la sobreexposición blanquecina (*bloom burnout*) sin comprometer la estética holográfica ni la intensidad reactiva:

| Parámetro | Valor Anterior | Nuevo Valor Calibrado | Justificación |
| :--- | :--- | :--- | :--- |
| `renderer.toneMappingExposure` | `1.15` | `1.00` | Evita saturar los canales RGB en el pase de mapeo tonal. |
| `bloomPass.strength` (WAITING) | `0.90` | `0.55` | Esfera en reposo nítida y sutil, sin neblina blanca. |
| `bloomPass.strength` (LISTENING) | `1.30` | `0.80` | Rojo de escucha claro sin desbordar los bordes. |
| `bloomPass.strength` (THINKING) | `1.70` (pulso 1.4 ± 0.55) | `0.75` (pulso `0.75 + Math.sin(timer) * 0.20`) | Pulso rítmico suave entre 0.55 y 0.95. |
| `bloomPass.strength` (SPEAKING) | `1.25 + bass * 0.95` (hasta 2.20) | `0.70 + bass * 0.40` (máximo 1.10) | Brillo moderado que no encandila al usuario. |
| `dynamicBloom` en vértices | `lerp(0.85, 1.85, crest) + bass * 0.3` | `lerp(0.85, 1.25, crest) + bass * 0.15` | Modulación controlada que no quema las puntas de los triángulos. |

### 4.2. Preservación de la Dinámica Cromática Carmesí
En `renderFrame()`, se mantiene intacta la curva de viraje hacia el rojo carmesí puro (`#D60B0B`):
```javascript
const speechIntensity = THREE.MathUtils.clamp(this.smoothedBass * 1.6 + this.smoothedMid * 0.6, 0, 1);
const redG = (180 - speechIntensity * 120) / 255;
const redB = (180 - speechIntensity * 120) / 255;
this.targetColorTop.setRGB(1.0, Math.max(0.12, redG), Math.max(0.12, redB));
this.targetColorBottom.setRGB(1.0, 0.0, 0.0);
```
Al modularse `dynamicBloom` y `brightness` a valores ≤ 1.25, el color resultante de los vértices (`tempColor * brightness`) permanece dentro de la gama carmesí vibrante y no satura a blanco `(1.0, 1.0, 1.0)`.

---

## 5. Pilar 3: Integración de la Voz Femenina Oficial (`fr-FR-VivienneMultilingualNeural`)

### 5.1. Configuración de Edge-TTS
Tanto en la vía rápida (Track A) como en la vía analítica (Track B), la síntesis de voz se estandariza con la voz neuronal multilingüe de Microsoft:
- **Voz:** `fr-FR-VivienneMultilingualNeural`
- **Rate:** `+0%`
- **Pitch:** `+0Hz`
- **Volume:** `+0%`

### 5.2. Módulos Involucrados
1. `src/backend/instant_ack.py`:
   - En `synthesize_ack_audio(ack_text)`:
     ```python
     communicate = edge_tts.Communicate(
         ack_text,
         voice="fr-FR-VivienneMultilingualNeural",
         pitch="+0Hz",
         rate="+0%",
         volume="+0%"
     )
     ```
   - Fallback ante fallo o timeout: `voice="es-ES-ElviraNeural"`.
2. `src/backend/core.py`:
   - En función interna `generate_tts(text_to_speak)`:
     ```python
     communicate = edge_tts.Communicate(
         text_to_speak,
         voice="fr-FR-VivienneMultilingualNeural",
         pitch="+0Hz",
         rate="+0%",
         volume="+0%"
     )
     ```
   - Fallback en reintento: `voice="es-ES-ElviraNeural"`.
   - En `announce_fallback_voice()`: usar `fr-FR-VivienneMultilingualNeural` con fallback a `es-ES-ElviraNeural`.

### 5.3. Resiliencia Silenciosa (Zero-Bloatware / No Popups)
Si ocurre `asyncio.TimeoutError` (> 1.4 s) o una desconexión HTTP/WebSocket de Edge-TTS, el backend conmuta de inmediato al buffer de `es-ES-ElviraNeural`, registrando la advertencia en `logs/akai.log`. En ningún caso se mostrarán ventanas `MessageBox` del sistema ni se detendrá el bucle de eventos.

---

## 6. Pilar 4: Botón de Minimizar y Modo Mini-Visualizador Low-Poly (88 × 88 px)

### 6.1. Decisión de Diseño: Ventana Unificada vs. 3ra Ventana
Se descarta formalmente la creación de una tercera ventana PyWebView para el modo mini:
- **Sobrecarga de Recursos Evitada:** Crear un tercer `HWND` de WebView2 aumentaría el consumo de RAM en 80-120 MB y duplicaría la inicialización del motor Chromium.
- **Continuidad Acústica Total:** Al mantener el visualizador dentro de `dock_window`, el nodo `MediaElementSourceNode` de Web Audio API permanece acoplado al `<audio>` sin sufrir desconexiones ni reinicios si el usuario minimiza o expande el dock a mitad de una locución.

### 6.2. Estructura de UI y Clases CSS
En `index.html`:
```html
<div id="visualizer-module" class="smoked-glass">
  <!-- Botón de Minimizar (—) a la izquierda de Cerrar -->
  <button id="btn-minimize-dock" class="btn-dock-action" title="Minimizar a modo compacto (—)">
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round">
      <line x1="5" y1="12" x2="19" y2="12"></line>
    </svg>
  </button>
  
  <!-- Botón de Cierre (✕) -->
  <button id="btn-close-dock" class="btn-dock-action" title="Pasar a Standby / Reposo">...</button>
  
  <!-- Tirador de Arrastre Exclusivo del Modo Mini (• • •) -->
  <div id="mini-drag-handle" class="mini-drag-handle" title="Arrastrar mini-visualizador">
    <span class="dot"></span>
    <span class="dot"></span>
    <span class="dot"></span>
  </div>

  <div id="visualizer-container"></div>
</div>
```

En `styles.css`:
- Botón `#btn-minimize-dock`: posicionado en `top: 10px; right: 44px;` (dejando a `#btn-close-dock` en `right: 10px;`).
- Regla `.mini-mode`:
  ```css
  #dock-container.mini-mode {
    padding: 0 !important;
    gap: 0 !important;
    width: 88px !important;
    height: 88px !important;
  }
  #dock-container.mini-mode #preview-module,
  #dock-container.mini-mode #status-module,
  #dock-container.mini-mode #btn-minimize-dock,
  #dock-container.mini-mode #btn-close-dock {
    display: none !important;
  }
  #dock-container.mini-mode #right-column {
    width: 88px !important;
    height: 88px !important;
    gap: 0 !important;
  }
  #dock-container.mini-mode #visualizer-module {
    width: 88px !important;
    height: 88px !important;
    border-radius: 14px;
    cursor: pointer; /* Clic restaura el dock normal */
  }
  #dock-container.mini-mode #visualizer-container,
  #dock-container.mini-mode #visualizer-container canvas {
    width: 88px !important;
    height: 88px !important;
  }
  #dock-container.mini-mode #mini-drag-handle {
    display: flex !important;
    position: absolute;
    top: 5px;
    left: 50%;
    transform: translateX(-50%);
    z-index: 30;
    cursor: grab;
  }
  ```

### 6.3. Conmutación en Caliente en `visualizer.js`: `setMiniMode(isMini)`
El objeto `AkaiVisualizer` implementa un método de cambio dimensional y geométrico sin pausar el renderer ni el AudioContext:
```javascript
setMiniMode(isMini) {
  this.isMini = isMini;
  const w = isMini ? 88 : 210;
  const h = isMini ? 88 : 210;
  this.width = w;
  this.height = h;

  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  this.renderer.setSize(w, h);
  this.composer.setSize(w, h);
  this.camera.aspect = w / h;
  this.camera.updateProjectionMatrix();

  // Conmutación de Geometría
  if (isMini) {
    // Low-Poly: Icosaedro con detalle 3 (~120 caras/vértices visibles y limpios)
    this.geometry.dispose();
    this.geometry = new THREE.IcosahedronGeometry(this.baseRadius, 3);
    this.pointsMaterial.size = 0.12; // Puntos más notorios
    this.ambientParticles.visible = false; // Desactivar partículas de fondo para evitar ruido visual
  } else {
    // Normal: Icosaedro con detalle 20 (alta definición geodésica)
    this.geometry.dispose();
    this.geometry = new THREE.IcosahedronGeometry(this.baseRadius, 20);
    this.pointsMaterial.size = 0.07;
    this.ambientParticles.visible = true;
  }

  this.originalPositions = this.geometry.attributes.position.array.slice();
  this.vertexCount = this.geometry.attributes.position.count;
  this.colorAttributeArray = new Float32Array(this.vertexCount * 3);
  this.geometry.setAttribute('color', new THREE.BufferAttribute(this.colorAttributeArray, 3));

  this.coreMesh.geometry = this.geometry;
  this.wireframeMesh.geometry = this.geometry;
  this.pointsMesh.geometry = this.geometry;
}
```

### 6.4. Controladores en `src/backend/core.py`
1. **Estado de Sesión:**
   ```python
   is_minimized: bool = False
   session_mini_state = {
       "x": None,
       "y": None,
       "has_custom_position": False
   }
   _is_dragging_mini: bool = False
   ```
2. **Cálculo de Geometría Física del Mini:**
   ```python
   def get_mini_physical_geometry(scale: float = 1.0):
       """Calcula posición física del widget mini (88x88 lógicos)."""
       left, top, right, bottom = get_work_area()
       w_phys = int(88 * scale)
       h_phys = int(88 * scale)
       margin_phys = int(16 * scale)

       if session_mini_state["has_custom_position"] and session_mini_state["x"] is not None:
           x_phys = session_mini_state["x"]
           y_phys = session_mini_state["y"]
       else:
           # Esquina inferior derecha sobre el reloj por defecto
           x_phys = right - w_phys - margin_phys
           y_phys = bottom - h_phys - margin_phys

       return int(x_phys), int(y_phys), int(w_phys), int(h_phys)
   ```
3. **Métodos Expuestos en `AkaiApi`:**
   - `minimize_to_mini()`:
     - `global is_minimized, is_expanded_open`
     - `is_minimized = True`
     - Si `is_expanded_open`: oculta `expanded_window` (`is_expanded_open = False`) preservando intacto `current_left_module_html`.
     - Invoca en frontend: `dock_window.evaluate_js("if(typeof window.enterMiniMode === 'function') window.enterMiniMode();")`.
     - Ajusta geometría Win32 de `dock_window` a 88 × 88 físicos mediante `SetWindowPos` y reaplica `configure_window_transparency(dock_window)`.
   - `start_drag_mini()`:
     - Lanza hilo ligero `_drag_mini_thread` a ~120 FPS que sigue a `GetCursorPos` mientras `GetAsyncKeyState(0x01)` esté presionado.
     - Aplica restricción perimetral: asegura que al menos el 80% del área del mini-widget permanezca dentro de los límites del área virtual del escritorio multimonitor.
     - Al soltar el ratón, guarda las coordenadas en `session_mini_state["x"]` y `session_mini_state["y"]`, marcando `has_custom_position = True`.
   - `restore_from_mini()`:
     - `is_minimized = False`
     - Invoca en frontend: `dock_window.evaluate_js("if(typeof window.exitMiniMode === 'function') window.exitMiniMode();")`.
     - Reposiciona `dock_window` **exclusivamente en su Posición Oficial fija** sobre el reloj (`get_dock_physical_geometry(has_left_module=bool(current_left_module_html), scale)`).
     - Si `current_left_module_html` contenía información, reactiva `set_dock_hit_region(has_left_module=True)` y restaura las tarjetas con `setSplitView(current_left_module_html)`.
4. **Acumulación en Segundo Plano durante `run_track_b_deep_brain`:**
   - Cuando Gemini retorna la respuesta:
     - Si `is_minimized == True`:
       - Almacena `current_left_module_html = html_rendered` y actualiza el contenido DOM en segundo plano.
       - **NO** altera la geometría de `dock_window` a 242/514 px ni remueve la clase `.mini-mode`.
       - Emite el audio con `playAkaiVoice`: la esfera low-poly reacciona acústicamente en estado `SPEAKING` mientras se mantiene en sus 88 × 88 px.
     - Si el usuario hace clic en el mini-orbe durante o después de la locución, `restore_from_mini()` despliega el dock oficial mostrando instantáneamente el contenido enriquecido acumulado.
5. **Persistencia tras Standby (RF-15b):**
   - Si Akai pasa a Standby mediante un comando verbal (`"standby"`, `"descansa"`) mientras `is_minimized == True`:
     - Oculta `dock_window` y pasa a `is_standby = True`, pero **retiene** `is_minimized = True`.
     - Al despertar con la Wake Word (`on_wake_word_detected`):
       - Detecta que `is_minimized == True`.
       - Despierta y posiciona `dock_window` en la última ubicación de sesión en modo mini (88 × 88 px) sin desplegar el dock grande.
   - Si pasa a Standby haciendo clic en el botón de cierre `✕` del dock normal, `is_minimized = False` y despierta en el dock normal.

---

## 7. Diagrama de Secuencia de Flujos Clave

### 7.1. Minimización, Respuesta en Segundo Plano y Restauración Determinista

```mermaid
sequenceDiagram
    autonumber
    actor Usuario
    participant Frontend as PyWebView (app.js / visualizer.js)
    participant Core as Backend Python (core.py)
    participant Brain as Daemon Gemini (agy.exe)
    participant TTS as Edge-TTS (Vivienne)

    Usuario->>Frontend: Clic en botón '—' (#btn-minimize-dock)
    Frontend->>Core: api.minimize_to_mini()
    Core->>Core: is_minimized = True, oculta expanded_window
    Core->>Frontend: window.enterMiniMode()
    Frontend->>Frontend: setMiniMode(true) -> Icosahedron Detail 3 (88x88)
    Core->>Core: Win32 SetWindowPos (88x88 px en sesión/reloj)

    Note over Usuario,Frontend: Usuario arrastra con #mini-drag-handle a otra posición
    Usuario->>Frontend: Mousedown en #mini-drag-handle
    Frontend->>Core: api.start_drag_mini()
    Core->>Core: _drag_mini_thread (120Hz SetWindowPos) -> guarda session_mini_state

    Note over Core,Brain: Llega respuesta de Gemini en segundo plano
    Brain-->>Core: Response (voz, modulo_izquierdo, texto_orbe)
    Core->>TTS: Sintetizar voz (Vivienne)
    TTS-->>Core: Audio bytes Base64
    Core->>Core: Detecta is_minimized == True: NO expande geometría
    Core->>Frontend: playAkaiVoice(b64, texto_orbe, modulo_izquierdo)
    Frontend->>Frontend: Acumula HTML en preview, vibra orbe Low-Poly (SPEAKING)

    Usuario->>Frontend: Clic en cuerpo de #visualizer-module
    Frontend->>Core: api.restore_from_mini()
    Core->>Core: is_minimized = False
    Core->>Frontend: window.exitMiniMode()
    Frontend->>Frontend: setMiniMode(false) -> Detail 20 (210x210)
    Core->>Core: Win32 SetWindowPos SIEMPRE en Posición Oficial (Reloj Win32)
    Frontend->>Frontend: Muestra #preview-module con datos acumulados
```

---

## 8. Gestión de Riesgos y Mitigaciones

| Riesgo Técnico | Impacto | Mitigación Arquitectónica |
| :--- | :--- | :--- |
| **Pérdida de Transparencia WebGL:** Al redimensionar el canvas o recomponer el post-procesado, WebView2 o Three.js podrían resetear el framebuffer a opaco. | Alto | Reinvocar explícitamente `renderer.setClearColor(0x000000, 0)` y verificar que el parche de `compositeMaterial` fije el canal alfa proporcional a la luminancia. Ejecutar `configure_window_transparency(dock_window)` tras cada cambio de tamaño Win32. |
| **Corte de Audio al Conmutar Modo Mini:** Si se reconstruyera el elemento de audio o el visualizador, la locución se cancelaría abruptamente. | Alto | El método `setMiniMode` opera estrictamente sobre la geometría, cámara y tamaño de buffer en caliente. El `AudioContext`, el elemento `<audio id="akai-voice-audio">` y el nodo `MediaElementSourceNode` permanecen intactos. |
| **Fallo de Conexión en Edge-TTS con la Nueva Voz:** Caídas en la API de Microsoft para `fr-FR-VivienneMultilingualNeural`. | Medio | Fallback silencioso dual en `instant_ack.py` y `core.py` hacia `es-ES-ElviraNeural` en caso de timeout (> 1.4 s) o excepción de red, garantizando cero cuelgues y cero popups. |
| **Arrastre fuera de los límites en setups multimonitor:** Pérdida del widget mini fuera de la vista. | Bajo | Algoritmo de sujeción (*clamping*) en `_drag_mini_thread` basado en `EnumDisplayMonitors` o `GetSystemMetrics(SM_CXVIRTUALSCREEN)` para asegurar que al menos un 80% del área del widget quede visible. |

---

## 9. Criterios de Validación y Métricas Zero-Bloatware

1. **Uso de CPU en Reposo:** ≤ 1.0% promedio en AMD Ryzen 5 5500 cuando el visualizador está en `WAITING` o `STANDBY`.
2. **Consumo de VRAM Dedicada:** 0 MB asignados en la RTX 2060 (renderizado exclusivo en memoria de composición compartida de WebView2).
3. **Tasa de Refresco:** 60 FPS estables sin caídas perceptibles tanto en modo normal (210 px) como en modo mini (88 px).
4. **Sin Fugas de Procesos:** No se instancian ejecutables ni hilos huérfanos al arrastrar o cerrar. Cero popups nativos del SO.
