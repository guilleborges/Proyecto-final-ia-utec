# Diseño de la solución

## Problema y alcance

El Centro Horizonte recibe consultas sobre cursos, inscripciones, horarios y constancias. El
prototipo decide, para cada consulta, si puede **responderse con la documentación institucional**
(`resolved`) o si debe **derivarse a una persona** (`needs_review`), y conserva el resultado entre
ejecuciones.

**Dentro del alcance:** leer consultas desde `inbox/*.txt`, usar `knowledge/knowledge_base.md`
como única fuente, responder o derivar según la política de `especificacion_tecnica.md`, validar
el contrato JSON, registrar fallos técnicos como `error` y reintentarlos en la ejecución siguiente.

**Fuera del alcance (por consigna):** interfaz gráfica, envío de correos, bases de datos externas,
RAG, embeddings, agentes múltiples, despliegue público y vigilancia permanente de la carpeta. Solo
se usan datos sintéticos.

## Recorrido de una consulta

```text
inbox/consulta_XXX.txt
   │  Python lee el archivo (UTF-8); el id es el nombre sin extensión
   ▼
processor.py ── ¿ya está resolved o needs_review? ── sí ──► se omite
   │ no (nueva o en error)
   │ ¿vacía o ilegible? ── sí ──► error (no se envía a n8n)
   ▼
call_n8n  POST {"id", "question"} → http://127.0.0.1:5678/webhook/consultas-horizonte
   ▼
n8n: Webhook → Leer documentación → Extraer texto → Gemini → Armar respuesta (Code) → Respond to Webhook
   │                                                  └─ si falla Gemini o el JSON ──► HTTP 502
   ▼
processor.py valida el contrato ── inválido o fallo HTTP ──► error (motivo + intentos)
   │ válido
   ▼
data/state.json  (diccionario por id; se guarda después de cada consulta)
```

El diagrama completo con las decisiones está en [diagrama_flujo.png](diagrama_flujo.png); la fuente
editable es `diagrama_flujo.drawio`.

| Componente | Responsabilidad | No hace |
|---|---|---|
| **Python** | Leer configuración e inbox, saltear consultas finalizadas, validar la consulta, enviarla con intentos limitados, validar el contrato de la respuesta, persistir el estado, informar errores. | No decide si una consulta se responde o se deriva. |
| **n8n** | Recibir la consulta, leer y extraer la documentación montada en `/files/knowledge`, armar el prompt con el documento completo, llamar a Gemini, normalizar la salida y responder por el Webhook. | No guarda estado ni reintenta. |
| **Gemini** | Separar la consulta en partes, decidir `resolved` o `needs_review` según la política, redactar `answer` o `reason`, elegir categoría y fuentes. | No accede a otra información que la documentación del prompt. |

## Aplicación de la política de estados

| Situación | Tratamiento | Ejemplo verificado |
|---|---|---|
| Se responde con la documentación | `resolved`, `answer` + al menos una fuente | 006: contacto por correo |
| Ambigua o sin información suficiente | `needs_review`, `reason` explica qué falta | 012: "el curso" sin especificar; 011: sin información sobre presenciales |
| Varias preguntas, solo algunas respondibles | Se deriva **toda** la consulta y `reason` indica qué parte no se pudo resolver | 009 y 010 |
| Gestión reservada a una persona | `needs_review` | 014: convenio empresarial |
| Fuera de alcance | `needs_review`, `fuera_de_alcance`, `sources` vacía | 015 |
| Negación explícita en la documentación | `resolved` | 013: no se ofrece asesoramiento migratorio |
| Fallo técnico | Python registra `error` con motivo e intentos; se reintenta en la próxima ejecución | Conexión rechazada, HTTP 404, contrato incumplido |

## Decisiones

### Formas de entrada
- **Archivos en `inbox/`:** es la entrada principal y procesa todas las consultas pendientes.
- **Terminal (`python processor.py --preguntar`):** permite hacer una consulta y ver la respuesta en el momento.
- Las dos usan el mismo recorrido (`process_query`), la misma validación y el mismo archivo de
  estado. Solo cambia de dónde sale la pregunta.

### Estado y persistencia
- **Diccionario indexado por id** en `data/state.json`, con `status`, `category`, `answer`,
  `reason`, `sources`, `attempts` y `updated_at`.
- **Solo `resolved` y `needs_review` son finales.** `error` no lo es, por eso se reintenta en la
  próxima ejecución. *Alternativa descartada:* saltear todo id ya presente en el estado, que
  impedía reintentar los errores.
- **Guardado después de cada consulta**, con escritura a un archivo temporal y `os.replace`. Si el
  programa se corta, no se pierden los resultados anteriores ni queda un archivo a medio escribir.
- **Estado corrupto:** el programa se detiene con un mensaje claro (código 3) y no toca el archivo.
  *Alternativa descartada:* empezar con un estado vacío, que habría sobrescrito los resultados en silencio.

### Errores y reintentos
- **Máximo 2 intentos por ejecución** (`max_attempts`, con tope 3 en `config_loader.py`), para
  cumplir con "sin reintentos ilimitados".
- **Solo se reintentan en la misma ejecución los fallos de transporte reintentables** (conexión,
  timeout, 5xx). Un 404 corta enseguida porque indica que el workflow no está publicado y
  reintentar no lo arregla. Una respuesta que incumple el contrato queda en `error` y se reintenta en
  la ejecución siguiente. El primer diagrama reintentaba también las respuestas inválidas; se cambió
  porque, con temperatura 0, Gemini repite la misma respuesta (ver 010 y 012 en `pruebas.md`).
- **El nodo Gemini tiene salida de error** hacia un Respond to Webhook con HTTP 502, para que Python
  reciba un fallo técnico claro en lugar de esperar el timeout.

### Clasificación y fundamentación
- **Python no evalúa la ambigüedad.** Se consideró filtrar consultas ambiguas en Python para ahorrar
  tokens, pero se descartó: requiere entender el lenguaje y es la responsabilidad de Gemini. Python
  solo valida lo técnico (vacía, UTF-8, contrato).
- **Documento completo en el prompt**, como pide la consigna; es corto (unos 3 KB) y no justifica
  búsquedas ni RAG.
- **Temperatura 0**, para reducir la variación entre ejecuciones y que la comparación antes/después
  sea significativa.
- **El nodo Code** quita los bloques ```` ```json ````, fuerza `id` igual al recibido, elimina fuentes
  duplicadas y completa `sources: []` si falta. **No corrige** la coherencia entre `status`, `answer`,
  `reason` y `sources`: eso lo valida Python, para que los errores del modelo queden visibles.

### Decisiones sobre el prompt
- La política está escrita como reglas numeradas, con el formato de salida y las reglas de coherencia del contrato.
- **Modificación tras las pruebas:** la regla 5 distingue *negación explícita* (permite responder)
  de *ausencia de información* (obliga a derivar), con ejemplos de la documentación. Se agregaron
  reglas para la ambigüedad y para incluir siempre `sources`. El efecto medido está en
  [pruebas.md](pruebas.md#3-modificación-y-comparación-antesdespués).

### Entorno
- Se usa el `compose.yaml` del starter sin cambios (n8n 2.46.5, documentación montada en solo lectura).
- El procesador se ejecuta **fuera** del contenedor. Una versión anterior del compose tenía un
  servicio que corría Python dentro de Docker y otro que cargaba la credencial automáticamente; se
  descartaron por contradecir la consigna (ver bitácora).

## Uso responsable de IA

### Datos
- El sistema usa solo `knowledge_base.md` (sintético) y las consultas del inbox. La documentación se
  envía como **contexto** a Gemini; no se entrena ningún modelo.
- **Vacíos detectados:** no hay información sobre pagos en cuotas, cursos presenciales ni fechas para
  enero de 2027. En la línea de base, el modelo llenó esos vacíos afirmando que "no hay" (009, 011).
  Es el riesgo principal: una persona podría tomar como definitiva una respuesta que la institución nunca publicó.
- **Cómo reconoce el sistema que falta información:** por la regla 5 del prompt y la obligación de
  explicar el motivo en `reason`. Se verificó con 009–012 y 014–015.

### Herramientas y procesos
- Tecnologías: Python 3 (biblioteca estándar), n8n 2.46.5, Gemini `gemini-3.5-flash-lite`.
- Las respuestas se verificaron contrastando cada una con la documentación (tablas de `pruebas.md`).
  El material generado con IA durante el desarrollo se revisó y en varios casos se corrigió o se
  descartó (ver bitácora, "Uso de IA").

### Seguridad y privacidad
- **A Gemini se envía** solo el id, el texto de la consulta y la documentación sintética. **Localmente
  se guarda** el estado en `data/state.json`, que no se sube al repositorio.
- La API key vive solo en la credencial de n8n. `config.json`, `.env`, `data/*.json` y
  `credentials*.json` están en `.gitignore`, y el `workflow.json` exportado no contiene claves.
- **Con datos reales** aparecerían riesgos nuevos: consultas con datos personales enviadas a un
  servicio externo y almacenadas en texto plano. Haría falta anonimizar antes de enviar, definir
  cuánto tiempo se conserva el estado y revisar las condiciones de uso del proveedor.

### Funcionalidades y limitaciones
- El sistema comunica la necesidad de revisión con `needs_review` y un `reason` legible.
- **Riesgo pendiente:** consultas redactadas de otra forma podrían volver a confundir ausencia con
  negación; las pruebas cubren 16 consultas.
- **Riesgo pendiente:** Python valida la forma, no la veracidad. Una respuesta inventada con
  formato correcto pasaría la validación.

| Medidas implementadas | Mejoras pendientes |
|---|---|
| Documento completo como única fuente; temperatura 0 | Conjunto de pruebas más amplio con reformulaciones de las mismas preguntas |
| Regla explícita negación/ausencia y derivación de compuestas | Verificar automáticamente que las fuentes citadas contengan los hechos de `answer` |
| Validación estricta del contrato en Python | Revisión humana periódica de una muestra de `resolved` |
| Claves fuera del repositorio | Anonimización si se usaran datos reales |

## Organización del trabajo

| Integrante | Responsabilidad inicial |
|---|---|
| Gastón | `processor.py`, `state_store.py`, integración, `README.md`, `docs/diseno.md`, inicio de la bitácora |
| Vito | `inbox_reader.py`, `validators.py`, `tests/`, `docs/pruebas.md` |
| Guille | `http_client.py` (intentos sobre `call_n8n`), `config_loader.py`, `config.example.json`, sección de uso de IA |
| Los tres | Workflow de n8n y pruebas de integración |

**Orden acordado:** acordar el contrato y las firmas de las funciones, armar el workflow temprano,
trabajar en paralelo, integrar y después probar (12 consultas, segunda ejecución, ids nuevos y casos
técnicos). La revisión entre pares se hizo por pull requests en el repositorio (ver bitácora).
