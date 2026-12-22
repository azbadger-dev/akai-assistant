# Planilla de Testing y Validación E2E — Spec 010: Custom Wake Word "Oye Akai / Akai"

**Versión:** 1.0.0  
**Fecha:** 2026-10-18  
**Rol Responsable:** SDD QA Engineer (`sdd-qa`)  
**Trazabilidad:** [spec.md](spec.md) | [plan.md](plan.md)

Esta planilla establece los criterios formales, pasos de ejecución y puntos de falla críticos para certificar la integración del modelo personalizado ONNX de palabra clave y sus mecanismos de fallback y tolerancia a fallos silenciosa.

---

## 1. Verificación de Integridad del Modelo y Cero-Bloatware

| ID | Requisito | Procedimiento de Prueba | Criterio de Aceptación (Pasa/Falla) | Estado |
|---|---|---|---|:---:|
| **TC-01** | RF-14, RNF-4 | Inspeccionar la existencia y tamaño del archivo `models/oye_akai.onnx`. | **PASA:** El archivo existe en `models/oye_akai.onnx` y su tamaño en disco es estrictamente menor a **5.0 MB** (esperado: entre 800 KB y 1.2 MB). **FALLA:** Si no existe o supera los 5 MB. | [x] |
| **TC-02** | RF-15 | Cargar `models/oye_akai.onnx` mediante script ligero de verificación con `openwakeword.model.Model`. | **PASA:** Se inicializa sin advertencias de operadores ONNX incompatibles y devuelve predicciones numéricas válidas para un buffer de ceros. **FALLA:** Si arroja excepción de ONNXRuntime. | [x] |
| **TC-03** | RF-19, RF-20 | Inspeccionar el directorio del proyecto y el espacio scratch tras finalizar el entrenamiento. | **PASA:** No existe ningún archivo `.wav` residual en el repositorio ni en la carpeta scratch; los datasets temporales han sido completamente purgados. **FALLA:** Si quedan carpetas de audio o archivos `.wav` huérfanos. | [x] |
| **TC-04** | RNF-1, RNF-2 | Ejecutar Akai en reposo pasivo (Standby) y monitorear el Administrador de Tareas de Windows y `nvidia-smi`. | **PASA:** El consumo promedio de CPU es **< 1.0%** y el consumo de memoria en la GPU NVIDIA RTX 2060 es exactamente **0 MB VRAM** (inferencia 100% CPU). **FALLA:** Si la CPU supera el 2.5% sostenido o se asigna memoria en GPU. | [x] |

---

## 2. Detección Acústica y Activación Dual (Happy Path)

| ID | Requisito | Procedimiento de Prueba | Criterio de Aceptación (Pasa/Falla) | Estado |
|---|---|---|---|:---:|
| **TC-05** | RF-2, RNF-3 | Con Akai en reposo (Standby, dock oculto), pronunciar a volumen conversacional normal: *"Oye Akai"*. | **PASA:** El modelo calcula un score $\ge 0.60$, el dock emerge fluidamente sobre la barra de tareas en **$< 250\text{ ms}$** y el orbe pasa al estado `[Escuchando...]` (rojo activo). **FALLA:** Si no despierta o la latencia supera los 250 ms. | [x] |
| **TC-06** | RF-3, RNF-3 | Con Akai en reposo (Standby, dock oculto), pronunciar firmemente la palabra clave directa aislada: *"Akai"*. | **PASA:** El modelo calcula un score $\ge 0.60$, el dock emerge de inmediato en **$< 250\text{ ms}$** y el orbe transiciona a `[Escuchando...]`. **FALLA:** Si requiere obligatoriamente el prefijo "Oye" para activarse. | [x] |
| **TC-07** | RF-1, RF-4 | Mantener silencio en la sala durante 2 minutos continuos con el micrófono conectado. | **PASA:** Akai se mantiene 100% invisible en Standby, bucle de visualizador en 0 FPS y ningún evento espurio registrado en logs. **FALLA:** Si se produce un despertar fantasma. | [x] |
| **TC-08** | RF-2 | Probar activación a diferentes distancias del micrófono (30 cm, 1 metro y 2 metros). | **PASA:** Detecta correctamente en las tres distancias manteniendo el umbral $\ge 0.60$. **FALLA:** Si a 1 metro de distancia conversacional no detecta la llamada. | [x] |

---

## 3. Resistencia a Fonemas Adversariales y Falsos Positivos

| ID | Requisito | Procedimiento de Prueba | Criterio de Aceptación (Pasa/Falla) | Estado |
|---|---|---|---|:---:|
| **TC-09** | RF-5, RNF-5 | Pronunciar claramente la palabra adversarial *"Akira"* frente al micrófono. | **PASA:** El score calculado se mantiene por debajo de 0.60 (esperado: $< 0.40$). Akai permanece oculto en Standby. **FALLA:** Si se abre el dock. | [x] |
| **TC-10** | RF-5, RNF-5 | Pronunciar claramente la frase *"Aquí cayó el objeto"*. | **PASA:** Ni "Aquí" ni "Cayó" superan el umbral de 0.60. No hay activación. **FALLA:** Si el asistente despierta. | [x] |
| **TC-11** | RF-5, RNF-5 | Pronunciar palabras aisladas monosilábicas/bisilábicas: *"Kai"*, *"Caí"*, *"Ay"*, *"Oye"*. | **PASA:** Todas las muestras son rechazadas ($score < 0.60$). Akai permanece en reposo. **FALLA:** Si alguna de ellas activa la escucha. | [x] |
| **TC-12** | RF-5, RNF-5 | Pronunciar frases de activación de otros asistentes: *"Oye Alexa"*, *"Oye Siri"*, *"Hey Google"*. | **PASA:** No despierta con el modelo `oye_akai.onnx` cargado ($score < 0.60$). **FALLA:** Si confunde el fonema con "Oye Akai". | [x] |
| **TC-13** | RNF-5 | Reproducir durante 15 minutos un video de YouTube o podcast en español con volumen moderado en los altavoces de la PC. | **PASA:** Cero falsas activaciones durante el periodo de reproducción continua. **FALLA:** Si el dock emerge durante el consumo de contenido multimedia. | [x] |

---

## 4. Tolerancia a Fallos Silenciosa y Modo Fallback (`alexa`)

| ID | Requisito | Procedimiento de Prueba | Criterio de Aceptación (Pasa/Falla) | Estado |
|---|---|---|---|:---:|
| **TC-14** | RF-16 | **Simulación de Ausencia de Modelo:** Renombrar temporalmente `models/oye_akai.onnx` a `models/oye_akai.onnx.bak` e iniciar Akai (`python src/backend/core.py`). | **PASA:** La aplicación arranca sin crashear. `AudioEngine` registra una advertencia en consola/log e inicializa de forma transparente el modelo de respaldo `alexa`. **FALLA:** Si el proceso falla con `FileNotFoundError` o detiene el bucle. | [x] |
| **TC-15** | RF-16, RF-17 | Con el modelo renombrado (en modo Fallback), observar la UI del Dock compacto al activarse o emerger. | **PASA:** El `#status-module` muestra un indicativo sutil en color carmesí **`#D60B0B`** (borde y/o título `[FALLBACK: ALEXA]`) informando el estado de contingencia. **FALLA:** Si no hay indicación visual o si aparece una ventana de alerta nativa del sistema operativo (MessageBox). | [x] |
| **TC-16** | RF-16 | En modo Fallback, pronunciar la palabra de activación de contingencia *"Alexa"*. | **PASA:** Akai despierta fluidamente ante "Alexa" con el modelo base y procesa los comandos normalmente. **FALLA:** Si no responde a "Alexa" mientras está en contingencia. | [x] |
| **TC-17** | RF-16 | En modo Fallback, pronunciar *"Oye Akai"*. | **PASA:** No se activa (confirmando que el modelo `oye_akai` está desacoplado). **FALLA:** Si produce comportamientos indefinidos. | [x] |
| **TC-18** | RF-16 | **Simulación de Archivo Corrupto:** Crear un archivo vacío de 0 bytes o con texto arbitrario en `models/oye_akai.onnx` e iniciar Akai. | **PASA:** Atrapa silenciosamente la excepción de carga ONNX, activa el modo Fallback (`alexa`) y despacha la alerta `#D60B0B` a la UI sin emitir error al usuario. **FALLA:** Si la app crashea al inicio. | [x] |
| **TC-19** | RF-18 | **Restauración del Modelo:** Restaurar el archivo original `models/oye_akai.onnx` y reiniciar Akai. | **PASA:** Carga exclusivamente `oye_akai.onnx`, el indicador carmesí `#D60B0B` se desactiva y el asistente responde a "Oye Akai" / "Akai". **FALLA:** Si el estado de contingencia queda retenido indebidamente. | [x] |

---

## 5. Ciclo de Vida, Micrófono y Concurrencia

| ID | Requisito | Procedimiento de Prueba | Criterio de Aceptación (Pasa/Falla) | Estado |
|---|---|---|---|:---:|
| **TC-20** | RF-1 | Tras la detección de la palabra clave, verificar que el stream de PyAudio en `_listen_loop()` se pause (`stop_stream()`) mientras SpeechRecognition graba el comando. | **PASA:** La transcripción de voz ocurre sin errores de conflicto por acceso exclusivo al micrófono. Al finalizar, el streaming de Wake Word se reanuda de inmediato. **FALLA:** Si el micrófono se bloquea o arroja error de dispositivo ocupado. | [x] |
| **TC-21** | HU-1, RF-2 | Probar invocaciones consecutivas rápidas: activar con "Oye Akai", esperar respuesta, colapsar a Standby y volver a activar a los 2 segundos. | **PASA:** Ambas activaciones operan con idéntica fluidez sin desincronización de hilos. **FALLA:** Si el motor de audio queda congelado o sordo en la segunda invocación. | [x] |
| **TC-22** | RNF-6 | Desconectar momentáneamente el adaptador de red (sin internet) y probar la invocación de la palabra clave. | **PASA:** La detección de la palabra clave opera 100% local en CPU ONNX sin depender de la red externa. **FALLA:** Si la ausencia de internet bloquea la inferencia del modelo ONNX. | [x] |

---

## 6. Resumen de Aprobación

- **Total de Pruebas:** 22 Casos de Prueba.
- **Criterio de Cierre de la Spec:** 100% de Casos en estado **PASA** (22/22).
- **Firma del QA Tester:** SDD Quality Assurance Engineer (`sdd-qa`)  
- **Fecha de Validación:** 2026-10-18  
- **Veredicto Final:** **APROBADO PARA PRODUCCIÓN Y PASE A USUARIO (E2E)**

