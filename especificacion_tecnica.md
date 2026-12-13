# Especificación técnica del proyecto

Aquí se define qué datos intercambian los componentes y cómo se conservan los estados. Consulten esta especificación al diseñar la solución y al implementar y probar el procesador Python y el workflow.

## Contrato de consultas y estados

Cada archivo `.txt` contiene una consulta. Su nombre sin extensión es el identificador: `consulta_001.txt` corresponde a `consulta_001`. Para este prototipo, no cambien el contenido de una consulta finalizada manteniendo el mismo identificador: utilicen un identificador nuevo para una nueva prueba.

Python envía un objeto JSON:

```json
{"id": "ejemplo", "question": "¿Cómo puedo contactar al área administrativa?"}
```

n8n devuelve un objeto con estas seis propiedades:

| Campo | Requisito |
|---|---|
| id | Cadena idéntica al identificador recibido |
| category | Una de institucion, cursos, inscripciones, horarios, calendario, certificaciones o fuera_de_alcance |
| status | resolved o needs_review |
| answer | Texto no vacío si resolved; null si needs_review |
| reason | null si resolved; explicación no vacía si needs_review |
| sources | Lista sin duplicados con identificadores de secciones utilizados |

Las fuentes válidas son `institucion`, `cursos`, `inscripciones`, `calendario` y `certificaciones`. Una respuesta `resolved` debe citar al menos una fuente que respalde realmente sus afirmaciones. Para `needs_review`, citen las fuentes que justifiquen la derivación; la lista puede estar vacía si la consulta carece de relación con la base.

Por ejemplo, una respuesta con el formato esperado podría ser:

```json
{
  "id": "ejemplo",
  "category": "institucion",
  "status": "resolved",
  "answer": "La atención administrativa se realiza por consultas@centrohorizonte.example.",
  "reason": null,
  "sources": ["institucion"]
}
```

La categoría indica el tema principal. En una consulta con varios temas, justifiquen su elección de categoría principal y atiendan todas las partes.

Apliquen esta política:

- `resolved`: todas las partes relevantes pueden contestarse con hechos explícitos de la documentación y no requieren una actuación humana indicada en ella.
- `needs_review`: falta información, la pregunta es ambigua, alguna parte no puede resolverse, el tema está fuera de alcance o la documentación reserva la gestión a una persona.
- Una negación explícita sobre un tema institucional dentro del alcance puede resolver una pregunta. Las consultas ajenas al alcance se derivan. En cambio, “no hay información publicada” no confirma que una actividad no vaya a existir: si se pregunta por esa disponibilidad futura, debe derivarse.
- Si una consulta tiene varias partes y una requiere revisión, deriven el conjunto y expliquen el motivo. No se exige responder parcialmente dentro de `answer`.
- `error` representa un fallo técnico y lo registra Python, no una decisión funcional del modelo. Conserven el identificador, un motivo útil y los resultados anteriores.

Mantengan un diccionario indexado por identificador y persístanlo como JSON. No vuelvan a enviar consultas `resolved` o `needs_review` al ejecutar nuevamente el programa. Las consultas en `error` deben volver a intentarse en una ejecución posterior. No implementen un ciclo de reintentos ilimitado. Un archivo de estado corrupto debe producir un error visible sin ser sobrescrito silenciosamente.
