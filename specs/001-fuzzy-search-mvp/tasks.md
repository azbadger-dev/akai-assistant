# Tareas — Spec 001 Fuzzy Search MVP

- [x] **T1. Configuración de dependencias.** Instalar PyWebView, pvporcupine (Picovoice), y dependencias del LLM.
  - Hecho cuando: `pip freeze` muestre los módulos y el proyecto siga ejecutándose sin errores de importación.
- [x] **T2. Puente Base PyWebView.** Configurar `core.py` para abrir `index.html` en pantalla completa sin bordes y exponer una API de Python mínima.
  - Hecho cuando: Al ejecutar el script, se abre una ventana negra que se puede cerrar programáticamente.
- [x] **T3. Interfaz Visual (HTML/CSS/JS).** Construir el esqueleto Glassmorphism con un estado de "reposo" invisible o muy sutil, y un estado de "escucha activa" (animación CSS simple, acentos `#D60B0B`). RF-5, RNF-2.
  - Hecho cuando: Invocando funciones JS desde la consola de DevTools, la UI cambia entre reposo, escuchando y mostrando un texto de resultado.
- [x] **T4. Motor Wake Word.** Implementar `audio_engine.py` con Porcupine corriendo en un hilo asíncrono, que notifique a PyWebView al escuchar "Oye Akai". RF-1, RNF-1.
  - Hecho cuando: Al decir la palabra, la UI pase al estado de "escucha activa" y la CPU se mantenga en ~0% en reposo.
- [x] **T5. Grabación de Comando.** Tras despertar, grabar el audio del usuario por unos segundos o hasta silencio, y transcribirlo a texto (puede ser con una API ligera o librería offline rápida). RF-2.
  - Hecho cuando: El texto que el usuario dijo se imprima en la consola de Python.
- [x] **T6. Cliente LLM.** Enviar la transcripción a la API de Groq/Gemini en `llm_client.py` con un prompt estricto para extraer variables: `{"filename": "...", "path": "...", "ext": "..."}`. RF-3.
  - Hecho cuando: Python imprima el JSON estructurado.
- [x] **T7. Integración Voidtools Everything.** Implementar `search_engine.py` para ejecutar el CLI de Everything (`es.exe`) asíncronamente con los parámetros extraídos. RF-4, RF-6.
  - Hecho cuando: Python devuelva la ruta real absoluta del archivo en el sistema.
- [x] **T8. Confirmación y Cierre de Flujo.** Conectar el resultado final para que la UI lo muestre, Python inicie una breve escucha para confirmar (ej. "sí"), ejecute el archivo con `os.startfile`, y vuelva a estado de reposo. RF-5, RF-8.
  - Hecho cuando: Todo el ciclo (Hablar -> LLM -> Search -> UI -> "Sí" -> Abre archivo -> Reposo) funcione sin tocar el teclado.
