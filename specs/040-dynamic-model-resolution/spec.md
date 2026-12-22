# Spec 040 — Resolución Dinámica de Modelos y Preset Custom

Estado: implementada

## Contexto y objetivo
Actualmente A.K.A.I. mantiene nombres e identificadores de modelos estáticos (`Hydrogen`, `Neon`) repartidos en perfiles de razonamiento, presets de consumo, avisos de degradación segura, plantillas cognitivas y etiquetas visibles de la interfaz. Cuando Google renombra o rota familias dentro de Antigravity CLI (por ejemplo, la transición de `Hydrogen` a `Helium` o futuros reemplazos de `Neon`), el sistema queda desactualizado y exige cambios manuales en múltiples archivos.

Esta especificación habilita la **resolución dinámica del catálogo real accesible por la cuenta** y añade un tercer modo de preset **`Custom`** que permite al usuario elegir libremente el modelo y nivel de esfuerzo para **Base** y **Avanzado** —tanto en el asistente inicial (Onboarding) como desde Configuración (`⚙`)— manteniendo salvaguardas inteligentes para impedir configuraciones incoherentes y conservando retrocompatibilidad total con instalaciones previas.

## Usuarios
- **Usuario final / Desarrollador (AzDesktop o laptop nueva):** Quiere que los presets `Eficiente` y `Máximo` se adapten solos a los modelos vigentes de su cuenta sin editar código ni archivos JSON, y poder configurar libremente combinaciones `Custom` con su modelo y esfuerzo preferidos.

## Historias de usuario
- **HU-1.** Como usuario, quiero que Akai descubra automáticamente qué modelos Gemini están disponibles en mi cuenta para no depender de nombres hardcodeados cuando Google actualiza el catálogo.
- **HU-2.** Como usuario, quiero que los presets `Eficiente` y `Máximo` seleccionen automáticamente la familia base y la familia avanzada vigentes según las reglas recomendadas (hoy `Helium Low / Helium High` y `Helium High / Neon High`) para ahorrar cuota o maximizar inteligencia sin configuración manual.
- **HU-3.** Como usuario, quiero elegir un tercer preset **`Custom`** tanto en el Onboarding como desde Configuración (`⚙`) para definir qué modelo y qué esfuerzo usa Akai en modo Base y en modo Avanzado, con validación inteligente que impida asignar un modelo/esfuerzo inferior como Avanzado respecto al Base.
- **HU-4.** Como usuario existente, quiero que mi configuración previa con IDs antiguos (como `gemini-4-hydrogen-*`) migre silenciosamente sin perder mi preferencia ni bloquear el arranque de Akai.
- **HU-5.** Como usuario, quiero que las etiquetas visibles (píldora Deep Focus, perfil en Dock, tooltips de presets, subtítulo de Tokens y tarjetas del Onboarding) reflejen siempre los nombres reales resueltos.

## Definiciones
- **Catálogo accesible:** Lista de modelos y esfuerzos reportados por Antigravity CLI (`agy models`) para la cuenta activa.
- **Familia de modelo:** Agrupación lógica de variantes de esfuerzo de un mismo modelo (por ejemplo, `Gemini Neon`, `Gemini Carbon`, `Gemini Helium`, `Gemini Hydrogen`).
- **Esfuerzo (effort):** Nivel de profundidad de razonamiento soportado por una familia (`none`, `low`, `medium`, `high`, `xhigh`, `max`), restringido a las variantes realmente disponibles para esa familia en el catálogo.
- **Preset de consumo:** Configuración de inteligencia activa con tres valores válidos: `efficient` (Eficiente), `maximum` (Máximo) y `custom` (Personalizado).
- **Rango jerárquico de capacidad:** Orden relativo compuesto por `(rango_de_familia, rango_de_esfuerzo)` donde un valor superior indica mayor capacidad o profundidad de razonamiento.
- **Caché local:** Copia persistida localmente (ignorada en Git) del último catálogo válido obtenido, con vigencia temporal para evitar consultas bloqueantes en cada arranque.

## Requisitos funcionales
- **RF-1 (Descubrimiento dinámico del catálogo):** EL SISTEMA deberá obtener el catálogo de modelos y esfuerzos disponibles mediante Antigravity CLI (`agy models`), filtrando por defecto las familias Gemini elegibles para conversación (excluyendo `Orchestrator` y proveedores ajenos al bucket Gemini), conservando el orden de jerarquía expuesto por el catálogo.
- **RF-2 (Caché no bloqueante y fallback seguro):**
  - CUANDO Akai inicia, EL SISTEMA deberá cargar de inmediato el catálogo desde la caché local (vigencia objetivo `24h`) sin bloquear el arranque de la interfaz y disparar un refresco en segundo plano cuando la caché haya expirado o no exista.
  - SI `agy models` falla (sin red, timeout o error de CLI), ENTONCES EL SISTEMA deberá utilizar el último catálogo válido en caché o, en su ausencia, un respaldo mínimo seguro registrado en log sin mostrar ventanas de error del sistema operativo.
- **RF-3 (Resolución automática de roles `base` y `avanzado`):**
  - EL SISTEMA deberá resolver automáticamente la familia **Avanzada** como la primera familia Gemini elegible del catálogo vigente (hoy `Neon`).
  - EL SISTEMA deberá resolver automáticamente la familia **Base** priorizando familias ligeras/estándar vigentes frente a familias heredadas (hoy `Helium` por encima de `Hydrogen`), con respaldo automático hacia la siguiente familia disponible si el catálogo cambia.
  - EL SISTEMA deberá aplicar los presets recomendados sobre las familias resueltas:
    - **`Eficiente`:** Base = familia Base con esfuerzo mínimo adecuado (prioridad `low`), Avanzado = familia Base con esfuerzo alto (prioridad `high`).
    - **`Máximo`:** Base = familia Base con esfuerzo alto (prioridad `high`), Avanzado = familia Avanzada con esfuerzo alto (prioridad `high`).
- **RF-4 (Preset `Custom` y libertad de selección):**
  - EL SISTEMA deberá soportar el tercer preset `custom`, permitiendo al usuario seleccionar explícitamente: (a) familia y esfuerzo del modo **Base**, (b) familia y esfuerzo del modo **Avanzado**, y (c) si las herramientas MCP opcionales de iluminación se habilitan en el entorno cognitivo (switch opcional).
  - EL SISTEMA deberá restringir los esfuerzos seleccionables de cada familia únicamente a los realmente disponibles en el catálogo vigente.
  - En el menú de primer inicio (Onboarding), `Custom` se despliega como un panel inline bajo las 3 tarjetas de preset. En el panel `⚙` del Dock compacto (`210×212 px`), el bloque **Preset** se muestra en 2 filas apiladas (fila superior: `Preset` + botón discreto `Editar` cuando `Custom` está activo; fila inferior: segmentado `Eficiente | Máximo | Custom` a ancho completo `1fr 1fr 1fr`). Al pulsar `Custom` o `Editar` desde el Dock, EL SISTEMA abrirá la ventana existente de Onboarding enfocada directamente en la sección Preset con el panel `Custom` desplegado (1 sola fuente de verdad HTML/JS, cero duplicación).
- **RF-5 (Validación inteligente de jerarquía):**
  - SI el usuario intenta guardar una combinación `Custom` cuyo rango jerárquico **Avanzado** sea estrictamente inferior al rango **Base** (`advanced < base`), ENTONCES EL SISTEMA deberá impedir el guardado, deshabilitar la acción de confirmación y mostrar una explicación clara indicando el conflicto detectado.
  - EL SISTEMA permitirá `Avanzado == Base` (mismo modelo y esfuerzo en ambos modos) mostrando un aviso informativo sutil de que ambos modos usarán la misma configuración.
  - EL SISTEMA deberá validar esta misma invariante en backend antes de persistir cambios, rechazando silenciosamente configuraciones inválidas con un mensaje legible.
- **RF-6 (Re-materialización cognitiva y refresco ante error):**
  - CUANDO cambia el preset (`efficient`, `maximum` o `custom`) o cambian los IDs efectivos resueltos tras una actualización de catálogo, EL SISTEMA deberá actualizar la configuración de perfiles activos y las secciones de modelo del archivo cognitivo `AGENTS.md` (y `mcp_config.json`) de Akai preservando intactos `long_term_memory.json` y `last_session_context.json`.
  - SI durante un turno un modelo configurado devuelve un error de acceso o inexistencia (`MODEL_NOT_ALLOWED`), ENTONCES EL SISTEMA deberá refrescar el catálogo en caliente, degradar el turno de forma segura al modelo **Base** vigente e informar el nombre real del modelo en el aviso de voz/tarjeta sin mencionar nombres estáticos obsoletos.
- **RF-7 (Migración retrocompatible silenciosa):**
  - SI una instalación existente conserva IDs de modelos heredados (por ejemplo `gemini-4-hydrogen-*` o `gemini-4-neon-*`) o una configuración sin campos de modelo dinámico, ENTONCES EL SISTEMA deberá migrar transparentemente al rol/ID vigente (respetando el preset guardado) sin obligar al usuario a reconfigurar manualmente ni perder preferencias.
- **RF-8 (Etiquetas dinámicas en toda la UI):**
  - EL SISTEMA deberá mostrar dinámicamente en toda la interfaz los nombres reales de los modelos activos:
    - Píldora de modo Deep Focus (Dock y Ventana Expandida): nombre corto en mayúsculas de la familia Avanzada activa (ej. `NEON`).
    - Etiqueta de perfil en el menú de Configuración: `Base · <Familia>` o `Avanzado · <Familia>`.
    - Subtítulo de la pestaña **Tokens**: texto neutro agnóstico a nombres de modelos (`Ventanas compartidas de modelos Gemini`).
    - Tooltips/descripciones de los presets `Eficiente`, `Máximo` y `Custom` en Configuración y Onboarding.

## Requisitos no funcionales
- **RNF-1 (Zero-Bloatware y Arranque No Bloqueante):** El refresco del catálogo no debe retrasar la apertura del Dock ni consumir CPU en reposo; la resolución en caché debe completarse en `< 5 ms`.
- **RNF-2 (Modularidad):** Toda la lógica pura de parseo, ranking, caché, validación de jerarquía y migración debe residir en un módulo dedicado nuevo (`<= 850` líneas), manteniendo el núcleo existente únicamente como pegamento IPC ligero y respetando los límites de modularidad del proyecto.
- **RNF-3 (Cero dependencias externas):** Implementación 100% con librería estándar de Python (`subprocess`, `json`, `re`, `threading`, `time`) y frontend nativo HTML/CSS/JS (*Flat Matte Dark Surface Elevation*, cero frameworks externos).
- **RNF-4 (Testing determinista):** Cobertura unitaria completa con `unittest` estándar (`0` dependencias nuevas) sobre el parseo real de `agy models`, ranking, migración, caché y validación de jerarquía, además de verificación visual real en PyWebView.

## Casos límite
- `agy models` devuelve una familia sin prefijo numérico de versión (ej. `gemini-helium-high`) junto a otras con versión (`gemini-4-neon-high`).
- `agy models` introduce una familia completamente nueva y retira `Hydrogen` y `Neon` en el futuro.
- Una familia tiene solo un subconjunto de esfuerzos (ej. `medium`, `high`, sin `low`).
- El usuario tiene `custom` activo con una familia que deja de estar disponible en su cuenta: degradar silenciosamente al modelo recomendado equivalente y advertir de forma limpia sin bloquear el arranque.
- No hay conexión a Internet durante el primer inicio o al expirar la caché: operar con la última caché válida o respaldo mínimo seguro sin popups del SO.
- El usuario intenta enviar un `custom` inválido manipulando el estado UI o llamando directo al backend: el backend lo rechaza conservando intacta la configuración previa.
- El usuario selecciona exactamente el mismo `(familia, esfuerzo)` para Base y Avanzado: permitido con aviso informativo sutil.

## Fuera de alcance
- Soporte de selección de modelos de otros proveedores (Claude / GPT) o de `Orchestrator` dentro de Akai (reservado para la Sección 22 — Framework Multi-Agente).
- Modificación de las guías internas de desarrollo SDD (`ENVIRONMENT.md`, `.agents/skills/sdd-lite/SKILL.md`, `.agents/skills/sdd-team/SKILL.md`).
- Creación de un sistema de plugins o descarga de modelos locales (prohibido por la Constitución).

## Criterios de finalización
- `tools/qa_baseline.py --all` retorna `PASS` (incluyendo pruebas unitarias nuevas y chequeo de modularidad).
- Los 3 presets (`Eficiente`, `Máximo`, `Custom`) funcionan de extremo a extremo tanto en Onboarding como en Configuración (`⚙`), persistiendo en `config.json` y actualizando `src/akai_brain/AGENTS.md` sin tocar `long_term_memory.json`.
- La validación de jerarquía bloquea combinaciones incoherentes tanto en UI como en backend con mensaje claro.
- No quedan menciones funcionales hardcodeadas a `Hydrogen` o `Neon` en el flujo de ejecución, avisos de degradación ni textos visibles de UI.

## Dudas abiertas
- Ninguna. Decisiones cerradas en Grill-Me Inicial y Secundario (Spec 040 aprobada).
