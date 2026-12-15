# Bitácora de Reuniones — Proyecto Centro Horizonte

---

## Minuta de 1.ª reunión — 1 de diciembre de 2026

* **Modalidad:** Presencial
* **Participantes:** Guillermo y Victoria

### Objetivo de la reunión
* Organizar la metodología de trabajo y las herramientas del proyecto.

### Temas tratados
* **Organización del equipo:** Se definieron los horarios de trabajo considerando la disponibilidad de cada integrante.
* **Documentación compartida:** Se habilitó un espacio en Google Drive para centralizar los documentos necesarios y facilitar el acceso de todos.
* **Creación del repositorio:** Se creó el repositorio donde se desarrollaría el proyecto.
* **Diseño de flujo:** Se comenzó a diseñar el diagrama de flujo utilizando la herramienta `draw.io`.

### Acuerdos y próximos pasos
* Crear un grupo en Discord para coordinar el trabajo junto con Gastón.

---

## Minuta de 2.ª reunión — 3 de diciembre de 2026

* **Modalidad:** Presencial
* **Participantes:** Guillermo y Victoria

### Objetivo de la reunión
* Finalizar el flujo y comenzar a realizar los primeros pasos del proyecto.

### Temas tratados
* **Organización del equipo:** Se definieron los horarios de trabajo considerando la disponibilidad de cada integrante.
* **Documentación compartida:** Se habilitó un espacio en Google Drive para centralizar los documentos necesarios y facilitar el acceso de todos.
* **Creación del repositorio:** Se creó el repositorio donde se desarrollaría el proyecto.
* **Diseño de flujo:** Se continuó trabajando en el diseño del flujo mediante `draw.io`.

### Acuerdos y próximos pasos
* Realizar un grupo en Discord para coordinar con Gastón.

---

## Minuta de 3.ª reunión — 8 de diciembre de 2026

* **Modalidad:** Virtual (Google Meet)
* **Participantes:** Gastón, Victoria y Guillermo

### Objetivo de la reunión
* Acordar el diseño de la solución del Centro Horizonte, definiendo el flujo de una consulta (desde la lectura del archivo hasta el guardado del resultado) y las responsabilidades de cada componente.

### Temas tratados
* **Revisión inicial:** Se descargó y descomprimió el *starter*. Se leyeron el `README.md`, la guía de inicio, la especificación técnica y la rúbrica para comprender los requisitos, además de revisar la base de conocimiento del Centro Horizonte y las 12 consultas del `inbox`.
* **Definición de arquitectura:**
  * **Python:** Lee los archivos, guarda el estado/resultados y valida que las respuestas lleguen correctamente.
  * **n8n:** Conecta los componentes; recibe la consulta, lee la documentación y se la envía a Gemini.
  * **Gemini:** Decide si la consulta se puede responder citando fuentes o si debe pasar a revisión humana.
* **Casos de uso y flujo:** Se analizaron los distintos escenarios (consulta respondible, ambigua, con múltiples preguntas o con fallos) y se compartió el diagrama de flujo en la reunión.
* **Resolución técnica:** Se solucionó un problema de configuración al conectar la API key con Docker siguiendo los pasos de la guía e información consultada.

### Acuerdos y próximos pasos
* Comenzar en la próxima sesión con la programación de la parte de `config`, siguiendo la recomendación de la clase de consulta.
* Conectarse nuevamente el 10/12.

---

## Minuta de 4.ª reunión — 10 de diciembre de 2026

* **Modalidad:** Virtual (Google Meet)
* **Participantes:** Gastón, Victoria y Guillermo

### Objetivo de la reunión
1. Retomar y detallar el diseño del diagrama de flujo.
2. Una vez configurado n8n con Docker, dividir el desarrollo en Python en tres partes para agilizar el trabajo.

### Temas tratados
* **Diagrama de flujo por capas:** Se dividió el diagrama en tres columnas (**Python**, **n8n** y **Gemini**) para delimitar las responsabilidades de cada etapa:
  1. Cargar los resultados anteriores al iniciar el programa y saltear consultas ya procesadas.
  2. Validar en Python que cada archivo sea legible y no esté vacío antes de armar el mensaje (`id` y consulta) y enviarlo a n8n.
  3. Leer la base de conocimiento en n8n y preparar las instrucciones para Gemini.
  4. Dividir la consulta en partes desde Gemini, verificar claridad y alcance dentro del tema, y comprobar si existe respuesta en la documentación sin ser información reservada.
  5. Asignar el estado correspondiente: `resolved` (si se responde todo) o `needs_review` (si requiere derivación humana).
  6. Realizar doble validación de la respuesta: primero en n8n antes de devolverla y luego en Python al recibirla.
  7. Gestionar fallos técnicos (archivo ilegible, falta de respuesta de n8n o respuesta inválida) registrándolos como `error` y ejecutando un reintento.
  8. Guardar cada resultado de forma incremental sin sobrescribir los anteriores y mostrar un resumen al finalizar.

### Reparto de tareas

| Integrante | Rol / Módulo | Archivos asignados |
| :--- | :--- | :--- |
| **Gastón** | Núcleo y estado | `processor.py`, `state_store.py` |
| **Vito** | Entrada y validaciones | `inbox_reader.py`, `validators.py`, `tests/` |
| **Guille** | Conexión y configuración | `http_client.py` (basado en `call_n8n`, con timeout, reintentos y errores HTTP), `config_loader.py`, `config.json` |
| **Equipo completo** | Workflow de n8n | Flujo `Webhook → leer knowledge_base.md → Gemini → Code → Respond to Webhook`, prompt con políticas, salida de error y exportación sin credenciales |

### Acuerdos y próximos pasos
* Reunirse al día siguiente para estructurar los nodos necesarios en n8n.
* Tener lista cada parte asignada de Python para el sábado 12/12.

---

## Minuta de 5.ª reunión — 12 de diciembre de 2026

* **Modalidad:** Virtual (Google Meet)
* **Participantes:** Gastón, Victoria y Guillermo

### Objetivo de la reunión
* Integrar las tres partes de Python desarrolladas por cada integrante, verificar su funcionamiento conjunto y revisar el flujo de n8n.

### Temas tratados
* **Revisión de integración en Python:** Cada integrante subió su avance al repositorio. Al unir las partes se detectaron inconsistencias: nombres de funciones que no coinciden entre módulos, ausencia del campo `category` en el validador y dos archivos ubicados en carpetas incorrectas.
* **Revisión del flujo en n8n:** El flujo funcionaba, pero estaba armado en n8n Cloud en lugar de Docker (como exige la consigna). Además, faltaba el campo `category`, las fuentes no respetaban los nombres exactos y los fallos técnicos se estaban registrando como revisión humana en vez de `error`.
* **Ajustes y verificación:** Se redactó un nuevo prompt con todas las reglas de la especificación técnica y se agregó un nodo `Code` para detectar respuestas mal formadas de Gemini. Se utilizó IA como apoyo para generar parte del código y revisar la integración, verificando todo mediante pruebas y contraste con la especificación técnica.

### Acuerdos y próximos pasos
* Unificar los nombres de las funciones y corregir los desajustes en cada módulo.
* Probar el sistema con las 12 consultas del `inbox` y exportar el flujo definitivo para la entrega.

---

## Minuta de 6.ª reunión — 13 de diciembre de 2026

* **Modalidad:** Virtual (Google Meet)
* **Participantes:** Gastón, Victoria y Guillermo

### Objetivo de la reunión
* Resolver los problemas de integración en Python, migrar el flujo de n8n a Docker y dejar el repositorio ordenado para la entrega final.

### Temas tratados
* **Integración en Python:** Se unieron las ramas individuales a `main` mediante *pull requests*. Se estandarizaron los nombres de las funciones entre módulos, se incorporó el campo `category` al validador y se movieron `processor.py` y `state_store.py` a la raíz del proyecto.
* **Migración de n8n a Docker:** Se reconstruyó el flujo en n8n corriendo en Docker local. Ahora lee `knowledge_base.md` directamente desde el volumen montado, utiliza el modelo `gemini-3.5-flash-lite` con temperatura `0` e incorpora una rama de error que devuelve código HTTP `502` ante fallos para que Python los registre como `error` y los reintente. Se exportó el flujo limpio en `workflow.json` (sin credenciales).
* **Ordenamiento del repositorio y entrega:** Se subieron `compose.yaml`, la carpeta `knowledge`, las 12 consultas originales en `inbox`, la guía de inicio, la especificación técnica, el diagrama de flujo y la plantilla de pruebas. Se actualizó el `README.md`, se eliminaron archivos innecesarios y se grabó el video de demostración solicitado por la consigna.

### Acuerdos y próximos pasos
* Realizar la demostración de los componentes locales desde la computadora de Victoria durante la defensa.
* Preparar la presentación y el guion con los puntos clave del proyecto para el martes.

---

## Registro técnico — 13 de diciembre de 2026: pruebas y corrección del workflow

* **Propósito:** probar el sistema completo con las 12 consultas y corregir los desvíos.
* **Línea de base:** 10 `resolved`, 0 `needs_review`, 2 `error`.
* **Causas encontradas:** las reglas del prompt no separaban "la documentación dice que no" de "la documentación no lo dice", y el nodo `Code` rechazaba respuestas en las que Gemini omitía `sources`.
* **Cambios:** se ajustaron las reglas del prompt y el nodo `Code` en `workflow.json`. Se agregaron cuatro casos propios (`consulta_013` a `consulta_016`).
* **Resultado:** 8 `resolved`, 4 `needs_review`, 0 `error` en las 12 originales. Los cuatro casos propios dieron lo esperado. Detalle en `docs/pruebas.md`.

---

## Registro técnico — 15 de diciembre de 2026: consulta interactiva

* **Propósito:** facilitar el uso del sistema y preparar la defensa.
* **Cambios:** opción `--preguntar` en `processor.py`, para escribir una consulta en la terminal y ver la respuesta en el momento. Dos pruebas nuevas en `tests/test_processor.py`.
* **Decisión:** reutilizar `process_query`. La lectura desde `inbox/` no cambió.
* **Resultado:** 40 pruebas unitarias correctas y tres consultas reales con la respuesta esperada.
