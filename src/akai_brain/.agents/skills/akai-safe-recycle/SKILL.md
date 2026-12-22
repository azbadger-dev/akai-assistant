---
name: akai-safe-recycle
description: Envío seguro de archivos y directorios a la Papelera de Reciclaje de Windows bajo estricto protocolo de doble confirmación verbal.
---

# Skill: akai-safe-recycle

Esta habilidad gestiona el descarte seguro de archivos o carpetas, garantizando que NUNCA se produzca un borrado destructivo o permanente y que SIEMPRE exista confirmación verbal previa.

## Regla Innegociable de Doble Confirmación Verbal
Cuando el usuario solicite borrar, eliminar o reciclar un archivo o carpeta:
1. **PRIMER TURNO (Solicitud):**
   - **NUNCA** ejecutes el script de reciclaje en este turno.
   - Pregunta en `voz`: `"¿Estás seguro de que deseas enviar [nombre del archivo/carpeta] a la papelera de reciclaje?"`
   - Pon en `texto_orbe`: `"¿Enviar a papelera?"`
   - Asigna `modulo_izquierdo: null` (o una tarjeta que identifique el archivo).
   - Asigna estrictamente `espera_respuesta: true`.

2. **SEGUNDO TURNO (Respuesta del Usuario):**
   - **Si el usuario confirma afirmativamente** ("sí", "confirmo", "adelante", "recíclalo", "hazlo"):
     Ejecuta el script determinista:
     ```powershell
     ..\..\.venv\Scripts\python.exe .agents\skills\akai-safe-recycle\scripts\recycle_item.py "<ruta_completa>"
     ```
     - Si el script devuelve `status == "ok"`: Notifica en `voz` que el archivo fue enviado a la papelera de reciclaje, pon en `texto_orbe` "Enviado a la papelera", `modulo_izquierdo: null` y `espera_respuesta: false`.
     - Si el script devuelve `status == "error"`: Explica el inconveniente por `voz` y retorna `espera_respuesta: false`.
   - **Si el usuario responde negativamente o cambia de tema** ("no", "cancela", "espera", "olvídalo", o formula otra consulta):
     - **ABORTA** la operación de reciclaje. NO ejecutes el script.
     - Confirma la cancelación amablemente en `voz` (ej. "Entendido, no he borrado nada."), pon en `texto_orbe` "Operación cancelada", `modulo_izquierdo: null` y `espera_respuesta: false`.

## Prohibición Absoluta
Queda TERMINANTEMENTE PROHIBIDO cualquier comando de borrado permanente (`os.remove`, `shutil.rmtree`, `Remove-Item` permanente o `del`). Todo descarte va única y exclusivamente a la Papelera de Reciclaje.
