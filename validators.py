from typing import Any

ALLOWED_STATUSES = {"resolved", "needs_review"}
ALLOWED_CATEGORIES = {
    "institucion",
    "cursos",
    "inscripciones",
    "horarios",
    "calendario",
    "certificaciones",
    "fuera_de_alcance",
}
REQUIRED_FIELDS = {"id", "category", "status", "answer", "reason", "sources"}


def validate_query(text: str | None) -> str | None:
    """Valida el texto de la consulta antes de enviarla a n8n.
    Devuelve None si es válida, o un str con el motivo del error.
    """
    if text is None or not isinstance(text, str):
        return "La consulta no contiene texto válido."

    if not text.strip():
        return "El archivo de consulta está vacío."

    return None


def validate_response(data: Any, expected_id: str) -> str | None:
    """Valida el diccionario JSON recibido desde n8n contra el contrato técnico.
    Devuelve None si es válido, o un str con el motivo del error.
    """
    if not isinstance(data, dict):
        return "La respuesta de n8n no es un objeto JSON válido."

    missing = REQUIRED_FIELDS - data.keys()
    if missing:
        return f"Faltan campos obligatorios en la respuesta: {', '.join(sorted(missing))}."

    extra = data.keys() - REQUIRED_FIELDS
    if extra:
        return f"La respuesta incluye campos no permitidos: {', '.join(sorted(extra))}."

    if not isinstance(data["id"], str) or data["id"] != expected_id:
        return f"El id recibido ({data.get('id')!r}) no coincide con el esperado ({expected_id!r})."

    category = data["category"]
    if not isinstance(category, str) or category not in ALLOWED_CATEGORIES:
        return f"Categoría inválida recibida desde n8n: {category!r}."

    status = data["status"]
    if not isinstance(status, str) or status not in ALLOWED_STATUSES:
        return f"Estado inválido recibido desde n8n: {status!r}."

    answer = data["answer"]
    reason = data["reason"]
    sources = data["sources"]

    if answer is not None and not isinstance(answer, str):
        return "El campo 'answer' debe ser texto o null."

    if reason is not None and not isinstance(reason, str):
        return "El campo 'reason' debe ser texto o null."

    if not isinstance(sources, list) or not all(isinstance(s, str) and s.strip() for s in sources):
        return "El campo 'sources' debe ser una lista de textos no vacíos."

    if status == "resolved":
        if answer is None or not answer.strip():
            return "Una consulta con estado 'resolved' debe incluir una respuesta ('answer') no vacía."
        if len(sources) == 0:
            return "Una consulta con estado 'resolved' debe incluir al menos una fuente en 'sources'."

    if status == "needs_review":
        if reason is None or not reason.strip():
            return "Una consulta con estado 'needs_review' debe indicar el motivo en 'reason'."

    return None