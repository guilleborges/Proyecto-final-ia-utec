"""Punto de entrada: procesa las consultas de inbox/ y guarda sus resultados.

Uso:
    python processor.py
    python processor.py --config otra_config.json
"""

import argparse
import sys
import time

from config_loader import ConfigError, load_config
from inbox_reader import QueryReadError, list_queries, read_query
from n8n_client import N8nRequestError, send_query
from state_store import (
    StateFileError,
    is_final,
    load_state,
    record_error,
    record_result,
    save_state,
)
from validators import validate_question, validate_response

DEFAULT_CONFIG_PATH = "config.json"


def ask_n8n_with_retries(query_id, question, config):
    """Envía la consulta a n8n hasta max_attempts veces.

    Devuelve (respuesta_valida, intentos, motivo_del_ultimo_fallo).
    Si ningún intento funcionó, respuesta_valida es None.
    """
    max_attempts = config.get("max_attempts", 2)
    retry_delay = config.get("retry_delay_seconds", 2)
    last_problem = ""

    for attempt in range(1, max_attempts + 1):
        try:
            response = send_query(
                config["webhook_url"], query_id, question, config.get("timeout_seconds", 60)
            )
        except N8nRequestError as exc:
            last_problem = f"fallo de conexión con n8n: {exc}"
        else:
            errors = validate_response(response, query_id)
            if not errors:
                return response, attempt, ""
            last_problem = "respuesta que no cumple el contrato: " + "; ".join(errors)

        if attempt < max_attempts:
            time.sleep(retry_delay)

    return None, max_attempts, last_problem


def process_query(query_id, path, config, state):
    """Procesa una consulta, actualiza state y devuelve el estado resultante."""
    try:
        question = read_query(path)
    except QueryReadError as exc:
        record_error(state, query_id, f"No se pudo leer la consulta: {exc}", 0)
        return "error"

    problem = validate_question(question)
    if problem:
        record_error(state, query_id, f"{problem} (no se envió a n8n)", 0)
        return "error"

    response, attempts, last_problem = ask_n8n_with_retries(query_id, question, config)
    if response is None:
        record_error(state, query_id, f"Falló tras {attempts} intentos: {last_problem}", attempts)
        return "error"

    record_result(state, query_id, response, attempts)
    return response["status"]


def print_summary(summary):
    print("\nResumen:")
    print(f"  resolved:     {summary['resolved']}")
    print(f"  needs_review: {summary['needs_review']}")
    print(f"  error:        {summary['error']}")
    print(f"  omitidas:     {summary['omitidas']}")


def run(config):
    """Ejecuta un ciclo completo. Devuelve el código de salida del programa."""
    state_path = config["state_file"]

    try:
        state = load_state(state_path)
    except StateFileError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        print("El archivo no se modificó. Revisalo o renombralo y volvé a ejecutar.", file=sys.stderr)
        return 3

    try:
        queries = list_queries(config["inbox_dir"])
    except OSError as exc:
        print(f"ERROR: no se pudo leer la carpeta de consultas: {exc}", file=sys.stderr)
        return 2

    if not queries:
        print("El inbox está vacío: no se envió ninguna solicitud.")
        return 0

    summary = {"resolved": 0, "needs_review": 0, "error": 0, "omitidas": 0}
    for query_id, path in queries:
        if is_final(state, query_id):
            summary["omitidas"] += 1
            print(f"[omitida]      {query_id} (ya estaba {state[query_id]['status']})")
            continue

        status = process_query(query_id, path, config, state)
        try:
            save_state(state_path, state)
        except OSError as exc:
            print(f"ERROR: no se pudo guardar el estado: {exc}", file=sys.stderr)
            print("Los resultados guardados antes de esta consulta se conservan.", file=sys.stderr)
            return 4

        summary[status] += 1
        print(f"[{status}] {query_id}")

    print_summary(summary)
    return 1 if summary["error"] else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Procesa las consultas del Centro Horizonte.")
    parser.add_argument("--config", default=DEFAULT_CONFIG_PATH, help="ruta del archivo de configuración")
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print(f"ERROR de configuración: {exc}", file=sys.stderr)
        return 2

    return run(config)


if __name__ == "__main__":
    sys.exit(main())