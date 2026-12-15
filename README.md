# Sistema inteligente de gestión de consultas: Centro Horizonte

Prototipo que lee consultas desde `inbox/*.txt`, las envía a un workflow de n8n
que usa Gemini y la documentación institucional, y guarda el resultado de cada
una en `data/state.json`. Cada consulta termina como `resolved` (respondida con
la documentación), `needs_review` (derivada a una persona) o `error` (fallo
técnico, que se reintenta en la próxima ejecución).

## Integrantes

- Gastón
- Guille
- Vito

## Cómo funciona

```text
inbox/consulta_XXX.txt → processor.py → n8n (Webhook) → Gemini → n8n → processor.py → data/state.json
```

| Componente | Responsabilidad |
|---|---|
| Python (`processor.py` y módulos) | Lee la configuración y el inbox, valida la consulta, la envía a n8n con intentos limitados, valida el contrato JSON de la respuesta y guarda el estado. |
| n8n (`workflow.json`) | Recibe la consulta por Webhook, lee `knowledge_base.md`, arma el prompt, llama a Gemini y devuelve el JSON. |
| Gemini | Decide si la consulta se responde con la documentación (`resolved`) o se deriva (`needs_review`). |

Módulos de Python:

| Archivo | Qué hace |
|---|---|
| `processor.py` | Punto de entrada; coordina el procesamiento. |
| `config_loader.py` | Lee y valida `config.json`. |
| `inbox_reader.py` | Lista y lee las consultas `.txt` (el id es el nombre del archivo sin extensión). |
| `validators.py` | Valida la consulta antes de enviarla y la respuesta de n8n según el contrato. |
| `http_client.py` | `call_n8n` (provista por el starter) y los intentos limitados. |
| `state_store.py` | Carga y guarda el archivo de estado de forma segura. |

## Requisitos

- Docker Desktop con Docker Compose.
- Python 3.11 o posterior (solo biblioteca estándar).
- Una API key de la capa gratuita de Gemini.

## Configuración (la primera vez)

1. Levantar n8n desde la carpeta del proyecto:
   ```powershell
   docker compose up -d
   ```
2. Abrir http://localhost:5678 y crear la cuenta local de n8n.
3. Crear una credencial de Gemini en n8n (**Credentials → Add credential → Google Gemini (PaLM) API**) con tu API key.
4. Importar el workflow: **Create workflow → ⋯ → Import from File → `workflow.json`**.
5. En el nodo **Modelo Gemini**, elegir la credencial creada y el modelo `gemini-3.5-flash-lite`.
6. Publicar el workflow. La URL de producción queda en
   `http://127.0.0.1:5678/webhook/consultas-horizonte`.
7. Crear la configuración local a partir del ejemplo:
   ```powershell
   Copy-Item config.example.json config.json
   ```

`config.json` no se sube al repositorio. Claves disponibles:

| Clave | Uso |
|---|---|
| `webhook_url` | URL de producción del workflow. |
| `inbox_dir` | Carpeta de consultas (`inbox`). |
| `state_file` | Archivo de estado (`data/state.json`). |
| `timeout_seconds` | Espera máxima por respuesta (90 s, mayor que el límite de 60 s de n8n). |
| `max_attempts` | Intentos por consulta en cada ejecución (2). |
| `retry_wait_seconds` | Pausa entre intentos. |

## Ejecución

Con n8n prendido y el workflow publicado:

```powershell
python processor.py
```

- Las consultas `resolved` o `needs_review` no se vuelven a enviar.
- Las consultas en `error` se reintentan en la próxima ejecución.
- Para procesar una consulta nueva, agregar `inbox/consulta_XXX.txt` y volver a ejecutar.

Para escribir las preguntas en la terminal y ver cada respuesta en el momento:

```powershell
python processor.py --preguntar
```

No lee `inbox/`. Cada pregunta sigue el mismo recorrido y se guarda en `data/state.json`
con un id propio (`pregunta_001`, `pregunta_002`…). Para salir, Enter sin escribir nada.

Códigos de salida: `0` todo bien, `1` alguna consulta quedó en `error`,
`2` configuración inválida, `3` archivo de estado corrupto (no se modifica),
`4` no se pudo guardar el estado.

Para apagar n8n: `docker compose down` (los datos de n8n quedan en el volumen).

## Pruebas

Pruebas unitarias (no necesitan n8n):

```powershell
python -m unittest discover -s tests -v
```

Las pruebas de integración, los casos propios (`consulta_013` a `consulta_016`),
las comprobaciones técnicas y la comparación antes/después están en
[docs/pruebas.md](docs/pruebas.md).

Para repetir el conjunto completo desde cero sin perder los resultados actuales:

```powershell
Copy-Item data/state.json data/state_respaldo.json
Remove-Item data/state.json
python processor.py
```

Para las pruebas que alteran el estado (archivo corrupto, fallo de conexión),
usar una copia y otro archivo de configuración: `python processor.py --config <copia>/config.json`.

## Limitaciones conocidas

- Python valida el contrato JSON, no si la respuesta está bien fundamentada; eso se revisó a mano en las pruebas.
- Una respuesta que incumple el contrato se intenta una vez por ejecución y se reintenta en la
  siguiente; con temperatura 0 el modelo suele repetir el mismo fallo.
- En la línea de base, Gemini confundió "no hay información publicada" con "no". El prompt actual lo
  corrige en las 16 consultas probadas, pero consultas reformuladas podrían volver a fallar.
- Depende de la cuota gratuita de Gemini; si se supera, las consultas quedan en `error` hasta la próxima ejecución.
- El procesamiento empieza al ejecutar el programa; no vigila la carpeta `inbox/`.

## Documentación

- [Diseño](docs/diseno.md)
- [Bitácora](docs/bitacora.md)
- [Pruebas](docs/pruebas.md)
- [Presentación](presentacion/README.md)
