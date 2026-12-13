"""Persistencia del diccionario de estados (archivo JSON indexado por id)."""

import json
import os
import tempfile
from datetime import datetime, timezone

FINAL_STATUSES = ("resolved", "needs_review")


class StateFileError(Exception):
    """El archivo de estado existe pero no se puede usar (corrupto o ilegible)."""


def load_state(path):
    """Devuelve el diccionario de estados.

    Si el archivo no existe, empieza con un diccionario vacío.
    Si existe pero está corrupto, lanza StateFileError y NO lo toca.
    """
    if not os.path.exists(path):
        return {}

    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, ValueError) as exc:  # ValueError cubre JSON y UTF-8 inválidos
        raise StateFileError(f"No se pudo leer el archivo de estado '{path}': {exc}") from exc

    if not isinstance(data, dict):
        raise StateFileError(f"El archivo de estado '{path}' no contiene un objeto JSON.")

    for query_id, entry in data.items():
        if not isinstance(entry, dict) or "status" not in entry:
            raise StateFileError(
                f"El archivo de estado '{path}' tiene una entrada inválida para '{query_id}'."
            )

    return data


def save_state(path, state):
    """Guarda el estado de forma segura: escribe un temporal y lo reemplaza.

    Si algo falla a mitad de camino, el archivo anterior queda intacto.
    """
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)  # por ejemplo, data/ la primera vez
    fd, temp_path = tempfile.mkstemp(prefix=".state-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(state, file, ensure_ascii=False, indent=2, sort_keys=True)
            file.write("\n")
        os.replace(temp_path, path)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


def is_final(state, query_id):
    """True si la consulta ya terminó (resolved o needs_review) y no hay que reenviarla."""
    entry = state.get(query_id)
    return entry is not None and entry.get("status") in FINAL_STATUSES


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _total_attempts(state, query_id, attempts_this_run):
    previous = state.get(query_id, {}).get("attempts", 0)
    return previous + attempts_this_run


def record_result(state, query_id, response, attempts_this_run):
    """Guarda una respuesta válida de n8n (resolved o needs_review)."""
    state[query_id] = {
        "id": query_id,
        "category": response["category"],
        "status": response["status"],
        "answer": response["answer"],
        "reason": response["reason"],
        "sources": list(response["sources"]),
        "attempts": _total_attempts(state, query_id, attempts_this_run),
        "updated_at": _now(),
    }


def record_error(state, query_id, reason, attempts_this_run):
    """Guarda un fallo técnico. Se reintentará en la próxima ejecución."""
    state[query_id] = {
        "id": query_id,
        "category": None,
        "status": "error",
        "answer": None,
        "reason": reason,
        "sources": [],
        "attempts": _total_attempts(state, query_id, attempts_this_run),
        "updated_at": _now(),
    }