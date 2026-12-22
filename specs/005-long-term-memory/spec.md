# Spec 005 - Long-Term Memory & Identity Pronouns

## Motivación y Contexto
Akai OS Assistant necesita mantener consistencia en su identidad (usando pronombres femeninos para sí misma y masculinos para el usuario) y recordar preferencias, reglas o hechos importantes definidos por el usuario a largo plazo. Actualmente, el contexto se pierde entre sesiones. Para solucionar esto sin inflar el consumo de recursos (zero-bloatware), implementaremos un sistema de memoria a largo plazo (LTM) basado en un archivo ligero y actualizaremos el System Prompt base para reflejar su identidad de género y las memorias almacenadas.

## Requerimientos Funcionales (RF)
- **RF1. Identidad de Género en el System Prompt:** El System Prompt base de Akai debe instruir al LLM para que utilice exclusivamente pronombres femeninos al referirse a sí misma (ej. "yo soy tu asistente lista") y pronombres masculinos al referirse al usuario.
- **RF2. Archivo de Memoria LTM y Categorización:** Debe existir un archivo ligero y nativo en disco (ej. `long_term_memory.json`) estructurado en categorías lógicas: "Contexto General", "Reglas" y "Contexto Usuario".
- **RF3. Inyección de Memoria en el System Prompt:** El contenido del archivo de memoria a largo plazo (LTM) debe ser leído e inyectado dinámicamente como parte del System Prompt en todas y cada una de las peticiones realizadas al LLM.
- **RF4. Comando Explícito de Guardado (Recordar):** Akai debe poder procesar un comando o acción específica desde el LLM (a través de `parse_command`) para añadir nuevos datos al archivo LTM en su categoría correspondiente, asignándoles un ID y un título.
- **RF5. Comando Explícito de Borrado/Edición por ID (Olvidar/Modificar):** Para evitar errores, Akai debe procesar comandos para eliminar o modificar registros previos en el archivo LTM usando explícitamente su ID numérico (ej. "Borra el recuerdo 5 de mi contexto personal").
- **RF6. Visualización de Memoria (Listar Contexto):** Akai debe poder procesar una solicitud del usuario para listar y mostrar de forma estructurada (por categorías y con su respectivo título e ID) todo el contexto LTM almacenado, representándolo en su "Módulo Izquierdo" en la interfaz.

## Requerimientos No Funcionales (RNF)
- **RNF1. Zero-Bloatware:** Se prohíbe el uso de bases de datos vectoriales (como ChromaDB, Pinecone, etc.) o dependencias de terceros pesadas. El almacenamiento y gestión de la memoria LTM debe realizarse estrictamente usando módulos nativos de la librería estándar de Python (`json`).
- **RNF2. Persistencia y Tolerancia a Fallos:** Las operaciones de lectura/escritura sobre el archivo LTM deben manejar fallos silenciosamente. Si el archivo no existe, debe crearse vacío o con estructura por defecto sin arrojar ventanas de error o crashear la aplicación.
- **RNF3. Eficiencia de Tokenización:** El contenido inyectado en el System Prompt desde el LTM debe ser conciso, estructurado y limitarse a los hechos clave, para evitar saturar la ventana de contexto o ralentizar los tiempos de inferencia del LLM.

## Casos de Uso (Flujo de Interacción)

1. **Definir un nuevo recuerdo:**
   - **Usuario:** "Akai, añade a mis reglas que siempre debes hablar de manera formal."
   - **Akai (LLM):** Detecta la orden explícita y emite el comando de guardado. Responde al usuario: "Entendido, he guardado esta nueva regla."
   - **Backend:** Recibe el comando desde el LLM, añade la preferencia a la categoría "Reglas" con un nuevo ID y lo guarda en disco.

2. **Mostrar el Contexto (LTM):**
   - **Usuario:** "Akai, muéstrame todo lo que recuerdas sobre mí."
   - **Akai (LLM):** Emite el comando para mostrar contexto.
   - **Frontend/Backend:** Lee el JSON y renderiza en el Módulo Izquierdo las listas de recuerdos separadas por "Contexto General", "Reglas" y "Contexto Usuario", mostrando cada entrada con su Título e ID.

3. **Olvidar o modificar un recuerdo por ID:**
   - **Usuario:** "Akai, borra la regla número 3, ya no hace falta que me hables formal."
   - **Akai (LLM):** Detecta la orden explícita de eliminación con el ID objetivo (3) y la categoría "Reglas", emitiendo el comando correspondiente. Responde: "He eliminado la regla número 3."
   - **Backend:** Actualiza el archivo LTM, eliminando la entrada con dicho ID.
