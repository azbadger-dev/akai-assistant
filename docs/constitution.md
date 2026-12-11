# Akai OS Assistant - Project Constitution

Principios innegociables y arquitectura base. Toda spec, plan y tarea debe cumplirlos.

## 1. Identidad del Proyecto
Akai es un asistente virtual a nivel de sistema operativo diseñado para ser ultraligero, rápido y no intrusivo. Su objetivo principal inicial es la búsqueda y ejecución difusa de archivos locales, gestionado mediante interacción por voz (wake word "Oye Akai") y respuestas visuales, operando de manera invisible hasta que es invocado.

## 2. Stack Tecnológico y Arquitectura
*   **Backend:** Python. Encargado de la lógica principal.
*   **Frontend / UI:** HTML/CSS/JS nativo renderizado a través de PyWebView (WebView2).
*   **Motor de Búsqueda:** Búsqueda nativa asíncrona con PowerShell (`CREATE_NO_WINDOW`, rutas prioritarias y early-break; Everything purgado en Spec 016 para ahorrar 20–40 MB de RAM).
*   **Motor de Wake Word y Voz:** **OpenWakeWord** (`models/oye_akai.onnx`, ligero, open-source y 100% local) + **Edge-TTS** (`Catalina -> Dalia`, `xml:lang='es-ES'`).
*   **Inteligencia Artificial (LLM):** Modelos ultra rápidos en la nube (Gemini vía Antigravity CLI `agy.exe` y Groq). Prohibida la ejecución de LLMs locales para preservar la RAM y VRAM. Las API Keys se gestionan en `.env` (ignorado en Git; plantilla `.env.example`).
*   **Persistencia de Datos:** Estado dinámico local desacoplado de Git (`config.json` y memoria en `src/akai_brain/`) inicializado automáticamente mediante `blueprints/` + `src/backend/bootstrap.py`.

## 3. Principios de Desarrollo (Reglas de Oro)
1. **Política Zero-Bloatware**: El consumo de CPU en reposo debe ser ~0%. La huella de memoria y procesos en segundo plano debe ser la mínima indispensable.
2. **Resource Monitor Lock (Candado de Procesos)**: Akai debe suspender sus procesos de escucha e interfaz visual automáticamente si detecta la ejecución de aplicaciones de alta exigencia (ej. Apex Legends, renderizados).
3. **Memoria Espacial (Multi-Display)**: La interfaz visual debe recordar en qué monitor fue cerrada por última vez (guardado en `config.json`) para reaparecer exactamente allí en modo pantalla completa.
4. **La Spec manda (SDD en 3 Niveles):** Ningún código se escribe sin una especificación formal activa en `specs/` (`/sdd-lite` o `/sdd-team`) o un registro atómico en `hotfixes/` (`/hotfix`, ≤ 2 archivos).
5. **Estrategia de Testing:** Harness ligero `tools/qa_baseline.py --all` + pruebas unitarias deterministas con la librería estándar de Python (`unittest`, `0` dependencias externas) sobre módulos de lógica pura + pruebas reales verificando la UI directamente en PyWebView. Quedan prohibidos frameworks externos de testing (como `pytest`) para mantener la simplicidad y la política Zero-Bloatware.

## 4. Sistema de Diseño (UI/UX)
La interfaz generada por PyWebView opera como un ecosistema visual minimalista y audio-reactivo (Dock Compacto + Panel Modular de Configuración + Mini-Widget + Ventana Expandida de Contenido/Consola/Tokens), sin campos de entrada de texto conversacionales (la interacción principal con el asistente es por voz).
*   **Estilo:** **Flat Matte Dark Surface Elevation** (CSS nativo sin frameworks externos; cero tintes borgoña/vino ni tonos salmón/rosados).
*   **Superficies y Fondos:** Capas mate neutras en gris/grafito oscuro con translucidez sutil (`~86–90%`, base `rgba(18, 18, 21, 0.88)`), elevación discreta (`rgba(27, 27, 32, 0.90)`) y ranuras hundidas (`rgba(12, 12, 14, 0.92)`).
*   **Bordes y Elevación:** Bordes *hairline* neutros `1px` (`rgba(255, 255, 255, 0.12)`) con reflejo superior sutil (`inset 0 1px 0 rgba(255, 255, 255, 0.06)`) y sombra mate limpia sin halos cromáticos.
*   **Regla del Rojo Puro:** En reposo (`WAITING`/`STANDBY`), la UI y el Orbe 3D se mantienen 100% monocromáticos (grafito, blanco `#FFFFFF` y platino `#E5E4E2`). El rojo puro saturado (`#D60B0B` / `#E11D2E` / `#9E0808`) se reserva exclusivamente para estados activos (`LISTENING`, `THINKING`, `SPEAKING`, `DEEP_FOCUS`, `FALLBACK`), el Orbe 3D activo y controles interactivos activos. Excepción única aprobada: `#FF7A8A` exclusivamente para severidad media (`warning`) en la pestaña **Tokens**.
*   **Modo Deep Focus (`Neon High`):** Superficie obsidiana mate neutra (`94%`, `rgba(11, 11, 13, 0.94)`), borde *hairline* neutro, riel superior fino en rojo puro (`2px` recortado por `overflow: hidden`) y píldora discreta **`NEON`**, sin halos difusos (`0 0 24px`).
*   **Animaciones GPU Cero-Parpadeo:** Exclusivamente propiedades compuestas en GPU (`transform`, `opacity`) a `60–165 Hz` (`~320–380 ms` con física *spring* sutil y soporte `prefers-reduced-motion: reduce`), respaldadas en PyWebView/Win32 por inicialización única de DWM (`_dwm_initialized_hwnds`), lienzo constante / cambio geométrico atómico invisible y coreografía en 2 tiempos.
*   **Iconografía:** Librería Boxicons y SVG inline limpio.