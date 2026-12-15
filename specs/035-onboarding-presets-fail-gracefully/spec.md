# Spec 035 — Menú de Primer Inicio (Onboarding Portable), Guía de Antigravity, Presets de Consumo y Manejo Elegante de Errores (*Fail Gracefully*)

**Estado:** Validada (Grill-Me Inicial y Secundario completados)  
**Flujo:** `/sdd-team` (multi-subsistema: Onboarding UI/Backend, Presets/Blueprints, `antigravity_daemon`, `quota_monitor`, Configuración Modular y catálogo *Fail Gracefully*)  
**Referencia de Roadmap:** Sección 13 (`13.1`, `13.2`, `13.3`) de `docs/roadmap.md`  
**Principios rectores:** *Flat Matte Dark Surface Elevation*, *Zero-Bloatware*, Tolerancia a Fallos Silenciosa y Portabilidad Multi-Usuario.

---

## 1. Motivación y Contexto

Hasta ahora, configurar A.K.A.I. en una máquina nueva requiere conocimientos técnicos manuales: crear o editar `.env`, abrir una terminal para autenticar Google Antigravity CLI (`agy`), editar archivos JSON y ajustar perfiles de modelos según el tipo de cuenta del usuario. Esto impide distribuir A.K.A.I. como aplicación portable lista para cualquier usuario final —especialmente usuarios con cuenta gratuita de Google Antigravity— y expone el sistema a bloqueos silenciosos o errores poco claros si falta algún prerrequisito, falla la red o se intenta usar un modelo restringido por la cuenta.

Esta especificación resuelve cuatro necesidades conectadas:
1. **Onboarding Portable en 2 Partes:** Guiar al usuario nuevo mediante una ventana visual independiente (*Flat Matte Dark*), verificando prerrequisitos reales y permitiendo vincular Antigravity (`agy`), configurar opcionalmente `GROQ_API_KEY` y personalizar preferencias iniciales sin tocar archivos manuales ni consolas.
2. **Presets de Consumo Inteligentes:** Permitir elegir entre **Modo Ahorro de Tokens / Eficiente** (`efficient`) y **Modo Inteligencia Máxima / Extendido** (`maximum`), parametrizando dinámicamente los perfiles de razonamiento y los blueprints de memoria/herramientas en `src/akai_brain/` sin exponer etiquetas "Free vs. Pro".
3. **Soporte Real para Cuentas Gratuitas en Monitoreo de Cuota:** Adaptar `src/backend/quota_monitor.py` para interpretar cuentas que únicamente reportan bucket semanal (sin bucket de 5 horas) sin generar errores de parseo ni falsos avisos.
4. **Manejo Elegante de Errores (*Fail Gracefully*):** Proveer un catálogo tipificado de errores en español (causa exacta + pasos de resolución + cero *tracebacks*) tanto en las tarjetas de diagnóstico del Onboarding como durante la operación diaria de Akai, incluyendo *fallback* automático elegante si la cuenta no tiene acceso a `Neon`.

---

## 2. Alcance y Exclusiones

### En alcance
1. **Asistente visual independiente de Onboarding** (`src/frontend/onboarding.html`, `src/frontend/onboarding.js`, `src/frontend/onboarding.css`) en ventana PyWebView exclusiva, con destrucción/liberación total al cerrar o completar.
2. **Orquestación de primer arranque** integrada con la presentación vocal de bienvenida (Spec 020) y bandera CLI `--onboarding`, además de reapertura desde el Panel de Configuración (`⚙`).
3. **Detección, flujo de login y verificación de 0 tokens de `agy`**, validación en vivo y escritura atómica segura de `GROQ_API_KEY` en `.env`, y paso opcional ligero de nombre de usuario, módulos Fast-Path y apps favoritas rápidas (`fast_path_config.json`).
4. **Selector de Presets de Consumo (`efficient` vs `maximum`)** persistido en `config.json`, parametrización dinámica de `REASONING_PROFILES` en `src/backend/antigravity_daemon.py`, renderizado condicional/recortado de blueprints (`src/akai_brain/AGENTS.md` y `src/akai_brain/mcp_config.json`) con preservación estricta de memoria persistente, y cambio de preset desde `⚙`.
5. **Adaptación de `src/backend/quota_monitor.py`** para cuentas sin bucket de 5 horas.
6. **Catálogo tipificado *Fail Gracefully*** para Onboarding y runtime diario, con registro silencioso en `logs/akai.log` y *fallback* automático a `Hydrogen` cuando `Neon` no esté permitido por la cuenta.
7. **Módulo backend puro dedicado** (`src/backend/<dominio>.py`, `<= 850` líneas) conectado mediante fachada IPC en `src/backend/core.py` (`AkaiApi`), manteniendo `requirements.txt` y `src/backend/tray_manager.py` sin cambios innecesarios.

### Fuera de alcance
- Instalador nativo `.exe` / MSI o descarga automática de binarios externos (`agy.exe`) sin acción del usuario.
- Compra, suscripción o gestión de facturación dentro de la interfaz de Akai.
- Reescritura de la lógica interna de comandos Fast-Path existentes o modificación del motor Wake Word / Edge-TTS.
- Eliminación de archivos de memoria existentes del usuario durante actualizaciones de presets.

---

## 3. Usuarios e Historias de Usuario

### Perfiles de Usuario
- **U1 — Usuario Final Nuevo (Portable / Cuenta Gratuita o Estándar):** Persona sin experiencia técnica en terminal o archivos `.env` que ejecuta Akai por primera vez y busca dejarlo listo en pocos minutos cuidando su cuota semanal.
- **U2 — Usuario Avanzado / Cuenta AI Pro o Ultra:** Usuario que desea aprovechar toda la capacidad de razonamiento (`Neon High`) y herramientas completas, o ajustar rápidamente su nombre, módulos y aplicaciones favoritas.
- **U3 — Usuario en Operación Diaria:** Persona que utiliza Akai cotidianamente y requiere diagnósticos claros en español ante cortes de red, expiración de sesión Google, cuota agotada o restricciones de modelo, sin cuelgues ni mensajes técnicos incomprensibles.

### Historias de Usuario
- **HU-01:** Como **U1**, quiero que al iniciar Akai por primera vez me salude por voz si hay conexión y luego me guíe paso a paso en una ventana clara, para configurar todo sin editar `.env` ni abrir la consola.
- **HU-02:** Como **U1**, quiero que si no tengo internet al abrir Akai por primera vez, la aplicación no se quede trabada esperando hablar, sino que abra directamente el asistente y me explique qué falta.
- **HU-03:** Como **U1**, quiero un botón para iniciar sesión con Google y otro para verificar que la conexión funciona sin gastar tokens, para estar seguro de que Antigravity responde antes de terminar.
- **HU-04:** Como **U1 / U2**, quiero elegir entre un modo que ahorre tokens y un modo de máxima inteligencia explicado según mi objetivo (sin tecnicismos de planes comerciales), y poder cambiar esa elección después desde Configuración (`⚙`).
- **HU-05:** Como **U2**, quiero configurar de forma opcional mi nombre, qué módulos de Fast-Path activar y mis apps favoritas rápidas durante el onboarding, sin que sea obligatorio si quiero empezar rápido.
- **HU-06:** Como **U1**, quiero poder elegir *"Configurar después"* si prefiero explorar Akai primero, pero que si cierro la ventana accidentalmente con la `X` antes de decidir, el asistente vuelva a aparecer en el siguiente inicio.
- **HU-07:** Como **U3**, quiero que si falla internet, caduca mi cuenta de Google, falta `agy` o mi cuenta no tiene permiso para `Neon`, Akai me muestre qué pasó y cómo solucionarlo en español claro (y use `Hydrogen` automáticamente si aplica) en lugar de fallar en silencio o mostrar errores de código.

---

## 4. Requerimientos Funcionales (Formato EARS)

### 4.1. Activación, Secuencia de Primer Arranque y Ciclo de Ventana

* **RF-01 (Detección de Primer Arranque y Secuencia con Spec 020):**  
  **CUANDO** Akai inicie y detecte estado de primera ejecución (`is_first_run`, cuando `onboarding_completed` no exista o sea `false` en `config.json`), **EL SISTEMA DEBERÁ** evaluar si hay conectividad y disponibilidad de Edge-TTS:
  1. Si hay red y TTS operativo, **DEBERÁ** reproducir primero la presentación vocal de bienvenida (Spec 020) y a continuación desplegar el Asistente de Primer Inicio.
  2. Si no hay conexión o falla TTS, **DEBERÁ** abrir directamente el Asistente visual de Primer Inicio sin quedar bloqueado en estado `STANDBY`.

* **RF-02 (Apertura Manual vía Configuración y Bandera CLI):**  
  **CUANDO** Akai sea ejecutado con la bandera CLI `--onboarding` o el usuario active la acción de reabrir el asistente desde el Panel Modular de Configuración (`⚙`), **EL SISTEMA DEBERÁ** desplegar el Asistente de Primer Inicio independientemente del valor actual de `onboarding_completed`.

* **RF-03 (Ventana PyWebView Independiente y Liberación de Recursos):**  
  **EL SISTEMA DEBERÁ** renderizar el Asistente de Primer Inicio en una ventana PyWebView independiente y exclusiva (`src/frontend/onboarding.html`, `src/frontend/onboarding.js`, `src/frontend/onboarding.css`) siguiendo estrictamente la estética *Flat Matte Dark Surface Elevation* (superficies grafito/obsidiana mate, bordes *hairline* `1px`, cero tintes borgoña/vino ni halos difusos, rojo puro `#D60B0B`/`#E11D2E` reservado a controles/estados activos e iconografía Boxicons / SVG inline).  
  **CUANDO** el usuario complete, omita o cierre la ventana de Onboarding, **EL SISTEMA DEBERÁ** destruir la ventana y liberar por completo sus recursos visuales para preservar el consumo ~0% de CPU en reposo.

* **RF-04 (Sellado Explícito de `onboarding_completed`):**  
  **EL SISTEMA DEBERÁ** persistir `onboarding_completed = true` en `config.json` **únicamente** cuando el usuario complete el flujo del asistente o seleccione explícitamente la opción de omisión (*"Configurar después"*).  
  **CUANDO** el usuario elija *"Configurar después"*, **EL SISTEMA DEBERÁ** establecer `consumption_preset = "efficient"` por defecto (si no había un preset previamente elegido) para proteger cuentas gratuitas y conservar el estado base de módulos/apps del blueprint.  
  **SI** el usuario cierra la ventana de forma abrupta (botón cerrar `X`, cierre del SO o interrupción previa) sin haber completado ni elegido *"Configurar después"*, **EL SISTEMA NO DEBERÁ** establecer `onboarding_completed = true`.

### 4.2. Flujo del Asistente en 2 Partes

* **RF-05 (Parte 1 — Guía de Prerrequisitos Paso a Paso y Auditoría de Entorno):**  
  **MIENTRAS** el usuario se encuentre en la Parte 1 del asistente, **EL SISTEMA DEBERÁ** presentar de forma clara y secuencial:
  1. Qué requisitos se necesitan antes de sincronizar: instalación de Google Antigravity CLI (`agy`), inicio de sesión con cuenta Google, obtención opcional de API Key de Groq y cualquier otra credencial que exija el stack de voz/servicios vigente en el backend.
  2. El resultado de una auditoría automática del entorno actual que indique visualmente qué requisitos ya están listos y cuáles están pendientes.

* **RF-06 (Parte 2 — Detección de `agy`, Login con Google y Verificación de `0` Tokens):**  
  **CUANDO** el usuario avance a la Parte 2 del asistente, **EL SISTEMA DEBERÁ**:
  1. Detectar automáticamente la disponibilidad del ejecutable `agy` en `PATH`.
  2. Proveer un botón **"Iniciar sesión con Google"** que inicie el flujo oficial de autenticación de `agy` sin exigir interacción manual con la consola.
  3. Proveer un botón **"Verificar conexión"** que ejecute la comprobación de estado/cuota (`agy -p "/usage" --output-format json`, `0` tokens consumidos) y muestre en pantalla si la cuenta está autenticada y operativa o el diagnóstico accionable correspondiente.

* **RF-07 (Parte 2 — Configuración Segura de `GROQ_API_KEY`):**  
  **EL SISTEMA DEBERÁ** incluir un campo opcional para `GROQ_API_KEY` (con opción de mostrar/ocultar) y verificación en vivo contra el servicio de Groq antes de persistir.  
  **SI** el usuario decide dejar vacío u omitir el campo `GROQ_API_KEY`, **EL SISTEMA DEBERÁ** mostrar un aviso claro indicando qué capacidades quedarán limitadas sin dicha clave, permitiendo continuar el asistente sin bloqueo.  
  **CUANDO** se guarden credenciales, **EL SISTEMA DEBERÁ** escribir en `.env` mediante escritura atómica segura preservando intactas todas las demás claves, valores y entradas existentes en el archivo.

* **RF-08 (Parte 2 — Personalización Opcional Ligera: Nombre, Módulos y Apps Fast-Path):**  
  **EL SISTEMA DEBERÁ** ofrecer dentro de la Parte 2 un bloque opcional ligero para definir:
  1. Nombre del usuario, persistido en `src/akai_brain/long_term_memory.json` (`contexto_usuario`) **sin borrar ni alterar** otros recuerdos o entradas previas del usuario.
  2. Activación/desactivación inicial de módulos Fast-Path (`enabled_modules`).
  3. Selector rápido de aplicaciones favoritas mediante chips de sugerencias comunes de Windows con detección rápida de ruta + campo opcional para añadir una aplicación personalizada (`apps` en `fast_path_config.json`).  
  **SI** el usuario omite este bloque opcional, **EL SISTEMA DEBERÁ** conservar o inicializar los valores por defecto seguros del blueprint sin bloquear la finalización.

### 4.3. Presets de Consumo, Blueprints y Monitoreo de Cuota

* **RF-09 (Selector de Presets de Consumo y Parametrización de `REASONING_PROFILES`):**  
  **EL SISTEMA DEBERÁ** presentar en el Onboarding (y mantener editable desde Configuración `⚙`) dos presets orientados al objetivo del usuario, sin etiquetarlos como planes comerciales ("Free vs. Pro"):
  1. **Modo Ahorro de Tokens / Eficiente (`"efficient"`):** parametrizando `REASONING_PROFILES` en `src/backend/antigravity_daemon.py` a `LOW = ("gemini-4-hydrogen-low", "low")` y `HIGH = ("gemini-4-hydrogen-high", "high")`.
  2. **Modo Inteligencia Máxima / Extendido (`"maximum"`):** parametrizando `REASONING_PROFILES` en `src/backend/antigravity_daemon.py` a `LOW = ("gemini-4-hydrogen-high", "high")` y `HIGH = ("gemini-4-neon-high", "high")`.  
  **EL SISTEMA DEBERÁ** persistir la selección en `config.json` bajo `consumption_preset` (`"efficient"` | `"maximum"`) y leerla dinámicamente al resolver los perfiles de razonamiento.

* **RF-10 (Materialización de Blueprints Recortados y Preservación de Memoria):**  
  **CUANDO** se aplique un preset (tanto en la instalación inicial como en un cambio posterior desde Configuración `⚙`), **EL SISTEMA DEBERÁ** materializar en `src/akai_brain/` los artefactos correspondientes al perfil elegido:
  1. Para `"efficient"`: `src/akai_brain/AGENTS.md` compacto (omitiendo la sección completa de *Herramientas de Iluminación Local / Magic Home MCP* y ajustando los textos de modelos a `Hydrogen Low` / `Hydrogen High`) y `src/akai_brain/mcp_config.json` con MCPs opcionales (`magichome-lighting`) desactivados/excluidos por defecto para reducir definiciones de herramientas y contexto por turno.
  2. Para `"maximum"`: `src/akai_brain/AGENTS.md` completo (con sección de Iluminación MCP y referencias `Hydrogen High` / `Neon High`) y `src/akai_brain/mcp_config.json` completo según el blueprint extendido.  
  **EN TODA** re-aplicación o cambio de preset posterior, **EL SISTEMA DEBERÁ** preservar intactos `src/akai_brain/long_term_memory.json` y `src/akai_brain/last_session_context.json` sin sobrescribir ni truncar la memoria acumulada del usuario.

* **RF-11 (Soporte de Cuentas Gratuitas en `quota_monitor.py`):**  
  **CUANDO** `src/backend/quota_monitor.py` reciba datos de `/usage` provenientes de una cuenta gratuita de Antigravity que únicamente contenga el bucket de cuota semanal (sin bucket de 5 horas), **EL SISTEMA DEBERÁ** parsear y reportar el estado de la cuota semanal correctamente sin lanzar excepciones, sin registrar errores de parseo y sin emitir falsos avisos de agotamiento por ausencia del bucket de 5 horas.

* **RF-12 (Cambio de Preset y Acceso al Onboarding desde Configuración `⚙` con Validación de Reinicio):**  
  **EL SISTEMA DEBERÁ** aprovechar las 2 filas libres de la **Página 2** (`data-page="1"`) del Panel Modular de Configuración (`⚙`) —manteniendo exactamente 3 páginas limpias de máx. 3 filas— para exponer:
  1. **Fila 2:** Selector/conmutador del `consumption_preset` vigente (`Eficiente` / `Máximo`).
  2. **Fila 3:** Botón de acción para reabrir el Asistente inicial (*Onboarding*).  
  **CUANDO** el usuario cambie el preset desde Configuración (`⚙`), **EL SISTEMA DEBERÁ** guardar el nuevo preset en `config.json`, actualizar `src/akai_brain/AGENTS.md` y `mcp_config.json` (preservando la memoria LTM) y mostrar una validación breve informando que se requiere reiniciar el sistema para aplicar por completo el cambio, permitiendo elegir entre **"Reiniciar ahora"** (reinicio inmediato de la instancia de Akai) o **"Aplicar después"** (dejar guardado para el próximo reinicio completo de Akai).

### 4.4. Catálogo Tipificado *Fail Gracefully* (Onboarding y Runtime Diario)

* **RF-13 (Catálogo Tipificado de Errores en Español sin Tracebacks):**  
  **EL SISTEMA DEBERÁ** centralizar las incidencias de conectividad, CLI, credenciales y cuota en un catálogo tipificado en español que asocie cada error con: identificador tipificado, mensaje claro de causa exacta, pasos concretos de resolución y **cero *tracebacks*** visibles para el usuario, cubriendo como mínimo los siguientes escenarios:
  1. `agy` no encontrado en `PATH`.
  2. Sesión de Google no autenticada o expirada.
  3. `GROQ_API_KEY` inválida o ausente.
  4. Sin conexión a internet / fallo de red.
  5. Cuota agotada (`429` / `RESOURCE_EXHAUSTED`).
  6. Modelo no permitido por la cuenta.

* **RF-14 (Visualización Accionable en Onboarding):**  
  **CUANDO** ocurra cualquiera de los errores catalogados durante la detección, autenticación, verificación `agy` o validación de `GROQ_API_KEY` dentro del Onboarding, **EL SISTEMA DEBERÁ** renderizar una tarjeta de diagnóstico accionable en español con la causa, pasos de solución y controles apropiados (ej. *Reintentar*, *Ver guía*, *Iniciar sesión con Google*), manteniendo operativa la ventana sin colapsar.

* **RF-15 (Manejo Elegante y Fallback Automático en Runtime Diario):**  
  **CUANDO** ocurra una incidencia catalogada durante el uso diario de Akai (consultas LLM, cuota o red), **EL SISTEMA DEBERÁ**:
  1. Mostrar un mensaje limpio y comprensible en español en el Dock / módulo izquierdo (sin popups del sistema operativo ni *tracebacks*).
  2. Registrar el detalle técnico completo silenciosamente en `logs/akai.log`.
  3. **SI** el error corresponde a un modelo `Neon` no permitido por la cuenta del usuario, aplicar **fallback automático elegante a `Hydrogen`** para responder la solicitud sin interrumpir el flujo del usuario y notificar brevemente la degradación segura.

---

## 5. Requerimientos No Funcionales (RNF)

* **RNF-01 (Modularidad y Restricciones Arquitectónicas):**
  - Toda lógica nueva de backend debe residir en módulo(s) puro(s) dedicado(s) (`src/backend/<dominio>.py`, `<= 850` líneas).
  - `src/backend/core.py` actuará exclusivamente como fachada/pegamento IPC (`AkaiApi`).
  - El frontend de Onboarding (`onboarding.html`, `onboarding.js`, `onboarding.css`) debe usar HTML/CSS/JS nativo sin bundlers ni librerías externas.
  - `src/backend/tray_manager.py` debe permanecer intacto salvo causa técnica estrictamente justificada.

* **RNF-02 (Zero-Bloatware y Subprocesos Silenciosos en Windows):**
  - Cero nuevas dependencias en `requirements.txt`.
  - Todo subproceso Windows (`agy`, verificación de `PATH`, autenticación) debe ejecutarse con `creationflags=0x08000000` (`CREATE_NO_WINDOW`) para no abrir jamás ventanas de consola visibles.
  - Ninguna operación de red o subproceso en Onboarding ni en runtime puede bloquear el hilo principal de PyWebView.

* **RNF-03 (Seguridad y Privacidad de Credenciales):**
  - Las claves de API nunca se guardan en `config.json` ni se imprimen en texto plano en `logs/akai.log` o en mensajes de error al usuario.
  - La escritura en `.env` debe ser atómica y preservar claves previas no gestionadas por el asistente.

* **RNF-04 (Calidad Verificable y QA Baseline):**
  - El proyecto completo debe superar `tools/qa_baseline.py --all --strict-tray --strict-reqs` sin nuevas advertencias de modularidad ni violaciones de privacidad/higiene.
  - La lógica pura (catálogo de errores, escritura atómica de `.env`, parametrización de presets, renderizado de blueprints con preservación de memoria, parseo de `quota_monitor` sin bucket 5h y sellado de `onboarding_completed`) debe quedar cubierta por pruebas deterministas en `unittest` (`0` dependencias externas).

---

## 6. Casos de Uso y Casos Límite

### Casos de Uso Principales
1. **CU-01 (Primer Inicio Portable Feliz):** Usuario descarga Akai por primera vez (`is_first_run`). Con internet y TTS disponibles, escucha la presentación Spec 020; acto seguido se abre la ventana de Onboarding. Revisa Parte 1, pasa a Parte 2, detecta `agy` en `PATH`, verifica conexión con Google (`0` tokens), ingresa y valida `GROQ_API_KEY`, elige **Modo Ahorro de Tokens / Eficiente**, opcionalmente agrega su nombre y finaliza. Se sella `onboarding_completed = true`, se destruye la ventana y Akai queda operativo en reposo.
2. **CU-02 (Primer Inicio Offline):** Usuario abre Akai sin internet. La comprobación previa detecta ausencia de red/TTS, omite el bloqueo de Spec 020 y abre directamente el Onboarding mostrando tarjetas diagnósticas claras en español cuando intenta verificar servicios externos.
3. **CU-03 (Omisión Explícita vs. Cierre Abrupto):** Si el usuario pulsa *"Configurar después"*, se sella `onboarding_completed = true` y la ventana se destruye. Si cierra la ventana con `X` en mitad del proceso, `onboarding_completed` permanece `false` y el asistente volverá a mostrarse en el siguiente arranque.
4. **CU-04 (Cambio de Preset Posterior desde `⚙`):** Un usuario que inició en `"efficient"` adquiere acceso extendido y cambia desde Configuración (`⚙`) a `"maximum"`. `config.json` actualiza `consumption_preset`, `REASONING_PROFILES` pasa a `Hydrogen High` + `Neon High`, `src/akai_brain/AGENTS.md` y `mcp_config.json` se actualizan al blueprint completo, y `long_term_memory.json` + `last_session_context.json` permanecen exactamente iguales.
5. **CU-05 (Cuenta sin Acceso a `Neon` en Runtime):** Usuario tiene configurado `"maximum"` pero su cuenta actual rechaza `Neon`. Al hacer una petición profunda, Akai captura el rechazo catalogado, registra el detalle en `logs/akai.log`, ejecuta *fallback* automático a `Hydrogen` y muestra un aviso limpio en el Dock / módulo izquierdo sin tracebacks.
6. **CU-06 (Reapertura Manual):** Usuario ejecuta Akai con `--onboarding` o pulsa el botón de reabrir asistente en Configuración (`⚙`) para volver a verificar `agy` o actualizar su `GROQ_API_KEY`.

### Casos Límite (Edge Cases)
- **CL-01:** `.env` preexistente con claves adicionales (ej. llaves de terceros o comentarios del usuario) o permisos de lectura/escritura restrictivos -> preservación íntegra de otras variables o mensaje tipificado si no se puede escribir.
- **CL-02:** `agy` no instalado o instalado fuera de `PATH` -> tarjeta tipificada con causa exacta e instrucciones para instalarlo / añadirlo al `PATH`.
- **CL-03:** `agy -p "/usage" --output-format json` devuelve estructura válida pero solo con bucket semanal (sin bucket de 5h), o devuelve salida no JSON / vacía / timeout -> `quota_monitor.py` interpreta limpiamente la ausencia de bucket 5h como comportamiento válido en cuentas gratuitas; si falla el formato o hay timeout, aplica catálogo *Fail Gracefully* sin colapsar.
- **CL-04:** `GROQ_API_KEY` omitida vs ingresada con espacios accidentales vs revocada/inválida (`401`) vs caída de red durante validación -> trim seguro, distinción clara entre clave inválida y falta de red, y continuación permitida si se omite.
- **CL-05:** `src/akai_brain/long_term_memory.json` o `last_session_context.json` ya contienen historial del usuario cuando se cambia o re-aplica preset -> ambos archivos deben permanecer bit a bit intactos (o sin pérdida alguna de datos).
- **CL-06:** `fast_path_config.json` inexistente en primer arranque vs existente con personalizaciones previas al reabrir `--onboarding` -> no destruir configuraciones previas válidas de rutinas o apps al reabrir.
- **CL-07:** Invocación concurrente o doble apertura del Onboarding (por ejemplo clic repetido en `⚙`) -> reutilizar o enfocar la ventana existente sin duplicar instancias PyWebView.

---

## 7. Criterios de Aceptación Medibles

1. **Secuencia de Primer Arranque Validada:** En primer arranque con red+TTS se ejecuta bienvenida Spec 020 seguida del Onboarding; en primer arranque offline o sin TTS el Onboarding abre directamente sin bloqueo en `STANDBY`.
2. **Sellado Estricto de Estado:** `onboarding_completed = true` se escribe en `config.json` únicamente tras completar el flujo o pulsar *"Configurar después"*; cerrar con `X` mantiene `onboarding_completed` sin sellar.
3. **Ciclo de Vida y Estética de Ventana:** La ventana independiente cumple *Flat Matte Dark Surface Elevation* (sin halos ni tintes borgoña/vino) y libera su instancia PyWebView al cerrarse (`~0%` CPU en reposo).
4. **Detección, Login y Verificación `agy`:** Detección automática en `PATH`, botón de login con Google operativo y verificación vía `agy -p "/usage" --output-format json` (`0` tokens) funcionando con `CREATE_NO_WINDOW`.
5. **Escritura Atómica de `.env` y Groq Opcional:** Validar/guardar `GROQ_API_KEY` preserva `100%` de las claves previas en `.env`; omitir `GROQ_API_KEY` muestra aviso informativo y permite finalizar.
6. **Presets y Preservación de Memoria:** Elegir o cambiar entre `"efficient"` y `"maximum"` actualiza `config.json`, parametriza `REASONING_PROFILES`, materializa los blueprints correspondientes en `src/akai_brain/` (`AGENTS.md` y `mcp_config.json`) y deja `long_term_memory.json` y `last_session_context.json` `100%` intactos.
7. **Cuota Gratuita Sin Errores:** `quota_monitor.py` procesa respuestas `/usage` sin bucket de 5h con `0` excepciones y `0` falsos avisos de agotamiento.
8. **Catálogo *Fail Gracefully* Completo:** Los 6 escenarios mínimos obligatorios (`agy` ausente, sesión no autenticada/expirada, Groq inválida/ausente, sin internet, cuota `429`/`RESOURCE_EXHAUSTED`, modelo no permitido) muestran diagnósticos limpios en español con `0` tracebacks en UI, registro completo en `logs/akai.log` y *fallback* automático a `Hydrogen` cuando `Neon` sea rechazado.
9. **QA Gate y Modularidad:** `tools/qa_baseline.py --all --strict-tray --strict-reqs` devuelve `VEREDICTO: PASS` con `0` advertencias nuevas de modularidad, `0` dependencias nuevas en `requirements.txt` y suite `unittest` aprobada al `100%`.
