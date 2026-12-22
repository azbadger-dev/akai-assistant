# Spec 034 — Fast-Path de Control de Pantallas, Brillo y Paso de Rutina `display`

**Estado:** Aprobada (Grill-Me Inicial y Secundario completados)  
**Flujo:** `/sdd-lite` (`<= 1` subsistema principal + integraciones declarativas acotadas)  
**Predecesora directa:** Spec 033 (`Control Nativo de Brillo y Apagado de Pantallas` vía `display_control.py`)  
**Subsistemas afectados:** `FastPathRouter`, `FastPathConfigManager`, `RoutineExecutor` / `routine_catalog`, Panel Modular Pág. 3 (`#fastpath-domains-row-2`), Consola `Rutinas`, skill `akai-fastpath-manager` y suite `unittest`.

---

## 1. Propósito y Contexto (POR QUÉ)

Con Spec 033 Akai adquirió la capacidad nativa (Win32 `dxva2.dll` DDC/CI + fallback WMI + `SC_MONITORPOWER = 2`) de consultar y ajustar brillo por monitor y apagar las pantallas. Sin embargo, cada orden verbal del usuario (p. ej. *"Akai, baja el brillo"*, *"pon el brillo al 40%"*, *"apaga las pantallas"*) sigue atravesando el cerebro LLM (`agy.exe`), consumiendo tokens semanales y varios segundos de latencia.

Esta especificación resuelve esas órdenes mecánicas de forma **determinista y local (`< 150 ms` de enrutamiento, `0` tokens LLM)** dentro del `FastPathRouter`, permitiendo además:
- Encender o apagar este dominio (`"display"`) desde `fast_path_config.json` y desde el Panel Modular de Configuración (Pág. 3).
- Componer pasos `"display"` dentro de rutinas multi-paso de `0` tokens (p. ej. modo noche que atenúa pantallas y ajusta iluminación, o rutina de salida que apaga pantallas).

---

## 2. Alcance y Exclusiones

### En alcance
1. Nuevo dominio modular `"display"` en `fast_path_router.py` delegado en un módulo puro dedicado `src/backend/fastpath_display.py`, reutilizando como única fuente de verdad el backend físico `display_control.py` de Spec 033.
2. Acciones soportadas en lenguaje natural en español: `set` (brillo absoluto), `adjust` (brillo relativo con paso por defecto `±20%`), `get` (consulta de brillo actual) y `power-off` (apagado inmediato sin confirmación).
3. Clave modular `"display"` en `enabled_modules` de `fast_path_config.json` y `blueprints/fast_path_config.blueprint.json`, con retrocompatibilidad para archivos v1 existentes sin esa clave.
4. Botón toggle `#btn-fp-display` (`data-module="display"`) en Pág. 3 del panel modular de configuración (fila `Sistema`, junto a telemetría, iluminación y rutinas).
5. Paso declarativo `{"type": "display", ...}` soportado en validación de esquema, `RoutineExecutor`, diagnóstico en `routine_catalog.py`, badge en Consola `Rutinas` y documentación de `akai-fastpath-manager`.
6. Batería completa de pruebas unitarias deterministas (`unittest` stdlib) con backend falso inyectado.

### Fuera de alcance
- Controles de Wi-Fi, Bluetooth, volumen de sistema o modo nocturno/temperatura de color (night light / gamma LUT).
- Reordenamiento de pantallas, resolución, tasa de refresco o encendido forzado Wake-on-mouse desde código.
- Creación de nuevas rutinas personales precargadas en el blueprint neutro.

---

## 3. Requisitos Funcionales (Formato EARS)

* **RF-01 (Enrutamiento Fast-Path de Pantallas):**  
  **CUANDO** el módulo `"display"` esté habilitado (`enabled_modules.get("display", True) == True`) y el usuario emita una orden inequívoca de brillo o apagado de pantallas, **EL SISTEMA DEBERÁ** resolver la intención localmente en `< 150 ms` de enrutamiento (excluyendo el tiempo de síntesis TTS / E/S de hardware) sin invocar al LLM ni consumir tokens.

* **RF-02 (Objetivo por Defecto y Selectores de Monitor):**  
  **CUANDO** el usuario omita el monitor en un comando de brillo o mencione `"todos"` / `"todas"` / `"ambos"` / `"ambas"`, **EL SISTEMA DEBERÁ** dirigir la orden a `"all"` (todos los monitores compatibles).  
  **CUANDO** el usuario especifique un monitor mediante ordinal o índice (`"principal"`, `"primero"`, `"monitor 1"`, `"secundario"`, `"segundo"`, `"monitor 2"`, `"tercero"`, `"monitor 3"`, `"monitor N"` / `"pantalla N"`), **EL SISTEMA DEBERÁ** dirigir la orden exclusivamente a ese monitor lógico (orden primario primero según Spec 033).

* **RF-03 (Ajuste Absoluto, Relativo, Presets y Consulta de Brillo):**  
  1. **Ajuste absoluto (`set`):** **CUANDO** el usuario indique un porcentaje (`0`–`100`, en dígitos o palabras en español) o preset (`mínimo`/`cero` = `0%`, `mitad`/`medio` = `50%`, `máximo`/`tope`/`cien` = `100%`), **EL SISTEMA DEBERÁ** fijar el brillo en ese porcentaje clampeado a `[0, 100]`.  
  2. **Ajuste relativo (`adjust`):** **CUANDO** el usuario pida subir o bajar el brillo sin especificar cantidad, **EL SISTEMA DEBERÁ** aplicar un delta por defecto de **`+20%`** o **`-20%`** respectivamente; si especifica cantidad (dígitos o palabras), aplicará ese delta exacto.  
  3. **Consulta (`get`):** **CUANDO** el usuario consulte el brillo actual (`"qué brillo tengo"`, `"cuánto brillo tiene el monitor 2"`), **EL SISTEMA DEBERÁ** leer el estado vigente y anunciarlo en voz natural.

* **RF-04 (Apagado Directo de Pantallas sin Confirmación y Aclaración):**  
  **CUANDO** el usuario ordene apagar o suspender las pantallas/monitores (`"apaga las pantallas"`, `"apaga los monitores"`, `"apaga el monitor"`, `"dormir pantallas"`), **EL SISTEMA DEBERÁ** responder de inmediato por voz (`"Listo, apagando las pantallas."`) sin pedir confirmación verbal previa, y ejecutar `power-off` de forma asíncrona con un retardo (`delay ≈ 1.5 s`) para no cortar la confirmación ni reactivar los monitores por redibujo inmediato del Dock.  
  **CUANDO** el usuario responda `"las pantallas"` o `"los monitores"` ante una re-pregunta `clarify_power_off` (tras decir solo `"apaga"`), **EL SISTEMA DEBERÁ** resolver la aclaración hacia `display:power-off`.

* **RF-05 (Guardas Anti-Colisión Estrictas):**  
  **EL SISTEMA NO DEBERÁ** interceptar ni capturar comandos que pertenezcan a otros dominios o conversaciones abiertas; en particular debe rechazar y devolver `None` ante:
  1. **Iluminación/Domótica:** menciones a `"luz"`, `"luces"`, `"lámpara"`, `"foco"`, `"bombilla"`, `"tira"`, `"led"`, `"habitación"`, `"cuarto"` o alias configurados en `lighting_devices.json` / `lighting.device_aliases` (ej. *"baja el brillo de la lámpara"*).
  2. **Apagado de PC (`shutdown`):** menciones a `"computadora"`, `"computador"`, `"pc"`, `"equipo"`, `"sistema"`, `"windows"`, `"ordenador"`.
  3. **Volumen/Audio:** menciones a `"volumen"`, `"sonido"`, `"audio"`.
  4. **Negaciones, temporizadores y conversación abierta:** presencia de negaciones (`"no"`, `"nunca"`, `"evita"`, `"sin"`), programación diferida (`"en 5 minutos"`, `"a las 10"`, `"después de"`, `"cuando"`), palabra `"silencio"` o preguntas explicativas abiertas (`"por qué"`, `"cómo funciona"`, `"explica"`, `"qué es"`, `"cuéntame"`).

* **RF-06 (Módulo Configurable `"display"` y Retrocompatibilidad v1):**  
  **EL SISTEMA DEBERÁ** incluir `"display"` en `FASTPATH_MODULES` y en `blueprints/fast_path_config.blueprint.json` con valor inicial `true`. Si un `fast_path_config.json` v1 existente en disco omite la clave `"display"`, la validación **DEBERÁ** aceptarlo y compilar `"display": True` por defecto sin romper configuraciones de usuario previas. Al desactivar `"display"`, el router **DEBERÁ** omitir el interceptado de pantallas y devolver `None`.

* **RF-07 (Botón Toggle en Panel Modular Pág. 3):**  
  **EL SISTEMA DEBERÁ** mostrar un cuarto conmutador compacto `#btn-fp-display` (`data-module="display"`) en la fila `Sistema` (`#fastpath-domains-row-2`) de Pág. 3 del panel modular, manteniendo el tamaño compacto `210×212 px` sin desbordamiento horizontal, con estado sincronizado vía `toggle_fastpath_module("display", bool)` / `setFastPathState` y estética *Flat Matte Dark* + Rojo Puro.

* **RF-08 (Paso Declarativo `"display"` en Rutinas y Consola):**  
  **EL SISTEMA DEBERÁ** admitir `{"type": "display", "action": "set|adjust|power-off", ...}` como 6.º tipo de paso válido en rutinas multi-paso (`fastpath_config.py`, `RoutineExecutor`, `routine_catalog.py`, `expanded.js` y `akai-fastpath-manager/SKILL.md`), permitiendo especificar `monitor` opcional (por defecto `"all"`), `value` (`0..100`) para `"set"`, `delta` (`-100..100`, distinto de `0`) para `"adjust"`, y `delay` opcional (`0.0..10.0`) para `"power-off"`. Un fallo en un paso `"display"` dentro de una rutina **DEBERÁ** registrarse como advertencia en `logs/akai.log` y permitir que el resto de pasos continúe.

* **RF-09 (Tolerancia a Fallos Silenciosa y Éxito Parcial):**  
  **CUANDO** falle el backend físico (DDC/CI no soportado en todos o en parte de los monitores, monitor inexistente o excepción Win32), **EL SISTEMA DEBERÁ** informar por voz natural el resultado o falla (incluido éxito parcial si algunos monitores responden y otros no) y registrar en `logs/akai.log` sin mostrar jamás popups del sistema operativo ni bloquear el hilo principal de PyWebView.

* **RF-10 (Calidad, Modularidad y Zero-Bloatware):**  
  **EL SISTEMA DEBERÁ** implementar toda nueva lógica pura en `src/backend/fastpath_display.py` (`<= 850` líneas), mantener intactos `requirements.txt` y `src/backend/tray_manager.py`, y pasar `tools/qa_baseline.py --all --strict-tray --strict-reqs` sin advertencias nuevas de modularidad.

---

## 4. Criterios de Aceptación Medibles

1. **Latencia de enrutamiento:** `parse_display_intent` + despacho Fast-Path (sin contar tiempo de bloque de red Edge-TTS ni E/S DDC/CI) resuelve en `< 150 ms` (habitualmente `< 5 ms`).
2. **Desambiguación 100% segura:** Comandos de luces con palabra `"brillo"` o nombres de luces nunca activan `fastpath_display`; comandos de pantallas nunca activan `_evaluate_shutdown` ni `_evaluate_lighting`.
3. **Retrocompatibilidad garantizada:** Un `fast_path_config.json` v1 válido previo a Spec 034 (con solo las 6 claves originales en `enabled_modules`) pasa `validate_fastpath_config` sin errores y opera con `"display": True`.
4. **UI Pág. 3 limpia:** Los 4 botones en `#fastpath-domains-row-2` (`telemetry`, `lighting`, `display`, `routines`) caben dentro de la tarjeta `Sistema` sin recortes, desbordamientos ni scroll horizontal.
5. **Rutinas verificadas:** Se validan, diagnostican y ejecutan pasos `display` (`set`, `adjust`, `power-off`) tanto en `unittest` como en la vista `Rutinas` de la Consola (`badge` `"Pantalla"` y estado de salud).
6. **QA Gate:** `tools/qa_baseline.py --all --strict-tray --strict-reqs` retorna `VEREDICTO: PASS` con `0` advertencias nuevas de modularidad.
