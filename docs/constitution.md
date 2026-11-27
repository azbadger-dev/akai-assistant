# Akai OS Assistant - Project Constitution

Principios innegociables y arquitectura base. Toda spec, plan y tarea debe cumplirlos.

## 1. Identidad del Proyecto
Akai es un asistente virtual a nivel de sistema operativo diseñado para ser ultraligero, rápido y no intrusivo. Su objetivo principal inicial es la búsqueda y ejecución difusa de archivos locales, gestionado mediante interacción por voz (wake word "Oye Akai") y respuestas visuales, operando de manera invisible hasta que es invocado.

## 2. Stack Tecnológico y Arquitectura
*   **Backend:** Python. Encargado de la lógica principal.
*   **Frontend / UI:** HTML/CSS/JS nativo renderizado a través de PyWebView (WebView2).
*   **Motor de Búsqueda:** Voidtools "Everything" (vía Everything SDK/CLI) para acceso instantáneo a la Master File Table (MFT) sin indexación redundante.
*   **Motor de Wake Word:** OpenWakeWord. Ligero, open-source y gratuito, capaz de ejecutar modelos .onnx localmente.
*   **Inteligencia Artificial (LLM):** Modelos ultra rápidos en la nube (ej. Gemini o Groq). Prohibida la ejecución de LLMs locales para preservar la RAM y VRAM. Las API Keys se gestionarán de forma segura en un archivo `.env` o `config.json`.
*   **Persistencia de Datos:** Un archivo `config.json` local (o en AppData) almacenará preferencias (ej. último monitor usado) y el historial de uso ligero.

## 3. Principios de Desarrollo (Reglas de Oro)
1. **Política Zero-Bloatware**: El consumo de CPU en reposo debe ser ~0%. La huella de memoria y procesos en segundo plano debe ser la mínima indispensable.
2. **Resource Monitor Lock (Candado de Procesos)**: Akai debe suspender sus procesos de escucha e interfaz visual automáticamente si detecta la ejecución de aplicaciones de alta exigencia (ej. Apex Legends, renderizados).
3. **Memoria Espacial (Multi-Display)**: La interfaz visual debe recordar en qué monitor fue cerrada por última vez (guardado en `config.json`) para reaparecer exactamente allí en modo pantalla completa.
4. **La Spec manda**: Ningún código se escribe sin que exista una especificación formal activa en la carpeta `specs/`.
5. **Estrategia de Testing**: Pruebas manuales ejecutando el script y verificando la UI directamente en PyWebView. Sin frameworks de testing automático (como pytest) por ahora para mantener la simplicidad y evitar dependencias innecesarias.

## 4. Sistema de Diseño (UI/UX)
La ventana generada por PyWebView operará puramente como un visualizador de respuesta audio-reactivo, sin campos de entrada de texto.
*   **Estilo:** Glassmorphism limpio (sin frameworks CSS pesados).
*   **Fondos:** Negro obsidiana.
*   **Tonos Base:** Gris platino para elementos estructurales y blancos.
*   **Acentos:** Rojo (#D60B0B).
*   **Iconografía:** Librería Boxicons.