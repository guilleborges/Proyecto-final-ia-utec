"""Transporte HTTP hacia el Webhook de n8n.

Parte del starter: call_n8n y WebhookError. Lo que agregamos:
- WebhookError ahora indica si el fallo es "reintentable" (puede arreglarse
  solo, como un timeout) o no (como un 404 por URL equivocada).
- Mensajes con pistas para diagnosticar los errores más comunes.
- send_with_retries: llama a call_n8n con un número LIMITADO de intentos.

Este módulo no clasifica consultas, no valida el contrato de 6 campos
(eso es validators.py) y no guarda estado (eso es state_store.py).
Si todos los intentos fallan, lanza WebhookError y el procesador registra
la consulta como "error" para reintentarla en la próxima ejecución.
"""

import json
import time
from http.client import HTTPException
from urllib import error, request

# Códigos HTTP en los que vale la pena volver a intentar:
# 429 = demasiadas solicitudes; 5xx = fallo del servidor (n8n o Gemini).
RETRYABLE_STATUS = {429, 500, 502, 503, 504}

HTTP_HINTS = {
    404: "¿El workflow está activo? Revisen que la URL use /webhook/ y no /webhook-test/.",
    500: "Falló el workflow en n8n (por ejemplo Gemini). Revisen Executions en n8n.",
}


class WebhookError(Exception):
    """Fallo técnico del Webhook o respuesta que no contiene un objeto JSON.

    retryable indica si tiene sentido volver a intentar en esta ejecución.
    """

    def __init__(self, message: str, retryable: bool = False, attempts: int = 1):
        super().__init__(message)
        self.retryable = retryable
        self.attempts = attempts  # cuántos intentos se hicieron antes de fallar


def describe_http_error(status: int) -> str:
    """Arma un mensaje útil para un código HTTP de error."""
    message = f"El Webhook devolvió HTTP {status}"
    hint = HTTP_HINTS.get(status)
    return f"{message}. {hint}" if hint else message


def call_n8n(webhook_url: str, payload: dict, timeout: float = 90) -> dict:
    """Envía una consulta UNA vez y devuelve el diccionario recibido.

    La espera predeterminada supera el límite de ejecución de n8n (60 s).
    Lanza WebhookError si hay un fallo de red, HTTP o JSON.
    """
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = request.Request(
        webhook_url,
        data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=timeout) as response:
            body = response.read().decode("utf-8")
    except error.HTTPError as exc:
        # HTTPError va primero porque es una subclase de URLError.
        status = exc.code
        exc.close()
        raise WebhookError(
            describe_http_error(status), retryable=status in RETRYABLE_STATUS
        ) from exc
    except TimeoutError as exc:
        raise WebhookError(
            f"El Webhook no respondió en {timeout} segundos", retryable=True
        ) from exc
    except error.URLError as exc:
        # urlopen a veces envuelve el timeout dentro de un URLError.
        if isinstance(exc.reason, TimeoutError):
            raise WebhookError(
                f"El Webhook no respondió en {timeout} segundos", retryable=True
            ) from exc
        raise WebhookError(
            f"No se pudo conectar con el Webhook: {exc.reason}", retryable=True
        ) from exc
    except (OSError, HTTPException) as exc:
        # Por ejemplo: n8n apagado (conexión rechazada) o la red cortada.
        raise WebhookError(
            f"No se pudo conectar con el Webhook: {exc}", retryable=True
        ) from exc
    except UnicodeError as exc:
        raise WebhookError("La respuesta del Webhook no está en UTF-8") from exc

    try:
        result = json.loads(body)
    except json.JSONDecodeError as exc:
        # Puede pasar si Gemini devuelve texto mal formado: otro intento puede salir bien.
        raise WebhookError("El Webhook devolvió JSON inválido", retryable=True) from exc
    if not isinstance(result, dict):
        raise WebhookError("La respuesta del Webhook debe ser un objeto JSON")
    return result


def send_counting_attempts(
    webhook_url: str,
    payload: dict,
    timeout: float = 90,
    max_attempts: int = 2,
    wait_seconds: float = 2,
) -> tuple[dict, int]:
    """Envía una consulta con un número limitado de intentos.

    Devuelve (respuesta, intentos_usados).
    - Si el error no es reintentable (por ejemplo 404), corta enseguida.
    - Si se agotan los intentos, lanza el último WebhookError, indicando
      cuántos intentos se hicieron (en el mensaje y en exc.attempts).
    """
    if max_attempts < 1:
        raise ValueError("max_attempts debe ser al menos 1")

    for attempt in range(1, max_attempts + 1):
        try:
            return call_n8n(webhook_url, payload, timeout=timeout), attempt
        except WebhookError as exc:
            last_attempt = attempt == max_attempts
            if not exc.retryable or last_attempt:
                raise WebhookError(
                    f"{exc} (intento {attempt} de {max_attempts})",
                    retryable=exc.retryable,
                    attempts=attempt,
                ) from exc
            time.sleep(wait_seconds)

    # No debería llegar acá: el bucle siempre devuelve o lanza.
    raise WebhookError("No se pudo enviar la consulta", attempts=max_attempts)


def send_with_retries(
    webhook_url: str,
    payload: dict,
    timeout: float = 90,
    max_attempts: int = 2,
    wait_seconds: float = 2,
) -> dict:
    """Igual que send_counting_attempts, pero devuelve solo la respuesta."""
    response, _ = send_counting_attempts(
        webhook_url, payload, timeout, max_attempts, wait_seconds
    )
    return response
