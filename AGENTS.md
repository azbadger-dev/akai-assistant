# Antigravity Rules & SDD Team Guidelines - Akai OS Assistant
<!-- harness_version: 2.0 -->

## 1. Directivas Principales del Agente
Toda solución de código generada por Antigravity debe adherirse estrictamente a la arquitectura híbrida (Python + PyWebView). Queda terminantemente prohibido sugerir migraciones a frameworks pesados de escritorio (Electron, Tauri) o librerías gráficas de Python complejas (CustomTkinter, PyQt) para la interfaz visual.

## 2. Flujo de Trabajo (Specs, Tasks & Hotfixes)
*   **Nivel 1 — Correcciones Quirúrgicas y Micro-Ajustes (`/hotfix`, ≤ 2 archivos):**
    *   Para bugfixes post-spec, micro-ajustes cosméticos, calibración de constantes/timeouts o ajustes técnicos puntuales (≤ 2 archivos afectados, 0 dependencias nuevas), se utiliza la skill `/hotfix` (0 subagentes).
    *   Cada hotfix se aísla en `hotfixes/HF-NNN-nombre/hotfix.md` como documento atómico que contiene Diagnóstico, Causa Raíz, Tareas y Harness de Auditoría QA.
*   **Nivel 2 — Funcionalidades Acotadas (`/sdd-lite`, 3–6 archivos / 1 subsistema):**
    *   Para especificaciones nuevas acotadas dentro de un único subsistema (ej. paneles modulares, controles puntuales, renderizado local), se utiliza `/sdd-lite`.
    *   Mantiene los 4 documentos formales en `specs/NNN-nombre/` (`spec.md`, `plan.md`, `tasks.md`, `testing-checklist.md`), las validaciones Grill-Me con el usuario y el QA al 100%, orquestando solo 2 subagentes (`sdd-developer` + `sdd-qa`) para ahorrar cuota sin sacrificar determinismo.
*   **Nivel 3 — Funcionalidades Mayores y Multi-Subsistema (`/sdd-team`, > 6 archivos):**
    *   Ninguna funcionalidad mayor se escribe o modifica sin una especificación formal en `specs/NNN-nombre/` (`spec.md`, `plan.md`, `tasks.md`, `testing-checklist.md`), siguiendo el ciclo completo de 5 subagentes con `/sdd-team` (*Model Tiering*: `inherit`/`pro` para Architect/Developer; `flash` para Spec Writer/Reviewer/QA).
*   **Contratos Deterministas en `plan.md` y Revisión de `git diff`:** Todo `plan.md` debe incluir obligatoriamente tres bloques antes de aprobar implementación: **(1)** contrato exacto de entrada/salida de datos, **(2)** modos de fallo y fallbacks cubiertos, y **(3)** pruebas deterministas reproducibles. Antes de autorizar cualquier commit, se inspecciona el `git diff` de la lógica central (anti *vibe coding*).
*   **Historial de Progreso:** Marcar siempre los checkboxes (`[x]`) al finalizar cada tarea.
*   **Ordenamiento del Roadmap (`docs/roadmap.md`):** Toda nueva entrada, hotfix o especificación que se agregue al roadmap DEBE ubicarse estrictamente en orden ascendente de **menor complejidad/impacto a mayor complejidad/impacto**: primero hotfixes quirúrgicos y pulido del sistema principal/interfaz, luego integraciones de alcance medio, y dejando siempre al final las evoluciones arquitectónicas mayores de alto impacto (como Gemini Live Full-Duplex o el ecosistema multiagente AKAI Swarm). Al insertar en medio, renumerar limpiamente las secciones posteriores y sus referencias cruzadas.
*   **Limpieza del Área de Trabajo:** Al finalizar y cerrar cualquier spec, hotfix o sesión de debugging, el agente ESTÁ OBLIGADO a eliminar cualquier archivo temporal creado (ej. scripts de `patch`, mocks temporales, o tests en la raíz). El repositorio debe mantenerse siempre inmaculado.

## 2.5. Gobernanza de Contexto y Política de Lectura Selectiva (Eficiencia de Tokens)
Para evitar el agotamiento innecesario de cuota y preservar el determinismo, todo agente y subagente debe respetar estrictamente esta frontera de lectura:
*   **Core Context Obligatorio (lectura permitida por defecto):**
    1. `AGENTS.md` (reglas base del proyecto).
    2. `MEMORY.md` (contexto recurrente, estado actual e índice resumido de 1 línea por hito, mantenido `<= 10 KB`).
    3. `ENVIRONMENT.md` (preferencias de shell Git Bash, Mutex y cortacircuitos anti-cuelgue).
    4. `docs/constitution.md` (principios innegociables).
*   **On-Demand Only (PROHIBIDO leer automáticamente salvo petición explícita del usuario o rol autorizado):**
    *   `docs/history.md`: archivo histórico técnico detallado. **No leer** salvo que el usuario lo solicite explícitamente o se requiera auditar un bug/decisión puntual antigua.
    *   `docs/roadmap.md`: **no leer** por defecto. Solo lo consulta el Orquestador cuando el usuario pregunta qué sigue o pide editar el roadmap, o `sdd-spec-writer` leyendo **únicamente el rango de líneas de la sección específica** entregado por el Orquestador.
    *   `specs/` cerradas: **no auto-leer** historial pasado. Solo se lee la **spec activa (`specs/NNN-actual/`)** y, como máximo, las **últimas 2 specs** únicamente si hace falta plantilla/referencia o el usuario lo pide.
    *   `hotfixes/`: **no auto-leer** salvo petición explícita del usuario o depuración directa de un fallo en ese mismo módulo.
    *   `USER.md` y `.git-archive-log.md`: archivos privados locales ignorados en `.gitignore` (perfil personal del desarrollador y mapa del historial archivado); **no leer** automáticamente salvo petición explícita o necesidad directa.
*   **Lectura Quirúrgica de Archivos Grandes (`> 400` líneas):** En archivos extensos (ej. `src/backend/core.py`, `src/backend/fast_path_router.py`), localizar primero funciones/símbolos con búsqueda (`Select-String`) o `git diff` y leer únicamente el rango necesario (`StartLine`/`EndLine`).

## 3. Estándares de Código
*   **Python (Backend):** Utilizar funciones asíncronas (`asyncio`) para el manejo del micrófono, red y búsqueda nativa asíncrona con PowerShell (Everything purgado en Spec 016), garantizando que el hilo principal de PyWebView no se bloquee. Implementar tipado estático estricto.
*   **Web (Frontend):** Utilizar CSS nativo y HTML semántico. Queda prohibido el uso de librerías CSS externas o frameworks JS. El JavaScript se limitará a la manipulación del DOM y a la recepción de eventos desde Python.
*   **Comunicación IPC:** Utilizar exclusivamente la API expuesta por `pywebview.api` para el paso de mensajes y estados.
*   **Motor de Audio:** **OpenWakeWord** (`models/oye_akai.onnx`) para la detección de "Oye Akai" con ~0% de CPU en reposo y **Edge-TTS** (`Catalina -> Dalia`, `xml:lang='es-ES'`).
*   **LLM y Secretos:** Gemini (vía Antigravity CLI `agy.exe`) y Groq gestionados mediante API Keys en `.env` (ignorado en Git; plantilla `.env.example`) y preferencias en `config.json`.
*   **Modularidad y Techo Anti-Monolito:**
    *   `src/backend/core.py` actúa únicamente como fachada/pegamento IPC (`AkaiApi`); toda nueva funcionalidad (ej. Onboarding, Multi-Agente) DEBE implementarse en un módulo puro propio (`src/backend/<dominio>.py`, `<= 850` líneas) reutilizando `src/backend/akai_logger.py` para logging silencioso.
    *   Frontend sin bundlers: toda nueva vista o subsistema DEBE separarse en archivos hermanos (`src/frontend/<modulo>.js` + `src/frontend/<modulo>.css`, patrón `markdown_enhancer.js`/`visualizer.js`) sin inflar `app.js`, `styles.css` ni `expanded.*`.
    *   Cumplimiento validado vía `tools/qa_baseline.py --check-modularity` (incluido en `--all`), que aplica techo `850`L a módulos regulares y **Ratchet** estricto a archivos legacy. Ante ampliaciones post-validación `> 300` líneas, auditar `git diff` y registrarlas en un commit separado.

## 4. Tolerancia a Fallos Silenciosa
*   El agente debe implementar un manejo de excepciones que nunca bloquee la pantalla del usuario. Si falla la red con la API del LLM, Edge-TTS o un subproceso nativo no responde, Akai debe registrar el error en `logs/akai.log` y volver a su estado de reposo en el tray icon, o mostrar un indicador sutil `#D60B0B` en la UI. Nunca emitir ventanas de error del sistema operativo.

## 5. Gestión de Memoria Continua en 2 Niveles (`MEMORY.md` + `docs/history.md`)
*   El agente debe actualizar ambos niveles de forma proactiva al concluir hitos significativos (cierre de spec, hotfix relevante o integración clave):
    1. **`MEMORY.md` (≤ 10 KB):** actualizar el bloque de continuidad/siguiente paso y añadir **como máximo 1 línea ultra-resumida** en el índice de hitos (sin párrafos extensos).
    2. **`docs/history.md` (On-Demand Only):** anexar el detalle técnico completo (archivos, métricas QA, decisiones y arquitectura) manteniendo así `MEMORY.md` liviano para futuras sesiones.
*   **Regla de preservación:** Queda prohibido sobrescribir o borrar el contexto base preexistente (hardware, stack tecnológico) o el registro histórico en `docs/history.md`.

## 6. Memoria de Entorno y Preferencias del Desarrollador (ENVIRONMENT.md)
*   **Consulta Obligatoria:** El agente y todos los subagentes DEBEN consultar `ENVIRONMENT.md` antes de sugerir comandos, snippets de consola o scripts para el desarrollador.
*   **Shell Predeterminado del Usuario:** **Git Bash**. Queda terminantemente prohibido sugerir comandos en PowerShell o CMD para las pruebas del usuario, salvo que este lo pida de forma explícita.
*   **Sintaxis y Compatibilidad en Git Bash:** Utilizar siempre rutas relativas POSIX (`./.venv/Scripts/python.exe`), dobles barras para flags nativos de Windows (`taskkill //F //IM pythonw.exe 2>/dev/null || true`) y encadenamiento `;` / `&&`.
*   **Aprendizaje y Persistencia Proactiva y Autónoma:** Si al ejecutar comandos o scripts descubres un error de sintaxis del entorno (MSYS2, Git Bash, flags de Windows) y logras la forma correcta tras iterar, o si el usuario indica una preferencia/corrección, el agente ESTÁ OBLIGADO a actualizar `ENVIRONMENT.md` de inmediato de forma autónoma (sin esperar a que el usuario lo pida) para evitar que el conocimiento se pierda con el truncamiento de contexto.

## 7. Verificación y Testing
*   **Estrategia:** Zero-Bloatware. Ejecutar primero `tools/qa_baseline.py --all` (compilación, privacidad, higiene Git, presupuesto de gobernanza `MEMORY.md`/`AGENTS.md`, recursos y suite `unittest` estándar cuando aplique) y pruebas reales en PyWebView.
*   **Guardrails Deterministas (`.agents/hooks.json`):** El repositorio activa hooks `PreToolUse` que exigen confirmación explícita (`force_ask`) ante `git commit`/`git push` y bloquean comandos prohibidos (`tasklist` en Windows).
*   **Permisos de Testing:** Los agentes (QA o Developer) tienen permiso total para abrir las ventanas, interfaces gráficas y probar el software E2E ("a sus anchas") utilizando herramientas de automatización o inputs simulados. Se debe testear lo visual localmente sin usar mocks ciegos siempre que sea posible.
*   **Pruebas Unitarias Estándar (`unittest`):** Se permite y fomenta el uso exclusivo de la librería estándar de Python (`unittest`, `0` dependencias nuevas) para blindar módulos de lógica pura (ej. `parse_markdown_to_html`, `fast_path_router.py`, `bootstrap.py`, `quota_monitor.py`, `is_standby_command()`). Quedan prohibidos frameworks externos de testing (`pytest` u otros paquetes en `requirements.txt`).

## 8. Límites y Prohibiciones
*   ❌ **Nunca:** Añadir dependencias que aumenten el consumo de recursos de fondo.
*   ❌ **Nunca:** Ejecutar modelos locales que compitan con la RTX 2060.
*   ❌ **Nunca:** Versionar `USER.md` o `.git-archive-log.md` (son locales e ignorados en `.gitignore`).
*   ❌ **Nunca:** Crear commits (`git commit`) de forma autónoma o anticipada. Queda terminantemente prohibido hacer commit sin la confirmación y autorización explícita del usuario tras haber validado él mismo que los cambios funcionan.
*   ❌ **Nunca:** Eliminar o suprimir características, componentes, voces o funcionalidades previamente implementadas por cuenta propia ante un error o fallo. Si detectas un error de código o sintaxis, corrígelo; pero si la solución implica retirar, degradar o alterar una característica existente, DEBES explicar el problema, presentar tus propuestas técnicas y consultar explícitamente al desarrollador para que él decida qué hacer.
*   ✅ **Solo cuando se pida explicitamente:** Leer `USER.md` o `.git-archive-log.md`.
*   ✅ **Siempre:** Lee `docs/constitution.md` y la especificación activa antes de tocar código.
*   ✅ **Siempre:** Guarda configuraciones en un `config.json` y respeta la memoria espacial del usuario en su setup de 3 monitores.
*   ✅ **Siempre (Formato de Commits):** Antes de generar cualquier `git commit`, revisa obligatoriamente el historial del repositorio (`git log -n 15 --oneline`) para validar los nombres/números de especificaciones y hotfixes vigentes (`Spec NNN`, `HF-NNN`) y el estilo de formato usado en el proyecto (Conventional Commits en inglés, ej. `docs(roadmap): ...`, `feat(scope): ...`, `fix(scope): ... (HF-NNN)`), redactando el mensaje en estricta coherencia con ese formato.
