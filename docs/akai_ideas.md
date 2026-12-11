# Akai — Ideas y Propuestas Futuras (`akai_ideas.md`)

> **Autoría y propósito:** Este archivo es redactado directamente por **Akai** (la asistente) durante sus conversaciones con Fabricio para registrar ideas, mejoras y propuestas a futuro apenas surjan.  
> **Nota para el agente de desarrollo:** Las entradas aquí registradas son borradores conceptuales escritos por Akai, no especificaciones definitivas. Cuando Fabricio te pida procesarlas, tradúcelas al formato técnico oficial del proyecto, intégralas en `docs/roadmap.md` (respetando el orden ascendente de complejidad/impacto definido en `AGENTS.md`) o en una Spec/Hotfix, y actualiza su estado aquí.

---

## Formato de Registro
Cada nueva idea agregada por Akai seguirá esta estructura ligera:

- **Fecha:** `YYYY-MM-DD`
- **Estado:** `Pendiente de revisión` | `Migrada a Roadmap` | `Descartada`
- **Resumen / Idea:** Descripción clara de lo conversado con Fabricio.
- **Valor / Objetivo:** Qué problema resuelve o qué capacidad aporta a Akai.
- **Notas técnicas iniciales (opcional):** Pistas de arquitectura, restricciones de `constitution.md` o posibles puntos de integración.

---

## Ideas Pendientes

### 1. Menú de Primer Inicio (Onboarding) para Versión Portable
- **Fecha:** `2026-12-08`
- **Estado:** `Migrada a Roadmap` (`docs/roadmap.md` — Sección 13, fusionada con Idea #8)
- **Resumen / Idea:** Cuando A.K.A.I. evolucione hacia una versión portable/distribuible, implementar un flujo guiado de primer arranque (First-Run Onboarding) con la misma identidad visual e interfaz gráfica actual del dock/orbe. Después de que Akai se presente por primera vez explicando quién es, debe desplegarse un menú dividido en dos partes:
  1. **Parte 1 — Requisitos y Guía Inicial:** Sección informativa que le explique al usuario de forma clara qué cuentas, credenciales y configuraciones necesita tener listas para que el programa funcione.
  2. **Parte 2 — Formulario de Configuración e Inicio de Sesión:** Formulario limpio donde el usuario pueda ingresar todas sus credenciales y enlazar sus cuentas sin tocar archivos de texto ni consola. Debe incluir:
     - **Inicio de sesión en Antigravity:** Idealmente con un botón de acceso rápido mediante Google (siguiendo el flujo habitual de autenticación de Antigravity) para dejar operativo el cerebro principal y sus modos de razonamiento (ej. motores base/avanzados o modelos configurados).
     - **API Key de Groq** (y cualquier otra API key requerida por el stack de voz/STT/TTS o servicios externos).
     - **Configuración básica restante:** Campos o validaciones mínimas necesarias para que Akai quede completamente operativa tras completar el asistente.
- **Valor / Objetivo:** Eliminar la barrera técnica de configuración manual (`.env`, scripts o terminal) cuando A.K.A.I. se distribuya como aplicación portable para cualquier usuario final, ofreciendo una experiencia de bienvenida cohesiva y estética desde el segundo cero.
- **Notas técnicas iniciales (opcional):**
  - El agente de desarrollo deberá auditar qué variables de entorno, tokens OAuth/CLI (Antigravity/Google) y API keys reales necesita el backend en ese momento para no omitir ningún campo en la Parte 1 ni en el formulario de la Parte 2.
  - Mantener consistencia estética estricta con la UI existente (tema oscuro/monocromo, acentos rojo carmesí y paneles Glassmorphism).
  - Contemplar validación de conectividad/credenciales antes de finalizar el onboarding y guardado seguro local de la configuración.

### 2. Framework Multi-Agente Estandarizado y Selector de Motor en Configuración
- **Fecha:** `2026-12-08`
- **Estado:** `Migrada a Roadmap` (`docs/roadmap.md` — Sección 14, evolucionando la antigua 13.5)
- **Resumen / Idea:** Evolucionar a A.K.A.I. para que funcione como un framework estandarizado e independiente del proveedor de agente que corre por debajo, manteniendo siempre su identidad, interfaz de orbe/dock, voz y capacidades de asistencia proactiva en la computadora. Conforme el proyecto sume compatibilidad con distintos motores/agentes además de Antigravity/Gemini (por ejemplo, **Claude Code**, **Codex**, u otros agentes futuros), incorporar un menú de selección de agente (tanto en el onboarding como en configuración):
  1. **Selector de Agente / Motor:** El usuario elige con qué agente desea que opere Akai (Antigravity, Claude Code, Codex, etc.).
  2. **Formulario Dinámico de Credenciales y Parámetros:** Al elegir una opción, se muestran los campos específicos necesarios para ese agente (autenticación, API keys, rutas de CLI o parámetros propios).
  3. **Capa de Adaptación Interna al Guardar:** Al presionar Guardar, un proceso interno normaliza la configuración ingresada y la adapta al entorno interno de Akai (protocolo de invocación, variables, contexto, contrato de salida y capacidades de sistema) para que Akai continúe operando de forma transparente sobre el agente seleccionado.
- **Valor / Objetivo:** Evitar el acoplamiento estricto a un único agente o proveedor, permitiendo que Fabricio (y futuros usuarios de la versión portable) cambien o combinen motores de IA según su preferencia o disponibilidad sin perder la experiencia, interfaz ni herramientas de Akai como asistente permanente del escritorio.
- **Notas técnicas iniciales (opcional):**
  - Complementa directamente la idea **#1 (Menú de Primer Inicio / Onboarding)** al extender el formulario de configuración hacia una arquitectura modular basada en adaptadores/drivers por agente.
  - Requiere definir una interfaz común (contrato estandarizado de entrada/salida, manejo de memoria LTM, reglas del sistema y formato de respuesta de Akai) que cada adaptador de agente (Antigravity, Claude Code, Codex, etc.) implemente por detrás.

### 3. Habilitar `unittest` Estándar en `constitution.md` y `AGENTS.md` para Blindaje Determinista (Zero-Bloatware)
- **Fecha:** `2026-12-08`
- **Estado:** `Migrada a Roadmap` (Gobernanza aplicada en `docs/constitution.md` §3.5 y `AGENTS.md` §7; implementación de suite base en `docs/roadmap.md` — Sección 11)
- **Resumen / Idea:** Actualizar `docs/constitution.md` (§3.5) y `AGENTS.md` (§7) para levantar la prohibición sobre `unittest` (manteniendo prohibidos frameworks externos como `pytest`), permitiendo escribir pruebas unitarias deterministas con la librería estándar de Python (`unittest`) sobre módulos de lógica pura e integrarlos en `tools/qa_baseline.py --all`.
- **Valor / Objetivo:** Evitar regresiones silenciosas cuando los agentes de desarrollo modifican subsistemas existentes, elevando el determinismo y la confianza en cada cambio sin añadir una sola dependencia externa ni peso en runtime (`0` bloatware).
- **Notas técnicas iniciales (opcional):**
  - Mantener las pruebas reales en PyWebView para UI/E2E, pero respaldar con `unittest` la lógica pura y crítica: parser Markdown/GFM (`parse_markdown_to_html`), `src/backend/fast_path_router.py`, `src/backend/bootstrap.py`, `src/backend/quota_monitor.py` y filtros como `is_standby_command()`.
  - `unittest` viene incluido en Python estándar (`0` entradas nuevas en `requirements.txt`, `0 MB` extra en `.venv`).

### 4. Saneamiento del `roadmap.md`: Depuración de Secciones Históricas Obsoletas (17, 18 y 20)
- **Fecha:** `2026-12-08`
- **Estado:** `Migrada a Roadmap` (Aplicada en `docs/roadmap.md`: antiguas 17, 18 y 20 depuradas; controles de brillo/Wi-Fi/Bluetooth rescatados en Sección 21)
- **Resumen / Idea:** Auditar y limpiar las secciones **17** (*Migración a Arquitectura de Plugins y Function Calling*), **18** (*El Sistema Operativo como API / Powershell Bridge*) y **20** (*Integración "Context-Aware" Visual Profunda*) de `docs/roadmap.md`, ya que corresponden a borradores tempranos que quedaron superados o resueltos por la arquitectura actual (`skills/`, servidor MCP `magichome-lighting`, PowerShell Golden Commands y lectura multimodal con `akai-screen-view`).
- **Valor / Objetivo:** Mantener `docs/roadmap.md` como un backlog vivo, coherente y libre de ruido histórico contradictorio cuando el agente de desarrollo o Fabricio lo consulten.
- **Notas técnicas iniciales (opcional):**
  - Verificar en `docs/history.md` y `src/akai_brain/` si queda algún micro-requisito vigente de la sección 18 (como toggles puntuales de sistema tipo brillo/Wi-Fi/Bluetooth) para reubicarlo en `19` o como skill acotada antes de archivar/eliminar 17, 18 y 20.

### 5. Contratos Explícitos y Regla de Validación Determinista en el Flujo SDD (`plan.md` y Revisión de `git diff`)
- **Fecha:** `2026-12-08`
- **Estado:** `Migrada a Roadmap` (Aplicada en `AGENTS.md` §2, `.agents/agents/sdd-architect.md`, `.agents/skills/sdd/SKILL.md` y `.agents/skills/sdd-lite/SKILL.md`)
- **Resumen / Idea:** Reforzar el flujo SDD en `AGENTS.md` / plantillas de `specs/` para exigir que todo `plan.md` incluya de forma obligatoria tres bloques antes de aprobar implementación: **(1)** contrato exacto de entrada/salida de datos, **(2)** modos de fallo y fallbacks cubiertos, y **(3)** pruebas deterministas reproducibles. Complementarlo con una práctica de revisión técnica donde Fabricio inspeccione el `git diff` de la lógica central antes de autorizar commits bloqueados por `.agents/hooks.json`.
- **Valor / Objetivo:** Maximizar el determinismo del desarrollo asistido por agentes y asegurar dominio real del código crítico sin caer en validación puramente "a ciegas" (anti vibe coding).
- **Notas técnicas iniciales (opcional):**
  - No requiere cambios de runtime en Akai; es una mejora de gobernanza SDD en `AGENTS.md` y en los prompts/plantillas de `sdd-plan` / `sdd-architect`.

### 6. Estrategia Incremental Pragmática para Voz Full-Duplex (Sección 11) y AKAI Swarm (Sección 12)
- **Fecha:** `2026-12-08`
- **Estado:** `Migrada a Roadmap` (`docs/roadmap.md` — Secciones 15.3 y 16.5, marcada como horizonte muy a futuro / post-portabilidad)
- **Resumen / Idea:** Establecer dos guardrails de ejecución antes de abordar los hitos mayores del roadmap:
  1. **Voz Full-Duplex (Sección 11):** Priorizar primero las **Fases A** (*barge-in* / interrupción local) y **B** (*streaming* TTS por oraciones) sobre el pipeline actual antes de evaluar la **Fase C** (Gemini Live WebSocket), evitando comprometer la compatibilidad con el contrato JSON de 4 campos, Fast-Path y MCP.
  2. **AKAI Swarm (Sección 12):** Validar primero **un único agente de dominio** (ej. **Aoi**) completando un flujo real de principio a fin con telemetría de tokens y aislamiento de workspace antes de construir el enjambre completo de 5 agentes y el dashboard 3D.
- **Valor / Objetivo:** Reducir drásticamente el riesgo de sobre-ingeniería, proteger la cuota de Antigravity/Google One y obtener mejoras tangibles de latencia y autonomía de forma escalonada y medible.
- **Notas técnicas iniciales (opcional):**
  - Alinear estas notas directamente dentro de las secciones 11 y 12 de `docs/roadmap.md` cuando se revisen junto al agente de desarrollo.

### 7. Bloques de Código con Botón Funcional de Copiado Rápido (Estilo Gemini Web) junto a LaTeX y Markdown Enriquecido
- **Fecha:** `2026-12-08`
- **Estado:** `Migrada a Roadmap` (`docs/roadmap.md` — Sección 10.1 / Spec 030)
- **Resumen / Idea:** Actualmente, en el módulo izquierdo (`modulo_izquierdo` / `#preview-module`), los bloques de código se renderizan únicamente como separaciones visuales sin ninguna interactividad ni botón real de copiado rápido (a diferencia de los cuadros de código en la interfaz web de Gemini, que incluyen cabecera de lenguaje, botón de copiar funcional y lógica detrás). Integrar esta funcionalidad dentro de la misma especificación futura que implemente el soporte de **LaTeX offline (`KaTeX`)** y **Markdown enriquecido** (actualmente pendiente en la Sección 10.1 / Spec 030 del roadmap).
- **Valor / Objetivo:** Permitir a Fabricio copiar fragmentos de código, comandos o salidas técnicas en un solo clic directamente desde el módulo izquierdo y la ventana expandida, logrando una experiencia visual y práctica equivalente a Gemini Web sin depender de selección manual con el mouse.
- **Notas técnicas iniciales (opcional):**
  - Requiere lógica real de frontend + puente de portapapeles (ej. cabecera con nombre del lenguaje detectado, botón de copiar con feedback temporal `"Copiado"` y copiado seguro hacia el portapapeles vía `navigator.clipboard` o helper Win32 `CF_UNICODETEXT` en `pywebview.api`, reutilizando el patrón ya validado en la consola de `expanded_window`).
  - Asegurar renderizado consistente tanto en `#preview-content` (módulo izquierdo compacto) como en `expanded_window` manteniendo la estética *Flat Matte Dark*.

### 8. Onboarding Portable con Guía de Antigravity, Presets de Consumo ("Ahorro de Tokens" vs. "Inteligencia Máxima") y Fallo Elegante (*Fail Gracefully*)
- **Fecha:** `2026-12-08`
- **Estado:** `Migrada a Roadmap` (`docs/roadmap.md` — Sección 13, fusionada con Idea #1)
- **Resumen / Idea:** Extender el **Menú de Primer Inicio (Onboarding)** (Idea #1) para que cualquier usuario —incluso con una cuenta gratuita de Google Antigravity— pueda instalar, validar y usar A.K.A.I. sin fricción ni errores crudos, incorporando tres pilares:
  1. **Guía de Prerrequisitos y Sincronización Guiada:** Sumar al menú de onboarding una sección paso a paso con todo lo que el usuario debe descargar y dejar listo primero (instalación de Google Antigravity CLI `agy`, inicio de sesión con su cuenta de Google y dependencias base). Una vez listo Antigravity, el onboarding solicita únicamente los datos necesarios para sincronizar Akai con esa cuenta y entorno ya configurados.
  2. **Manejo Elegante de Errores (*Fail Gracefully*):** Envolver todo el proceso de detección, sincronización y validación en bloques `try/except` bien tipificados que nunca colapsen la UI ni muestren tracebacks técnicos. En caso de fallo, el menú debe indicar visualmente y de forma clara **exactamente qué falló y cómo solucionarlo** (ej. `agy` CLI no encontrado en `PATH`, sesión de Google no autenticada o expirada, API key inválida, sin conexión, cuota agotada o modelo no permitido por la cuenta).
  3. **Selector de Preset de Rendimiento/Consumo en la Instalación Inicial (con Blueprints Recortados):** En lugar de etiquetarlo como "Plan Free vs. Plan Pro", presentar dos perfiles orientados al objetivo del usuario (nombres sugeridos a refinar):
     - **Modo Ahorro de Tokens / Eficiente** (ideal para cuentas gratuitas de Antigravity o usuarios que quieren maximizar su cuota): configura el modo base en **Gemini 4 Hydrogen (esfuerzo bajo)** y el análisis profundo en **Gemini 4 Hydrogen (esfuerzo alto)** —evitando dependencia de Neon— y materializa el entorno inicial desde **blueprints recortados y livianos** (ej. `AGENTS.md` compacto sin secciones inactivas, MCPs opcionales como `magichome-lighting` desactivados por defecto para ahorrar decenas de definiciones de herramientas por turno, contexto mínimo de arranque).
     - **Modo Inteligencia Máxima / Extendido** (ideal para cuentas Google AI Pro/Ultra que buscan el máximo poder analítico): utiliza la configuración completa actual (**Gemini 4 Hydrogen esfuerzo alto** en base + **Gemini 4 Neon esfuerzo alto** en razonamiento avanzado) junto al stack completo de contexto y capacidades.
- **Valor / Objetivo:** Hacer que A.K.A.I. sea genuinamente portable y utilizable por personas sin suscripción paga de Antigravity sin quemar su cuota semanal en pocos turnos, ofreciendo una experiencia profesional, transparente ante errores y escalable según el perfil de cada usuario.
- **Notas técnicas iniciales (opcional):**
  - Complementa directamente la **Idea #1 (Onboarding)** y el sistema de auto-bootstrap de `src/backend/bootstrap.py` (Spec 020), añadiendo variantes de blueprints por perfil (ej. `blueprints/eco/` vs. `blueprints/full/` o renderizado condicional al completar el onboarding).
  - En `src/backend/antigravity_daemon.py`, parametrizar `REASONING_PROFILES` desde `config.json` (ej. perfil `token_saver` -> `LOW: hydrogen-low`, `HIGH: hydrogen-high` vs. `max_intelligence` -> `LOW: hydrogen-high`, `HIGH: neon-high`).
  - Adaptar `src/backend/quota_monitor.py` para manejar cuentas gratuitas (cuota con reinicio semanal sin bucket de 5h) sin falsos avisos ni errores de parseo.

### 9. Fast-Path Router Modular y Configurable por el Usuario (Deshardcodeo de Alias, Apps y Acciones Rápidas)
- **Fecha:** `2026-12-08`
- **Estado:** `Migrada a Roadmap` (`docs/roadmap.md` — Sección 12.1)
- **Resumen / Idea:** Actualmente `src/backend/fast_path_router.py` es un híbrido: aunque indexa dinámicamente los accesos directos del Menú Inicio (`StartMenuAppIndexer`) y lee dispositivos/escenas de luces desde JSON, mantiene **hardcodeados en código Python** los diccionarios de alias/homófonos (`HOMOPHONES_DICT` como `"navegador" -> Chrome`, `"terminal" -> Warp`, `"musica" -> Spotify`, `"samsung notes"`), las frases de voz (`APP_VOICE_PHRASES`), las rutas de respaldo por app, las regex de objetivos de iluminación (`monitor`/`barra`, `cama`/`cabecera`) y la lista fija de módulos activos (apps, hora/fecha, clima, telemetría, luces, apagado). La propuesta es deshardcodear esta capa para volverla **variable y controlada por el usuario**:
  1. **Configuración Externa Editable (`fast_path_config.json` + blueprint):** Sacar a un archivo JSON (y exponer en el menú de Onboarding / Configuración) los toggles de qué módulos rápidos desea activar el usuario (apps, hora/fecha, clima, telemetría, domótica, control multimedia/sistema) y sus mapeos personalizados (qué navegador, terminal, reproductor o apps frecuentes corresponden a sus alias/comandos rápidos).
  2. **Extensibilidad Dinámica por Voz / Contexto:** Permitir que Akai (vía una herramienta o skill dedicada, equivalente a `akai-ltm-memory`) pueda agregar, editar o desactivar atajos y alias del Fast-Path cuando el usuario se lo pida verbalmente, recargando en caliente sin reiniciar la aplicación ni tocar código Python.
- **Valor / Objetivo:** Eliminar supuestos personales de Fabricio (como Warp, Chrome, Samsung Notes o focos específicos de monitor/cama) para que la versión portable se adapte a cualquier PC y permita a usuarios en **Modo Ahorro de Tokens** resolver la mayor cantidad posible de tareas cotidianas en `< 150 ms` y **0 tokens**.
- **Notas técnicas iniciales (opcional):**
  - Mantener `StartMenuAppIndexer` (descubrimiento automático del Menú Inicio) como base universal, pero cargar `HOMOPHONES_DICT`, `APP_DISPLAY_NAMES`, `APP_VOICE_PHRASES`, aliases de objetivos domóticos y flags `enabled_modules` desde `fast_path_config.json` con `reload_if_changed()` (mismo patrón ya usado por `SceneManager` y `DeviceManager`).
  - Integrar la selección inicial de módulos/apps favoritas como un paso opcional ligero dentro del Onboarding (Idea #1 / Idea #8) o en el panel de Configuración.
  - Respetar el límite de latencia `< 5 ms` de CPU en clasificación cacheando en RAM la configuración y recompilando regex solo cuando cambia el `mtime` del JSON.

### 10. Motor de Rutinas Dinámicas, Auto-Registro de Apps y Pre-Síntesis de Audio bajo Harness Determinista
- **Fecha:** `2026-12-08`
- **Estado:** `Migrada a Roadmap` (`docs/roadmap.md` — Sección 12.2)
- **Resumen / Idea:** Evolucionar la **Idea #9** para que el usuario pueda pedirle a Akai por voz nuevas automatizaciones locales repetitivas (ej. *"crea una rutina 'entorno de trabajo' que abra VS Code, Chrome y estos 2 archivos"*) o el registro de aplicaciones nuevas que aún no estén en el Fast-Path, siguiendo un flujo **100% controlado por Harness y libre de código autogenerado**:
  1. **Motor de Rutinas (Secuencias Multi-Paso en `0 tokens`):** Permitir registrar macros declarativas asociadas a un comando disparador que ejecuten en secuencia segura una lista acotada de acciones permitidas (aplicaciones, archivos/carpetas locales, URLs o escenas de luces) en `< 150 ms` sin pasar por el LLM en ejecuciones futuras.
  2. **Auto-Descubrimiento y Registro Determinista de Apps:** Cuando el usuario mencione una app no registrada, Akai la busca en el sistema (`StartMenuAppIndexer`, rutas estándar o registro de Windows) y la incorpora con su ruta resuelta, alias fonéticos y frase de confirmación mediante una **Skill oficial dedicada** (ej. `akai-fastpath-manager` con script CLI único, análogo a `akai-ltm-memory`), nunca editando JSONs a mano ni creando scripts ad-hoc.
  3. **Pre-Cacheo Automático de Audio de Respuesta (Zero-Latency TTS):** Al registrar una nueva app o rutina, el harness invoca automáticamente el sintetizador (`edge_tts` con voz oficial `es-CL-CatalinaNeural`, reutilizando el patrón de `src/backend/cached_acks.py`) para pre-generar y guardar el MP3 de confirmación (ej. *"Abriendo tu entorno de trabajo."*), de modo que la ejecución futura no requiera LLM ni síntesis TTS en vivo (con fallback seguro al flujo TTS normal si falla la red durante el registro).
  4. **Harness de Seguridad y Consistencia (*Data-Driven, No Code-Gen*):** El código Python de `fast_path_router.py` permanece fijo, versionado y validado por pruebas unitarias; lo único que varía entre usuarios son archivos JSON declarativos validados por un **schema estricto** (escritura atómica, backup `.bak`, detección de colisiones de alias/triggers, prohibición de comandos arbitrarios de shell y límite de acciones por rutina).
- **Valor / Objetivo:** Combinar la personalización total del usuario (rutinas diarias, apps propias y respuestas instantáneas con audio pre-cacheado en `0 tokens`) con la estabilidad, seguridad y trazabilidad de un sistema determinista idéntico en cualquier instalación portable.
- **Notas técnicas iniciales (opcional):**
  - **Skill + Script único (`akai-fastpath-manager`):** Exponer operaciones cerradas (`add_app`, `add_routine`, `remove_entry`, `list_entries`, `validate`) para evitar que distintos agentes o sesiones generen formatos dispares.
  - **Guardrails obligatorios del Harness:** (a) Bloquear triggers genéricos o demasiado cortos que secuestren conversación normal (`"abre"`, `"trabajo"`, `"ver"`); (b) Lista blanca estricta de tipos de paso (`app`, `file`, `url`, `scene`) sin `shell=True` ni comandos arbitrarios; (c) Reutilizar `StartMenuAppIndexer` / `AppUserModelId` antes de guardar rutas absolutas frágiles; (d) Cuota máxima / limpieza LRU para MP3s pre-generados en `assets/cached_fastpath/`.

### 11. Hotfix: Alinear Instrucción de `akai-screen-view/SKILL.md` con Formatos Enriquecidos de Spec 030
- **Fecha:** `2026-12-11`
- **Estado:** `Aplicada en Hotfix HF-023` (`hotfixes/HF-023-align-brain-skills-spec030/hotfix.md`)
- **Resumen / Idea:** Actualizar la línea 53 de `src/akai_brain/.agents/skills/akai-screen-view/SKILL.md`, que aún conserva la restricción obsoleta *"sin tablas Markdown ni LaTeX"* al describir el formato de `modulo_izquierdo`, para alinearla con las directivas ya actualizadas en `src/akai_brain/AGENTS.md` tras la **Spec 030** (donde tablas GFM, LaTeX/KaTeX, callouts, checklists y bloques de código interactivos ya están habilitados).
- **Valor / Objetivo:** Evitar instrucciones contradictorias entre `AGENTS.md` y la skill `akai-screen-view` cuando Akai inspeccione la pantalla de Fabricio y necesite presentar comparativas tabulares, fórmulas o bloques de código limpios en `modulo_izquierdo`.
- **Notas técnicas iniciales (opcional):**
  - Archivo afectado: `src/akai_brain/.agents/skills/akai-screen-view/SKILL.md` (línea 53).
  - Se auditó el resto de `src/akai_brain/.agents/` y es la única coincidencia residual con la antigua prohibición de tablas o LaTeX.
  - Si se contempla en el mismo hotfix o revisión menor de `AGENTS.md`, también puede evaluarse mencionar explícitamente los delimitadores alternativos `\(...\)` y `\[...\]` o citas estándar `>`, aunque `$...$` y `$$...$$` ya cubren el uso habitual.
