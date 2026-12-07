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
5. **Estrategia de Testing:** Harness ligero `tools/qa_baseline.py --all` + pruebas reales verificando la UI directamente en PyWebView. Sin frameworks de testing automático (como pytest) para mantener la simplicidad y evitar dependencias innecesarias.

## 4. Sistema de Diseño (UI/UX)
La interfaz generada por PyWebView opera como un ecosistema visual minimalista y audio-reactivo (Dock Compacto + Panel Modular de Configuración + Ventana Expandida de Contenido/Consola/Tokens), sin campos de entrada de texto conversacionales (la interacción principal con el asistente es por voz).
*   **Estilo:** Glassmorphism limpio (sin frameworks CSS pesados).
*   **Fondos:** Negro obsidiana.
*   **Tonos Base:** Gris platino para elementos estructurales y blancos.
*   **Acentos:** Rojo (#D60B0B).
*   **Iconografía:** Librería Boxicons.