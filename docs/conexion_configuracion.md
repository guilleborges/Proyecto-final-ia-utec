# Parte de Guille: conexión y configuración

## Archivos

| Archivo | Qué hace |
|---|---|
| `config.example.json` | Ejemplo de configuración, sin secretos. Se sube al repo. |
| `config.json` | Copia local de `config.example.json`. **No se sube** (ya está en el `.gitignore`). |
| `config_loader.py` | Lee `config.json`, lo valida y devuelve un diccionario listo para usar. |
| `http_client.py` | El `call_n8n` del starter, más errores con pistas y `send_with_retries` con intentos limitados. |
| `tests/test_conexion_config.py` | 13 pruebas que usan un servidor falso, sin n8n ni Gemini. |

## Cómo se usa desde `processor.py` (para Gastón)

```python
from config_loader import ConfigError, load_config
from http_client import WebhookError, send_with_retries

try:
    config = load_config()
except ConfigError as exc:
    raise SystemExit(f"Error de configuración: {exc}")

payload = {"id": query_id, "question": question}
try:
    response = send_with_retries(
        config["webhook_url"],
        payload,
        timeout=config["timeout_seconds"],
        max_attempts=config["max_attempts"],
        wait_seconds=config["retry_wait_seconds"],
    )
    # después: validators.py comprueba el contrato de 6 campos (parte de Vito)
except WebhookError as exc:
    # se guarda {"id": query_id, "status": "error", "reason": str(exc)}
    ...
```

`config["inbox_dir"]` y `config["state_file"]` llegan como rutas absolutas (`Path`), calculadas desde la carpeta donde está `config.json`.

## Decisiones (para la defensa y la bitácora)

1. **Configuración aparte del código.** La URL y las rutas cambian según la computadora, así que cada integrante tiene su propio `config.json` sin tocar el código. La clave de Gemini no va acá: vive solo en la credencial de n8n.
2. **Si la configuración está mal, el programa se detiene con un mensaje claro.** Es mejor que seguir con valores inventados. Es el mismo criterio que pide la especificación para un archivo de estado corrupto.
3. **Timeout de 90 segundos.** n8n corta las ejecuciones a los 60 s (`EXECUTIONS_TIMEOUT` en `compose.yaml`). Con un valor mayor, si Gemini tarda, n8n corta primero y devuelve un error que podemos registrar.
4. **Solo se reintenta lo que puede arreglarse solo:**
   - Se reintentan los timeouts, n8n apagado o sin conexión, HTTP 429 y 5xx (por ejemplo, un fallo de Gemini) y un JSON inválido, porque Gemini puede responder bien en el segundo intento.
   - No se reintenta un HTTP 404 (workflow inactivo o URL equivocada) ni una respuesta que no es un objeto JSON. Repetir no cambia nada, solo hace esperar.
5. **Los intentos tienen límite.** Son 2 por defecto, con un máximo de 3 que valida `config_loader`, porque la especificación prohíbe los reintentos ilimitados. Si se agotan, la consulta queda como `error` y se vuelve a intentar en la **próxima ejecución** del programa.
6. **`http_client` no valida el contrato ni guarda el estado.** Cada módulo tiene una sola responsabilidad, así que se puede probar por separado.

## Cómo probarlo

```text
python -m unittest tests/test_conexion_config.py -v
python config_loader.py
```

La segunda línea muestra la configuración cargada (necesita un `config.json`).

## Posible entrada para la bitácora (completen la fecha y lo que corresponda)

- **Propósito:** implementar la configuración y la conexión con n8n.
- **Cambios:** `config_loader.py`, `http_client.py` (extendido desde el starter), `config.example.json` con timeout e intentos, y pruebas con servidor falso (13/13 OK).
- **Decisiones:** reintentar solo los errores transitorios, con un máximo de 3 intentos, y no reintentar el 404.
- **Uso de IA:** el borrador del código lo generó Claude. Lo revisamos, ejecutamos las pruebas y verificamos cada decisión contra `especificacion_tecnica.md` y `compose.yaml`. *(Anoten qué cambiaron o descartaron.)*
- **Próximos pasos:** integrarlo con `processor.py` (Gastón) y `validators.py` (Vito), y probarlo con el workflow real.
