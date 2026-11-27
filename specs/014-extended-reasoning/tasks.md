# Tareas de Implementación — Spec 014: Modo de Razonamiento Extendido (Extended Reasoning) y Conmutación Cognitiva Dinámica

Este documento contiene el desglose secuencial de tareas atómicas para la implementación de la especificación `spec.md` según el diseño técnico formulado en `plan.md`. Cada tarea debe ejecutarse de forma independiente, verificarse manualmente y marcarse con `[x]` al concluir.

---

## Fase 1: Motor Cognitivo y Conmutación en Caliente (`src/backend/antigravity_daemon.py`)

- [x] **T1. Parametrización Dinámica de Modelo, Esfuerzo y Continuidad en `AntigravityDaemon`.** RF-5, RF-6, RF-7
  - Modificar el constructor de [AntigravityDaemon](../../src/backend/antigravity_daemon.py) para incorporar los atributos `self.current_reasoning_mode = "LOW"`, `self.current_model = "gemini-3.8-flash-low"` y `self.current_effort = "low"`.
  - Actualizar `_start_unlocked()` para recibir los parámetros opcionales `model: str = "gemini-3.8-flash-low"`, `effort: str = "low"` y `use_continue: bool = False`.
  - Cuando `use_continue` sea `True`, inyectar la bandera `--continue` en la lista del comando de `agy.exe`, preservando intacto el identificador de sesión y evitando la re-inyección innecesaria de arranque en frío.
  - Asegurar que bajo ningún concepto se transmitan comandos interactivos (`/model`, `/effort`) a través del pipe `stdin` en modo `stream-json`.
  - Hecho cuando: Una prueba unitaria/manual en consola comprueba que `_start_unlocked(model="gemini-3.8-flash-high", effort="high", use_continue=True)` lanza el proceso con los flags correctos y sin errores de argumentos de Antigravity CLI.

- [x] **T2. Implementación de `switch_reasoning_mode()` con Watchdog y Resiliencia.** RF-6, RF-7, RF-18
  - Implementar en [AntigravityDaemon](../../src/backend/antigravity_daemon.py) el método asíncrono `switch_reasoning_mode(self, target_mode: str) -> bool`.
  - Aplicar validación de idempotencia: si `target_mode.upper() == self.current_reasoning_mode`, retornar inmediatamente `True` sin detener procesos.
  - Adquirir `self.lock`, invocar `await self._stop_unlocked()` (con terminación en cascada `taskkill /F /T` para 0 procesos zombi) y relanzar con `_start_unlocked(model=..., effort=..., use_continue=True)`.
  - Envolver la operación en un watchdog de seguridad con `asyncio.wait_for(..., timeout=5.0)`. Si se agota el tiempo o ocurre una excepción, registrar la advertencia en [logs/akai.log](../../logs/akai.log), recuperar el modelo base Low y retornar `False`.
  - Hecho cuando: Ejecutar un script de prueba que alterne entre `"HIGH"` y `"LOW"` efectúa la conmutación en ~800 ms, registra el cambio en el log y no deja procesos residuales en Windows.

---

## Fase 2: Pre-filtro Léxico y Vía Rápida Track A (`core.py` e `instant_ack.py`)

- [x] **T3. Pre-filtro Léxico Síncrono de Intención (<2 ms) en `src/backend/core.py`.** RF-1, RF-2, RNF-3
  - Implementar en [src/backend/core.py](../../src/backend/core.py) la función `detect_reasoning_intent(texto: str) -> bool`.
  - Compilar expresiones regulares normalizadas (NFKD sin tildes ni mayúsculas) cubriendo: *"razonamiento avanzado"*, *"razonamiento extendido"*, *"pensamiento profundo"*, *"modo razonamiento"*, *"analiza a fondo"*, *"piensa esto muy bien"*, *"razona esto a fondo"*, *"mayor nivel de inteligencia"*, *"máximo nivel de razonamiento"*.
  - Garantizar tiempo de ejecución estricto < 2 milisegundos sin bloqueos de I/O ni llamadas a red.
  - Hecho cuando: Un test local con 20 frases (10 positivas y 10 negativas/casuales) clasifica con 100% de precisión y tiempo promedio medido < 0.5 ms.

- [x] **T4. Acuse Acústico Especializado de Razonamiento en `src/backend/instant_ack.py`.** RF-3, RF-4, RNF-2
  - Incorporar en [src/backend/instant_ack.py](../../src/backend/instant_ack.py) el soporte para acuses de razonamiento avanzado vía prompt especializado (`REASONING_ACK_PROMPT`) y Tool Calling (`activar_razonamiento_avanzado`).
  - Calibrar la longitud de la locución (≤ 16 palabras, ≤ 85 caracteres) para confirmar explícitamente la elevación cognitiva y amortiguar el tiempo de pensamiento profundo (ej: *"Activando razonamiento avanzado, dame unos segundos para pensarlo a fondo y te respondo en breve"*).
  - Incluir frases pre-sintetizadas de contingencia en caso de timeout en Groq (>2.5s) para garantizar 0 ms de fricción acústica.
  - Hecho cuando: Al invocar `generate_ack_text(..., is_reasoning_high=True)`, Groq genera en <500 ms la frase de confirmación de pensamiento profundo y la síntesis con `VOICE_CASCADE` produce el audio Base64 de forma inmediata.

- [x] **T5. Disparo Concurrente de Conmutación y Acuse (Latencia Oculta 0 ms).** RF-7, RNF-2
  - En [src/backend/core.py](../../src/backend/core.py), coordinar la ejecución concurrente en `on_command_detected`:
    - Disparar Track A (locución de Instant Ack de ~2.8s).
    - Disparar en paralelo `daemon.switch_reasoning_mode("HIGH")` (~800 ms).
  - Garantizar que el demonio en modo High concluya su preparación antes o al mismo tiempo que finaliza la locución de acuse, permitiendo que la inferencia profunda comience con 0 ms percibidos por el usuario.
  - Hecho cuando: Al pedir verbalmente *"usa razonamiento avanzado"*, el usuario escucha el acuse sin pausas ni interrupciones mientras en segundo plano el proceso de `agy.exe` conmuta limpiamente a `gemini-3.8-flash-high`.

---

## Fase 3: Sesgo a Base (Bias hacia Low) y Gestión de Turnos Conversacionales

- [x] **T6. Retorno Automático a Low en Tareas de Paso Único (`espera_respuesta: false`).** RF-8, RF-9, RNF-4
  - En [src/backend/core.py](../../src/backend/core.py), dentro de `on_tts_finished(audio_type="final")`:
    - Si `current_reasoning_mode == "HIGH"` y `last_espera_respuesta == False`:
      - Disparar en segundo plano `daemon.switch_reasoning_mode("LOW")` con `--continue`.
      - Remover clase `.dock-deep-focus` en la UI mediante llamada JS.
      - Restablecer `current_reasoning_mode = "LOW"`.
      - Actualizar tooltip de bandeja a estado normal.
  - Hecho cuando: Ante una consulta puntual (ej. *"con razonamiento avanzado explica la arquitectura monolítica"*), Akai responde exhaustivamente y al terminar la voz revierte de inmediato a Low sin que el usuario tenga que intervenir.

- [x] **T7. Reglas Cognitivas para Tareas Multi-Paso en `src/akai_brain/AGENTS.md`.** RF-10, HU-5
  - Editar [src/akai_brain/AGENTS.md](../../src/akai_brain/AGENTS.md) añadiendo la sección directiva de Razonamiento Extendido.
  - Instruir al modelo que cuando opere en High y emita `espera_respuesta: true`, debe incorporar orgánicamente al final de su locución de voz la pregunta:
    *"¿Deseas que continúe el siguiente paso con razonamiento avanzado?"* (o fórmula conversacional equivalente).
  - Preservar rigurosamente el Contrato Estricto de 4 Campos JSON.
  - Hecho cuando: Al formular una petición compleja de varios pasos en High, la respuesta del LLM incluye naturalmente la pregunta de confirmación al final de `voz` y marca `espera_respuesta: true`.

- [x] **T8. Evaluador de Afirmaciones y Procesamiento de Órdenes Compuestas.** RF-11, RF-12
  - Implementar en [src/backend/core.py](../../src/backend/core.py) la función `is_affirmative_confirmation(texto: str) -> Tuple[bool, Optional[str]]`.
  - Reconocer afirmaciones explícitas (*"sí"*, *"claro"*, *"por favor"*, *"continúa"*, *"dale"*, *"adelante"*).
  - Si el usuario incluye una instrucción en la misma frase (ej: *"Sí, ahora analiza la base de datos"*), extraer la orden secundaria y despacharla de inmediato en modo High dentro de esa misma interacción.
  - Hecho cuando: Ante la pregunta de confirmación, decir *"Sí, dale"* mantiene High, y decir *"Sí, revisa el index.js"* ejecuta el análisis de `index.js` directamente en High sin requerir un turno extra.

- [x] **T9. Reversión Inmediata ante Desistimiento, Timeout (10s), Standby o Cierre Manual.** RF-12, RF-18, RF-19
  - En [src/backend/core.py](../../src/backend/core.py):
    - En `on_timeout()`: si `current_reasoning_mode == "HIGH"` o `awaiting_reasoning_confirmation == True`, revertir a Low inmediatamente.
    - Si el usuario responde negativamente (*"no"*, *"déjalo ahí"*), revertir a Low.
    - Si el usuario emite una orden común no afirmativa (*"abre la calculadora"*), revertir a Low y despachar la orden en modo base.
    - En `request_standby()`, `is_standby_command()` y cierre por `✕`: cancelar inferencia activa y forzar la reversión a Low antes de consolidar el reposo.
  - Hecho cuando: Cualquiera de estos eventos revierte limpiamente el demonio a `gemini-3.8-flash-low`, retira `.dock-deep-focus` y previene el consumo innecesario de cuotas.

---

## Fase 4: Sistema de Diseño e Identidad Visual (PyWebView / Three.js / Tray)

- [x] **T10. Estilos CSS `.dock-deep-focus` y Transición Suave (400ms) en UI.** RF-13, RF-14, RF-15
  - En [src/frontend/styles.css](../../src/frontend/styles.css) y [src/frontend/expanded.css](../../src/frontend/expanded.css), definir la clase `.dock-deep-focus`:
    - Fondo negro opaco profundo: `#000000` / `#050505` (sustituyendo la translucidez `.smoked-glass`).
    - Borde carmesí láser de alta definición: `rgba(255, 30, 30, 0.65)`.
    - Resplandor y sombra exterior: `0 0 24px rgba(220, 15, 15, 0.28)`.
    - Transición suave de salida de 400ms (`transition: background 400ms ease, border-color 400ms ease, box-shadow 400ms ease`).
  - Asegurar la sincronización entre `#dock-container`, `#preview-module` y `#expanded-window`.
  - Hecho cuando: Al activarse `.dock-deep-focus`, la interfaz cambia instantáneamente a negro obsidiana y rojo láser; al desactivarse, retorna fluidamente al vidrio translúcido ahumado en 400ms.

- [x] **T11. Adaptación del Visualizador 3D Three.js a Modo Alta Concentración.** RF-14, RF-15, RF-16
  - En [src/frontend/visualizer.js](../../src/frontend/visualizer.js), implementar el método `setDeepFocusMode(enabled: boolean)`.
  - Transicionar los gradientes superior e inferior a rojo neón láser saturado (`colorTop = #FF2020`, `colorBottom = #DD0F0E`).
  - Elevar la ganancia de `UnrealBloomPass` a un resplandor concentrado y nítido (`targetBloom = 0.92`).
  - En modo mini-visualizador (88×88 px), proyectar el pulso de malla en rojo láser con borde reforzado.
  - Hecho cuando: Durante el modo High, la esfera 3D exhibe un brillo carmesí concentrado e intenso sin desviaciones hacia el violeta o azul.

- [x] **T12. Sincronización en Controladores de UI y Tooltip de Bandeja.** RF-14, RF-16, RF-17
  - En [src/frontend/app.js](../../src/frontend/app.js) y [src/frontend/expanded.js](../../src/frontend/expanded.js), crear la función global `window.setDeepFocus(enabled: boolean)`.
  - Configurar el texto del orbe como `[Razonamiento Avanzado]`, con truncamiento defensivo a ≤ 60 caracteres.
  - En [src/backend/tray_manager.py](../../src/backend/tray_manager.py), añadir al `STATUS_MAP` el estado `"REASONING_HIGH"` con el tooltip:
    *"Akai — Razonamiento Avanzado (Pensando a fondo)"*.
  - Hecho cuando: Tanto la interfaz visual como el tooltip del Tray reflejan de forma sincronizada el estado de razonamiento avanzado.

---

## Fase 5: Validación Integral, Casos Límite y Certificación Zero-Bloatware

- [x] **T13. Validación de Casos Límite y Contingencias.** RF-18, RF-19
  - Verificar que invocaciones repetidas de razonamiento avanzado no generen reinicios innecesarios (idempotencia).
  - Verificar que si el usuario corta con `✕` en pleno pensamiento profundo, el subproceso se aborta en <50ms y revierte a Low en reposo.
  - Validar que ante desconexión de red o crash inducido de `agy.exe`, Akai responda con el mensaje de recuperación sin ventanas de error del sistema operativo.
  - Hecho cuando: Todos los escenarios de contingencia operan de forma suave y silenciosa con trazas en `logs/akai.log`.

- [x] **T14. Auditoría de Métricas No Funcionales (Zero-Bloatware).** RNF-1 a RNF-6
  - Medir que en reposo (`STANDBY`) el uso de CPU sea **~0.00%** y la VRAM en la RTX 2060 sea **0 MB**.
  - Medir que el proceso principal no incremente más de 8 MB de RAM durante los reinicios en caliente.
  - Confirmar que la conmutación a High mantiene **0 ms de latencia percibida** gracias al acuse de Track A.
  - Hecho cuando: El Administrador de Tareas y Process Explorer ratifican el 100% de cumplimiento de los límites de hardware de AzDesktop.
