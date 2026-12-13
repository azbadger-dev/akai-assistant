---
name: commit
description: >-
  [SOLO COMANDO MANUAL] No invocar de forma autónoma. Ejecuta el flujo oficial de commit (y push opcional con `/commit push`) en A.K.A.I.: valida higiene del árbol, alinea Conventional Commits en inglés con `git log`, evita reintentos fallidos de sandbox en `.git/index.lock` y reporta el resultado. Usar únicamente cuando el usuario invoque `/commit` o autorice explícitamente hacer commit.
---

# Commit Manager (`/commit`)

## Propósito
Estandarizar y agilizar la creación de commits (y push opcional) en A.K.A.I. una vez que el usuario haya validado los cambios y lo autorice explícitamente, evitando desperdiciar tokens en errores previsibles de sandbox y garantizando higiene y formato consistente.

---

## Procedimiento Obligatorio

### 1. Inspección de higiene e historial (solo lectura, en sandbox)
1. Ejecutar `git status -s` y `git log -n 10 --oneline`.
2. Si `git status -s` está vacío:
   - Si el usuario invocó `/commit push` (o pidió push explícitamente) y `git status -sb` muestra commits locales adelantados, pasar directo al **Paso 4**.
   - En caso contrario, informar que el árbol está limpio y no hay cambios para commitear.
3. Verificar que no existan archivos temporales, carpeta `scratch/`, secretos (`.env`) ni archivos locales/privados (`USER.md`, `.git-archive-log.md`, `config.json`, `fast_path_config.json`, `logs/`). Si aparece alguno, detenerse y reportarlo al usuario antes de hacer staging.
4. Verificar la regla de *split-commit* (`AGENTS.md` §3): si se mezclan cambios independientes o una ampliación post-validación `> 300` líneas con una spec base, sugerir dividirlos salvo indicación explícita del usuario.

### 2. Redacción del mensaje (Conventional Commits en inglés)
1. Alinear tipo, alcance y referencias (`Spec NNN`, `HF-NNN`) con `git log -n 10 --oneline`:
   - `feat(scope): ... (Spec NNN)`
   - `fix(scope): ... (HF-NNN)`
   - `refactor(scope): ...`
   - `docs(scope): ...`
   - `chore(scope): ...`
2. Redactar un mensaje imperativo, conciso y fiel al diff real, respetando cualquier foco o instrucción adicional indicada por el usuario al invocar `/commit`.

### 3. Staging y Commit directo (`BypassSandbox: true`)
En Windows, el sandbox bloquea la creación de `.git/index.lock` (`Permission denied`). Por ello, tras haber verificado el árbol limpio en el Paso 1, ejecutar **directamente con `BypassSandbox: true`** (sin quemar un intento previo fallido en sandbox, manteniendo activo el hook `PreToolUse` `force_ask` en `.agents/hooks.json`):
1. `git add <rutas>` (staging selectivo si hay archivos a excluir) o `git add -A` cuando todo el árbol auditado pertenezca al commit.
2. `git commit -m "<mensaje>"` (comando literal sin `$(...)` ni encadenamientos para preservar aprobación limpia por prefijo).

### 4. Push opcional (solo bajo petición explícita)
- **Nunca** ejecutar `git push` cuando el usuario invoque `/commit` a secas.
- Únicamente si el usuario invoca `/commit push` o solicita el push de forma explícita, ejecutar `git push` **directamente con `BypassSandbox: true`** (requiere acceso de red).

### 5. Verificación y reporte final (en sandbox)
1. Ejecutar `git status -sb` y `git log -n 2 --oneline`.
2. Reportar de forma compacta:
   - Rama actual, hash corto + mensaje del commit y archivos modificados/agregados.
   - Confirmación de árbol limpio (y estado de sincronización con `origin` si se realizó push).

---

## Restricciones Innegociables
- **Nunca autónomo:** Prohibido ejecutar esta skill o hacer `git commit`/`git push` sin invocación o autorización explícita del usuario.
- **Integridad del historial:** Prohibido usar `--no-verify`, `--amend` sobre commits ya publicados o `git push --force` salvo orden explícita del usuario.
- **Ante fallos reales:** Si un comando falla por conflictos, rechazo remoto o error de hook (no por restricciones de sandbox), detenerse de inmediato y reportar la causa raíz al usuario.
