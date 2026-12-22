# Plan de Arquitectura Técnica — Spec 014: Modo de Razonamiento Extendido (Extended Reasoning) y Conmutación Cognitiva Dinámica

## 1. Resumen Ejecutivo y Visión Arquitectónica

El presente documento establece el diseño de arquitectura de software para implementar el **Modo de Razonamiento Extendido / Avanzado (Extended Reasoning)** en Akai OS Assistant. Este sistema permite elevar dinámicamente la capacidad analítica del asistente bajo demanda verbal, conmutando desde el perfil de operación base cotidiano:
`gemini-3.8-flash-low` con `--effort low`
hacia el perfil de alta concentración:
`gemini-3.8-flash-high` con `--effort high`.

La solución honra de forma innegociable la constitución del proyecto y los principios **Zero-Bloatware**:
1. **Reinicio en Caliente con Continuidad (`--continue`):** Dado que en modo no interactivo (`--input-format stream-json --output-format stream-json`), `agy.exe` rechaza comandos interactivos de chat como `/model` o `/effort` arrojando error *"takes no arguments"*, la conmutación se efectúa finalizando limpiamente el proceso demonio activo y relanzándolo con `--continue`, preservando la memoria conversacional de la sesión viva.
2. **Latencia Oculta (0 ms Percibidos):** El reinicio en caliente (~800 ms) se ejecuta concurrentemente en segundo plano durante la síntesis y locución de voz del **Instant Ack en Track A** (~2.5s a 3.0s vía Groq y Edge-TTS), logrando que la inferencia profunda de Deep Brain comience sin demoras perceptibles por el usuario.
3. **Pre-filtro Léxico Síncrono (<2 ms):** Inspección léxica inmediata en Python en [src/backend/core.py](../../src/backend/core.py) para disparar la conmutación antes de emitir llamadas de red, complementado por Function Calling (`activar_razonamiento_avanzado`) en Track A.
4. **Sesgo Estricto de Retorno a la Base (Bias hacia Low):** Para proteger las cuotas de Gemini API y volver siempre a la máxima velocidad:
   - Consultas auto-conclusivas (`espera_respuesta: false`): Akai responde exhaustivamente y revierte **automáticamente** a Low al silenciarse el audio.
   - Tareas multi-paso (`espera_respuesta: true`): Akai incluye orgánicamente en su locución la pregunta de confirmación (*"¿Deseas que continúe el siguiente paso con razonamiento avanzado?"*). Si el usuario no confirma explícitamente ("sí", "continúa"), o ante un silencio de 10 segundos, o comandos de reposo (*"ciérrate"*), Akai revierte de inmediato a Low.
5. **Identidad Visual Carmesí y Modo "Deep Focus":** Fiel al nombre "Akai" ("Rojo"), se prohíben tonalidades púrpuras o azules. La concentración cognitiva se proyecta mediante un **negro opaco profundo** (`#000000` / `#050505`) en el Dock, previsualizador y Ventana Grande (`.dock-deep-focus`), con bordes carmesí láser (`rgba(255, 30, 30, 0.65)`), un orbe Three.js en rojo neón saturado (`#FF2020` / `#DD0F0E`), bloom concentrado y transición suave de 400ms al retornar a `.smoked-glass`.
6. **Tolerancia a Fallos Silenciosa:** Si la conmutación falla o supera un watchdog de 5.0 segundos, el backend despacha la consulta en modo base Low y registra la incidencia en [logs/akai.log](../../logs/akai.log), sin generar alertas intrusivas del sistema operativo.

---

## 2. Contexto de Ejecución y Métricas de Rendimiento (Zero-Bloatware)

Akai opera en la estación de trabajo principal del desarrollador (AzDesktop: AMD Ryzen 5 5500, NVIDIA GeForce RTX 2060 6GB VRAM, 16GB RAM a 3600 MT/s, 3 monitores).

| Parámetro / Recurso | Modo Base (Low Effort) | Modo Razonamiento Avanzado (High Effort) | Reposo (`STANDBY`) |
| :--- | :--- | :--- | :--- |
| **Modelo Antigravity** | `gemini-3.8-flash-low` | `gemini-3.8-flash-high` | Proceso demonio inactivo en Low |
| **Bandera Effort** | `--effort low` | `--effort high` | N/A |
| **Uso de CPU** | <1.5% durante inferencia | <2.0% durante inferencia | **~0.00%** (picos <0.5% en VAD) |
| **Uso de VRAM (RTX 2060)** | **0 MB** dedicada | **0 MB** dedicada | **0 MB** dedicada |
| **Incremento en RAM** | Baseline (~85 MB Python) | < +8 MB pico durante reinicio | Baseline (~85 MB) |
| **Latencia Percibida** | <1.2s inicio de voz | **0 ms** adicionales (oculta en acuse) | 0 ms |
| **FPS Visualizador 3D** | ~60 FPS interactivo | ~60 FPS interactivo | **0 FPS** (loop pausado) |
| **Presencia en SO** | 0 consolas negras CMD | 0 consolas negras CMD | 0 consolas negras CMD |

---

## 3. Arquitectura del Sistema y Flujo de Datos

```mermaid
sequenceDiagram
    autonumber
    actor Usuario
    participant Core as Backend Python (core.py)
    participant Prefilter as Pre-filtro Léxico (<2ms)
    participant TrackA as Track A (Instant Ack - Groq)
    participant UI as PyWebView (Dock / Three.js)
    participant Daemon as Track B (AntigravityDaemon agy.exe)
    participant Tray as TrayManager (System Tray)

    Usuario->>Core: "Oye Akai, analiza a fondo con razonamiento avanzado el flujo de datos"
    Core->>Prefilter: detect_reasoning_intent(texto)
    Prefilter-->>Core: True (match en <0.5 ms)
    Core->>UI: setProcessing() -> [Pensando...]
    Core->>Tray: update_status("REASONING_HIGH")

    par Ejecución Concurrente: Acuse Rápido vs Reinicio en Caliente
        Core->>TrackA: generate_ack_text(texto, is_reasoning_high=True)
        TrackA-->>Core: "Activando razonamiento avanzado, dame unos segundos..."
        Core->>UI: playAkaiVoice(b64, "[Razonamiento Avanzado]", audioType="ack")
        Core->>UI: setDeepFocus(true) -> .dock-deep-focus (Negro #000000 + Rojo Láser #FF2020)
    and
        Core->>Daemon: switch_reasoning_mode("HIGH")
        Note over Daemon: Detiene agy.exe actual (PID A)<br/>Lanza agy.exe --continue --model gemini-3.8-flash-high --effort high (PID B)
        Daemon-->>Core: Demon en High listo (~800ms)
    end

    Note over Core,Daemon: El demonio está listo antes de que concluya el acuse vocal (0ms percibidos)
    Core->>Daemon: send_instruction(texto + directiva profunda)
    Daemon-->>Core: Retorna JSON {voz, texto_orbe, modulo_izquierdo, espera_respuesta}

    Core->>UI: playAkaiVoice(b64_final, texto_orbe, modulo_izquierdo, espera_respuesta, "final")

    alt Caso A: espera_respuesta == false (Paso Único)
        UI-->>Core: on_tts_finished("final")
        Core->>Daemon: switch_reasoning_mode("LOW") (segundo plano con --continue)
        Core->>UI: setDeepFocus(false) -> Transición 400ms a .smoked-glass
        Core->>Tray: update_status("STANDBY")
    else Caso B: espera_respuesta == true (Multi-paso)
        UI-->>Core: on_tts_finished("final") con "¿Deseas continuar con razonamiento avanzado?"
        Core->>Core: awaiting_reasoning_confirmation = True
        Core->>UI: setListening() (Timeout 10 segundos)
        alt Usuario afirma: "Sí, continúa" / "Sí, ahora evalúa la API"
            Usuario->>Core: "Sí, dale"
            Core->>Core: awaiting_reasoning_confirmation = False
            Core->>Daemon: Procesa turno subsiguiente manteniendo High
        else Usuario niega, guarda silencio (10s), dice "ciérrate" o pulsa ✕
            Usuario->>Core: [Silencio / "No" / "Ciérrate"]
            Core->>Core: awaiting_reasoning_confirmation = False
            Core->>Daemon: switch_reasoning_mode("LOW")
            Core->>UI: setDeepFocus(false) -> Transición 400ms a .smoked-glass
            Core->>Tray: update_status("STANDBY")
        end
    end
```

---

## 4. Diseño Detallado por Componentes

### 4.1. Núcleo Cognitivo: `AntigravityDaemon` ([src/backend/antigravity_daemon.py](../../src/backend/antigravity_daemon.py))

#### 4.1.1. Atributos de Estado y Modos
- `self.current_reasoning_mode: str = "LOW"` (Valores: `"LOW"`, `"HIGH"`).
- `self.current_model: str = "gemini-3.8-flash-low"` (En High: `"gemini-3.8-flash-high"`).
- `self.current_effort: str = "low"` (En High: `"high"`).
- `self._is_switching_mode: bool = False` (Bandera para evitar reinicios concurrentes o solapados).

#### 4.1.2. Método `_start_unlocked()` Parametrizado
Se extiende el método interno de arranque para aceptar parámetros dinámicos y la bandera de continuidad:
```python
async def _start_unlocked(
    self,
    model: str = "gemini-3.8-flash-low",
    effort: str = "low",
    use_continue: bool = False
) -> None:
```
- Si `use_continue` es `True`:
  El comando de ejecución inyecta la bandera `--continue`:
  ```python
  cmd = [
      "agy.exe",
      "--continue",
      "--model", model,
      "--effort", effort,
      "--input-format", "stream-json",
      "--output-format", "stream-json",
      "--dangerously-skip-permissions"
  ]
  ```
- Si `use_continue` es `False` (arranque en frío o reset de sesión), no se añade `--continue` y se preserva la lógica de inyección de LTM y `last_session_context.json` en el turno #1.
- `self.current_model = model`
- `self.current_effort = effort`
- `self.current_reasoning_mode = "HIGH" if effort == "high" else "LOW"`

#### 4.1.3. Método `switch_reasoning_mode()`
```python
async def switch_reasoning_mode(self, target_mode: str) -> bool:
```
1. **Idempotencia defensiva:** Si `target_mode.upper() == self.current_reasoning_mode`, retornar inmediatamente `True` sin realizar ninguna operación ni detener procesos.
2. **Adquisición del Lock:** Bloquear `async with self.lock:` para proteger el subproceso y canal `stdin`/`stdout`.
3. **Mapeo de Parámetros:**
   - `"HIGH"`: `target_model = "gemini-3.8-flash-high"`, `target_effort = "high"`.
   - `"LOW"`: `target_model = "gemini-3.8-flash-low"`, `target_effort = "low"`.
4. **Detención Limpia y Relanzamiento:**
   - Invocar `await self._stop_unlocked()` (garantizando `taskkill /F /T` para 0 procesos huérfanos).
   - Invocar `await self._start_unlocked(model=target_model, effort=target_effort, use_continue=True)`.
5. **Watchdog de Seguridad (5.0s):** Envolver el proceso de reinicio bajo `asyncio.wait_for(..., timeout=5.0)`.
   - Si se produce `asyncio.TimeoutError` o excepción al conmutar a High:
     - Registrar advertencia en [logs/akai.log](../../logs/akai.log).
     - Intentar restablecer de inmediato el proceso en modo base Low (`gemini-3.8-flash-low`, `effort=low`, `use_continue=True`).
     - Retornar `False` para que el invocador prosiga con el flujo base sin alertar al sistema operativo.

---

### 4.2. Orquestador Central y Pre-filtro: `core.py` ([src/backend/core.py](../../src/backend/core.py))

#### 4.2.1. Pre-filtro Léxico Síncrono (`detect_reasoning_intent`)
Función pura en Python de resolución determinista ultrarrápida (<2 ms) que clasifica el texto mediante expresiones regulares normalizadas:
```python
REASONING_PATTERNS = [
    r'\brazonamiento\s+(avanzado|extendido|profundo)\b',
    r'\bpensamiento\s+(avanzado|extendido|profundo)\b',
    r'\bmodo\s+razonamiento\b',
    r'\banaliza\s+(esto\s+)?a\s+fondo\b',
    r'\bpiensa\s+(esto\s+)?(muy\s+bien|a\s+fondo)\b',
    r'\brazona\s+(esto\s+)?a\s+fondo\b',
    r'\b(mayor|máximo|maximo)\s+nivel\s+de\s+(inteligencia|razonamiento)\b',
    r'\bcon\s+razonamiento\s+(avanzado|extendido)\b',
    r'\bactiva\s+(el\s+)?razonamiento\s+(avanzado|extendido)\b'
]
_COMPILED_REASONING_RE = [re.compile(p, re.IGNORECASE) for p in REASONING_PATTERNS]

def detect_reasoning_intent(text: str) -> bool:
    if not text:
        return False
    clean = unicodedata.normalize('NFKD', text).encode('ASCII', 'ignore').decode('utf-8').lower()
    return any(rx.search(clean) for rx in _COMPILED_REASONING_RE)
```

#### 4.2.2. Detector de Confirmación Afirmativa (`is_affirmative_confirmation`)
Clasifica la respuesta del usuario ante la pregunta multi-paso:
```python
AFFIRMATIVE_WORDS = {
    'si', 'claro', 'por favor', 'porfa', 'continua', 'continualo',
    'dale', 'adelante', 'procede', 'hazlo', 'seguro', 'obvio', 'correcto'
}
```
- Si la frase contiene una afirmación clara y luego una orden (ej. *"Sí, ahora refactoriza el módulo de audio"*), extrae la orden subsiguiente para despacharla de inmediato en modo High.
- Si la respuesta es negativa (*"no"*, *"déjalo ahí"*, *"así está bien"*), silenciosa (timeout 10s), o no clasificable como afirmación, revierte a Low.

#### 4.2.3. Variables Globales de Estado en `core.py`
- `current_reasoning_mode: str = "LOW"`
- `awaiting_reasoning_confirmation: bool = False`
- `pending_reasoning_instruction: Optional[str] = None`

#### 4.2.4. Coordinación en `on_command_detected()`
1. Si `awaiting_reasoning_confirmation` es `True`:
   - Evaluar respuesta del usuario.
   - Si es afirmativa: mantener `current_reasoning_mode = "HIGH"`, asignar `awaiting_reasoning_confirmation = False`, y si hay instrucción asociada, asignarla como `texto`.
   - Si no es afirmativa: disparar en segundo plano `daemon.switch_reasoning_mode("LOW")`, enviar a la UI el retiro de `.dock-deep-focus`, resetear `awaiting_reasoning_confirmation = False` y, si la frase contenía otra orden (ej. *"abre la calculadora"*), ejecutarla en Low.
2. Si `awaiting_reasoning_confirmation` es `False`:
   - Evaluar `is_reasoning = detect_reasoning_intent(texto)`.
   - Si `is_reasoning` es `True` y `current_reasoning_mode != "HIGH"`:
     - Marcar elevación cognitiva.
     - Enviar a la UI la orden de activar `.dock-deep-focus` y pasar a Three.js el estado High.
     - Lanzar `daemon.switch_reasoning_mode("HIGH")` de forma concurrente con Track A (Instant Ack).
     - Actualizar tray a `"REASONING_HIGH"`.

#### 4.2.5. Reversión Automática y Puntos de Salida (Bias a Low)
- **Fin de Locución Final (`on_tts_finished("final")`):**
  - Si `current_reasoning_mode == "HIGH"`:
    - Si `last_espera_respuesta` es `False` (tarea de un solo paso):
      - Disparar `daemon.switch_reasoning_mode("LOW")`.
      - Remover clase `.dock-deep-focus` en UI.
      - Retornar tray a `"STANDBY"`.
      - `current_reasoning_mode = "LOW"`.
    - Si `last_espera_respuesta` es `True`:
      - Activar `awaiting_reasoning_confirmation = True`.
      - Iniciar captura de audio con timeout de 10s.
- **Timeout de Micrófono (`on_timeout()`):**
  - Si `awaiting_reasoning_confirmation` es `True` o `current_reasoning_mode == "HIGH"`:
    - Revertir de inmediato `daemon.switch_reasoning_mode("LOW")`.
    - Remover clase `.dock-deep-focus`.
    - `awaiting_reasoning_confirmation = False`.
    - `current_reasoning_mode = "LOW"`.
- **Cancelación por `request_standby()` o Comando de Reposo:**
  - Si `current_reasoning_mode == "HIGH"`:
    - Forzar reversión inmediata a Low (`switch_reasoning_mode("LOW")`).
    - Remover `.dock-deep-focus`.
    - Cancelar tareas activas (`global_interaction_id += 1`).

---

### 4.3. Vía Rápida Acústica: `InstantAckSpeaker` ([src/backend/instant_ack.py](../../src/backend/instant_ack.py))

#### 4.3.1. Detección por Tool Calling / System Prompt
Se dota a `InstantAckSpeaker` de la capacidad de reconocer explícitamente solicitudes de razonamiento avanzado y formular acuses especializados:
```python
REASONING_ACK_PROMPT = (
    "Fabricio te ha pedido expresamente que utilices razonamiento avanzado, pensamiento extendido o tu mayor nivel de inteligencia.\n"
    "Emite un ACUSE DE RECIBO inmediato y natural confirmando que activas el razonamiento avanzado y que necesitas unos instantes para pensarlo a fondo.\n"
    "DIRECTIVAS ESTRICTAS:\n"
    "1. UNA SOLA FRASE corta de 9 a 14 palabras (máximo 75 caracteres).\n"
    "2. Sin markdown, sin comillas ni opiniones técnicas.\n"
    "3. Concluye con frases breves como: 'y te respondo en breve' o 'y ya te digo'.\n"
    "EJEMPLOS:\n"
    "- 'Activando razonamiento avanzado, dame unos segundos para pensarlo a fondo y te respondo en breve.'\n"
    "- 'Entendido Fabricio, elevaré mi nivel de razonamiento para analizarlo y ya te digo.'\n"
    "- 'Comprendido, activo razonamiento profundo para revisar esto con cuidado y te cuento enseguida.'"
)
```
- Parámetro `is_reasoning_high: bool = False` en `generate_ack_text(user_text, is_reasoning_high=False)`.
- Si `is_reasoning_high` es `True`, se aplica `REASONING_ACK_PROMPT` con presupuesto de tokens optimizado (`max_tokens = 45`), garantizando síntesis ultrarrápida (<600 ms).
- En caso de caída de Groq API o timeout (>2.5s), el sistema utiliza una frase pre-calibrada en memoria: *"Activando razonamiento avanzado, lo analizo a fondo y te respondo en breve."*, manteniendo 0 ms de fricción acústica.

---

### 4.4. Reglas Cognitivas del Asistente: `src/akai_brain/AGENTS.md` ([src/akai_brain/AGENTS.md](../../src/akai_brain/AGENTS.md))

Se incorpora la sección formal de gobernanza cognitiva para el modo de razonamiento extendido:
```markdown
## Modo de Razonamiento Extendido (High Effort)
Cuando te encuentres operando bajo modo de razonamiento avanzado / extendido (`gemini-3.8-flash-high` con `--effort high`):
1. **Profundidad Analítica:** Aplica cadenas de pensamiento completas y rigurosas antes de sintetizar la respuesta final. Estructura razonamientos lógicos, comparativas arquitectónicas o depuraciones paso a paso.
2. **Tareas de Paso Único (`espera_respuesta: false`):** Si la consulta queda completamente resuelta en este turno, concluye con naturalidad. El sistema revertirá automáticamente al modo base.
3. **Tareas Multi-Paso (`espera_respuesta: true`):** Si la tarea requiere fases sucesivas o confirmación intermedia de Fabricio, ES OBLIGATORIO añadir al final del texto de voz de forma orgánica:
   "¿Deseas que continúe el siguiente paso con razonamiento avanzado?" (o fórmula conversacional equivalente).
   Nunca olvides esta pregunta de cierre cuando `espera_respuesta` sea true en modo High.
```

---

### 4.5. Sistema de Diseño e Identidad Visual (PyWebView / Three.js / CSS)

#### 4.5.1. Reglas Cromáticas Innegociables
- **Prohibición absoluta:** Tonos azules, violáceos, morados o cyan.
- **Paleta Deep Focus:**
  - Fondo del Dock y paneles: `#000000` / `#050505` (opaco absoluto, cancelando la translucidez para simbolizar máxima densidad/concentración energética).
  - Bordes: `rgba(255, 30, 30, 0.65)` (Rojo Carmesí Láser).
  - Sombra de resplandor: `0 0 24px rgba(220, 15, 15, 0.28)`.
  - Malla Three.js: `colorTop = 0xFF2020`, `colorBottom = 0xDD0F0E`.

#### 4.5.2. Estilos CSS ([src/frontend/styles.css](../../src/frontend/styles.css) y [src/frontend/expanded.css](../../src/frontend/expanded.css))
```css
/* Estado de Máxima Concentración Cognitiva (Extended Reasoning) */
.dock-deep-focus,
#dock-container.dock-deep-focus .smoked-glass,
#expanded-window.dock-deep-focus {
  background: #020102 !important;
  border-color: rgba(255, 30, 30, 0.65) !important;
  box-shadow: 0 0 24px rgba(220, 15, 15, 0.28), inset 0 0 20px rgba(0, 0, 0, 0.9) !important;
  transition: background 400ms cubic-bezier(0.16, 1, 0.3, 1),
              border-color 400ms cubic-bezier(0.16, 1, 0.3, 1),
              box-shadow 400ms cubic-bezier(0.16, 1, 0.3, 1) !important;
}

#dock-container.dock-deep-focus #status-title {
  color: #FF3030 !important;
  text-shadow: 0 0 8px rgba(255, 30, 30, 0.5) !important;
}
```

#### 4.5.3. Visualizador 3D Three.js ([src/frontend/visualizer.js](../../src/frontend/visualizer.js))
- Método `setDeepFocusMode(enabled: boolean)`:
  - Cuando `enabled == true`:
    - `colorThinkingTop = new THREE.Color(255/255, 32/255, 32/255)` (`#FF2020`).
    - `colorThinkingBottom = new THREE.Color(221/255, 15/255, 14/255)` (`#DD0F0E`).
    - `targetBloom = 0.92` (Bloom nítido, concentrado y de alta pureza).
  - Cuando `enabled == false`:
    - Restablece gradientes estándar (`colorThinkingTop` a carmesí estándar, `targetBloom` a 0.75).
- Texto del orbe: `[Razonamiento Avanzado]`, truncado defensivamente a ≤ 60 caracteres.

#### 4.5.4. Sincronización en UI (`app.js`, `expanded.js`)
- Funciones globales expuestas a Python:
  - `window.setDeepFocus(enabled: boolean)`: Añade o remueve la clase `.dock-deep-focus` sincronizadamente en el dock, `#preview-module` y `expanded-window`, notificando también al visualizador 3D.
- En `playAkaiVoice()`: cuando se reciba la bandera de reasoning high o en la finalización de audio de tareas únicas, asegurar que la clase se mantenga durante toda la locución y se remueva con la transición de 400ms al silenciarse.

#### 4.5.5. Bandeja del Sistema ([src/backend/tray_manager.py](../../src/backend/tray_manager.py))
- Extensión del mapa `STATUS_MAP`:
  ```python
  "REASONING_HIGH": "Akai — Razonamiento Avanzado (Pensando a fondo)"
  ```

---

## 5. Matriz de Riesgos y Mitigaciones

| Riesgo Técnico | Impacto | Probabilidad | Estrategia de Mitigación |
| :--- | :--- | :--- | :--- |
| **Error "takes no arguments" al usar `/model` en `stream-json`** | Alto | 100% si se intenta | **Prohibición absoluta** de enviar comandos interactivos al pipe `stdin`. Todo cambio de modelo/esfuerzo se efectúa mediante reinicio en caliente con `--continue`. |
| **Latencia de reinicio perceptible por el usuario (~800 ms)** | Medio | Alta si es síncrono | **Concurrencia con Track A (Masked Latency):** El reinicio corre en paralelo con la síntesis y locución del Instant Ack (~2.8s), logrando 0 ms de espera perceptible. |
| **Agotamiento de cuotas de Gemini por permanencia accidental en High** | Alto | Media | **Sesgo Estricto a Base (Bias hacia Low):** Retorno automático en tareas de un solo paso; timeout de 10s y reversión inmediata ante cualquier silencio, negativa o standby. |
| **Cuelgue o crash del subproceso `agy.exe` al conmutar** | Alto | Baja | **Watchdog de 5.0 segundos:** Si el proceso tarda > 5s en responder, se aborta la conmutación, se recupera el modelo Low base y se atiende la consulta en modo estándar sin interrumpir al usuario. |
| **Discrepancia o colisión de colores en Three.js** | Bajo | Baja | Uso exclusivo de paleta carmesí láser (`#FF2020` / `#DD0F0E`), prohibición absoluta de azules o púrpuras, y transición fluida vía `THREE.Color.lerp()`. |
| **Desincronización visual entre Dock y Ventana Grande** | Medio | Baja | Inyección coordinada de `.dock-deep-focus` a través del puente PyWebView en ambas ventanas simultáneamente. |

---

## 6. Estrategia de Verificación y Testing

1. **Pruebas Manuales E2E en Vivo (Zero-Bloatware):** Sin frameworks pesados (`pytest`/`unittest`). Verificación directa ejecutando `core.py` en Windows (Git Bash) interactuando por voz.
2. **Harness de Auditoría QA (`testing-checklist.md`):** Planilla exhaustiva con 32 criterios verificables cubriendo happy paths, casos límite (respuestas ambiguas, timeout de 10s, cancelaciones por `✕`), mediciones de latencia (<2ms pre-filtro) y métricas de recursos (~0% CPU en reposo, 0 MB VRAM dedicada).
3. **Inspección de Procesos y Logs:** Comprobación mediante Process Explorer y [logs/akai.log](../../logs/akai.log) para certificar 0 procesos huérfanos tras los reinicios en caliente con `taskkill /F /T`.
