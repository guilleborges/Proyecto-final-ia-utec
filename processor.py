"""Punto de entrada: procesa las consultas de inbox/ y guarda sus resultados.

Uso:
    python processor.py
    python processor.py --preguntar
    python processor.py --config otra_config.json

Con --preguntar, las consultas se escriben en la terminal en vez de leerse de
inbox/. El recorrido es el mismo y las respuestas se guardan en el mismo estado.

Este módulo solo coordina. Cada tarea la hace otro módulo:
- config_loader: lee y valida config.json.
- inbox_reader: lista y lee las consultas .txt.
- validators: valida la consulta antes de enviarla y la respuesta de n8n.
- http_client: llama al Webhook con intentos limitados.
- state_store: guarda el resultado de cada consulta.

Códigos de salida:
    0  todo terminó en resolved o needs_review (o el inbox estaba vacío)
    1  alguna consulta quedó en error (se reintenta en la próxima ejecución)
    2  configuración inválida
    3  archivo de estado corrupto (no se modifica)
    4  no se pudo guardar el estado
"""

import argparse
import sys

from config_loader import DEFAULT_CONFIG_PATH, ConfigError, load_config
from http_client import WebhookError, send_counting_attempts
from inbox_reader import QueryItem, read_inbox
from state_store import (
    StateFileError,
    is_final,
    load_state,
    record_error,
    record_result,
    save_state,
)
from validators import validate_query, validate_response


def process_query(item: QueryItem, config: dict, state: dict) -> str:
    """Procesa una consulta, actualiza state y devuelve el estado resultante."""
    if item.read_error:
        record_error(state, item.id, f"No se pudo leer la consulta: {item.read_error}", 0)
        return "error"

    problem = validate_query(item.text)
    if problem:
        record_error(state, item.id, f"{problem} (no se envió a n8n)", 0)
        return "error"

    payload = {"id": item.id, "question": item.text.strip()}
    try:
        response, attempts = send_counting_attempts(
            config["webhook_url"],
            payload,
            timeout=config["timeout_seconds"],
            max_attempts=config["max_attempts"],
            wait_seconds=config["retry_wait_seconds"],
        )
    except WebhookError as exc:
        record_error(state, item.id, str(exc), exc.attempts)
        return "error"

    problem = validate_response(response, item.id)
    if problem:
        record_error(state, item.id, f"Respuesta que no cumple el contrato: {problem}", attempts)
        return "error"

    record_result(state, item.id, response, attempts)
    return response["status"]


def print_summary(summary: dict) -> None:
    print("\nResumen:")
    print(f"  resolved:     {summary['resolved']}")
    print(f"  needs_review: {summary['needs_review']}")
    print(f"  error:        {summary['error']}")
    print(f"  omitidas:     {summary['omitidas']}")


def run(config: dict) -> int:
    """Ejecuta un ciclo completo. Devuelve el código de salida del programa."""
    state_path = config["state_file"]

    try:
        state = load_state(state_path)
    except StateFileError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        print("El archivo no se modificó. Revisalo o renombralo y volvé a ejecutar.", file=sys.stderr)
        return 3

    items = read_inbox(config["inbox_dir"])
    if not items:
        print(f"No hay consultas .txt en {config['inbox_dir']}: no se envió ninguna solicitud.")
        return 0

    summary = {"resolved": 0, "needs_review": 0, "error": 0, "omitidas": 0}
    for item in items:
        if is_final(state, item.id):
            summary["omitidas"] += 1
            print(f"[omitida]      {item.id} (ya estaba {state[item.id]['status']})")
            continue

        status = process_query(item, config, state)
        try:
            save_state(state_path, state)
        except OSError as exc:
            print(f"ERROR: no se pudo guardar el estado: {exc}", file=sys.stderr)
            print("Los resultados guardados antes de esta consulta se conservan.", file=sys.stderr)
            return 4

        summary[status] += 1
        print(f"[{status}] {item.id}")

    print_summary(summary)
    return 1 if summary["error"] else 0


def next_question_id(state: dict) -> str:
    """Devuelve el primer id pregunta_NNN que todavía no se usó."""
    number = 1
    while f"pregunta_{number:03d}" in state:
        number += 1
    return f"pregunta_{number:03d}"


def ask_in_terminal(config: dict) -> int:
    """Lee preguntas del teclado, muestra cada respuesta y la guarda en el estado."""
    state_path = config["state_file"]

    try:
        state = load_state(state_path)
    except StateFileError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        print("El archivo no se modificó. Revisalo o renombralo y volvé a ejecutar.", file=sys.stderr)
        return 3

    print("Escribí una pregunta y apretá Enter. Para salir, Enter sin escribir nada.")
    while True:
        try:
            text = input("\nTu pregunta: ").strip()
        except (EOFError, KeyboardInterrupt):
            return 0
        if not text:
            return 0

        item = QueryItem(id=next_question_id(state), text=text)
        status = process_query(item, config, state)
        try:
            save_state(state_path, state)
        except OSError as exc:
            print(f"ERROR: no se pudo guardar el estado: {exc}", file=sys.stderr)
            return 4

        entry = state[item.id]
        print(f"[{status}] {entry['answer'] or entry['reason']}")
        if entry["sources"]:
            print(f"Fuentes: {', '.join(entry['sources'])}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Procesa las consultas del Centro Horizonte.")
    parser.add_argument(
        "--config", default=DEFAULT_CONFIG_PATH, help="ruta del archivo de configuración"
    )
    parser.add_argument(
        "--preguntar", action="store_true", help="escribir las preguntas en la terminal"
    )
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print(f"ERROR de configuración: {exc}", file=sys.stderr)
        return 2

    return ask_in_terminal(config) if args.preguntar else run(config)


if __name__ == "__main__":
    sys.exit(main())
