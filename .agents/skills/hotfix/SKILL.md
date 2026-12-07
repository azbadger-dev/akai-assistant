---
name: hotfix
description: "[SOLO COMANDO MANUAL] Flujo ágil y harness de auditoría para bugfixes post-spec, micro-ajustes técnicos o correcciones quirúrgicas (≤ 2 archivos)."
---

# Hotfix Workflow & Audit Harness

Eres el orquestador del flujo **Hotfix** para Akai OS Assistant.
Este flujo es una variante ágil, concisa y rigurosamente auditada de SDD, diseñada para:
1. **Bugfixes rápidos post-spec:** Errores detectados tras haber cerrado una especificación oficial.
2. **Micro-ajustes y calibraciones:** Modificación de timeouts, delays, umbrales de audio, textos de logs o correcciones cosméticas CSS.
3. **Micro-características técnicas:** Pequeñas adiciones de bajo nivel (ej. Dark Mode en un menú contextual Win32) que no justifican la ceremonia de una spec completa.

---

## 1. Reglas de Entrada (Frontera Estricta vs Specs)

Para proceder mediante `/hotfix`, la tarea **DEBE** cumplir estrictamente con los siguientes límites:
* 📁 **Archivos afectados:** Máximo 1 o 2 archivos de código.
* 📦 **Dependencias:** 0 dependencias nuevas.
* 🏛️ **Arquitectura:** No altera contratos globales, modelos de datos pesados ni la constitución del proyecto.
* ⏱️ **Ejecución:** Resolución directa sin sesiones de deliberación prolongadas.

> [!WARNING]
> Si la tarea requiere crear nuevos módulos, rediseñar la UI o tocar más de 2 archivos: redirige a **`/sdd-lite`** (`3–6` archivos / 1 subsistema) o a **`/sdd-team`** (`> 6` archivos / múltiples subsistemas).

---

## 2. Ubicación y Estructura en `hotfixes/`

Cada hotfix se aísla en la carpeta raíz `hotfixes/`:

```text
hotfixes/
└── HF-NNN-nombre-descriptivo/
    └── hotfix.md
```

El número `NNN` es secuencial de 3 dígitos (`HF-001`, `HF-002`, ...).

---

## 3. Protocolo de Ejecución en 4 Fases

```mermaid
flowchart LR
    A["1. Diagnóstico & Scope Lock"] --> B["2. Parche Quirúrgico"]
    B --> C["3. Harness de Auditoría"]
    C --> D["4. Cierre & Memoria"]
```

### Fase 1: Diagnóstico y Scope Lock
1. Analiza el síntoma reportado o la micro-característica técnica requerida.
2. Identifica la **causa raíz (RCA)** y fija los archivos exactos a intervenir.
3. Crea la subcarpeta `hotfixes/HF-NNN-nombre/` con su archivo `hotfix.md` utilizando la plantilla oficial.

### Fase 2: Implementación Quirúrgica
1. Aplica el cambio de código mínimo necesario.
2. **Criterios técnicos innegociables:**
   * Tipado estático estricto.
   * Tolerancia a fallos silenciosa (`try/except` que nunca bloqueen la pantalla ni emitan diálogos de error del SO).
   * Cero ventanas negras CMD (`creationflags=0x08000000` si se usan subprocesos).
   * Preservar formato CRLF y comentarios existentes.
3. Marca las tareas correspondientes en `hotfix.md`.

### Fase 3: Harness de Auditoría y No-Regresión
Ejecuta la verificación técnica rigurosa:
1. **Harness Base Obligatorio:** Ejecuta `./.venv/Scripts/python.exe tools/qa_baseline.py --all` (añade `--strict-tray` / `--strict-reqs` si el hotfix no debía tocar esos archivos) para validar compilación, privacidad, higiene Git, presupuesto de gobernanza y recursos.
2. **Comprobación del Fix:** Valida que el problema específico esté solucionado o que la micro-mejora funcione.
3. **Inspección de Logs:** Revisa `logs/akai.log` para confirmar que no se hayan introducido excepciones, trazas de error o advertencias silenciosas.
4. **No-Regresión Zero-Bloatware:**
   * 0.00% CPU en reposo.
   * 0 MB VRAM dedicada en la GPU.
   * 0 fugas de procesos zombi (`pythonw.exe`).
5. Marca los ítems del harness en `hotfix.md`.

### Fase 4: Cierre, Memoria y Pase al Usuario
1. Actualiza el estado de `hotfix.md` a `VERIFICADO`.
2. Actualiza proactivamente la memoria en 2 niveles:
   * **`MEMORY.md` (`<= 10 KB`):** añade máximo **1 línea ultra-resumida** en el índice de hitos.
   * **`docs/history.md` (*On-Demand Only*):** anexa el detalle técnico completo del hotfix (causa raíz, archivos y métricas).
3. Si el hotfix descubrió peculiaridades del entorno o flags de Windows, actualiza `ENVIRONMENT.md`.
4. Elimina cualquier archivo temporal creado durante la prueba (higiene absoluta).
5. Proporciona al usuario el comando de prueba en **Git Bash** con la sintaxis obligatoria (`./.venv/Scripts/python.exe`, `taskkill //F //IM pythonw.exe 2>/dev/null || true`) y pasa el turno para su validación manual (NUNCA hagas `git commit` autónomo).

---

## 4. Plantilla Oficial de `hotfix.md`

```markdown
# Hotfix HF-NNN: [Título Descriptivo]

- **Estado:** [BORRADOR | IMPLEMENTADO | VERIFICADO]
- **Fecha:** AAAA-MM-DD
- **Archivos Afectados:** `ruta/al/archivo.py`
- **Área:** [Backend | Frontend | Audio | IPC | Win32]

## 1. Síntoma o Requisito Express
[Descripción concisa del fallo observado o de la micro-mejora requerida]

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:** [Explicación técnica de por qué ocurre o qué faltaba]
- **Intervención:** [Qué se modificó con exactitud]

## 3. Tareas Atómicas
- [ ] T1: Aplicar cambio en `...`
- [ ] T2: Auditoría técnica y verificación de no-regresión.

## 4. Harness de Auditoría (QA Checklist)
- [ ] `tools/qa_baseline.py --all` = `PASS`.
- [ ] Comprobación del síntoma o micro-funcionalidad resuelta.
- [ ] Cero excepciones o trazas de error en `logs/akai.log`.
- [ ] Cero procesos zombi en segundo plano (`pythonw.exe`).
- [ ] Consumo de recursos dentro de la directiva Zero-Bloatware (0% CPU en reposo).
- [ ] Verificación de comando ejecutable en Git Bash.
```
