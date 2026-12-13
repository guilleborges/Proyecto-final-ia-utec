# Criterios de evaluación del proyecto integrador

Material v0.3.0. Se conserva la distribución de puntos de la rúbrica v0.2 del material de origen. Propuesta para revisión académica, alineada con la consigna y las tareas del proyecto en la plataforma. Se asigna una única nota de equipo sobre 100 puntos, igual para todos los integrantes. No se agrega un mínimo de aprobación ni una condición eliminatoria propia de este material.

| Dimensión | Puntos máximos | Evidencia |
|---|---:|---|
| Bitácora, proceso y decisiones | 45 | Diseño, decisiones, evolución, contribuciones y uso de IA |
| Solución funcional | 20 | Procesador, persistencia, workflow, respuestas y derivaciones |
| Pruebas y validación | 15 | Casos, resultados, diagnóstico y comparación de una mejora |
| Presentación y defensa | 20 | Demostración, comprensión y comunicación del equipo |
| Total | 100 | Revisión manual de evidencias y defensa |

## Distribución por criterio

| Criterio | Máximo | Para obtener el puntaje completo |
|---|---:|---|
| Análisis y diseño | 10 | Problema, límites, responsabilidades y recorrido coherentes con los requisitos |
| Decisiones justificadas | 10 | Alternativas y decisiones técnicas o funcionales sustentadas en evidencia |
| Bitácora y evolución | 15 | Registro durante el desarrollo con cambios, dificultades, resultados y próximos pasos verificables |
| Colaboración y uso de IA | 10 | Contribuciones identificadas, coordinación y revisión crítica del material generado con IA |
| Procesador y persistencia | 8 | Archivos, contrato, conservación del estado, prevención de reprocesamiento y tratamiento de errores correctos |
| Integración y documentación | 6 | n8n lee el Markdown y se comunica con Python y Gemini según el contrato; entorno reproducible |
| Respuestas y derivaciones | 6 | Clasificación pertinente, hechos respaldados y aplicación de la política resolved/needs_review |
| Cobertura de pruebas | 6 | Doce casos públicos, tres adicionales y comprobaciones técnicas relevantes con resultados esperados previos |
| Diagnóstico y mejora | 6 | Análisis de fallos y comparación antes/después con repetición del conjunto público completo |
| Reproducción de pruebas | 3 | Instrucciones y evidencias que permiten verificar los resultados |
| Comprensión compartida | 10 | Todos explican las decisiones, los artefactos y los resultados con sus límites |
| Demostración | 5 | Muestra un recorrido funcional, una derivación y la recuperación de un fallo técnico |
| Comunicación | 5 | Presentación clara y respuestas sustentadas en evidencias |
| Total | 100 | |

En cada criterio se asigna el máximo cuando se cumplen sus condiciones, cero si no existe evidencia pertinente y un puntaje intermedio proporcional a lo demostrado. El mentor debe justificar los puntajes parciales con observaciones concretas.

## Evidencias que se revisan

| Criterios | Evidencia principal |
|---|---|
| Análisis y diseño; Decisiones justificadas | `docs/diseno.md`, alternativas registradas en la bitácora y explicación del equipo |
| Bitácora y evolución; Colaboración y uso de IA | `docs/bitacora.md`, cambios vinculados a artefactos, contribuciones y verificación de la ayuda de IA |
| Procesador y persistencia | Código del procesador, ejecuciones con archivos y estados, y evidencias técnicas en `docs/pruebas.md` |
| Integración y documentación | `compose.yaml`, configuración de ejemplo, `workflow.json`, README y reproducción local |
| Respuestas y derivaciones | Resultados sintéticos contrastados con `knowledge/knowledge_base.md` y la política de la [especificación técnica](especificacion_tecnica.md) |
| Cobertura de pruebas; Diagnóstico y mejora; Reproducción de pruebas | `docs/pruebas.md`, esperados previos, resultados, comparación de la mejora e instrucciones de reproducción |
| Comprensión compartida; Demostración; Comunicación | `presentacion/README.md`, demostración y respuestas de todos los integrantes en la defensa |

Los máximos y las condiciones de la tabla anterior se aplican por criterio. Una evidencia puede informar más de un criterio, pero un mismo defecto no debe generar una penalización automática repetida: se valora qué demuestra el equipo en cada dimensión.

La evaluación de Gemini no exige coincidencias literales con una respuesta modelo. Se revisan los hechos, sus fuentes y la política de derivación publicada. Puede haber distintas categorías principales razonables en consultas con varios temas. Un fallo puntual del modelo afecta la evidencia de calidad correspondiente; no convierte automáticamente todo el proyecto en cero. Tampoco se considera correcta una funcionalidad únicamente porque el equipo haya documentado su ausencia.

No se suman puntos extra por RAG u otras extensiones. El uso de IA está permitido, pero el equipo debe verificarlo y comprenderlo. La revisión incluye preguntas a diferentes integrantes, manteniendo una sola nota grupal.
