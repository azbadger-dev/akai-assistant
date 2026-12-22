# Spec 038 — Instalador Portable / Setup Wizard Guiado de Despliegue

> **Referencia en Roadmap:** Sección 16 (`Instalador Portable / Setup Wizard Guiado de Despliegue (Hito Final de Portabilidad — Post-Onboarding)`)  
> **Nivel SDD:** `/sdd-team` (multi-subsistema: empaquetado/build Inno Setup 6, provisión de runtime/dependencias, integración SO, desinstalación y arranque encadenado)  
> **Base constitucional:** `docs/constitution.md` (Zero-Bloatware, sin Electron/Tauri, `CREATE_NO_WINDOW`, sin `tasklist`, código abierto editable y actualizable con `git pull`).

---

## 1. Contexto y Objetivo

Tras completar el Menú de Primer Inicio y su pulido visual y de flujo (Specs 035, 036 y 037), **A.K.A.I.** cuenta con un arranque interactivo guiado dentro de la aplicación, pero su despliegue inicial en una computadora nueva aún depende de pasos manuales en consola (`git clone`, instalación manual de Python, creación de `.venv`, `pip install` y registro manual).

El objetivo de esta especificación es cerrar el ciclo de portabilidad mediante un **Setup Wizard visual clásico de Windows (`.exe` nativo basado en Inno Setup 6)** que:

1. Permita a cualquier usuario instalar A.K.A.I. en una máquina Windows 10/11 virgen (incluido *Windows Sandbox*) sin abrir consolas negras CMD ni exponer archivos `.bat` en el escritorio.
2. Mantenga el código fuente abierto y editable en la carpeta elegida por el usuario (con soporte opcional para vincular el repositorio Git remoto y actualizar mediante `git pull` + reinicio).
3. Automatice de forma silenciosa y resiliente los prerrequisitos nativos (VC++ x64, WebView2, Python 3.11.9 embebido sin caer en el stub de Microsoft Store, entorno `.venv`, dependencias `pip` y modelos base de OpenWakeWord).
4. Conecte de manera continua con la **1.ª presentación de bienvenida**, el **Onboarding**, el reinicio `--post-onboarding`, la **2.ª presentación interactiva** y la residencia silenciosa en el **System Tray**.
5. Proporcione un **desinstalador limpio y seguro** que cierre instancias activas sin `tasklist`, elimine la integración de sistema y permita elegir si conservar o borrar los datos personales.

---

## 2. Alcance (In-Scope / Out-of-Scope)

### 2.1. In-Scope (Dentro del Alcance)
*   Script reproducible de compilación del instalador basado en **Inno Setup 6** (`ISCC.exe`), incluyendo instalación limpia de Inno Setup 6 en el entorno de build si no está presente.
*   Reglas de exclusión en `.gitignore` para artefactos pesados generados durante el empaquetado (`installer/dist/`, `installer/cache/`, `*.exe`).
*   Payload limpio de código fuente y activos empaquetado dentro del `.exe` instalador, libre de secretos, cachés o datos personales.
*   Asistente visual en español con selección de ruta de instalación por usuario (`%LOCALAPPDATA%\Akai` por defecto), opción de vinculación Git para `git pull` y progreso real paso a paso sin ventanas negras CMD (`CREATE_NO_WINDOW`).
*   Detección y provisión condicional de prerrequisitos del sistema (Visual C++ Redistributable x64 y Microsoft Edge WebView2 Runtime) con elevación UAC puntual únicamente cuando falten.
*   Detección estricta de Python 3.11 real (ignorando `WindowsApps\python.exe`) e instalación silenciosa del instalador oficial **Python 3.11.9 (`amd64`)** embebido dentro del `.exe` si falta.
*   Creación de `.venv`, instalación de `requirements.txt`, pre-descarga de modelos base de OpenWakeWord, creación del marcador `src/akai_brain/.git` de `0` bytes e integración nativa de sistema (Menú Inicio, Startup silencioso con `pythonw.exe` e iconos oficiales).
*   Manejo de fallos por paso con diagnóstico claro en español y botón **Reintentar paso** sin reiniciar todo el wizard.
*   Arranque encadenado opcional post-Finalizar hacia el flujo de presentaciones + Onboarding + System Tray.
*   Desinstalador nativo registrado en *Aplicaciones instaladas* de Windows con cierre ordenado de procesos y preservación o borrado total opcional de datos personales.

### 2.2. Out-of-Scope (Fuera del Alcance)
*   Empaquetado congelado monolítico del código Python mediante PyInstaller, cx_Freeze o Nuitka (violaría la editabilidad en caliente y actualizaciones con `git pull`).
*   Migración o envoltura del instalador o de la aplicación en Electron, Tauri, NW.js u otros runtimes pesados.
*   Instalación automática de Git for Windows o de Antigravity CLI (`agy.exe`) dentro del instalador (el primero es opcional para `git pull`; el segundo pertenece al Onboarding de la app).
*   Soporte para sistemas operativos distintos de Windows 10/11 x64 (`amd64`) o arquitecturas x86 de 32 bits / ARM64.
*   Firma digital comercial con certificado EV/OV de pago (el instalador debe operar sin requerir firma paga, aunque respete estándares nativos de Windows).

---

## 3. Usuarios e Historias de Usuario

*   **Usuario Final (PC Virgen / Sin Experiencia Técnica):**
    *   *Como usuario final en una computadora nueva*, quiero ejecutar un único instalador visual estándar de Windows, elegir dónde instalar A.K.A.I., ver en español qué se está preparando sin ver ventanas negras de consola y pulsar *Finalizar* para que Akai arranque directo con su bienvenida y Onboarding.
    *   *Como usuario final*, quiero que si se corta mi conexión a internet durante la descarga de dependencias o modelos de voz, el instalador me explique claramente qué ocurrió y me permita reintentar ese paso sin perder todo el avance.
    *   *Como usuario final*, quiero poder desinstalar A.K.A.I. desde *Aplicaciones instaladas* de Windows eligiendo si conservo mi configuración, claves `.env` y memorias, o si borro todo por completo.
*   **Usuario Avanzado / Desarrollador (Evolución Continua):**
    *   *Como usuario avanzado*, quiero que la carpeta instalada mantenga el código fuente editable (sin archivos congelados ni atributos `ReadOnly`) y me ofrezca vincular el repositorio Git durante la instalación para poder actualizar A.K.A.I. con `git pull` y un reinicio.
    *   *Como desarrollador del proyecto*, quiero un comando/script reproducible para compilar el `.exe` del Setup Wizard desde el repositorio sin incluir mis archivos privados (`.env`, `config.json`, memorias LTM ni `.venv`) dentro del instalador.

---

## 4. Requerimientos Funcionales (Formato EARS)

### RF-01 — Motor Nativo del Setup Wizard e Higiene de Build
*   **EL SISTEMA DE INSTALACIÓN DEBERÁ** construirse sobre **Inno Setup 6** generando un ejecutable clásico nativo de Windows (`Akai-Setup.exe`) registrado como **`A.K.A.I. OS Assistant`** en *Aplicaciones instaladas* de Windows, sin dependencias de Electron, Tauri ni frameworks web pesados.
*   **EL PROYECTO DEBERÁ** incluir un script reproducible de compilación del instalador que verifique la presencia de `ISCC.exe` (Inno Setup 6 Compiler) en el entorno de compilación y, si falta, realice una instalación limpia y automatizada de Inno Setup 6 antes de compilar.
*   **EL REPOSITORIO DEBERÁ** mantener ignorados en `.gitignore` todos los binarios y cachés pesados del proceso de empaquetado (`installer/dist/`, `installer/cache/` y artefactos `*.exe`), impidiendo que el ejecutable compilado o instaladores embebidos entren al control de versiones.

### RF-02 — Empaquetado Limpio del Payload y Editabilidad del Código
*   **AL COMPILAR EL INSTALADOR, EL SISTEMA DE BUILD DEBERÁ** empaquetar dentro del `.exe` exclusivamente el árbol de código fuente y recursos limpios del proyecto (`src/backend/`, `src/frontend/`, `src/akai_brain/`, `models/`, `blueprints/`, `tools/`, `assets/`, `requirements.txt`, `.env.example`, `.gitignore` y documentación de base necesaria).
*   **EL PAYLOAD EMPAQUETADO NO DEBERÁ** contener ningún secreto, dato personal ni artefacto generado localmente: quedan estrictamente excluidos `.env`, `config.json`, `src/akai_brain/long_term_memory.json`, `src/akai_brain/last_session_context.json`, `src/akai_brain/fast_path_config.json`, `src/akai_brain/lighting_*.json`, `src/akai_brain/tuya_devices.json`, `src/akai_brain/mcp_config.json`, `.venv/`, `logs/`, `__pycache__/`, `*.pyc`, `*.bak` y `USER.md`.
*   **AL DESPLEGAR LOS ARCHIVOS EN LA CARPETA DE DESTINO, EL WIZARD DEBERÁ** asegurar que el árbol instalado permanezca abierto, legible y editable por el usuario (sin atributos `ReadOnly` en archivos fuente o carpetas) y crear el archivo marcador vacío de `0` bytes `src/akai_brain/.git` para preservar la frontera de aislamiento cognitivo de `agy.exe`.

### RF-03 — Ruta por Defecto por Usuario y Elevación UAC Puntual
*   **EL WIZARD DEBERÁ** proponer `%LOCALAPPDATA%\Akai` como carpeta de instalación predeterminada y presentar un selector de directorio editable para que el usuario elija cualquier ruta válida de destino.
*   **CUANDO** la ruta de destino tenga permisos de escritura para el usuario estándar y los prerrequisitos de sistema ya estén instalados, **EL WIZARD DEBERÁ** completar toda la instalación (despliegue, Python per-user, `.venv`, dependencias y accesos directos) **sin solicitar elevación de Administrador (UAC)**.
*   **CUANDO** el usuario elija una ruta que requiera permisos de Administrador o falte alguno de los prerrequisitos de sistema (Visual C++ Redistributable x64 o Microsoft Edge WebView2 Runtime), **EL WIZARD DEBERÁ** solicitar elevación UAC de forma puntual únicamente para completar la acción que exige privilegios elevados.

### RF-04 — Detección y Provisión de Prerrequisitos Nativos (VC++ x64 y WebView2 Embebidos)
*   **EL WIZARD DEBERÁ** embeber dentro de `Akai-Setup.exe`, junto con Python 3.11.9, los instaladores oficiales de **Visual C++ Redistributable x64** y **Microsoft Edge WebView2 Bootstrapper/Runtime** para maximizar la resiliencia offline del Paso 2 (aceptando el incremento de peso de ~26 MB).
*   **ANTES DE CONFIGURAR PYTHON O LA INTERFAZ, EL WIZARD DEBERÁ** verificar la presencia de:
    1. **Visual C++ Redistributable x64** (`msvcp140.dll` / claves oficiales en Registro).
    2. **Microsoft Edge WebView2 Runtime** verificando claves de Registro en `HKLM`, `HKCU` y la ruta nativa del runtime en sistema.
*   **CUANDO** falte Visual C++ Redistributable x64 o WebView2 Runtime, **EL WIZARD DEBERÁ** ejecutar su instalación silenciosa desde el paquete embebido solicitando UAC puntual si es necesario.
*   **SI** el instalador de WebView2 Runtime retorna el código `0x80040902` (equivalente con signo `-2147219198`, *"ya se encuentra instalada una versión igual o superior"*), **EL WIZARD DEBERÁ** interpretarlo como éxito y continuar el flujo sin abortar ni mostrar error.

### RF-05 — Detección Anti-Stub e Instalación Oficial Visible (`/passive`) de Python 3.11.9 Embebido
*   **EL WIZARD DEBERÁ** incluir embebido dentro del `.exe` el instalador oficial de **Python 3.11.9 (`amd64`)** para poder provisionarlo sin depender de descargas de internet.
*   **AL BUSCAR PYTHON EN EL SISTEMA, EL WIZARD DEBERÁ** validar estrictamente que exista un intérprete real de **Python 3.11.x (`64-bit`)** ejecutable y funcional, descartando expresamente el alias/stub de Microsoft Store ubicado en `WindowsApps\python.exe` (o cualquier stub que redirija a Microsoft Store / retorne salida vacía o código de tienda).
*   **SI** no se detecta un Python 3.11 real en el sistema, **EL WIZARD DEBERÁ** ejecutar por usuario (*per-user*) el instalador oficial de **Python 3.11.9 (`amd64`)** embebido en modo **`/passive`** (mostrando la ventana oficial de progreso de Python sin requerir interacción manual), y retornar automáticamente al asistente de A.K.A.I. al finalizar.

### RF-06 — Creación de `.venv`, Dependencias, Modelos Base de Audio y Cero Consola Negra
*   **TODOS** los subprocesos y scripts auxiliares ejecutados durante la instalación (creación de `.venv`, `pip install`, descarga de modelos OpenWakeWord, integración de sistema y vinculación Git) **DEBERÁN** ejecutarse de manera oculta sin ventanas negras CMD (`CREATE_NO_WINDOW`), redirigiendo su avance hacia la interfaz del wizard.
*   **TRAS** asegurar Python 3.11 real, **EL WIZARD DEBERÁ** realizar en secuencia con barra/estado de progreso real en español:
    1. **Paso 1:** Despliegue de archivos base del payload limpio y creación del marcador `src/akai_brain/.git` (`0` bytes).
    2. **Paso 2:** Verificación/provisión de prerrequisitos (VC++ x64, WebView2) e instalación de Python 3.11.9 si faltaba.
    3. **Paso 3:** Creación del entorno virtual `.venv`, instalación completa de `requirements.txt` (incluyendo `pystray`, `pillow` y `psutil`) y pre-descarga por red de los modelos base de **OpenWakeWord** (`melspectrogram` y `embedding_model`) necesarios para cargar `models/oye_akai.onnx` desde el primer arranque (sin empaquetar cientos de MB de *wheels* offline dentro de `Akai-Setup.exe`; ante fallos de red se utiliza **`Reintentar paso`**).
    4. **Paso 4:** Integración nativa del sistema, vinculación Git opcional y preparación final.
*   **MIENTRAS** `pip` instala dependencias, **EL WIZARD DEBERÁ** evaluar el éxito según el código de salida del proceso y la disponibilidad real de los paquetes, tolerando mensajes informativos o advertencias en `stderr` (como avisos de versión de `pip`) sin generar falsos abortos.

### RF-07 — Integración Nativa de Sistema (Cero `.bat` en Escritorio) y Vinculación Git Opcional
*   **EL WIZARD DEBERÁ** registrar la aplicación en Windows utilizando `tools/setup_system_integration.py` (o equivalente integrado silencioso) para crear:
    *   Acceso directo oficial en el **Menú Inicio** con el icono oficial de A.K.A.I. apuntando al arranque silencioso vía `.venv\Scripts\pythonw.exe`.
    *   Entrada en **Startup** de Windows (registro por usuario) ejecutando A.K.A.I. en segundo plano mediante `.venv\Scripts\pythonw.exe`.
*   **EL WIZARD NO DEBERÁ** crear ningún archivo `.bat`, `.cmd` ni lanzador de consola visible en el Escritorio del usuario; cualquier script auxiliar necesario permanecerá encapsulado internamente dentro de la carpeta instalada.
*   **EL WIZARD DEBERÁ** ofrecer al usuario una opción explícita (por ejemplo, casilla de verificación en página de opciones) para **inicializar y vincular el repositorio Git remoto** en la carpeta instalada:
    *   **CUANDO** el usuario active dicha opción y `git` esté disponible en el sistema, **EL WIZARD DEBERÁ** inicializar la raíz Git de la carpeta instalada vinculándola mediante HTTPS público a `https://github.com/azbadger-dev/akai-assistant.git` en la rama **`main`** (sin exigir llaves SSH en PCs nuevas ni alterar el marcador `src/akai_brain/.git` o los datos locales ignorados en `.gitignore`), dejando el directorio listo para futuras actualizaciones con `git pull` + reinicio.
    *   **SI** `git` no está instalado en el sistema cuando el usuario seleccione o consulte la opción, **EL WIZARD DEBERÁ** informar de forma clara en español que Git no está presente y continuar la instalación sin fallar ni forzar la descarga de Git.

### RF-08 — Recuperación *Fail Gracefully* con Reintento de Paso
*   **SI** cualquiera de los pasos críticos posteriores al despliegue (descarga de prerrequisitos, creación de `.venv`, `pip install`, pre-descarga de modelos OpenWakeWord, registro de integración o vinculación Git) falla por error de red, bloqueo temporal o timeout, **EL WIZARD DEBERÁ**:
    1. Detener el avance automático sin cerrar abruptamente el asistente.
    2. Mostrar un diagnóstico claro en español indicando exactamente qué paso falló y la causa resumida legible.
    3. Ofrecer un botón **`Reintentar paso`** que re-ejecute únicamente desde el paso fallido sin obligar al usuario a reiniciar todo el instalador desde cero (además de registrar el detalle técnico en un log de instalación local).

### RF-09 — Arranque Encadenado Post-Finalizar
*   **EN LA PANTALLA FINAL DEL WIZARD, EL SISTEMA DEBERÁ** presentar una casilla opcional marcada por defecto con la etiqueta **"Iniciar A.K.A.I. al finalizar"**.
*   **CUANDO** el usuario pulse **Finalizar** con dicha casilla marcada, **EL WIZARD DEBERÁ** lanzar de forma silenciosa y desacoplada `.venv\Scripts\pythonw.exe src/backend/core.py` con directorio de trabajo en la carpeta instalada, desencadenando automáticamente el flujo continuo ya existente en A.K.A.I.:
    1. Reproducción de la **1.ª presentación de bienvenida**.
    2. Apertura automática del **Menú de Primer Inicio (Onboarding)**.
    3. Tras completar el Onboarding, reinicio automático con `--post-onboarding`.
    4. Ejecución de la **2.ª presentación interactiva** (recolección LTM de nombre, rutas y hábitos) y paso a estado residente en el **System Tray**.

### RF-10 — Desinstalador Limpio con Opción de Conservación de Datos
*   **EL INSTALADOR DEBERÁ** registrar un desinstalador oficial bajo el nombre **`A.K.A.I. OS Assistant`** accesible desde **Aplicaciones instaladas / Configuración de Windows** y desde el menú/carpeta de desinstalación de Inno Setup.
*   **AL INICIAR LA DESINSTALACIÓN, EL DESINSTALADOR DEBERÁ**:
    1. Detectar y cerrar de forma ordenada cualquier proceso activo de A.K.A.I. ejecutándose desde la carpeta instalada (respetando el Mutex de instancia única / procesos vinculados a la ruta instalada mediante mecanismos nativos o API de Windows, **sin utilizar `tasklist`** ni matar procesos ajenos de Python fuera de la instalación).
    2. Eliminar los accesos directos del Menú Inicio, la entrada de Startup silencioso y el registro de aplicación en Windows.
    3. Presentar al usuario una **elección explícita y clara en español** entre:
       *   **Conservar mis datos personales y configuración** (preservando `.env`, `config.json`, `src/akai_brain/long_term_memory.json`, `src/akai_brain/last_session_context.json`, `src/akai_brain/fast_path_config.json`, `src/akai_brain/lighting_*.json` y archivos de configuración/memoria de usuario, eliminando código, `.venv`, cachés y accesos directos).
       *   **Borrado 100% completo** (eliminar toda la carpeta instalada, incluidos datos personales, configuraciones, `.venv`, logs y restos, sin dejar carpetas vacías ni entradas huérfanas).

---

## 5. Requerimientos No Funcionales (RNF)

*   **RNF-01 — Zero-Bloatware y Fidelidad Constitucional:** Cero frameworks de escritorio pesados (prohibido Electron/Tauri) y cero procesos residentes adicionales del instalador tras finalizar la instalación.
*   **RNF-02 — Idioma y Experiencia Nativa:** Toda la interfaz del wizard y del desinstalador, mensajes de progreso, advertencias y diagnósticos de error deben presentarse en **español claro**, manteniendo coherencia visual limpia y nativa de Windows.
*   **RNF-03 — Cero Ventanas Negras de Consola:** Ninguna etapa de instalación, compilación de entorno, integración o desinstalación puede mostrar destellos o ventanas de `cmd.exe` o `powershell.exe` al usuario (`CREATE_NO_WINDOW` / ejecución oculta).
*   **RNF-04 — Seguridad y Privacidad del Build:** El instalador generado nunca debe incluir credenciales, API keys (`.env`), historial de usuario (`USER.md`), memorias personales ni bases de datos locales.
*   **RNF-05 — Tolerancia a Rutas con Espacios y Caracteres Unicode:** Todas las invocaciones internas entre el wizard, Python, `.venv`, `pip`, `git` y accesos directos deben citar correctamente las rutas para funcionar sin fallos en rutas con espacios y acentos (ej. `C:\Users\José María\Mis Programas\A.K.A.I.`).
*   **RNF-06 — Determinismo y Reproducibilidad del Empaquetado:** Cualquier desarrollador debe poder regenerar el `.exe` instalador en un entorno Windows limpio ejecutando un único punto de entrada documentado que valide o instale Inno Setup 6 y verifique que el payload generado cumple la lista blanca/negra de archivos.

---

## 6. Casos de Uso, Casos Límite y Modos de Fallo (*Fail Gracefully*)

### CU-01 — Instalación Limpia en Windows 10/11 Virgen (Windows Sandbox)
*   **Escenario:** PC sin Visual C++ x64, sin WebView2 Runtime, sin Python real (solo alias `WindowsApps\python.exe`), sin Git y sin datos previos.
*   **Comportamiento esperado:** El wizard despliega el payload en `%LOCALAPPDATA%\Akai`, solicita UAC puntual para VC++ x64 y WebView2 (tolerando `0x80040902` si alguno ya existe), detecta que `WindowsApps\python.exe` es un stub de tienda, instala Python 3.11.9 embebido por usuario sin internet, crea `.venv`, instala `requirements.txt` (con internet), descarga modelos base de OpenWakeWord, registra Menú Inicio y Startup, y al pulsar *Finalizar* inicia la 1.ª presentación + Onboarding.

### Caso Límite 1 — Sin Internet Durante `pip` o Descarga de Modelos OpenWakeWord
*   **Situación:** El usuario llega al Paso 3 sin conexión a internet (o con caída temporal de red durante `pip install` o la descarga de `melspectrogram`/`embedding_model` de OpenWakeWord).
*   **Comportamiento esperado:** Los Pasos 1 y 2 (payload + Python 3.11.9 embebido) completan normalmente offline. Al fallar el Paso 3 por red, el wizard no cierra ni borra lo ya instalado, muestra el mensaje en español (*"No se pudo conectar para descargar las dependencias o modelos de voz. Verifica tu conexión a internet e inténtalo nuevamente."*) y habilita el botón **`Reintentar paso`** para retomar directamente el Paso 3 en cuanto vuelva la red.

### Caso Límite 2 — Permisos Restringidos en Carpeta Elegida
*   **Situación:** El usuario cambia la ruta predeterminada `%LOCALAPPDATA%\Akai` a una ruta protegida (ej. `C:\Program Files\Akai`) o a una carpeta sin permisos de escritura / marcada como solo lectura.
*   **Comportamiento esperado:** El wizard detecta antes de iniciar el despliegue si la ruta elegida carece de permisos de escritura para el usuario actual. Si requiere elevación o es inválida/no escribible, informa en español al usuario solicitando elegir otra carpeta escribible o confirmar el acceso elevado requerido, evitando fallos a mitad de la copia o fallos posteriores al intentar crear `.venv` y escribir `config.json`/logs.

### Caso Límite 3 — Rutas con Espacios y Acentos / Caracteres Especiales
*   **Situación:** La ruta de usuario o la carpeta elegida contiene espacios y tildes (ej. `C:\Users\María José\Mi Escritorio\Akai OS`).
*   **Comportamiento esperado:** El despliegue del payload, la llamada a `python.exe -m venv`, `pip install`, el script de descarga de OpenWakeWord, los accesos directos de Menú Inicio/Startup y el arranque post-Finalizar entrecomillan todas las rutas y soportan UTF-8 sin truncar argumentos ni corromper rutas en Windows.

### Caso Límite 4 — Reinstalación o Actualización Sobre Carpeta Existente
*   **Situación:** El usuario ejecuta nuevamente `Setup.exe` apuntando a una carpeta donde A.K.A.I. ya estaba instalado y existen `.env`, `config.json`, memorias LTM y procesos posiblemente abiertos.
*   **Comportamiento esperado:**
    1. Si existe una instancia activa de A.K.A.I. en esa ruta, se solicita/ejecuta el cierre ordenado previo antes de reemplazar archivos de código.
    2. Los archivos personales existentes (`.env`, `config.json`, `src/akai_brain/long_term_memory.json`, `last_session_context.json`, `fast_path_config.json`, `lighting_*.json`) **nunca son sobrescritos ni eliminados**.
    3. El código fuente se actualiza limpiamente, se reutiliza el `.venv` existente si emplea un Python 3.11 válido (ejecutando `pip install -r requirements.txt` para asegurar dependencias) y solo se recrea limpio si está dañado o cambió la versión base de Python, conservando la integridad del marcador `src/akai_brain/.git`.

### Caso Límite 5 — Cancelación en Medio de la Instalación
*   **Situación:** El usuario pulsa *Cancelar* mientras está en progreso el despliegue, la instalación de Python embebido o el Paso 3 (`.venv` / `pip`).
*   **Comportamiento esperado:** El wizard solicita confirmación breve de cancelación, termina limpiamente el subproceso en curso sin dejar procesos huérfanos en segundo plano y revierte o limpia los artefactos parciales de esa sesión (sin dejar accesos directos rotos en Menú Inicio/Startup ni archivos corruptos), preservando cualquier dato personal previo si se trataba de una reinstalación.

### Caso Límite 6 — Conflictos entre `src/akai_brain/.git` y la Raíz Git para `git pull`
*   **Situación:** El usuario activa la vinculación Git para habilitar `git pull`, pero la carpeta `src/akai_brain/.git` es un archivo marcador de `0` bytes para aislar el contexto de `agy.exe`, y `.gitignore` excluye `src/akai_brain/.git` y archivos de estado locales.
*   **Comportamiento esperado:** Al inicializar/vincular el repositorio en la raíz de la carpeta instalada (`{app}`), el wizard asegura que `src/akai_brain/.git` (archivo vacío) permanezca ignorado por el `.gitignore` raíz y no sea tratado como submódulo ni cause errores de `git status` / `git pull` / `git reset`, permitiendo que futuros `git pull` actualicen el código sin tocar `src/akai_brain/.git` ni las memorias locales.

### Caso Límite 7 — Stub de Python de Microsoft Store Presente
*   **Situación:** Windows 11 contiene `%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe` (alias de Microsoft Store) pero no tiene Python 3.11 real instalado.
*   **Comportamiento esperado:** La rutina de detección descarta el alias de `WindowsApps`, determina correctamente que falta Python 3.11 real e instala automáticamente el paquete embebido **Python 3.11.9 (`amd64`)**, utilizando posteriormente esa ruta real (no el alias) para crear `.venv`.

---

## 7. Criterios de Aceptación Verificables

*   **CA-01 (Compilación Reproducible):** Ejecutar el script de build en un entorno limpio instala Inno Setup 6 si falta `ISCC.exe`, genera el instalador `.exe` sin errores y deja cero binarios pesados rastreados por `git status` (respetando `.gitignore`).
*   **CA-02 (Auditoría de Payload Limpio):** Inspeccionar la carpeta instalada tras completar el Setup en una máquina limpia confirma que contiene todo el árbol editable requerido (`src/backend/`, `src/frontend/`, `src/akai_brain/`, `models/`, `blueprints/`, `tools/`, `assets/`, `requirements.txt`, `.env.example`), incluye `src/akai_brain/.git` de `0` bytes, no tiene atributos `ReadOnly` y contiene **0** archivos secretos/personales (`.env`, `config.json`, memorias LTM, `__pycache__`, `.venv` pre-empaquetado).
*   **CA-03 (Instalación en Máquina Virgen / Sandbox sin Consola):** En un entorno Windows virgen (sin VC++, sin WebView2, solo stub `WindowsApps\python.exe`), ejecutar el `.exe` completa los 4 pasos sin abrir ninguna ventana negra CMD, eleva UAC únicamente si faltan VC++/WebView2 (tolerando código `0x80040902` / `-2147219198`), instala Python 3.11.9 embebido offline, crea `.venv`, instala `requirements.txt` y pre-descarga los modelos base de OpenWakeWord.
*   **CA-04 (Integración Nativa y Cero `.bat`):** Tras instalar, existen el acceso directo en Menú Inicio con icono oficial, la entrada en Startup silencioso vía `pythonw.exe` y la entrada en *Aplicaciones instaladas* de Windows; no existe ningún archivo `.bat` creado en el Escritorio.
*   **CA-05 (Recuperación ante Fallo de Red):** Desconectando la red al llegar al Paso 3, el wizard muestra diagnóstico claro en español y el botón **`Reintentar paso`**; al reconectar la red y pulsar reintentar, el Paso 3 y el Paso 4 concluyen exitosamente sin reiniciar desde el Paso 1.
*   **CA-06 (Arranque Encadenado Post-Finalizar):** Con *"Iniciar A.K.A.I. al finalizar"* marcado, pulsar *Finalizar* inicia `pythonw.exe src/backend/core.py` -> muestra la 1.ª presentación -> abre Onboarding -> tras completar Onboarding reinicia con `--post-onboarding` -> ejecuta la 2.ª presentación -> queda residente en System Tray con `oye_akai.onnx` operativo.
*   **CA-07 (Vinculación Git y `git pull`):** Al instalar con la opción Git habilitada (en un equipo con Git), ejecutar `git pull` posteriormente en la carpeta instalada funciona sin conflictos con `src/akai_brain/.git` ni sobrescribe los datos locales del usuario.
*   **CA-08 (Desinstalación Limpia en Ambos Modos):**
    *   Ejecutar el desinstalador con A.K.A.I. abierto cierra ordenadamente el proceso activo sin usar `tasklist` ni cerrar otros procesos Python ajenos.
    *   Eligiendo **"Conservar datos personales"**, se eliminan código, `.venv` y accesos directos, permaneciendo intactos `.env`, `config.json` y archivos personales de `src/akai_brain/`.
    *   Eligiendo **"Borrado 100% completo"**, la carpeta instalada, accesos directos y entrada en *Aplicaciones instaladas* desaparecen completamente sin dejar residuos.
