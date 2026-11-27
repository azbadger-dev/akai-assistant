# Spec 001 — Fuzzy Search MVP

Estado: aprobada

## Contexto y objetivo
Akai debe ser capaz de escuchar comandos de voz imprecisos, interpretar la intención del usuario usando un LLM en la nube, y realizar búsquedas de archivos casi instantáneas en los discos locales a través del motor Everything, sin consumir recursos en reposo.

## Usuarios
- Usuario principal del sistema operativo (Admin).

## Historias de usuario
- HU-1. Como usuario, quiero decir "Oye Akai, busca el archivo X" para que el sistema encuentre el archivo rápidamente sin que yo tenga que teclear o navegar por carpetas.
- HU-2. Como usuario, quiero poder confirmar la ejecución de un archivo encontrado mediante la voz para mantener la experiencia 100% manos libres.

## Definiciones
- **Everything SDK/CLI**: Herramienta de Voidtools que lee la MFT (Master File Table) de Windows para indexación en cero segundos.
- **Wake Word**: "Oye Akai", procesado por Picovoice Porcupine con consumo ~0% CPU.
- **Fuzzy Search**: Búsqueda difusa o imprecisa, el usuario no necesita decir el nombre o ruta exacta. El LLM se encarga de estructurar el query de búsqueda de Everything.

## Requisitos funcionales
- RF-1: CUANDO el usuario dice la wake word "Oye Akai", EL SISTEMA activa la interfaz visual de escucha (PyWebView renderizado en pantalla completa).
- RF-2: MIENTRAS la interfaz visual está activa, EL SISTEMA captura el comando de voz del usuario a través del micrófono.
- RF-3: CUANDO se recibe un comando, EL SISTEMA lo envía al LLM en la nube para extraer los parámetros de búsqueda (nombre, posible ruta, extensión).
- RF-4: CUANDO el LLM devuelve los parámetros, EL SISTEMA ejecuta una consulta a Everything y obtiene la ruta exacta del archivo.
- RF-5: CUANDO se encuentra el archivo, EL SISTEMA lo muestra en la UI (ruta y nombre) y espera una confirmación verbal del usuario (ej. "sí", "ábrelo", "ejecutar").
- RF-6: SI Everything devuelve múltiples resultados o falsos positivos, ENTONCES EL SISTEMA filtra basándose en los parámetros del LLM o pide confirmación por voz para el primero.
- RF-7: SI ocurre un error de red (LLM no disponible) o Everything no responde, ENTONCES EL SISTEMA oculta la UI silenciosamente y registra el error en consola, sin mostrar pop-ups del SO.
- RF-8: CUANDO el usuario da la confirmación verbal afirmativa, EL SISTEMA ejecuta (abre) el archivo usando su aplicación predeterminada de Windows y vuelve al estado invisible.

## Requisitos no funcionales
- RNF-1 (Zero-Bloatware): El consumo de CPU del proceso en segundo plano esperando la wake word debe ser ~0%.
- RNF-2: La UI debe usar Glassmorphism (HTML/CSS/JS nativo) con fondo negro obsidiana, grises platino y acento `#D60B0B`.
- RNF-3: No bloquear el hilo principal de PyWebView; todas las llamadas a red y al SDK de Everything deben ser asíncronas (`asyncio`).

## Casos límite
- El LLM malinterpreta el nombre del archivo (búsqueda demasiado genérica).
- Voidtools Everything no está instalado o el servicio no está corriendo.
- El usuario cancela la búsqueda dejando de hablar o diciendo "cancela".
- El usuario deniega verbalmente la apertura del archivo encontrado.

## Fuera de alcance
- Resource Monitor Lock (no se suspenderá Akai por Apex Legends en este MVP, es meta futura).
- Memoria espacial (no se guardará/restaurará en qué monitor específico se abrió, usará el principal por defecto).

## Criterios de finalización
- El usuario puede decir "Oye Akai, busca el archivo de reporte", el archivo correcto se resalta en la pantalla, el usuario confirma con voz y el archivo se abre de forma 100% *manos libres*.
- El consumo de RAM y CPU en reposo cumple las métricas aceptables.
