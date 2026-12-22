# Spec 020 — Higiene del Repositorio, Sistema de Auto-Bootstrap por Blueprints, Desacoplamiento Total de Identidad y Experiencia de Primera Ejecución

**Estado:** Aprobada (SDD Phase 3 Completada)  
**Área:** Higiene Git / Ciclo de Arranque & Persistencia (`blueprints/`, `config.json`) / Desacoplamiento Personal (`core.py`, `fast_path_router.py`, `antigravity_daemon.py`, `instant_ack.py`, `magichome_mcp`, `AGENTS.md`, Skills) / Onboarding de Primera Ejecución  
**Alcance del Roadmap:** Sección 3 de [docs/roadmap.md](../../docs/roadmap.md) + Desacoplamiento Portable + Experiencia de Instalación Virgen / *Factory Reset*  
**Fecha:** Noviembre 2026  
**Autor:** SDD Spec Writer (Product Manager)

---

## 1. Contexto y Motivación

A medida que Akai OS Assistant ha madurado hasta convertirse en un asistente operativo diario con memoria a largo plazo (`long_term_memory.json`), historial conversacional rotativo (`last_session_context.json`), domótica local (`lighting_devices.json`, `lighting_scenes.json`) y secretos de entorno (`.env`), han emergido cuatro frentes inseparables para convertir a Akai en un producto verdaderamente limpio, portable y listo para instalarse en cualquier computadora sin perder un solo dato ni la experiencia personalizada en el equipo actual del usuario.

### 1.1. Bloque A — Higiene del Repositorio (`.gitignore`, `git rm --cached`, `.env.example`)
Actualmente, varios archivos de estado dinámico y configuración privada se encuentran rastreados activamente en Git:
- `src/akai_brain/last_session_context.json` muta en cada conversación con Akai, ensuciando constantemente `git status`.
- `src/akai_brain/long_term_memory.json` (y su respaldo `.bak`), `src/akai_brain/lighting_devices.json` (con IPs y MACs de red doméstica) y `src/akai_brain/lighting_scenes.json` contienen datos y personalizaciones privadas del usuario.
- `.env` se encuentra rastreado en el índice de Git exponiendo variables sensibles (`PICOVOICE_ACCESS_KEY`, `WAKE_WORD_MODEL_PATH`, `GROQ_API_KEY`) sin una plantilla pública `.env.example`.
- No existe aún un archivo `config.json` en la raíz del proyecto ignorado por Git para persistir preferencias locales, estado de primera ejecución (`onboarding_completed`) y futuros ajustes como `voice_volume` (Spec 022).

Ignorar archivos a ciegas en `.gitignore` rompería clones limpios (`git clone`) con errores de archivo faltante (`FileNotFoundError`), mientras que desvincularlos sin cuidado podría poner en riesgo los datos reales en el disco del desarrollador.

### 1.2. Bloque B — Carpeta `blueprints/`, Auto-Bootstrap y Migración No Destructiva
Para lograr portabilidad *out-of-the-box* en cualquier máquina nueva sin sacrificar el historial del desarrollador ni introducir *bloatware*, el proyecto necesita centralizar sus esquemas limpios en una carpeta versionada **`blueprints/`** en la raíz respaldada por un manifiesto único, junto con un proceso temprano y silencioso (`< 20 ms`) capaz de crear archivos faltantes, aplicar migración no destructiva ante nuevas claves y recuperarse automáticamente ante archivos JSON corruptos.

### 1.3. Bloque C — Desacoplamiento Total de Identidad Personal hacia LTM y Archivos Locales
Una auditoría completa del proyecto reveló múltiples referencias personales hardcodeadas directamente en código fuente, prompts de backend, directivas del cerebro y skills:
- Nombre (`"Fabricio"`), ubicación y coordenadas (`"San Francisco, Ciudad de Panamá"`, `8.9897, -79.5028`) y pronombres personales en [src/backend/core.py](../../src/backend/core.py), [src/backend/fast_path_router.py](../../src/backend/fast_path_router.py), [src/backend/antigravity_daemon.py](../../src/backend/antigravity_daemon.py), [src/backend/instant_ack.py](../../src/backend/instant_ack.py), [src/akai_brain/AGENTS.md](../../src/akai_brain/AGENTS.md), [src/akai_brain/.agents/skills/akai-os-control/SKILL.md](../../src/akai_brain/.agents/skills/akai-os-control/SKILL.md) y [src/akai_brain/.agents/skills/akai-screen-view/SKILL.md](../../src/akai_brain/.agents/skills/akai-screen-view/SKILL.md).
- Direcciones IP y MAC privadas de iluminación (`192.168.x.2`, `<MAC_MONITOR>`, `192.168.x.6`, `<MAC_CAMA>`) en [src/backend/fast_path_router.py](../../src/backend/fast_path_router.py), [src/akai_brain/magichome_mcp/controller.py](../../src/akai_brain/magichome_mcp/controller.py) y [src/akai_brain/AGENTS.md](../../src/akai_brain/AGENTS.md).

Para que Akai sea un asistente estándar y portable sin degradar la experiencia actual, toda identidad del usuario debe resolverse dinámicamente desde `long_term_memory.json` y todo dispositivo físico desde `lighting_devices.json`, manteniendo **paridad funcional transparente** en el equipo existente y neutralidad elegante en instalaciones limpias.

### 1.4. Bloque D — Detección de Primera Ejecución (*Factory Reset* / Instalación Virgen) y Presentación de Bienvenida
Cuando un usuario instala Akai por primera vez tras un `git clone` limpio o realiza un *Factory Reset*, el asistente necesita detectar con precisión cuándo se trata de una primera ejecución auténtica —sin dispararse por error en la PC actual del desarrollador— y tomar la iniciativa presentándose cálidamente por voz y tarjeta visual, explicando qué es, qué hace y cómo invocarla (*"Oye Akai"*) antes de abrir el micrófono para conocer al nuevo usuario.

### 1.5. La Solución Integral (Spec 020)
Esta especificación unifica los cuatro bloques junto con las restricciones estructurales de Akai: *Zero-Bloatware* (`0.00%` CPU en reposo, `0 MB` VRAM, `0` dependencias nuevas), tolerancia a fallos silenciosa en `logs/akai.log`, preservación íntegra de [src/backend/tray_manager.py](../../src/backend/tray_manager.py) y cumplimiento estricto del contrato JSON de 4 campos.

---

## 2. Usuarios e Historias de Usuario

### 2.1. Usuarios
- **Usuario Actual / Desarrollador (Fabricio / Azbadger):** Utiliza Akai diariamente en su setup con LTM, sesión previa, preferencias de trato y luces MagicHome locales. Exige que `git status` permanezca limpio tras interactuar con Akai, **cero pérdida de datos locales**, cero falsos disparos de bienvenida y **paridad funcional idéntica** (mismo trato por nombre, pronombres, clima local y luces).
- **Usuario Nuevo / Entorno Virgen (`git clone` limpio o *Factory Reset*):** Instala Akai en un equipo limpio sin memoria ni dispositivos previos. Espera que Akai arranque sin errores, se presente de forma proactiva, no lo llame con el nombre o ciudad de otra persona ni intente conectarse a IPs ajenas, y aprenda su perfil de forma natural en LTM.
- **Akai OS Assistant (Núcleo Local):** Orquestador híbrido Python + PyWebView que preserva `0.00%` CPU en reposo, `0 MB` VRAM en RTX 2060, `0` dependencias nuevas y tolerancia a fallos silenciosa.

### 2.2. Historias de Usuario (HU)

- **HU-1: Árbol de Git Inmaculado y Cero Pérdida de Datos (Bloque A)**  
  *Como* desarrollador que conversa diariamente con Akai, guarda recuerdos en LTM y ajusta escenas de luces,  
  *quiero* que todos los archivos dinámicos, configuraciones locales y secretos queden desacoplados de Git mediante `.gitignore` sin borrar los archivos existentes en mi disco,  
  *para* poder trabajar y hacer commits limpios sin contaminar el historial ni filtrar datos privados.

- **HU-2: Arranque Cero-Fricción y Migración Segura desde `blueprints/` (Bloque B)**  
  *Como* usuario o desarrollador que clona el proyecto en una máquina nueva o actualiza una instalación existente,  
  *quiero* que Akai materialice los archivos faltantes desde `blueprints/` en `< 20 ms`, inyecte solo claves nuevas sin sobrescribir mis datos y recupere archivos JSON corruptos respaldándolos como `.corrupt.bak`,  
  *para* garantizar funcionamiento inmediato *out-of-the-box* sin bloqueos ni pérdidas de información.

- **HU-3: Paridad Funcional Transparente en Equipos con LTM y Luces (Bloque C)**  
  *Como* usuario actual cuyos datos personales, pronombres preferidos, ubicación y luces están guardados en mis archivos locales (`long_term_memory.json` y `lighting_devices.json`),  
  *quiero* que Akai siga saludándome por mi nombre, respondiendo el clima de mi ciudad, hablando en mis pronombres y controlando mis tiras LED exactamente igual que antes,  
  *para* que la limpieza del código fuente no altere ni degrade mi experiencia diaria.

- **HU-4: Comportamiento 100% Neutro y Portable en Instalaciones Limpias (Bloque C)**  
  *Como* usuario en un equipo nuevo sin memoria LTM ni luces configuradas,  
  *quiero* que Akai omita nombres, ciudades, coordenadas e IPs personales hardcodeadas en saludos, despedidas, clima, acuses, re-preguntas, `AGENTS.md`, skills y controlador MagicHome,  
  *para* recibir un trato neutro, privado y libre de errores hasta que yo decida contarle quién soy o configurar mis dispositivos.

- **HU-5: Bienvenida Proactiva en Primera Ejecución sin Falsos Disparos (Bloque D)**  
  *Como* usuario que ejecuta Akai por primera vez en un entorno virgen (o tras un *Factory Reset*),  
  *quiero* que Akai detecte automáticamente que es nuestra primera vez, se presente por voz y con una tarjeta visual clara explicando qué hace y cómo llamarla (*"Oye Akai"*), y abra el micrófono al terminar para escucharme,  
  *para* entender al instante cómo interactuar con ella sin tener que adivinar comandos.

- **HU-6: Sellado Anti-Repetición y Tolerancia ante Falta de Red (Bloque D)**  
  *Como* usuario que ya escuchó la presentación de bienvenida (o que en su primer arranque no tenía internet),  
  *quiero* que la bienvenida nunca vuelva a repetirse una vez completada exitosamente, y que si falló la red o el TTS en el primer intento permanezca en reposo sin dock vacío hasta poder presentarse en un arranque con conexión,  
  *para* mantener una experiencia pulida y predecible en todo momento.

---

## 3. Definiciones y Terminología

- **Archivo Estático Versionado:** Recurso del código fuente, frontend, modelo acústico, activo visual, documentación, directivas estándar del cerebro o plantilla que forma parte del producto y permanece bajo seguimiento de Git.
- **Archivo Dinámico / Privado:** Archivo generado o modificado en tiempo de ejecución por el uso del usuario, configuración local de máquina o credenciales secretas, estrictamente excluido de Git.
- **Blueprint (`.blueprint.json`):** Plantilla JSON canónica, limpia de datos personales y secretos, versionada dentro de `blueprints/` que define la estructura inicial y contrato de claves esperado de un archivo dinámico.
- **Manifiesto Único de Blueprints:** Registro centralizado que declara el catálogo completo de blueprints, sus rutas destino en el proyecto y sus propiedades de bootstrap/migración.
- **Auto-Bootstrap:** Proceso temprano, automático y silencioso previo a la inicialización de los servicios del backend que asegura la existencia y validez estructural de todos los archivos declarados en el manifiesto.
- **Migración No Destructiva:** Actualización incremental de un archivo JSON existente mediante la inyección exclusiva de claves faltantes definidas en su blueprint, sin alterar ni eliminar valores o colecciones previas del usuario.
- **Paridad Funcional Transparente:** Garantía de que cualquier instalación provista de `long_term_memory.json` y `lighting_devices.json` poblados conserva exactamente el mismo comportamiento personalizado (nombre, ubicación/clima, pronombres, trato y control domótico) sin que el usuario perciba cambio alguno tras eliminar los valores hardcodeados del repositorio.
- **Sondeo Pre-Bootstrap:** Inspección inicial ejecutada antes de crear ningún archivo en disco sobre los tres indicadores de estado e identidad (`config.json`, `long_term_memory.json`, `last_session_context.json`) para determinar con exactitud si el entorno es virgen o preexistente.
- **Primera Ejecución (`is_first_run`):** Estado booleano de sesión que indica si Akai debe ejecutar la experiencia de Presentación de Bienvenida (instalación virgen, *Factory Reset* o onboarding aún no sellado como completado).
- **Regla Anti-Glitch:** Directiva según la cual Akai nunca despliega un dock vacío o mudo si no cuenta con audio TTS sintetizado válido para emitir su saludo o presentación, permaneciendo silenciosamente en `STANDBY`.
- **Factory Reset:** Restablecimiento manual o programado del estado del usuario eliminando los archivos de identidad y estado dinámico (`config.json`, `long_term_memory.json`, `last_session_context.json`).

---

## 4. Requisitos Funcionales (EARS)

### 4.1. Bloque A — Higiene del Repositorio (`.gitignore`, `git rm --cached`, `.env.example`)

- **RF-1 (Ubiquitous):** EL SISTEMA mantendrá una frontera estricta entre artefactos estáticos versionados (código en `src/backend/` y `src/frontend/`, modelos en `models/`, activos en `assets/`, documentación en `docs/`, especificaciones en `specs/` y `hotfixes/`, directivas estándar en `src/akai_brain/AGENTS.md` y `.agents/skills/`, carpeta `blueprints/` y `.env.example`) y archivos dinámicos o privados de ejecución, los cuales quedarán excluidos del seguimiento de Git.
- **RF-2 (Ubiquitous):** EL SISTEMA reforzará el archivo [.gitignore](../../.gitignore) para proteger explícitamente todo el inventario dinámico, privado y efímero:
  1. `config.json` (en la raíz del proyecto).
  2. `.env` (en la raíz del proyecto).
  3. `src/akai_brain/last_session_context.json`.
  4. `src/akai_brain/long_term_memory.json` y `src/akai_brain/long_term_memory.json.bak`.
  5. `src/akai_brain/lighting_devices.json`.
  6. `src/akai_brain/lighting_scenes.json`.
  7. Artefactos efímeros y respaldos de recuperación: `*.tmp`, `scratch/`, `*.bak`, `*.corrupt.bak`, `logs/`, `*.log`.
- **RF-3 (Event-driven):** CUANDO se realice el saneamiento del seguimiento de versiones sobre los archivos dinámicos y privados actualmente rastreados (`src/akai_brain/last_session_context.json`, `src/akai_brain/long_term_memory.json`, `src/akai_brain/lighting_devices.json`, `src/akai_brain/lighting_scenes.json` y `.env`), EL SISTEMA aplicará exclusivamente la desvinculación del índice de Git (`git rm --cached`) cumpliendo la **Regla de Cero Pérdida de Datos**: queda estrictamente prohibido eliminar, vaciar o sobrescribir las copias reales existentes en el disco del desarrollador.
- **RF-4 (Ubiquitous):** EL SISTEMA incluirá en la raíz del repositorio el archivo versionado `.env.example`, declarando todas las variables de entorno requeridas (`PICOVOICE_ACCESS_KEY`, `WAKE_WORD_MODEL_PATH`, `GROQ_API_KEY`) con marcadores vacíos o documentados, garantizando ausencia total de claves o secretos reales.
- **RF-5 (State-driven):** MIENTRAS el usuario opere Akai normalmente (conversaciones que actualicen el contexto de sesión, gestión de recuerdos en LTM con respaldo `.bak`, registro de dispositivos o escenas de iluminación, o cambios de preferencias en `config.json`), el comando `git status` permanecerá completamente limpio (`working tree clean`).

---

### 4.2. Bloque B — Carpeta `blueprints/`, Auto-Bootstrap y Migración No Destructiva

- **RF-6 (Ubiquitous):** EL SISTEMA centralizará todos los blueprints canónicos versionados dentro de la carpeta dedicada `blueprints/` en la raíz del repositorio, gobernados por un **manifiesto único** que declare el mapeo completo entre blueprint origen y archivo destino:
  1. `blueprints/config.blueprint.json` $\rightarrow$ `config.json`: contendrá `schema_version` (`1`), `onboarding_completed` (`false`), `voice_volume` (`1.0`, preparado para Spec 022) y la sección de preferencias de UI y memoria espacial (geometría/monitor de ventana expandida y mini-widget).
  2. `blueprints/last_session_context.blueprint.json` $\rightarrow$ `src/akai_brain/last_session_context.json`: contendrá `{"session_turns": []}`.
  3. `blueprints/long_term_memory.blueprint.json` $\rightarrow$ `src/akai_brain/long_term_memory.json`: contendrá `{"next_id": 1, "contexto_general": [], "reglas": [], "contexto_usuario": []}`.
  4. `blueprints/lighting_devices.blueprint.json` $\rightarrow$ `src/akai_brain/lighting_devices.json`: contendrá `{"devices": {}}`, libre de direcciones IP o MAC privadas.
  5. `blueprints/lighting_scenes.blueprint.json` $\rightarrow$ `src/akai_brain/lighting_scenes.json`: contendrá `"default_scene": "modo_normal"` y exclusivamente las **4 escenas base protegidas** (`modo_normal`, `modo_akai`, `modo_calido`, `modo_2022`), sin incluir escenas personalizadas de usuario (como `modo_cine`).
- **RF-7 (Event-driven):** CUANDO Akai arranque y **antes** de inicializar cualquier servicio dependiente (`LtmManager`, `AntigravityDaemon`, `FastPathRouter`, `InstantAckSpeaker`, configuración de UI o control de luces), EL SISTEMA ejecutará de forma temprana y silenciosa ("por debajo de la mesa") la verificación de todos los archivos del manifiesto en **menos de 20 milisegundos**:
  1. **Creación ante ausencia:** SI un archivo destino no existe en disco, EL SISTEMA garantizará la existencia de su carpeta padre y creará el archivo de forma atómica a partir de su blueprint correspondiente.
  2. **Migración no destructiva ante existencia:** SI un archivo destino ya existe y es JSON válido, EL SISTEMA comparará sus claves contra el blueprint correspondiente e inyectará **únicamente** las claves nuevas faltantes (incluyendo sub-claves faltantes en bloques de configuración anidados, sin alterar colecciones de datos del usuario), preservando intactos todos los valores configurados, recuerdos, turnos previos, dispositivos y escenas personalizadas. Si el archivo ya contiene todas las claves requeridas, no se modificará innecesariamente en disco.
- **RF-8 (Unwanted Behaviour):** SI un archivo JSON gestionado por el manifiesto resulta ilegible o estructuralmente corrupto en disco (error de sintaxis JSON o tipo de estructura raíz incompatible), ENTONCES EL SISTEMA lo respaldará preservando el contenido dañado bajo el sufijo `.corrupt.bak`, registrará una advertencia en `logs/akai.log` y regenerará el archivo de forma atómica desde su blueprint sin detener el arranque ni emitir ventanas de error del sistema operativo.

---

### 4.3. Bloque C — Desacoplamiento Total de Identidad Personal hacia LTM y Archivos Locales

- **RF-9 (Ubiquitous):** EL SISTEMA aplicará **paridad funcional transparente**: toda referencia a identidad del usuario (nombre, apodos, pronombres preferidos, ubicación/coordenadas) se resolverá dinámicamente desde `src/akai_brain/long_term_memory.json`, y todo dispositivo de iluminación se resolverá exclusivamente desde `src/akai_brain/lighting_devices.json`. Donde esos datos existan en disco (como en el equipo actual del desarrollador), la experiencia será idéntica a la actual; donde no existan (instalación limpia), Akai operará de forma neutra sin datos personales ajenos. *(Nota: El identificador técnico Win32 `AppUserModelID` `"azbadger.akai.assistant.v1"` corresponde a la marca del software/desarrollador y se mantiene intacto).*
- **RF-10 (State-driven):** En [src/backend/core.py](../../src/backend/core.py), el saludo de inicio (`_run_startup_greeting()`) y la despedida de apagado de equipo resolverán dinámicamente el nombre y la ubicación del usuario desde `src/akai_brain/long_term_memory.json`:
  1. **Nombre ausente en LTM:** Saludará y se despedirá de forma neutra y cálida sin hardcodear `"Fabricio"` (ej. *"Buenos días. Ya son las nueve de la mañana. Ya estoy lista para lo que necesites."* / *"Entendido, apagando el equipo. Hasta luego."*).
  2. **Ubicación ausente en LTM:** Omitirá el parte meteorológico en el saludo de inicio en lugar de asumir `"San Francisco, Ciudad de Panamá"` o consultar el clima de Panamá por defecto.
  3. **Nombre y/o ubicación presentes en LTM:** Conservará el saludo y despedida personalizados con el nombre conocido del usuario y el reporte meteorológico asociado a su ubicación registrada.
- **RF-11 (State-driven / Unwanted Behaviour):** En [src/backend/fast_path_router.py](../../src/backend/fast_path_router.py), EL SISTEMA eliminará los datos personales hardcodeados en sus tres dominios locales:
  1. **Consultas de clima local:** Resolverá la ubicación y coordenadas dinámicamente a partir de `src/akai_brain/long_term_memory.json`, eliminando las coordenadas fijas (`8.9897, -79.5028`) y el literal `"Panamá"` hardcodeados. SI la LTM no contiene una ubicación registrada, EL SISTEMA no inventará una ciudad ajena y responderá amablemente indicando que aún no tiene una ubicación configurada, preguntándole al usuario en qué ciudad se encuentra para recordarla con `espera_respuesta: true` (abriendo el micrófono automáticamente). Si existe ubicación registrada en LTM, resolverá el clima local dinámicamente manteniendo la experiencia rápida actual.
  2. **Re-preguntas mecánicas de comandos truncados (`clarify_*`) y mensajes de fallback / aclaración abortada:** Inyectará el nombre del usuario únicamente cuando esté registrado en LTM (ej. *"¿Qué aplicación quieres que abra, Fabricio?"*); si no existe en LTM, emitirá la frase limpia y natural sin nombre (ej. *"¿Qué aplicación quieres que abra?"* / *"No alcancé a captar qué necesitabas. Dime de nuevo cuando quieras."*).
  3. **Control de iluminación Fast-Path:** Leerá los dispositivos configurados exclusivamente desde `src/akai_brain/lighting_devices.json`, eliminando del código fuente el mapa fijo `DEVICE_IPS` con las IPs `192.168.x.2` y `192.168.x.6` y cualquier objetivo asumido fuera del archivo JSON. CUANDO `lighting_devices.json` esté vacío (`"devices": {}`) o no contenga el dispositivo solicitado, EL SISTEMA **NO** abrirá conexiones TCP ni emitirá paquetes a IPs fijas y responderá con cortesía (contrato JSON de 4 campos) indicando que aún no hay luces configuradas.
- **RF-12 (Ubiquitous):** En [src/backend/antigravity_daemon.py](../../src/backend/antigravity_daemon.py) y [src/backend/instant_ack.py](../../src/backend/instant_ack.py):
  1. `AntigravityDaemon.send_instruction()` eliminará `"Fabricio"` hardcodeado de su respuesta de fallback ante entrada vacía, inyectando el nombre desde `long_term_memory.json` solo si existe o emitiendo una frase neutra en caso contrario.
  2. `InstantAckSpeaker` eliminará `"Fabricio"` hardcodeado de sus prompts (`SYSTEM_PROMPT`, `REASONING_ACK_PROMPT`, `LIGHTING_ACK_PROMPT`) y ejemplos de referencia, resolviendo el nombre dinámicamente desde `long_term_memory.json` si existe o instruyendo trato neutro al usuario cuando la LTM esté vacía.
- **RF-13 (Ubiquitous):** EL SISTEMA estandarizará las directivas del cerebro y skills versionadas eliminando todo dato personal, IP o MAC privada:
  1. [src/akai_brain/AGENTS.md](../../src/akai_brain/AGENTS.md): Reemplazar todas las referencias fijas a `"Fabricio"` e IPs/MACs personales (`192.168.x.2`, `<MAC_MONITOR>`, `192.168.x.6`, `<MAC_CAMA>`) por directivas estándar referidas a `"el usuario"`, indicando explícitamente que el nombre, trato, pronombres preferidos, apodos y ubicación se consulten siempre en `long_term_memory.json` (manteniendo tono neutro y cercano si la LTM aún está vacía), y que los dispositivos físicos de iluminación se consulten y operen exclusivamente mediante las herramientas MCP / `lighting_devices.json`.
  2. [src/akai_brain/.agents/skills/akai-os-control/SKILL.md](../../src/akai_brain/.agents/skills/akai-os-control/SKILL.md) y [src/akai_brain/.agents/skills/akai-screen-view/SKILL.md](../../src/akai_brain/.agents/skills/akai-screen-view/SKILL.md): Reemplazar referencias fijas a `"Fabricio"` por referencias estándar a `"el usuario"` (respetando los datos y trato registrados en `long_term_memory.json` cuando existan).
- **RF-14 (Ubiquitous / Unwanted Behaviour):** En [src/akai_brain/magichome_mcp/controller.py](../../src/akai_brain/magichome_mcp/controller.py), EL SISTEMA eliminará de `_load_default_devices()` las direcciones IP y MAC personales hardcodeadas (`192.168.x.2` / `<MAC_MONITOR>` y `192.168.x.6` / `<MAC_CAMA>`), asegurando que ante ausencia de archivo o fallo de carga inicialice un diccionario vacío `{}` y no intente conexiones a dispositivos ajenos.
- **RF-15 (Event-driven):** Para preservar **paridad funcional transparente** en el equipo local existente del desarrollador, EL SISTEMA asegurará que las preferencias personales que anteriormente residían únicamente en `src/akai_brain/AGENTS.md` (ej. preferencia de trato con pronombres masculinos y los datos necesarios para resolver dinámicamente su ubicación/clima) queden integradas dentro del `src/akai_brain/long_term_memory.json` local existente del usuario, manteniendo estrictamente limpio y vacío `blueprints/long_term_memory.blueprint.json`.

---

### 4.4. Bloque D — Detección de Primera Ejecución (*Factory Reset* / Instalación Virgen) y Presentación de Bienvenida

#### 4.4.1. Sondeo Pre-Bootstrap y Clasificación `is_first_run`
- **RF-16 (Event-driven):** **Antes** de que el proceso de Auto-Bootstrap cree ningún archivo en disco, EL SISTEMA ejecutará un **Sondeo Pre-Bootstrap** evaluando los tres archivos indicadores de estado e identidad (`config.json`, `src/akai_brain/long_term_memory.json` y `src/akai_brain/last_session_context.json`) conforme a la siguiente matriz exhaustiva:
  1. **0 de 3 existen (PC nueva / `git clone` limpio / *Factory Reset*):** El Bootstrap crea todos los archivos desde sus blueprints manteniendo `"onboarding_completed": false` en `config.json`, y clasifica la sesión como **`is_first_run = True`**.
  2. **Al menos 1 de 3 existía y `config.json` no existía (ej. equipo actual del desarrollador con LTM o historial de sesión previo):** El Bootstrap crea o migra los archivos faltantes y fija automáticamente `"onboarding_completed": true` en el nuevo `config.json`, clasificando la sesión como **`is_first_run = False`** para evitar disparos erróneos en instalaciones existentes.
  3. **`config.json` existe con `"onboarding_completed": false` (ej. arranque previo fallido, sin conexión o ejecutado previamente con `--standby` antes de completar la bienvenida):** El Bootstrap migra lo necesario preservando `false` y clasifica la sesión como **`is_first_run = True`**.
  4. **`config.json` existe con `"onboarding_completed": true`:** Operación normal con **`is_first_run = False`**; Akai nunca vuelve a ejecutar la presentación de bienvenida.

#### 4.4.2. Experiencia de Presentación de Bienvenida (`is_first_run == True`)
- **RF-17 (Event-driven):** CUANDO `is_first_run == True` y corresponda iniciar la presentación según el modo de arranque (ver RF-22), en lugar de comenzar escuchando en silencio (`LISTENING`) o emitir el saludo rutinario de hora/clima, Akai tomará la iniciativa hablando y presentándose al usuario.
- **RF-18 (Event-driven):** La locución de la **Presentación de Bienvenida** será generada por un guión determinista local (`0` tokens ni llamadas a LLM), sintetizada en **menos de 1.5 segundos** (generación + síntesis TTS sujeto a disponibilidad de red) mediante la cascada vocal oficial iniciada por Vivienne (`Vivienne -> Catalina -> Dalia`, `xml:lang='es-ES'`), y comunicará obligatoriamente:
  1. **Identidad:** Quién es (Akai, asistente de sistema operativo ultraligera para Windows).
  2. **Capacidades:** Qué hace y para qué sirve (abrir aplicaciones, buscar archivos locales, resolver consultas rápidas o con razonamiento avanzado, recordar preferencias y automatizar tareas).
  3. **Invocación:** Cómo llamarla por voz (*"Oye Akai"*).
  4. **Invitación:** Invitación cálida y abierta para que el usuario le cuente cómo se llama o en qué puede ayudarle.
- **RF-19 (Event-driven):** Simultáneamente con la locución de bienvenida, EL SISTEMA desplegará el panel izquierdo `#preview-module` del Dock Compacto mostrando una **tarjeta visual de bienvenida** construida con tarjetas numeradas `[1]`, `[2]`, `[3]` y viñetas `•` 100% compatibles con `parse_markdown_to_html` (estrictamente sin tablas Markdown GFM ni fórmulas LaTeX), junto a un `texto_orbe` conciso (`≤ 60` caracteres).
- **RF-20 (Event-driven):** La Presentación de Bienvenida se emitirá con `espera_respuesta: true`; al finalizar la reproducción de la voz de presentación, EL SISTEMA abrirá automáticamente el micrófono (`LISTENING`) para recibir la primera respuesta del usuario (como su nombre o su primera solicitud).
- **RF-21 (Event-driven / Unwanted Behaviour):** El sellado definitivo de `"onboarding_completed": true` en `config.json` se persistirá de forma atómica **exclusivamente** tras confirmar el despacho y reproducción exitosa de la Presentación de Bienvenida. SI no hay conexión a internet o fallan todas las voces de la cascada TTS durante el intento de bienvenida, ENTONCES EL SISTEMA aplicará la **regla anti-glitch** (permanecerá silenciosamente en `STANDBY` sin mostrar un dock vacío o mudo, registrará la incidencia en `logs/akai.log`) y conservará `"onboarding_completed": false` para reintentar automáticamente en la siguiente oportunidad con conexión.

#### 4.4.3. Comportamiento frente a Modos CLI de Arranque
- **RF-22 (State-driven):** Cuando `is_first_run == True`, EL SISTEMA responderá de forma explícita y diferenciada según el flag CLI de arranque recibido:
  1. **Modo Normal (sin flags) o `--wake`:** En lugar de abrir el micrófono escuchando en silencio tras cargar WebView2, ejecuta inmediatamente la **Presentación de Bienvenida** (RF-17 a RF-21).
  2. **Modo `--startup` (arranque automático con Windows):** En lugar de ejecutar el saludo rutinario `_run_startup_greeting()`, ejecuta la **Presentación de Bienvenida** (RF-17 a RF-21), aplicando la regla anti-glitch si aún no hay conexión a internet.
  3. **Modo `--standby` (arranque explícitamente silencioso en bandeja / reinicio interno):** Ejecuta el Sondeo Pre-Bootstrap y el Auto-Bootstrap de archivos en `< 20 ms`, pero **respeta el reposo silencioso** sin emerger ni emitir voz durante el arranque del proceso y mantiene `"onboarding_completed": false` pendiente; al producirse la primera activación interactiva posterior del usuario (despertar por Wake Word *"Oye Akai"*, clic *"Despertar Akai"* en el System Tray o señal de instancia única), Akai ejecutará la **Presentación de Bienvenida** pendiente antes de entrar al flujo normal y sellará `"onboarding_completed": true` al completarla.
  4. **Modo `--test-greeting`:** Ejecuta la **Presentación de Bienvenida** si `is_first_run == True`, o el saludo rutinario `_run_startup_greeting()` si `is_first_run == False`, facilitando la verificación manual de ambos flujos.

---

### 4.5. Restricciones Transversales de Integridad y Contrato

- **RF-23 (Ubiquitous):** EL SISTEMA mantendrá [src/backend/tray_manager.py](../../src/backend/tray_manager.py) (System Tray) **100% intacto**, sin alterar su estética nativa Windows Dark Mode, su icono ni sus opciones o callbacks de menú.
- **RF-24 (Ubiquitous):** Toda locución emitida localmente por esta especificación (Presentación de Bienvenida, clima sin ubicación configurada y respuestas de cortesía ante luces no configuradas) respetará estrictamente el contrato JSON de 4 campos (`voz`, `texto_orbe` `≤ 60` caracteres, `modulo_izquierdo`, `espera_respuesta`).

---

## 5. Requerimientos No Funcionales (RNF)

- **RNF-1 (Rendimiento de Arranque y Bienvenida):**
  - El Sondeo Pre-Bootstrap, la verificación completa del manifiesto, la materialización de archivos faltantes y la migración no destructiva se completarán en **< 20 milisegundos** en total.
  - La generación del guión determinista y tarjeta visual de bienvenida consumirá **0 tokens LLM** y completará su preparación y síntesis TTS objetivo en **< 1.5 segundos** (sujeto a latencia de red del servicio TTS).
- **RNF-2 (Zero-Bloatware — CPU, RAM, VRAM y Dependencias):**
  - Consumo en reposo (`STANDBY`): **0.00% CPU**.
  - Huella en tarjeta gráfica NVIDIA GeForce RTX 2060: **0 MB VRAM** dedicada.
  - Nuevas dependencias externas añadidas al entorno `.venv`: **0** (uso estricto de librería estándar de Python).
- **RNF-3 (Tolerancia a Fallos Silenciosa):**
  - Toda contingencia (JSON corrupto respaldado como `.corrupt.bak`, ausencia de red durante el primer arranque, fallo total de la cascada TTS, falta de ubicación para clima o ausencia de dispositivos de iluminación) se registrará limpiamente en `logs/akai.log` y retornará a estado seguro sin bloquear el arranque ni mostrar jamás ventanas de error o cuadros de diálogo modales de Windows.
- **RNF-4 (Integridad de Datos y Privacidad):**
  - Cero eliminación o sobrescritura de datos reales del usuario durante el saneamiento de Git (`git rm --cached`), migraciones de esquema o actualizaciones de `config.json`.
  - Cero credenciales, claves de API, nombres de usuario final, ubicaciones, coordenadas, direcciones IP o MAC privadas dentro del código fuente versionado, prompts estáticos, `AGENTS.md`, `SKILL.md`, `blueprints/` o `.env.example`.
- **RNF-5 (Coherencia Visual y Vocal):**
  - La tarjeta visual de bienvenida en `#preview-module` usará exclusivamente sintaxis soportada por `parse_markdown_to_html` (encabezados, negritas, tarjetas `[1]`, `[2]`, `[3]` y viñetas `•`), prohibiendo tablas GFM y LaTeX.
  - Toda síntesis de voz preservará la cascada oficial (`Vivienne -> Catalina -> Dalia`) con `xml:lang='es-ES'`.

---

## 6. Casos de Uso y Flujos de Interacción

```mermaid
flowchart TD
    Start["Inicio de Akai (core.py)"] --> Probe["Sondeo Pre-Bootstrap (0-3 indicadores existen)"]
    Probe --> Bootstrap["Auto-Bootstrap y Migracion < 20 ms desde blueprints/"]
    Bootstrap --> Corrupt{"Archivo JSON corrupto?"}
    Corrupt -- "Si" --> Bak["Respaldar .corrupt.bak + Log + Regenerar"]
    Corrupt -- "No" --> ModeCheck
    Bak --> ModeCheck{"is_first_run == True?"}
    ModeCheck -- "No (instalacion existente)" --> Normal["Flujo habitual (LTM y dispositivos locales si existen; neutro si estan vacios)"]
    ModeCheck -- "Si (virgen o onboarding=false)" --> CliCheck{"Flag CLI?"}
    CliCheck -- "--standby" --> StandbyWait["Permanecer oculto en STANDBY; diferir bienvenida a primera activacion"]
    CliCheck -- "Normal / --wake / --startup" --> NetTTS{"Red y TTS disponibles?"}
    NetTTS -- "No" --> AntiGlitch["Regla Anti-Glitch: STANDBY silencioso, onboarding_completed=false"]
    NetTTS -- "Si" --> Present["Presentacion Vivienne + Tarjeta #preview-module + espera_respuesta=true"]
    Present --> Seal["Sellar config.json: onboarding_completed=true + Abrir microfono LISTENING"]
```

### 6.1. Matriz de Comportamiento por Modo CLI en Primera Ejecución

| Modo de Arranque | `is_first_run == True` (Entorno Virgen / Pendiente) | `is_first_run == False` (Instalación Existente / Sellada) |
|---|---|---|
| **Normal (sin flags) / `--wake`** | Despliega Dock con tarjeta de bienvenida en `#preview-module`, Vivienne se presenta (`< 1.5s`), sella `onboarding_completed: true` y abre micrófono (`LISTENING`). | Despierta normalmente en modo `LISTENING` esperando orden del usuario. |
| **`--startup`** | Ejecuta Presentación de Bienvenida en lugar del saludo rutinario; sella `onboarding_completed: true` tras despacho exitoso; si no hay red aplica regla anti-glitch (`STANDBY`, sigue `false`). | Ejecuta `_run_startup_greeting()` habitual (personalizado si hay datos en LTM, neutro y sin parte climático si está vacía). |
| **`--standby`** | Ejecuta Pre-Bootstrap y Bootstrap en `< 20 ms`, permanece silenciosamente oculto en `STANDBY` manteniendo `onboarding_completed: false`; dispara la bienvenida en la primera activación interactiva. | Arranca silenciosamente oculto en `STANDBY`. |
| **`--test-greeting`** | Ejecuta Presentación de Bienvenida (útil para validar flujo virgen). | Ejecuta `_run_startup_greeting()` habitual (útil para validar saludo neutro vs. personalizado). |

### 6.2. Flujo 1: Clon Limpio (`git clone`) en PC Nueva (`0` de `3` archivos)
1. Un usuario nuevo clona el repositorio, copia `.env.example` a `.env` con sus propias claves y arranca Akai en modo normal (sin flags) o `--startup`.
2. En `< 20 ms`, el Sondeo Pre-Bootstrap detecta `0` de `3` archivos indicadores (`config.json`, `long_term_memory.json`, `last_session_context.json`) y marca `is_first_run = True`.
3. El Auto-Bootstrap crea atómicamente los 5 archivos destino desde `blueprints/` (incluyendo `config.json` con `onboarding_completed: false`, `lighting_devices.json` con `{"devices": {}}` y `lighting_scenes.json` solo con las 4 escenas base).
4. Al estar lista la interfaz visual, Akai toma la iniciativa: Vivienne habla presentándose (*quién es, qué hace, "Oye Akai"* e invitación a conocerse) mientras `#preview-module` despliega las tarjetas `[1]`, `[2]`, `[3]`.
5. Al terminar de hablar, Akai sella `onboarding_completed: true` en `config.json` y abre automáticamente el micrófono (`LISTENING`). El usuario responde su nombre (ej. *"Hola, me llamo Sofía"*), y Akai puede recordarlo en `long_term_memory.json` desde su primer turno.

### 6.3. Flujo 2: Paridad Transparente en Equipo Existente del Desarrollador
1. En la máquina actual de Fabricio ya existen `long_term_memory.json` (con nombre, ubicación, pronombres masculinos y recuerdos), `last_session_context.json`, `lighting_devices.json` y `lighting_scenes.json` (con `modo_cine`), aunque falte `config.json`.
2. El Sondeo Pre-Bootstrap detecta `>= 1` archivo indicador preexistente antes de crear nada.
3. El Bootstrap crea `config.json` fijando automáticamente `"onboarding_completed": true` (`is_first_run = False`) y verifica/migra el resto de archivos sin sobrescribir ningún recuerdo, turno, dispositivo ni escena personalizada.
4. En `--startup` y en el uso diario (clima, re-preguntas, acuses, despedida, luces, MCP y Deep Brain), Akai lee los datos desde `long_term_memory.json` y `lighting_devices.json` ofreciendo exactamente el mismo trato personalizado y control físico que antes.
5. Tras conversar, guardar un recuerdo o crear una escena, `git status` reporta `working tree clean`.

### 6.4. Flujo 3: Consultas de Clima y Control de Luces en Entorno Virgen (Sin LTM ni Dispositivos)
1. En una instalación limpia (`long_term_memory.json` vacío y `lighting_devices.json` con `{"devices": {}}`), el usuario pregunta *"¿cómo está el clima?"* o pide *"enciende las luces"*.
2. `FastPathRouter` consulta LTM y `lighting_devices.json` sin encontrar ciudad/coordenadas ni dispositivos físicos.
3. Para clima sin ubicación, responde amablemente que no tiene una ciudad configurada todavía sin inventar `"Panamá"` ni usar coordenadas ajenas y abre el micrófono (`espera_respuesta: true`) preguntando su ciudad para recordarla; para luces vacías, no abre sockets TCP hacia IPs hardcodeadas y responde cortésmente que aún no hay luces configuradas (`espera_respuesta: false`).

### 6.5. Flujo 4: Primer Arranque Sin Conexión a Internet y Reintento Posterior
1. En un equipo nuevo (`0` de `3` archivos), el usuario inicia Akai sin conexión a internet.
2. El Bootstrap crea los archivos con `onboarding_completed: false` (`is_first_run = True`).
3. Al intentar sintetizar la Presentación de Bienvenida, falla la red/cascada TTS.
4. Aplicando la regla anti-glitch, Akai registra el evento en `logs/akai.log`, no despliega dock vacío, permanece en `STANDBY` y conserva `"onboarding_completed": false`.
5. Al reiniciar Akai ya con internet (o al activarla por primera vez con conexión), Akai detecta `"onboarding_completed": false`, ejecuta la Presentación de Bienvenida completa y entonces sella `"onboarding_completed": true`.

---

## 7. Casos Límite y Contingencias

1. **Corrupción de `config.json` en Instalación Existente:** Si `config.json` está corrupto en disco pero existen `long_term_memory.json` o `last_session_context.json` válidos (o al menos uno de los otros dos indicadores existe), el sistema respaldará el archivo dañado como `config.json.corrupt.bak`, registrará advertencia en `logs/akai.log` y regenerará `config.json` fijando `onboarding_completed: true` (tratándolo como instalación existente y no como máquina virgen). Si todos los indicadores estaban corruptos o ausentes, regenerará con `onboarding_completed: false`.
2. **Corrupción Parcial de Otros JSON Dinámicos (`long_term_memory.json`, `last_session_context.json`, `lighting_devices.json`, `lighting_scenes.json`):** Cualquiera de ellos que falle el parseo JSON será respaldado como `<nombre>.corrupt.bak`, logueado en `logs/akai.log` y regenerado desde su blueprint antes de cargar servicios, sin bloquear el arranque ni emitir popups del SO. (En el caso de `long_term_memory.json`, el respaldo automático previo `.bak` de `LtmManager` permanece protegido y respetado).
3. **Preservación de Escenas Personalizadas Durante Migración:** Si `lighting_scenes.json` del usuario contiene escenas adicionales a las 4 base (ej. `modo_cine`, `modo_lectura`), la migración no destructiva conservará todas las escenas personalizadas intactas e inyectará únicamente claves de esquema de nivel superior faltantes (como `default_scene` si faltara) o escenas base protegidas ausentes.
4. **Usuario con Nombre Registrado en LTM pero sin Ubicación (o Viceversa):** Si `long_term_memory.json` contiene el nombre del usuario pero no una ciudad/ubicación, `_run_startup_greeting()` lo saludará por su nombre omitiendo el parte meteorológico, y las consultas de clima indicarán que falta registrar su ubicación.
5. **Cierre o Cancelación Abrupta Durante la Bienvenida:** Si el usuario cierra la aplicación o fuerza salida (`Escape`) antes de que la presentación llegue a despacharse para reproducción, `"onboarding_completed"` permanecerá en `false` para no dar por completada una bienvenida interrumpida antes de emitirse.
6. **Reinicio Interno (`restart_akai()`):** Dado que el reinicio en caliente desde UI/Tray relanza el proceso con `--standby`, si ocurre tras un *Factory Reset* antes de completar el onboarding, el comportamiento de `--standby` (RF-22.3) evita que el dock salte de golpe durante el reinicio silencioso y pospone la presentación hasta la primera activación interactiva del usuario.
7. **Primer Arranque sin `.env` o sin claves (`GROQ_API_KEY`, `PICOVOICE_ACCESS_KEY`):** El Bootstrap de archivos JSON no depende de `.env` y se ejecutará igualmente sin bloquear; si falta `.env` o alguna clave requerida, el sistema registrará únicamente una advertencia silenciosa en `logs/akai.log` y aplicará la contingencia habitual silenciosa (sin emitir ventanas de error ni avisos verbales forzados).

---

## 8. Fuera de Alcance

- **Implementación del Panel de Engranaje (`⚙`), Slider de Volumen y Botón Replay (Specs 021, 022, 023):** `blueprints/config.blueprint.json` deja preparado el campo `voice_volume: 1.0` y el bloque de preferencias espaciales/UI, pero la interfaz gráfica y lógica de esos controles permanecen fuera de esta spec.
- **Asistente Interactivo GUI de Emparejamiento de Luces MagicHome o Edición de `.env` por UI:** El usuario configura sus dispositivos en `lighting_devices.json` y sus claves en `.env` fuera de un wizard visual de red.
- **Persistencia en Tiempo Real de Geometría Multi-Monitor en `config.json`:** Aunque `config.blueprint.json` incluye la estructura base para preferencias de UI/espaciales, las mejoras de arrastre/animaciones o paneles futuros permanecen en sus respectivas specs.
- **Cambios en `tray_manager.py`, `AppUserModelID` (`"azbadger.akai.assistant.v1"`) o en el Contrato de 4 Campos JSON:** Se mantienen sin modificaciones.
- **Dependencias Externas o Frameworks de Tests Automáticos:** Prohibido añadir librerías nuevas o suites como `pytest`/`unittest`.

---

## 9. Criterios de Finalización y Trazabilidad (QA)

La **Spec 020** se considerará lista para cierre (marcando `[x]` en la Sección 3 de [docs/roadmap.md](../../docs/roadmap.md)) cuando se verifiquen los siguientes criterios de aceptación:

| ID | Bloque | Condición de Prueba | Comportamiento Esperado | RF / RNF |
|---|---|---|---|---|
| **CA-01** | Bloque A | Auditar índice Git, `.gitignore` y archivos en disco tras `git rm --cached` | `.env`, `config.json`, los 4 JSON de `src/akai_brain/` + `.bak`, `*.tmp` y `scratch/` ignorados en `.gitignore`; copias locales del desarrollador 100% intactas | RF-1..RF-3, RNF-4 |
| **CA-02** | Bloque A | Verificar `.env.example` e interactuar por voz (conversación, LTM, escenas) | `.env.example` versionado sin secretos reales; `git status` reporta `working tree clean` tras usar Akai | RF-4, RF-5, RNF-4 |
| **CA-03** | Bloque B | Inspeccionar carpeta `blueprints/` y manifiesto único en el repo | Existen los 5 `.blueprint.json` exactos (`lighting_devices` vacío, `lighting_scenes` solo 4 escenas base, `last_session_context` con `session_turns`, `long_term_memory` vacío, `config` con `schema_version`, `onboarding_completed: false`, `voice_volume: 1.0`, preferencias UI/espaciales) | RF-6, RNF-4 |
| **CA-04** | Bloque B | Borrar los 5 archivos destino (simulación de clone limpio) y arrancar Akai | Auto-Bootstrap crea todos los archivos atómicamente en `< 20 ms` antes de instanciar servicios dependientes, sin errores | RF-7, RNF-1 |
| **CA-05** | Bloque B | Eliminar una clave nueva del blueprint en `config.json` / `lighting_scenes.json` existente con datos previos y arrancar | Migración no destructiva inyecta únicamente la clave faltante manteniendo intactos recuerdos LTM, historial y `modo_cine` | RF-7, RNF-4 |
| **CA-06** | Bloque B | Corromper manualmente un JSON dinámico (`{invalido`) y arrancar Akai | Respalda archivo como `.corrupt.bak`, registra advertencia en `logs/akai.log`, regenera desde blueprint sin popups ni bloqueo | RF-8, RNF-3 |
| **CA-07** | Bloque C | Auditar código fuente, `AGENTS.md`, `SKILL.md` (`akai-os-control`, `akai-screen-view`), `instant_ack.py`, `antigravity_daemon.py` y `magichome_mcp/controller.py` | 0 referencias hardcodeadas a `"Fabricio"`, `"San Francisco, Ciudad de Panamá"`, `8.9897`/`-79.5028` o IPs/MACs personales (`192.168.x.2`, `192.168.x.6`, `<MAC_MONITOR>`, `<MAC_CAMA>`); `AppUserModelID` `"azbadger.akai.assistant.v1"` intacto | RF-9..RF-14, RNF-4 |
| **CA-08** | Bloque C | Probar en entorno limpio (LTM vacía + `devices: {}`) saludo, despedida, clima, comandos truncados, luces y `InstantAckSpeaker` | Saludo/despedida/acuses/re-preguntas neutros sin nombre; clima sin ciudad inventada; luces sin sockets TCP hacia IPs ajenas y respuesta cortés | RF-9..RF-14, RF-24 |
| **CA-09** | Bloque C | Probar en el entorno actual existente (LTM poblada + `lighting_devices.json` con dispositivos + pronombres en LTM) | Paridad funcional 100% transparente: mismo trato personalizado por nombre/pronombres, clima de la ubicación registrada y control físico de luces | RF-9..RF-15 |
| **CA-10** | Bloque D | Probar los 4 casos del Sondeo Pre-Bootstrap (0/3, >=1/3 sin `config.json`, `false`, `true`) | `0/3` $\rightarrow$ `is_first_run=True`; `>=1/3` sin `config.json` $\rightarrow$ fija `onboarding_completed: true` y `False`; `false` $\rightarrow$ `True`; `true` $\rightarrow$ `False` | RF-16 |
| **CA-11** | Bloque D | Ejecutar primer arranque virgen (`0/3`) en modo normal/`--wake` y en `--startup` | Presentación local determinista (`0` tokens LLM, `< 1.5s`), Vivienne TTS, tarjeta `[1]`/`[2]`/`[3]` en `#preview-module` (sin tablas ni LaTeX), `espera_respuesta: true` abre micrófono `LISTENING`, y sella `onboarding_completed: true` | RF-17..RF-21, RF-24, RNF-1, RNF-5 |
| **CA-12** | Bloque D | Probar primer arranque virgen sin internet y primer arranque con `--standby` | Sin red aplica anti-glitch (`STANDBY` sin dock vacío, `onboarding_completed: false`); con `--standby` permanece oculto respetando reposo y difiere bienvenida a primera activación | RF-21, RF-22, RNF-3 |
| **CA-13** | Transversal | Auditar `tray_manager.py`, CPU en reposo, VRAM RTX 2060, dependencias y `logs/akai.log` | `tray_manager.py` sin cambios, `0.00%` CPU en reposo, `0 MB` VRAM, `0` dependencias nuevas y `0` popups del SO | RF-23, RNF-2, RNF-3 |
