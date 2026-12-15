# Planilla de Testing QA — Spec 035: Onboarding Portable, Presets de Consumo y *Fail Gracefully*

**Veredicto QA:** `PASS` (16/16 ítems aprobados: `QA-00` a `QA-15` · `105` tests `unittest` OK · `0` procesos zombi · CPU en reposo tras cierre `0.0%`)  
**Spec:** [spec.md](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger%E2%80%99s%20Kernel%20Automated%20Intelligence)/specs/035-onboarding-presets-fail-gracefully/spec.md)  
**Plan:** [plan.md](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20(Azbadger%E2%80%99s%20Kernel%20Automated%20Intelligence)/specs/035-onboarding-presets-fail-gracefully/plan.md)  
**Regla de Entorno:** Todos los comandos de usuario se ejecutan en **Git Bash** con `./.venv/Scripts/python.exe`. Antes de lanzar pruebas en vivo de `core.py`, matar instancias previas (`taskkill //F //IM pythonw.exe 2>/dev/null || true`).

---

## Paso 1 Obligatorio — Harness Base, Modularidad, Higiene y `unittest`

- [x] **QA-00 (QA Baseline Completo):** Ejecutar en Git Bash:
  ```bash
  ./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs
  ```
  - **PASA** si el comando termina con `VEREDICTO: PASS`, `0` violaciones de privacidad/higiene, `0` dependencias nuevas en `requirements.txt`, `0` advertencias nuevas de modularidad (`core.py <= 5020`L, `antigravity_daemon.py <= 1020`L, `quota_monitor.py <= 850`L, `app.js <= 2220`L, `styles.css <= 1900`L, módulos nuevos `<= 850`L y funciones `<= 120`L), y toda la suite `unittest` aprobada al `100%`.
  - **FALLA** si aparece cualquier advertencia/error de modularidad, fallo en `unittest`, fuga de datos o código de salida `!= 0`.

---

## Paso 2 — Verificación Funcional por Requerimiento (Happy Path)

- [x] **QA-01 (RF-01 Primer Arranque Online con Spec 020):** Con `onboarding_completed: false` en `config.json`, conexión a internet activa y Edge-TTS operativo, arrancar Akai:
  - **PASA** si primero emerge el Dock reproduciendo la locución de bienvenida (Spec 020) y al concluir despliega la ventana independiente del Asistente de Primer Inicio, sin sellar `onboarding_completed` todavía.
  - **FALLA** si el asistente no abre, si se sella `onboarding_completed = true` antes de completar/omitir, o si se abre duplicado.

- [x] **QA-02 (RF-01 Primer Arranque Offline / Sin TTS):** Con `onboarding_completed: false` y sin conexión a internet (o bloqueando salida de red), arrancar Akai:
  - **PASA** si Akai **no** queda atascado en `STANDBY`, **no** muestra Dock en blanco, y abre directamente la ventana visual de Onboarding.
  - **FALLA** si queda esperando TTS/red en silencio o emerge un Dock vacío.

- [x] **QA-03 (RF-02 Bandera CLI `--onboarding` y Reapertura desde `⚙`):** Con `onboarding_completed: true`, ejecutar `./.venv/Scripts/python.exe src/backend/core.py --onboarding` y luego probar el botón *"Asistente inicial"* -> *"Abrir"* en la Página 2 de `⚙`:
  - **PASA** si en ambos casos se despliega la ventana de Onboarding; si se pulsa de nuevo *"Abrir"* mientras ya está abierta, enfoca la ventana existente sin duplicar instancias (CL-07).
  - **FALLA** si ignora `--onboarding`, si falla al abrir desde `⚙`, o si crea dos ventanas simultáneas.

- [x] **QA-04 (RF-03 Estética *Flat Matte Dark* y Liberación de Recursos):** Inspeccionar la ventana de Onboarding abierta y luego cerrarla/completarla:
  - **PASA** si usa superficies grafito/obsidiana mate con bordes *hairline* `1px`, cero tintes borgoña/vino, cero halos difusos, rojo puro `#D60B0B`/`#E11D2E` solo en activos/errores, y al cerrarse destruye el WebView2 liberando recursos (`~0%` CPU en reposo en `Get-Process`).
  - **FALLA** si presenta halos rosados/borgoña, errores COM RCW al destruir o consumo sostenido de CPU tras cerrar.

- [x] **QA-05 (RF-04 Sellado Estricto: `X` vs *"Configurar después"* vs *"Finalizar"*):**
  1. En `onboarding_completed: false`, abrir asistente y cerrar con botón `X` -> revisar `config.json`:
     - **PASA** si `onboarding_completed` sigue `false` y el asistente reaparece en el próximo arranque.
  2. Abrir de nuevo y pulsar *"Configurar después"* -> revisar `config.json`:
     - **PASA** si `onboarding_completed` cambia a `true` y `consumption_preset` queda en `"efficient"` (si no existía preset previo).
  3. Reabrir con `--onboarding` y pulsar *"Finalizar y comenzar"*:
     - **PASA** si `onboarding_completed` es `true` y persiste todas las selecciones confirmadas.
  - **FALLA** si `X` sella `true` o si *"Configurar después"* deja `onboarding_completed` en `false`.

- [x] **QA-06 (RF-05 Parte 1 — Guía y Auditoría en Vivo):** Revisar la Parte 1 del asistente:
  - **PASA** si explica secuencialmente los requisitos (`agy`, login Google, `GROQ_API_KEY` opcional, stack de voz) y muestra el resultado real de auditoría (`Listo` / `Pendiente` / `Opcional`), actualizándose al pulsar *Re-auditar*.
  - **FALLA** si muestra estados estáticos falsos o texto en inglés/técnico confuso.

- [x] **QA-07 (RF-06 Parte 2 — Detección, Login y Verificación `0` Tokens de `agy`):**
  - **PASA** si detecta `agy` en `PATH`, el botón *"Iniciar sesión con Google"* lanza el flujo oficial sin abrir ventana negra CMD (`CREATE_NO_WINDOW`), y *"Verificar conexión"* ejecuta `agy -p "/usage" --output-format json` (`0` tokens consumidos) mostrando el resultado en pantalla sin congelar la UI.
  - **FALLA** si parpadea una consola CMD, si el proceso se cuelga por falta de `stdin=DEVNULL`, o si consume tokens.

- [x] **QA-08 (RF-07 Parte 2 — `GROQ_API_KEY` Opcional y `.env` Atómico):**
  1. Dejar `.env` con comentarios y claves previas (`WAKE_WORD_MODEL_PATH`, `PICOVOICE_ACCESS_KEY`, clave personalizada).
  2. Probar campo vacío -> verificar aviso claro de capacidades limitadas sin bloqueo.
  3. Ingresar clave válida (y probar toggle mostrar/ocultar), validar en vivo y guardar:
     - **PASA** si `.env` actualiza `GROQ_API_KEY` preservando `100%` intactas las demás entradas/comentarios y sin exponer la clave en `logs/akai.log` ni en `config.json`.
  - **FALLA** si borra variables previas de `.env`, bloquea avanzar al omitir Groq o loguea la API key en claro.

- [x] **QA-09 (RF-08 Personalización Opcional Ligera):** En Parte 2, configurar nombre de usuario, desactivar/activar un módulo Fast-Path y elegir 1 chip de app Windows + app personalizada (y validar también omisión total):
  - **PASA** si el nombre se guarda en `src/akai_brain/long_term_memory.json` (`contexto_usuario`) preservando intactos otros recuerdos, `fast_path_config.json` refleja módulos/apps sin borrar rutinas previas, y omitir el bloque conserva defaults seguros.
  - **FALLA** si borra recuerdos LTM o rutinas previas de `fast_path_config.json`.

- [x] **QA-10 (RF-09 & RF-10 Presets de Consumo, Blueprints y Preservación de Memoria):**
  1. Seleccionar `"efficient"` y luego cambiar a `"maximum"` (y viceversa):
     - **PASA** si la UI no muestra etiquetas "Free/Pro", `config.json` guarda `consumption_preset`, `AntigravityDaemon` resuelve `LOW/HIGH` acorde al preset (`hydrogen-low`/`hydrogen-high` vs `hydrogen-high`/`neon-high`), `src/akai_brain/AGENTS.md` y `mcp_config.json` se actualizan (`magichome-lighting` excluido en `"efficient"`, incluido en `"maximum"`), y el hash SHA-256 de `long_term_memory.json` y `last_session_context.json` permanece **idéntico**.
  - **FALLA** si aparece texto "Free"/"Pro", si se pierde cualquier byte de memoria LTM/sesión o si no cambian `AGENTS.md`/`mcp_config.json`.

- [x] **QA-11 (RF-11 Cuota Gratuita sin Bucket de 5h en `quota_monitor.py`):** Simular/inyectar salida `/usage` solo con bucket `gemini-weekly` (sin `gemini-5h`):
  - **PASA** si `quota_monitor.py` retorna `ok=True`, `five_hour=None`, `weekly` poblado, `0` excepciones, `0` logs de error de parseo y `0` falsos avisos de agotamiento.
  - **FALLA** si falla por clave faltante o reporta cuota agotada erróneamente.

- [x] **QA-12 (RF-12 Panel `⚙` Página 2 y Diálogo de Reinicio):** Abrir el Dock -> `⚙` -> navegar a Página 2 (`data-page="1"`):
  - **PASA** si el panel conserva exactamente 3 páginas de máx. 3 filas, Página 2 muestra Fila 1 Auto-pausa, Fila 2 Preset (`Eficiente`/`Máximo`) y Fila 3 *"Asistente inicial"* -> *"Abrir"*; al cambiar preset guarda `config.json` + blueprints (LTM intacta) y despliega confirmación breve con **"Reiniciar ahora"** (reinicia Akai limpiamente) y **"Aplicar después"** (cierra aviso conservando guardado).
  - **FALLA** si se desborda la altura `88px` de página, si no aparece la confirmación de reinicio o si falla **"Reiniciar ahora"**.

---

## Paso 3 — Pruebas de Estrés, Fallos y *Fail Gracefully* (RF-13, RF-14, RF-15)

- [x] **QA-13 (RF-13 & RF-14 Los 6 Escenarios en Onboarding):** Forzar/simular en Onboarding:
  1. `agy` ausente en `PATH` (`AGY_NOT_FOUND`).
  2. Sesión de Google no autenticada / expirada (`GOOGLE_AUTH_REQUIRED`).
  3. `GROQ_API_KEY` inválida `401` (`GROQ_KEY_INVALID`) y vacía (`GROQ_KEY_MISSING`).
  4. Sin internet (`NETWORK_OFFLINE`).
  5. Cuota `429` / `RESOURCE_EXHAUSTED` (`QUOTA_EXHAUSTED`).
  6. Modelo no permitido (`MODEL_NOT_ALLOWED`).
  - **PASA** si todos muestran tarjeta accionable en español (causa + pasos + botones *Reintentar*/*Ver guía*/*Iniciar sesión*) con **`0` tracebacks** en UI y la ventana permanece operativa.
  - **FALLA** si aparece cualquier traceback Python, alerta nativa del SO o bloqueo de la UI.

- [x] **QA-14 (RF-15 Runtime Diario y Fallback Automático `Neon -> Hydrogen`):**
  1. Simular rechazo de `gemini-4-neon-high` (`MODEL_NOT_ALLOWED`) en una petición `HIGH`:
     - **PASA** si registra el detalle en `logs/akai.log`, conmuta automáticamente a `Hydrogen` (`LOW`), responde la petición sin interrumpir al usuario y notifica brevemente la degradación segura.
  2. Simular fallo de red / sesión expirada / `429` en runtime:
     - **PASA** si muestra mensaje limpio en español en el Dock / módulo izquierdo (`0` popups del SO, `0` tracebacks) y registra el detalle completo en `logs/akai.log`.
  - **FALLA** si falla silenciosamente dejando al usuario sin feedback, si muestra traceback o si lanza popup de error Windows.

- [x] **QA-15 (Higiene Post-Testing y Cero Procesos Zombi):**
  - Verificar con `Get-Process` en entorno interno (o cerrar Akai desde Tray) que no quedan procesos `python`/`pythonw`/`agy` huérfanos tras cerrar Onboarding o reiniciar desde `⚙`, y confirmar que no quedaron archivos temporales en la raíz ni en `scratch/`.
  - **PASA** si `git status` muestra únicamente los archivos previstos de Spec 035 y `0` procesos zombi activos.
  - **FALLA** si quedan scripts de prueba temporales o procesos colgados.
