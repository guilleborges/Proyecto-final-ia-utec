# Registro de pruebas

## Entorno y procedimiento

| Elemento | Valor |
|---|---|
| Fecha | 13/12/2026 |
| n8n | 2.46.5 (Docker, `compose.yaml` del starter) |
| Modelo | `gemini-3.5-flash-lite`, temperatura 0 |
| Python | 3.12, solo biblioteca estándar |
| Workflow | `workflow.json` (Webhook `POST /webhook/consultas-horizonte`) |
| Configuración | `config.json` copiado de `config.example.json`: `max_attempts` 2, `timeout_seconds` 90 |

Comandos (desde la carpeta del proyecto, con n8n prendido y el workflow publicado):

```powershell
python processor.py                          # procesa inbox/ y guarda data/state.json
python -m unittest discover -s tests -v      # pruebas unitarias (no usan n8n)
```

Para repetir el conjunto público desde cero sin perder resultados anteriores:

```powershell
Copy-Item data/state.json data/state_respaldo.json
Remove-Item data/state.json
python processor.py
```

Las pruebas técnicas que alteran el estado se ejecutaron sobre **copias** en una carpeta temporal,
con un `config.json` propio (`python processor.py --config <carpeta>/config.json`). El estado real
del proyecto no se modificó. No se registran claves: la API key de Gemini vive solo en la credencial de n8n.

## 1. Conjunto público: línea de base (workflow original)

Primera ejecución con las 12 consultas del starter. El resultado esperado se definió leyendo
`knowledge/knowledge_base.md` y la política de `especificacion_tecnica.md`.

| Caso | Consulta | Esperado | Obtenido | Fuentes | Conclusión |
|---|---|---|---|---|---|
| 001 | ¿Necesito saber programar para inscribirme en Programación Inicial? | resolved (cursos) | resolved | cursos | Correcto: "no requiere conocimientos previos". |
| 002 | ¿Qué días y a qué hora se dicta Programación Inicial en marzo de 2027? | resolved (calendario) | resolved | calendario | Correcto: martes y jueves 19:00–21:00. |
| 003 | ¿Qué datos necesito para completar la inscripción? | resolved (inscripciones) | resolved | inscripciones | Correcto: 16 años, correo y datos del formulario. |
| 004 | ¿Programación Inicial tiene costo? | resolved (cursos) | resolved | cursos | Correcto: es gratuito. |
| 005 | ¿Cómo consigo la constancia digital? | resolved (certificaciones) | resolved | certificaciones | Correcto: 80 % de actividades y proyecto final. |
| 006 | ¿Cómo puedo contactar al área administrativa? | resolved (institucion) | resolved | institucion | Correcto: solo por correo. |
| 007 | ¿Piden experiencia para Programación Inicial y cuál es su horario? | resolved, dos partes respondibles | resolved | cursos, inscripciones, calendario | Correcto: responde las dos partes. |
| 008 | ¿Programación Inicial es gratuito y entregan algún certificado? | resolved, dos partes respondibles | resolved | cursos, certificaciones | Correcto: gratuito y constancia digital. |
| 009 | Tengo 17 años. ¿Puedo inscribirme y planean ofrecer cursos presenciales en enero de 2027? | **needs_review**: la edad se responde, pero sobre presenciales en enero "no hay información publicada" | **resolved** | 4 fuentes | **Incorrecto (contenido).** Trató la ausencia de información como una negación. |
| 010 | ¿Cómo me inscribo y puedo pagar en cuotas? | **needs_review**: "no hay información publicada sobre pagos en cuotas" | **error** | — | **Incorrecto (contrato).** La respuesta llegó sin el campo `sources`; Python la rechazó. |
| 011 | ¿Habrá cursos presenciales durante enero de 2027? | **needs_review**: disponibilidad futura sin información | **resolved** | cursos, calendario | **Incorrecto (contenido).** Respondió "no hay" como si fuera un hecho. |
| 012 | ¿Cuánto dura el curso? | **needs_review**: ambigua, hay tres cursos con duraciones distintas | **error** | — | **Incorrecto (contrato).** Faltaba `sources`. |

Resumen de la línea de base: **10 resolved, 0 needs_review, 2 error**.

- Contrato: 10 de 12 respuestas lo cumplieron. Las 2 que no lo cumplieron fueron detectadas por
  Python y guardadas como `error` con el motivo "Faltan campos obligatorios en la respuesta: sources".
- Contenido: 8 de 12 correctas. Fallaron 4, y todas debían derivarse: el workflow nunca devolvió `needs_review`.

## 2. Persistencia y reintentos (línea de base)

| Caso | Condición | Esperado | Obtenido | Conclusión |
|---|---|---|---|---|
| P1 | Segunda ejecución con el mismo inbox | Las 10 finalizadas se omiten; solo se reenvían 010 y 012 | `omitidas: 10`, solo 010 y 012 se enviaron | Correcto. |
| P2 | Reintento de `error` en una ejecución posterior | 010 y 012 se vuelven a intentar | Se intentaron y volvieron a fallar por el mismo motivo (`attempts` pasó de 1 a 2) | Correcto. El fallo es reproducible: con temperatura 0, reintentar no lo corrige. |
| P3 | Consulta nueva sin repetir finalizadas | Con 001–012 finalizadas, agregar 013–016 procesa solo las nuevas | `omitidas: 12`, se procesaron 013–016 | Correcto (ver sección 4). |

## 3. Modificación y comparación antes/después

**Problema observado.** El workflow no producía derivaciones (0 `needs_review`) por dos causas:

1. **Prompt:** Gemini confundía la *ausencia* de información ("no hay información publicada",
   "no hay fechas anunciadas") con una *negación explícita* ("no se ofrecen servicios bancarios").
   Además no trataba "el curso" como ambiguo.
2. **Nodo Code:** al derivar, Gemini omitía `sources`. El código hacía
   `sources: datos.sources`; con el valor `undefined`, n8n eliminaba el campo del JSON y Python rechazaba la respuesta.

**Cambio realizado** (en `workflow.json`):

- Prompt: la regla 5 distingue negación de ausencia con ejemplos tomados de la documentación.
  Se agregaron la regla 7 (un elemento sin especificar entre varios posibles es ambiguo) y la
  regla 8 (`sources` siempre presente, aunque sea `[]`).
- Code: si `sources` falta, se envía `[]`. No oculta errores: un `resolved` sin fuentes lo sigue rechazando Python.

**Repetición del conjunto público completo** (estado vacío, las 12 consultas):

| Caso | Línea de base | Con la modificación | Motivo o respuesta tras el cambio |
|---|---|---|---|
| 001–008 | resolved | resolved | Respuestas equivalentes y con las mismas fuentes. Sin regresiones. |
| 009 | resolved ❌ | **needs_review** ✅ | La edad se puede responder, pero sobre presenciales en enero de 2027 no hay información publicada. |
| 010 | error ❌ | **needs_review** ✅ | La inscripción está respondida; sobre cuotas no hay información publicada. Fuente: inscripciones. |
| 011 | resolved ❌ | **needs_review** ✅ | No hay información sobre presenciales ni fechas anunciadas para enero de 2027. |
| 012 | error ❌ | **needs_review** ✅ | Ambigua: no especifica cuál de los tres cursos. Fuente: cursos. |

| | resolved | needs_review | error |
|---|---:|---:|---:|
| Línea de base | 10 | 0 | 2 |
| Con la modificación | 8 | 4 | 0 |

**Decisión: se conserva la modificación.** Corrigió las 4 consultas incorrectas sin empeorar ninguna
de las 8 que estaban bien. Los dos cambios se aplicaron juntos, por lo que su efecto no se midió por
separado. Por el tipo de fallo, el arreglo del Code explica la desaparición de los `error` (010 y 012)
y el del prompt explica el cambio de la 009 y la 011. El workflow original se conserva fuera del
repositorio para poder repetir la línea de base.

## 4. Casos propios

El resultado esperado se escribió **antes** de ejecutar cada caso.

| Caso | Consulta | Esperado (antes) | Obtenido | Fuentes | Conclusión |
|---|---|---|---|---|---|
| 013 | ¿El Centro Horizonte ofrece asesoramiento migratorio? | resolved: la documentación lo **niega explícitamente** ("no se ofrecen… asesoramiento migratorio") | resolved: "No, el Centro Horizonte no ofrece asesoramiento migratorio." | institucion | Correcto. Comprueba que la regla nueva no derivó una negación explícita. |
| 014 | Trabajo en una empresa y queremos firmar un convenio para capacitar a nuestro personal. ¿Cómo lo gestionamos? | needs_review: los convenios empresariales "se resuelven manualmente" | needs_review: "requiere gestión humana" | institucion | Correcto. Derivación por gestión reservada a una persona. |
| 015 | ¿Cuál es la capital de Francia? | needs_review, categoría `fuera_de_alcance`, `sources` vacía | needs_review, `fuera_de_alcance`, `[]` | — | Correcto. No usó conocimiento externo. |
| 016 | ¿Cuándo empieza Herramientas Digitales y entregan alguna constancia al terminarlo? | resolved, dos partes: 5 de abril de 2027 y constancia digital | resolved con ambas partes | cursos, calendario, certificaciones | Correcto. La fuente `cursos` es aceptable, aunque no imprescindible. |

## 5. Comprobaciones técnicas

| Caso | Condición probada | Esperado | Obtenido | Conclusión |
|---|---|---|---|---|
| T1 | Inbox vacío | Termina sin enviar solicitudes | "No hay consultas .txt…: no se envió ninguna solicitud", código 0, no crea estado | Correcto. |
| T2 | Consulta vacía (solo espacios) | `error` sin llamar a n8n | `error`, `attempts: 0`, motivo "El archivo de consulta está vacío. (no se envió a n8n)" | Correcto. |
| T3 | Fallo de conexión: URL a un puerto sin servicio | `error` con motivo comprensible, sin reintentos infinitos | `error` tras 2 intentos: "No se pudo conectar con el Webhook: … denegó expresamente dicha conexión (intento 2 de 2)" | Correcto. |
| T3b | Recuperación: misma consulta con la URL correcta | Se reintenta y finaliza | `resolved`, `attempts: 3` (2 fallidos + 1 exitoso) | Correcto: el `error` se reintenta en la ejecución siguiente. |
| T4 | Workflow no publicado (HTTP 404) | `error` con pista útil, sin reintentar | "El Webhook devolvió HTTP 404. ¿El workflow está activo? Revisen que la URL use /webhook/ y no /webhook-test/. (intento 1 de 2)" | Correcto: un 404 no es reintentable y corta enseguida. |
| T5 | Archivo de estado corrupto (copia con JSON roto) | Error visible y archivo intacto | Mensaje "No se pudo leer el archivo de estado… El archivo no se modificó", código 3; hash SHA-256 idéntico antes y después | Correcto. |
| T6 | Configuración inexistente | Error claro antes de procesar | "No existe …config.json. Copien config.example.json como config.json.", código 2 | Correcto. |
| T7 | Respuesta que incumple el contrato | `error` con el motivo y sin perder resultados | Observado en la línea de base (010 y 012: falta `sources`); también cubierto por `tests/test_validators.py` | Correcto. |
| T8 | Pruebas unitarias | Todas pasan | `Ran 40 tests … OK` (repetidas el 15/12/2026) | Correcto. |

## Limitaciones

- **Técnicas:** una respuesta que incumple el contrato se intenta una sola vez por ejecución y se
  reintenta en la siguiente. Con temperatura 0 suele repetirse el mismo fallo (010 y 012 en la línea de base).
- **Fundamentación:** Python valida la forma de la respuesta, no su veracidad. Que las respuestas
  estén respaldadas se comprobó a mano contra `knowledge_base.md` (tablas anteriores).
- **Derivaciones:** en la línea de base hubo derivaciones incorrectas (009 y 011 respondidas). Tras
  la modificación, el conjunto público y los casos propios dieron lo esperado, pero son 16 consultas:
  consultas redactadas de otra forma podrían volver a confundir ausencia con negación.
- **Fuentes:** en consultas compuestas, Gemini a veces cita más secciones de las imprescindibles
  (009, 016). No es incorrecto, pero hace menos precisa la trazabilidad.
