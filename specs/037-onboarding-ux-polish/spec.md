# Spec 037 — Revisión Integral UX, Flujo Progresivo y Usabilidad del Onboarding

> **Referencia en Roadmap:** Sección 15 (`Revisión Integral de UX, Orden del Flujo y Usabilidad del Menú de Primer Inicio`)  
> **Nivel SDD:** `/sdd-lite` (subsistema único de Onboarding: 5–6 archivos)  
> **Base constitucional:** `docs/constitution.md` (*Flat Matte Dark Surface Elevation*, cero consola visible, cero supresión de funcionalidades de Spec 035/036).

---

## 1. Propósito y Problema a Resolver

La Spec 035 entregó la arquitectura funcional del Onboarding en 2 pasos (`1. Requisitos` y `2. Conexión y Perfil`). En uso real se detectaron fricciones visuales y de flujo que confunden al usuario y rompen la progresión natural:

1. **Atributos `hidden` anulados por CSS:** reglas de `display` (`flex` / `inline-flex`) sobrepasan `[hidden]`, dejando visibles cajas vacías debajo del botón de instalación, la caja de instalación en Paso 1 cuando `agy` ya está listo, todo el panel de código manual/verificación sin haber iniciado login, y botones del footer de ambos pasos simultáneamente.
2. **Duplicación entre Paso 1 y Paso 2:** la tarjeta de instalación de `agy` se repite en ambas pantallas y muestra mensajes de *"Falta Google Antigravity CLI"* incluso cuando ya está instalado (por ejemplo, al reabrir desde `"Abrir menú inicial"` en Configuración).
3. **Flujo no progresivo y controles desbalanceados en Paso 2:** todos los bloques aparecen activos a la vez con sub-numeración (`1., 2., 3.`) que compite con las pestañas principales (`1. Requisitos` / `2. Conexión y Perfil`). El botón `Verificar conexión (0 tokens)` compite visualmente con `Iniciar sesión con Google`, el mensaje de conexión exitosa aparece solo como caja temporal en lugar de un banner de estado permanente, el modo de enlace manual usa un checkbox sin retroalimentación clara ni respaldo ante timeout del navegador, y la sección `Personalización rápida` carece de indicador visual de desplegable (pareciendo un módulo vacío).

El objetivo es reordenar el flujo para que sea **lineal, progresivo y libre de redundancias**, manteniendo intactas todas las capacidades implementadas en las Specs 035 y 036.

---

## 2. Requisitos Funcionales (Formato EARS)

### RF-01 — Corrección Estricta de Visibilidad Condicional (`[hidden]`)
*   **CUANDO** cualquier elemento del Onboarding tenga el atributo HTML `hidden` (paneles de estado de instalación, cajas de error, panel interactivo de login, subcajas de código/verificación, botones del footer de otro paso), **EL SISTEMA DEBERÁ** ocultarlo completamente del renderizado y del flujo de layout sin dejar recuadros vacíos residuales.
*   **CUANDO** el usuario navegue entre `1. Requisitos` y `2. Conexión y Perfil`, **EL FOOTER DEBERÁ** mostrar exclusivamente los controles correspondientes al paso activo (`Continuar a Conexión →` en Paso 1; `← Requisitos` y `Finalizar y comenzar` en Paso 2).

### RF-02 — Paso 1 (`1. Requisitos`) Puramente Informativo y de Auditoría
*   **CUANDO** el usuario visualice `1. Requisitos`, **EL SISTEMA DEBERÁ** presentar únicamente la guía de requisitos, el resultado de la auditoría en vivo (`agy`, sesión Google, internet, motor de voz local), el botón `Re-auditar` y el botón de avance hacia el Paso 2 (`Continuar a Conexión →`).
*   **EL PASO 1 NO DEBERÁ** contener ningún bloque de instalación ni de descarga de Antigravity CLI, evitando duplicar controles con el Paso 2.

### RF-03 — Flujo Progresivo en Cascada en Paso 2 (`2. Conexión y Perfil`)
*   **EL PASO 2 DEBERÁ** eliminar la sub-numeración (`1.`, `2.`, `3.`) de sus tarjetas internas para mantener coherencia visual con los dos pasos superiores (`1. Requisitos` y `2. Conexión y Perfil`), organizando los bloques en orden secuencial claro:
    1. **Antigravity CLI (`agy`)** *(requisito base)*
    2. **Sesión de Google y Estado de Conexión** *(depende de `agy` instalado)*
    3. **Preset de consumo de inteligencia** *(depende de los pasos previos o se desbloquea en cascada según confirmación)*
    4. **Personalización rápida (Opcional)**
*   **MIENTRAS** un bloque requisito no esté completado (por ejemplo, `agy` sin instalar para el bloque de Sesión, o según la regla de cascada acordada), **LOS BLOQUES DEPENDIENTES DEBERÁN** mostrarse visualmente atenuados/deshabilitados (opacidad reducida, controles no interactivos y aviso breve del prerrequisito faltante) y habilitarse automáticamente en vivo al completarse el paso previo.

### RF-04 — Instalación y Reinstalación Segura de Antigravity CLI con Modal de Confirmación
*   **CUANDO** `agy` **no** esté instalado al entrar en Paso 2, **EL BLOQUE DE ANTIGRAVITY CLI DEBERÁ** mostrar el flujo de instalación automática en 1 clic (`Instalar Antigravity CLI automáticamente`), enlaces de ayuda y comando manual para copiar, ocultando el contenedor de progreso mientras no haya una instalación en curso.
*   **CUANDO** `agy` **sí** esté instalado (detectado en auditoría inicial o tras completar la instalación), **EL BLOQUE DE ANTIGRAVITY CLI DEBERÁ** contraerse a una barra compacta de confirmación (`Antigravity CLI instalado` + badge `Listo`) acompañada únicamente de un botón discreto **`Reinstalar Antigravity CLI`**.
*   **CUANDO** el usuario pulse `Reinstalar Antigravity CLI`, **EL SISTEMA DEBERÁ** abrir un modal de confirmación propio dentro de la interfaz *Flat Matte Dark* con advertencia explícita sobre los riesgos de reemplazar/reinstalar la instalación actual, exigiendo confirmación expresa antes de ejecutar la desinstalación/reinstalación limpia (con respaldo seguro para evitar dejar al usuario sin CLI funcional si falla la red durante el proceso).

### RF-05 — Banner Compacto de Conexión/Cuota, Botón Discreto de Refresco y Login Primario
*   **EL BLOQUE DE SESIÓN Y CONEXIÓN DEBERÁ** mostrar de forma permanente un **banner compacto de estado y cuota**:
    *   Si hay conexión y cuota verificada: indica conexión activa (`0 tokens consumidos`) y la cuota disponible (`% semanal` y `% 5h` cuando aplique).
    *   Si no hay sesión activa o no se ha verificado conexión: indica de forma limpia que no hay conexión activa / no hay datos de cuota que mostrar.
*   **JUNTO AL BANNER DE ESTADO, EL SISTEMA DEBERÁ** ubicar un **botón discreto de refrescar / verificar (`0 tokens`)** (estilo compacto con icono de recarga y etiqueta clara), evitando competir visualmente como CTA rojo principal contra el botón de inicio de sesión.
*   **CUANDO** falte sesión activa de Google, **`Iniciar sesión con Google` DEBERÁ** presentarse como la acción primaria destacada del bloque; **CUANDO** la sesión ya esté activa, **DEBERÁ** pasar a estilo secundario (`Re-autenticar / Cambiar cuenta`).

### RF-06 — Toggle Compacto `"Modo enlace manual"`, Ocultamiento al Verificar y Fallback Automático por Timeout
*   **EL CONTROL `"Modo enlace manual"` DEBERÁ** implementarse como un **interruptor (toggle switch) compacto** coherente con el diseño de rutinas de la Consola y ocultarse automáticamente cuando la sesión de Google ya esté verificada (volviendo a mostrarse al iniciar sesión o pulsar `Re-autenticar / Cambiar cuenta`).
*   **CUANDO** el usuario active el toggle `"Modo enlace manual"`, **EL SISTEMA DEBERÁ** desplegar de inmediato todo el cuadro de enlace y código manual (`#agy-interactive-panel` + `#agy-code-box`) e iniciar la obtención del enlace OAuth (`--no-browser`); al desactivarlo, cancelará y ocultará el cuadro manual.
*   **EL PANEL INTERACTIVO DE AUTENTICACIÓN (`agy-interactive-panel`, caja de código OAuth y caja de verificación Google) DEBERÁ** permanecer oculto mientras no exista un flujo de login en curso.
*   **CUANDO** el usuario inicie sesión en modo navegador automático (toggle desactivado) y el callback del navegador no regrese dentro de `20 segundos`, **EL SISTEMA DEBERÁ** cambiar automáticamente al modo con enlace y código manual desplegando el cuadro correspondiente sin requerir un botón intermedio.

### RF-07 — Sección `"Personalización rápida"` Desplegable con CTA Claro y Botón Final Contextual
*   **LA SECCIÓN `"Personalización rápida"` DEBERÁ** mostrarse inequívocamente como un acordeón/desplegable funcional:
    *   Cabecera con **píldora CTA explícita (`Configurar ▾` / `Ocultar ▴`)** con chevron animado (`180°` al desplegar), hover interactivo claro y resumen compacto dinámico de estado actual (`X módulos · Y apps`).
    *   Al desplegarse, conserva intactos el campo de nombre (`LTM`) con altura uniforme (`34 px`), los chips de módulos Fast-Path (`0 tokens`), las apps detectadas y la fila para añadir aplicaciones manuales.
*   **CUANDO** el usuario abra el asistente en un entorno ya configurado (`onboarding_completed` o datos guardados previos), **EL BOTÓN FINAL DEBERÁ** mostrar **`Guardar`**; en primer inicio sin configuración previa, mostrará **`Finalizar y comenzar`**.

---

## 3. Requisitos No Funcionales y Restricciones

1. **Zero-Bloatware y Modularidad:** Cero dependencias externas nuevas en Python o Frontend. CSS/JS/HTML nativo bajo estética *Flat Matte Dark Surface Elevation* (`#121215`, `#1B1B20`, `#0C0C0E`, bordes `1px`, rojo puro `#D60B0B` / `#E11D2E` exclusivo para activos, primarios y alertas).
2. **Compatibilidad Spec 035 y Spec 036:** Preservar el escalado proporcional (`ui_scaling`), la regla de cierre abrupto (`X` no sella `onboarding_completed`), el sellado atómico al finalizar (`complete_onboarding`), las tarjetas *Fail Gracefully* y la ejecución silenciosa (`CREATE_NO_WINDOW`).
3. **Techo de Líneas y QA:** Respetar los techos de `tools/qa_baseline.py --all` (incluyendo `--check-modularity` y `--check-unit` con `unittest` estándar).
