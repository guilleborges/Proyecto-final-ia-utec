"""Carga y valida la configuración local del procesador.

Responsabilidad de este módulo: leer config.json, comprobar que tenga todo lo
necesario y devolver un diccionario listo para usar. No lee consultas, no
llama a n8n y no guarda estado.

Decisiones:
- Si falta el archivo o está mal, se lanza ConfigError con un mensaje claro.
  Preferimos frenar antes de empezar a seguir con valores inventados.
- Las rutas se resuelven respecto de la carpeta donde está config.json, así el
  programa funciona aunque se ejecute desde otra carpeta.
- La clave de Gemini NO va acá: vive solo en la credencial de n8n.
"""

import json
from pathlib import Path

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "config.json"

REQUIRED_KEYS = ("webhook_url", "inbox_dir", "state_file")

# Valores opcionales. El timeout supera el límite de ejecución de n8n (60 s)
# para que, si Gemini tarda, sea n8n quien corte primero y nos avise.
OPTIONAL_DEFAULTS = {
    "timeout_seconds": 90,
    "max_attempts": 2,
    "retry_wait_seconds": 2,
}

# Tope de intentos: la especificación prohíbe reintentos ilimitados.
MAX_ATTEMPTS_LIMIT = 3


class ConfigError(Exception):
    """La configuración no existe, no es JSON válido o tiene valores incorrectos."""


def read_config_file(path: Path) -> dict:
    """Lee el archivo y lo convierte en diccionario. No valida el contenido."""
    if not path.is_file():
        raise ConfigError(
            f"No existe {path}. Copien config.example.json como config.json."
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError as exc:
        raise ConfigError(f"{path} no está en UTF-8: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"{path} no es JSON válido (línea {exc.lineno}, columna {exc.colno})."
        ) from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{path} debe contener un objeto JSON {{...}}.")
    return data


def check_required_keys(data: dict) -> None:
    """Comprueba que estén las claves obligatorias y que sean texto no vacío."""
    missing = [key for key in REQUIRED_KEYS if key not in data]
    if missing:
        raise ConfigError(f"Faltan claves obligatorias: {', '.join(missing)}.")
    for key in REQUIRED_KEYS:
        value = data[key]
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(f"'{key}' debe ser un texto no vacío.")


def check_webhook_url(url: str) -> None:
    """Comprueba que la URL del webhook sea http o https."""
    if not url.startswith(("http://", "https://")):
        raise ConfigError(
            f"'webhook_url' debe empezar con http:// o https:// (se recibió: {url!r})."
        )


def apply_optional_defaults(data: dict) -> dict:
    """Completa los valores opcionales que falten y los valida."""
    result = {**OPTIONAL_DEFAULTS, **data}

    timeout = result["timeout_seconds"]
    # bool es subclase de int en Python, por eso se excluye explícitamente.
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ConfigError("'timeout_seconds' debe ser un número mayor que 0.")

    attempts = result["max_attempts"]
    if isinstance(attempts, bool) or not isinstance(attempts, int):
        raise ConfigError("'max_attempts' debe ser un número entero.")
    if not 1 <= attempts <= MAX_ATTEMPTS_LIMIT:
        raise ConfigError(
            f"'max_attempts' debe estar entre 1 y {MAX_ATTEMPTS_LIMIT} "
            "(no se permiten reintentos ilimitados)."
        )

    wait = result["retry_wait_seconds"]
    if isinstance(wait, bool) or not isinstance(wait, (int, float)) or wait < 0:
        raise ConfigError("'retry_wait_seconds' debe ser un número mayor o igual a 0.")

    return result


def resolve_paths(data: dict, base_dir: Path) -> dict:
    """Convierte inbox_dir y state_file en rutas absolutas (objetos Path)."""
    result = dict(data)
    result["inbox_dir"] = (base_dir / data["inbox_dir"]).resolve()
    result["state_file"] = (base_dir / data["state_file"]).resolve()
    return result


def load_config(path: str | Path = DEFAULT_CONFIG_PATH) -> dict:
    """Punto de entrada: lee, valida y devuelve la configuración completa.

    Devuelve un diccionario con:
      webhook_url (str), inbox_dir (Path), state_file (Path),
      timeout_seconds (número), max_attempts (int), retry_wait_seconds (número).
    Lanza ConfigError si algo está mal.
    """
    path = Path(path).resolve()
    data = read_config_file(path)
    check_required_keys(data)
    check_webhook_url(data["webhook_url"])
    data = apply_optional_defaults(data)
    return resolve_paths(data, path.parent)


if __name__ == "__main__":
    # Comprobación rápida: python config_loader.py
    try:
        config = load_config()
    except ConfigError as exc:
        raise SystemExit(f"Error de configuración: {exc}")
    for key, value in config.items():
        print(f"{key}: {value}")
