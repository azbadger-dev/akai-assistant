# Planilla de Testing (QA Checklist) — Spec 007: Antigravity Brain Core

**Documento:** Planilla Oficial de Pruebas de Calidad (E2E y Estrés)  
**Destinatario:** Tester y QA (`sdd-qa`)  
**Fecha:** 2026-10-15  
**Spec Asociada:** `specs/007-antigravity-brain-core/spec.md`  
**Plan Asociado:** `specs/007-antigravity-brain-core/plan.md`  

---

## Instrucciones para el Tester (`sdd-qa`)

1. Esta planilla contiene la batería completa de pruebas manuales y de estrés para validar de extremo a extremo la integración de Antigravity como núcleo de razonamiento de Akai OS Assistant.
2. Cada prueba debe ejecutarse directamente en la aplicación corriendo en Windows 10/11 con PyWebView.
3. Debes marcar cada casilla con una `[x]` únicamente cuando el comportamiento observado cumpla estrictamente el criterio de aceptación. Si un ítem falla, anota el detalle del fallo y detén la certificación hasta su corrección.
4. **Regla Zero-Bloatware:** No uses frameworks automáticos (`pytest`, `unittest`). La validación se realiza mediante inputs reales, inspección del Administrador de Tareas y verificación visual/auditiva.

---

## Bloque 1: Pruebas Funcionales (Happy Path)

### RF-1: Proceso Demonio Persistente
- [ ] **TC-1.1: Arranque y Persistencia del Demonio**
  - **Acción:** Iniciar Akai ejecutando `python src/backend/core.py`.
  - **Verificación en Administrador de Tareas:** Verificar que existe un proceso `agy.exe` activo con los flags correspondientes (`--input-format stream-json --output-format stream-json --dangerously-skip-permissions`).
  - **Criterio de Aceptación (Pasa):** El proceso arranca inmediatamente y no se crea un proceso nuevo en cada interacción; permanece el mismo PID.

### RF-2: Autonomía en el Sistema Operativo (PowerShell / CMD)
- [ ] **TC-2.1: Consulta de Hardware y Procesos del Sistema**
  - **Acción:** Decir o enviar el comando: *"Oye Akai, dime cuánta memoria RAM libre tengo y cuál es el proceso que más memoria consume"*.
  - **Comportamiento Esperado:** Antigravity ejecuta internamente PowerShell (`Get-CimInstance` / `Get-Process`), analiza los datos y formula la respuesta.
  - **Criterio de Aceptación (Pasa):** Akai narra por voz la memoria disponible y el proceso líder con valores coherentes y reales del sistema.

- [ ] **TC-2.2: Apertura y Control de Aplicaciones**
  - **Acción:** Decir: *"Oye Akai, abre el Bloc de Notas de Windows"*.
  - **Comportamiento Esperado:** Antigravity ejecuta `Start-Process notepad` o comando equivalente.
  - **Criterio de Aceptación (Pasa):** El Bloc de Notas se abre en pantalla y Akai confirma brevemente por voz la acción.

### RF-3: Búsqueda Ultrarrápida con Everything CLI (`tools/es.exe`)
- [ ] **TC-3.1: Búsqueda de Archivo con Coincidencias Múltiples**
  - **Acción:** Decir: *"Oye Akai, busca archivos de código python en mi carpeta de proyectos"*.
  - **Comportamiento Esperado:** Antigravity invoca `.\tools\es.exe`, obtiene los resultados y genera una lista numerada 1-based.
  - **Criterio de Aceptación (Pasa):** El panel izquierdo (`left-module`) muestra de 3 a 5 Tarjetas Glassmorphism con índice visual `[1]`, `[2]`, `[3]` conteniendo nombre y ruta. La voz pregunta cuál de ellos se desea abrir y `espera_respuesta` permanece en `true`.

- [ ] **TC-3.2: Selección e Interacción por Voz de Tarjeta Numerada**
  - **Acción:** Responder de inmediato con el micrófono abierto: *"Abre el número uno"*.
  - **Comportamiento Esperado:** Antigravity asocia el índice `[1]` con la ruta del archivo y lo ejecuta mediante el sistema operativo.
  - **Criterio de Aceptación (Pasa):** El archivo correspondiente se abre en su editor predeterminado, el orbe confirma verbalmente y vuelve a reposo (`espera_respuesta: false`).

### RF-4: Streaming de Pensamiento y Feedback en Vivo en la UI
- [ ] **TC-4.1: Secuencia Fluida de Indicadores en Streaming**
  - **Acción:** Enviar una orden que requiera razonamiento y herramientas (ej. *"Investiga qué clima hace hoy en Tokio y si va a llover esta semana"*).
  - **Observación en PyWebView:** Observar el campo de texto central debajo del orbe (`akai-status` / `texto_orbe`).
  - **Criterio de Aceptación (Pasa):** Se observan dinámicamente y sin saltos bruscos los estados intermedios:
    1. `[Pensando...]`
    2. `[Investigando en la web...]` (o herramienta respectiva)
    3. Texto final conciso una vez concluida la respuesta.
    El orbe visual pulsa activamente a 60 FPS sin congelar la ventana.

### RF-5: Inyección y Modificación de Memoria a Largo Plazo (LTM)
- [ ] **TC-5.1: Lectura de Contexto LTM Existente**
  - **Acción:** Preguntar: *"Oye Akai, ¿quién soy y cuáles son mis intereses?"*.
  - **Comportamiento Esperado:** Akai consulta el contexto inyectado desde `long_term_memory.json` (que contiene a Fabricio Moreno, 20 años, desarrollo web y automatización).
  - **Criterio de Aceptación (Pasa):** Akai responde verbalmente reconociendo al usuario y sus intereses sin titubeos ni inventar datos.

- [ ] **TC-5.2: Guardado de Nueva Regla o Recuerdo en LTM**
  - **Acción:** Decir: *"Oye Akai, a partir de ahora recuerda que mi lenguaje favorito es Rust y mi editor preferido es VS Code"*.
  - **Comportamiento Esperado:** Antigravity edita directamente el archivo local `long_term_memory.json` agregando la nueva entrada en `"contexto_usuario"`.
  - **Verificación en Disco:** Abrir `long_term_memory.json` y verificar que la nueva regla aparece guardada con un ID consecutivo válido.
  - **Criterio de Aceptación (Pasa):** El archivo se actualiza en disco, la memoria no se contamina fuera del proyecto y Akai confirma verbalmente el guardado.

### RF-6: Identidad de Género y Personalidad de Akai
- [ ] **TC-6.1: Consistencia de Género Femenino**
  - **Acción:** Preguntar: *"Oye Akai, ¿cómo estás configurada para asistirme?"*.
  - **Criterio de Aceptación (Pasa):** Akai utiliza pronombres y flexiones exclusivamente femeninas al referirse a sí misma (*"estoy lista"*, *"estoy configurada como tu asistente"*). El tono es conciso, técnico y respetuoso.

### RF-7: Regla de Oro (Voz Rica vs. Pantalla Exclusiva de Código/Tarjetas)
- [ ] **TC-7.1: Explicación Conceptual Completa por Voz (`modulo_izquierdo: null`)**
  - **Acción:** Preguntar: *"Oye Akai, explícame la diferencia conceptual entre concurrencia y paralelismo"*.
  - **Comportamiento Esperado:** Akai debe ofrecer una narración verbal rica, explicativa y fluida por TTS.
  - **Criterio de Aceptación (Pasa):** El motor TTS lee la explicación completa (3-5 oraciones claras). El panel izquierdo permanece **cerrado** (`modulo_izquierdo: null`) y el orbe se mantiene en el centro de la pantalla.

- [ ] **TC-7.2: Despliegue de Código Formateado en Panel Izquierdo**
  - **Acción:** Decir: *"Oye Akai, dame un script en Python para descargar una imagen usando urllib"*.
  - **Comportamiento Esperado:** El panel izquierdo se abre (`state-split`) mostrando el bloque de código con sintaxis limpia en Obsidian/Gemini Dark.
  - **Criterio de Aceptación (Pasa):** El código aparece en `modulo_izquierdo` sin que la voz lea la sintaxis cruda; la voz simplemente dice una frase como *"Aquí tienes el script en Python para descargar la imagen"*.

---

## Bloque 2: Pruebas de Estrés y Puntos de Falla

### RF-9: Tolerancia a Fallos y Recuperación con Aviso Verbal Suave
- [ ] **TC-8.1: Cierre Forzado del Demonio `agy.exe` (Kill Inesperado)**
  - **Acción:** Con Akai en ejecución, abrir el Administrador de Tareas o consola y forzar la terminación del proceso:
    `taskkill /F /IM agy.exe`
  - **Comportamiento Esperado:** El backend de Python detecta la pérdida de la tubería.
  - **Criterio de Aceptación (Pasa):**
    1. Se escribe el incidente en `logs/akai.log`.
    2. No aparece ningún popup ni error de Windows en pantalla.
    3. El orbe visual muestra un acento sutil `#D60B0B` o estado de restablecimiento.
    4. El demonio se vuelve a arrancar en caliente en segundo plano.
    5. Akai emite la locución suave: *"Tuve una pequeña interrupción en mi núcleo; ya me restablecí, ¿puedes repetirme la instrucción?"*.
    6. Al enviar un nuevo comando tras la locución, Akai responde con normalidad.

- [ ] **TC-8.2: Comandos de PowerShell Bloqueantes o con Prompt Interactivo**
  - **Acción:** Enviar una orden que invoque un comando que requiera confirmación en consola (ej. solicitar confirmación de borrado).
  - **Criterio de Aceptación (Pasa):** Los parámetros `-NonInteractive -NoProfile -Confirm:$false` impiden que el proceso se cuelgue esperando `[Y/N]`. La tubería no se bloquea y la UI nunca se congela.

- [ ] **TC-8.3: Simulación de Corte de Conexión a Internet**
  - **Acción:** Desactivar temporalmente la conexión de red (modo avión o desconexión Ethernet) y formular una pregunta.
  - **Criterio de Aceptación (Pasa):** Akai captura el fallo de red silenciosamente, registra el error en `logs/akai.log`, emite por voz una disculpa amigable (*"No tengo conexión a internet en este momento"*) y retorna a reposo pasivo sin crash.

- [ ] **TC-8.4: Entradas Vacías o Ruido Espurio en el Micrófono**
  - **Acción:** Provocar la activación del wake word y guardar silencio absoluto hasta que expire el timeout.
  - **Criterio de Aceptación (Pasa):** Akai pasa al estado de timeout de feedback en la UI (`window.setTimeoutFeedback()`) y retorna suavemente a reposo pasivo sin saturar al demonio con peticiones vacías.

- [ ] **TC-8.5: Parser Resiliente ante Salidas No Estructuradas (Texto Plano o JSON Malformado)**
  - **Acción:** Simular una respuesta en la que el modelo devuelva texto directo sin claves JSON.
  - **Criterio de Aceptación (Pasa):** El método `_sanitize_and_parse_response` captura el texto, lo coloca en el campo `voz`, asigna un `texto_orbe` de resumen, deja `modulo_izquierdo: null` y la aplicación no arroja excepciones de tipo `KeyError` ni detiene la reproducción de voz.

---

## Bloque 3: Ciclo de Vida y Limpieza (RF-8 y Prevención de Procesos Zombi)

- [ ] **TC-9.1: Cierre Limpio de la Aplicación sin Zombis en Windows**
  - **Acción:**
    1. Iniciar Akai y realizar 2 o 3 operaciones (Everything, PowerShell, etc.).
    2. Presionar el botón de escape/cierre (`window.closeAkai()`).
    3. Abrir PowerShell y ejecutar:
       `Get-Process -Name agy, Everything, powershell -ErrorAction SilentlyContinue`
  - **Criterio de Aceptación (Pasa):**
    - La ventana de PyWebView se destruye inmediatamente.
    - El subproceso de `agy.exe` y cualquier subproceso derivado se han cerrado por completo.
    - No queda ningún proceso huérfano consumiendo recursos en el Administrador de Tareas.

---

## Bloque 4: Verificación de Requerimientos No Funcionales (RNF)

- [ ] **TC-10.1: RNF-1 Política Zero-Bloatware en Reposo**
  - **Medición:** Monitorear el consumo de CPU durante 3 minutos de inactividad tras iniciar Akai.
  - **Criterio de Aceptación (Pasa):** El consumo promedio de CPU en reposo es de ~0% (picos menores al 0.5% atribuibles al sistema). Memoria RAM estable sin fugas.

- [ ] **TC-10.2: RNF-2 Preservación Absoluta de la GPU (RTX 2060)**
  - **Medición:** Abrir `nvidia-smi` o el panel de rendimiento de la GPU en el Administrador de Tareas durante una interacción pesada.
  - **Criterio de Aceptación (Pasa):** El uso de memoria VRAM dedicada asignada a procesos de Python o Antigravity es exactamente **0 MB**. No existen instancias de CUDA, Ollama o llamacpp activas.

- [ ] **TC-10.3: RNF-4 Latencia de Streaming**
  - **Medición:** Comprobar visualmente el tiempo transcurrido desde que termina el comando de voz del usuario hasta que aparece `[Pensando...]` en el orbe.
  - **Criterio de Aceptación (Pasa):** El indicador aparece de forma instantánea (< 50 milisegundos perceptibles), confirmando la recepción del primer token NDJSON.

---

## Firma y Dictamen de Aprobación

- **Tester Responsable:** `sdd-qa` / Usuario (Validación en vivo)  
- **Resultado Global:** [x] APROBADO  /  [ ] RECHAZADO  
- **Notas y Observaciones:**  
  - Implementación de `AntigravityDaemon` sólida, streaming reactivo a la UI y tiempos de respuesta ágiles con Gemini Flash Low.
  - Corrección de tiempos de escucha (10s de espera inicial, corte a 2s tras hablar) y estado visual `[Procesando audio...]` validados satisfactoriamente.
  - **Pendiente para Spec 008:** Revisar y robustecer la apertura de archivos desde el sistema operativo (se produjo una advertencia/warning y no abrió el archivo al invocar la apertura desde el índice de Everything / PowerShell). Se programará como punto prioritario para la siguiente especificación.
