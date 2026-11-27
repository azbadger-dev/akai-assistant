# Tasks 012 — Transparencia Real, Brillo Equilibrado, Modo Mini-Visualizador Low-Poly y Voz Vivienne Multilingual

Estado de progreso: `[12/12] completadas`

---

## Fase 1: Gráficos 3D, Transparencia Real y Calibración de Brillo (Pilares 1 y 2)

- [x] **T1: Parchear el Fragment Shader de `UnrealBloomPass` para Transparencia Real del Canvas**
  - Archivo: `src/frontend/visualizer.js`
  - Requisitos: RF-1, RF-4, Criterio de Aceptación 1
  - Detalle:
    - En `initScene()`, interceptar `this.bloomPass.compositeMaterial.fragmentShader` reemplazando `gl_FragColor.a = 1.0;` por el cálculo de alfa proporcional a la luminancia (`float bloomAlpha = clamp(max(bloomColor.r, max(bloomColor.g, bloomColor.b)), 0.0, 1.0); gl_FragColor = vec4(bloomColor.rgb, bloomAlpha);`).
    - Habilitar `this.bloomPass.compositeMaterial.transparent = true`.
    - Asegurar `renderer.setClearColor(0x000000, 0)`, `renderPass.clearColor = new THREE.Color(0, 0, 0)` y `renderPass.clearAlpha = 0`.
    - Garantizar que el canvas no genere un fondo negro opaco sobre el contenedor.

- [x] **T2: Reducir Opacidad del Núcleo Esférico y Homogeneizar Smoked-Glass**
  - Archivos: `src/frontend/visualizer.js`, `src/frontend/styles.css`
  - Requisitos: RF-2, RF-3, RF-4, Criterio de Aceptación 1
  - Detalle:
    - En `visualizer.js`, reducir `coreMaterial.opacity` de `0.88` a `0.22` con `color: 0x0a0305` y `transparent: true`.
    - En `styles.css`, verificar que `#visualizer-module` mantenga los mismos gradientes, desenfoque (`backdrop-filter: blur(18px)`) y bordes carmesí que `#preview-module` y `#status-module`.
    - Confirmar que los iconos y ventanas detrás del visualizador se trasluzcan con idéntica homogeneidad.

- [x] **T3: Calibrar Curvas de Bloom, Dinámica Carmesí y Vértices sin Quemado**
  - Archivo: `src/frontend/visualizer.js`
  - Requisitos: RF-5, RF-6, RF-7, RF-8, Criterio de Aceptación 2
  - Detalle:
    - Ajustar `toneMappingExposure` a `1.0`.
    - Calibrar `bloomPass.strength`: `WAITING` a `0.55`, `LISTENING` a `0.80`, `THINKING` a pulso suave `0.75 + Math.sin(timer) * 0.20`, y `SPEAKING` a `0.70 + smoothedBass * 0.40`.
    - Moderar multiplicador de vértices en `renderFrame`: `dynamicBloom = lerp(0.85, 1.25, crestFactor) + smoothedBass * 0.15`.
    - Conservar intacto el viraje cromático a rojo carmesí puro (`#D60B0B`) en `targetColorTop` y `targetColorBottom` durante `SPEAKING`.
    - Verificar nitidez geométrica de los triángulos geodésicos en picos de audio sin saturación blanca.

---

## Fase 2: Nueva Identidad Vocal Oficial Vivienne Multilingual (Pilar 3)

- [x] **T4: Actualizar Síntesis de Voz del Acuse Inmediato a `fr-FR-VivienneMultilingualNeural`**
  - Archivo: `src/backend/instant_ack.py`
  - Requisitos: RF-9, RF-10, RF-12, Criterio de Aceptación 3
  - Detalle:
    - En `synthesize_ack_audio`, sustituir `es-US-PalomaNeural` por `fr-FR-VivienneMultilingualNeural` con `rate="+0%"`, `pitch="+0Hz"`, `volume="+0%"`.
    - Mantener fallback automático y silencioso ante excepciones o timeouts hacia `es-ES-ElviraNeural`.
    - Asegurar generación en memoria Base64 sin escribir archivos temporales en disco.

- [x] **T5: Actualizar Síntesis de Voz Principal y Avisos en `core.py`**
  - Archivo: `src/backend/core.py`
  - Requisitos: RF-9, RF-11, RF-12, Criterio de Aceptación 3
  - Detalle:
    - En `generate_tts(text_to_speak)`, configurar `voice="fr-FR-VivienneMultilingualNeural"` con `rate="+0%"`, `pitch="+0Hz"`, `volume="+0%"`.
    - Mantener reintento silencioso con `es-ES-ElviraNeural`.
    - Actualizar `announce_fallback_voice()` con la voz de Vivienne y fallback a Elvira.

---

## Fase 3: Interfaz y Geometría Low-Poly del Modo Mini-Visualizador (Pilar 4)

- [x] **T6: Maquetar Botón Minimizar (`—`), Tirador (`• • •`) y Estilos `.mini-mode`**
  - Archivos: `src/frontend/index.html`, `src/frontend/styles.css`
  - Requisitos: RF-13, RF-16, RF-19, RF-20, Criterio de Aceptación 4
  - Detalle:
    - En `index.html`, agregar `#btn-minimize-dock` (`—`) a la izquierda de `#btn-close-dock` en `#visualizer-module`.
    - Agregar `#mini-drag-handle` (`• • •`) dentro de `#visualizer-module`.
    - En `styles.css`, posicionar `#btn-minimize-dock` en `top: 10px; right: 44px;`.
    - Diseñar clase `.mini-mode` en `#dock-container`: dimensiones 88 × 88 px, padding y gap en 0, ocultar `#preview-module`, `#status-module` y botones de acción, y mostrar `#mini-drag-handle` en la parte superior con cursor de agarre.
    - Asignar `cursor: pointer` al cuerpo de `#visualizer-module` en `.mini-mode`.

- [x] **T7: Implementar Conmutación en Caliente Low-Poly `setMiniMode(isMini)`**
  - Archivo: `src/frontend/visualizer.js`
  - Requisitos: RF-17, RF-18, Criterio de Aceptación 4
  - Detalle:
    - Crear método `setMiniMode(isMini)`.
    - Alternar dimensiones entre 210 × 210 px y 88 × 88 px en renderer, composer y cámara.
    - Si `isMini`: sustituir geometría por `IcosahedronGeometry(4, 3)` (low-poly), `pointsMaterial.size = 0.12`, y ocultar `ambientParticles`.
    - Si `!isMini`: restaurar `IcosahedronGeometry(4, 20)` (alta definición), `pointsMaterial.size = 0.07`, y restaurar `ambientParticles`.
    - Garantizar que la conmutación se realice en caliente sin tocar `AudioContext`, sin pausar el `<audio>` y sin cortes acústicos.

- [x] **T8: Vincular Controladores de Eventos del Mini-Modo en `app.js`**
  - Archivo: `src/frontend/app.js`
  - Requisitos: RF-15, RF-20, RF-22, Criterio de Aceptación 4 y 5
  - Detalle:
    - Implementar funciones globales `window.enterMiniMode()` y `window.exitMiniMode()` que activan/remueven `.mini-mode` e invocan `viz.setMiniMode()`.
    - Listener en `#btn-minimize-dock`: invoca `pywebview.api.minimize_to_mini()`.
    - Listener `mousedown` en `#mini-drag-handle`: invoca `pywebview.api.start_drag_mini()`.
    - Listener `click` en `#visualizer-module`: si `#dock-container` tiene clase `.mini-mode` y el target no es el tirador de arrastre, invoca `pywebview.api.restore_from_mini()`.

---

## Fase 4: Backend Win32, Arrastre, Acumulación y Persistencia (Pilar 4)

- [x] **T9: Implementar Minimización Win32, Geometría y Arrastre a 120Hz**
  - Archivo: `src/backend/core.py`
  - Requisitos: RF-15, RF-16, RF-20, RF-21, Criterio de Aceptación 4 y 5
  - Detalle:
    - Crear estado de sesión: `is_minimized = False`, `session_mini_state = {"x": None, "y": None, "has_custom_position": False}`.
    - Implementar `get_mini_physical_geometry(scale)`.
    - En `AkaiApi.minimize_to_mini()`: fijar `is_minimized = True`, ocultar `expanded_window` si estaba abierta (preservando `current_left_module_html`), llamar a `enterMiniMode()` en JS, y redimensionar `dock_window` a 88 × 88 físicos con `SetWindowPos` y `configure_window_transparency`.
    - En `AkaiApi.start_drag_mini()`: hilo `_drag_mini_thread` que sigue a `GetCursorPos` a ~120 Hz mientras `GetAsyncKeyState(0x01)` esté presionado, con sujeción (*clamping*) para asegurar al menos 80% del widget visible, guardando `(x, y)` en `session_mini_state`.

- [x] **T10: Implementar Restauración Determinista a Posición Oficial del Dock**
  - Archivo: `src/backend/core.py`
  - Requisitos: RF-22, RF-25, Criterio de Aceptación 5
  - Detalle:
    - En `AkaiApi.restore_from_mini()`: fijar `is_minimized = False`, invocar `exitMiniMode()` en JS.
    - Posicionar `dock_window` **exclusivamente en la Posición Oficial fija** sobre el reloj de Windows mediante `get_dock_physical_geometry(has_left_module=bool(current_left_module_html), scale)` (NUNCA en la posición flotante arrastrada del mini).
    - Actualizar `set_dock_hit_region` y, si `current_left_module_html` tiene datos, emitir `setSplitView`.
    - Asegurar que si el asistente está hablando, la voz continúe sin reinicios.

- [x] **T11: Implementar Acumulación en Segundo Plano y Persistencia tras Standby**
  - Archivo: `src/backend/core.py`
  - Requisitos: RF-14, RF-15b, RF-23, RF-24, Criterio de Aceptación 4 y 6
  - Detalle:
    - En `run_track_b_deep_brain`: si `is_minimized == True` al recibir la respuesta final, guardar `current_left_module_html`, actualizar el DOM en segundo plano, pero **NO** alterar la geometría de la ventana ni retirar `.mini-mode`. Reproducir la voz en el mini-orbe vibrando en `SPEAKING`.
    - En `on_command_detected`: si se detecta comando verbal de Standby y `is_minimized == True`, pasar a Standby conservando `is_minimized = True`.
    - En `on_wake_word_detected`: si `is_minimized == True`, reemerger directamente en modo Mini-Visualizador en las coordenadas de `session_mini_state`.
    - Si el usuario pasa a Standby con el botón `✕` del dock normal, fijar `is_minimized = False`.

---

## Fase 5: Validación Integral E2E y Cierre

- [x] **T12: Ejecución de la Planilla de Pruebas `testing-checklist.md` y Verificación Zero-Bloatware**
  - Archivos: Todos los modificados
  - Requisitos: Todos (RF-1 a RF-25, RNF-1 a RNF-6)
  - Detalle:
    - Probar manualmente la aplicación completa ejecutando `src/backend/core.py`.
    - Verificar transparencia real smoked-glass sobre fondos claros y oscuros de Windows.
    - Evaluar locución de voz con `fr-FR-VivienneMultilingualNeural` y simulación de fallback.
    - Comprobar ciclo de minimización a 88 × 88 px, arrastre multimonitor, respuesta acumulada en segundo plano y restauración al reloj.
    - Verificar persistencia de standby por voz en modo mini.
    - Medir consumo de CPU (~0% en reposo) y 0 MB de VRAM en RTX 2060.
