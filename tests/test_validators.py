import tempfile
import unittest
from pathlib import Path

from inbox_reader import read_inbox
from validators import validate_query, validate_response


class TestInboxReader(unittest.TestCase):
    def test_reads_valid_utf8_and_ignores_non_txt(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            (base / "q-002.txt").write_text("¿Cuál es el horario?", encoding="utf-8")
            (base / "q-001.txt").write_text("Hola, info de cursos", encoding="utf-8")
            (base / "notas.md").write_text("No debería leerse", encoding="utf-8")

            items = read_inbox(base)

            self.assertEqual([i.id for i in items], ["q-001", "q-002"])
            self.assertIsNone(items[0].read_error)
            self.assertEqual(items[0].text, "Hola, info de cursos")

    def test_detects_invalid_utf8(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            (base / "q-bad.txt").write_bytes(b"\xff\xfe\xfd")

            items = read_inbox(base)

            self.assertEqual(len(items), 1)
            self.assertIsNone(items[0].text)
            self.assertIsNotNone(items[0].read_error)

    def test_missing_directory_returns_empty_list(self):
        items = read_inbox("carpeta_que_no_existe")
        self.assertEqual(items, [])


class TestValidators(unittest.TestCase):
    def test_validate_query_empty_or_whitespace(self):
        self.assertIsNotNone(validate_query(""))
        self.assertIsNotNone(validate_query("   \n\t  "))
        self.assertIsNotNone(validate_query(None))
        self.assertIsNone(validate_query("¿Cuándo empiezan las clases?"))

    def test_validate_response_resolved_ok(self):
        payload = {
            "id": "q-001",
            "category": "calendario",
            "status": "resolved",
            "answer": "Las clases comienzan en marzo.",
            "reason": None,
            "sources": ["calendario_academico"],
        }
        self.assertIsNone(validate_response(payload, "q-001"))

    def test_validate_response_needs_review_ok(self):
        payload = {
            "id": "q-002",
            "category": "calendario",
            "status": "needs_review",
            "answer": None,
            "reason": "La consulta pide una excepción no contemplada en la guía.",
            "sources": [],
        }
        self.assertIsNone(validate_response(payload, "q-002"))

    def test_validate_response_rejects_error_status_from_n8n(self):
        payload = {
            "id": "q-003",
            "category": "calendario",
            "status": "error",
            "answer": None,
            "reason": "Fallo interno",
            "sources": [],
        }
        self.assertIsNotNone(validate_response(payload, "q-003"))

    def test_validate_response_rejects_mismatched_id(self):
        payload = {
            "id": "q-999",
            "category": "calendario",
            "status": "resolved",
            "answer": "Respuesta",
            "reason": None,
            "sources": ["doc"],
        }
        self.assertIsNotNone(validate_response(payload, "q-001"))

    def test_validate_response_rejects_invalid_category(self):
        payload = {
            "id": "q-001",
            "category": "deportes",
            "status": "resolved",
            "answer": "Respuesta",
            "reason": None,
            "sources": ["calendario"],
        }
        self.assertIsNotNone(validate_response(payload, "q-001"))

    def test_validate_response_rejects_missing_or_extra_fields(self):
        missing_field = {
            "id": "q-001",
            "category": "calendario",
            "status": "resolved",
            "answer": "Respuesta",
            "sources": ["doc"],
        }
        extra_field = {
            "id": "q-001",
            "category": "calendario",
            "status": "resolved",
            "answer": "Respuesta",
            "reason": None,
            "sources": ["doc"],
            "extra": 123,
        }
        self.assertIsNotNone(validate_response(missing_field, "q-001"))
        self.assertIsNotNone(validate_response(extra_field, "q-001"))

    def test_validate_response_rejects_resolved_without_sources_or_answer(self):
        no_sources = {
            "id": "q-001",
            "category": "calendario",
            "status": "resolved",
            "answer": "Respuesta válida",
            "reason": None,
            "sources": [],
        }
        no_answer = {
            "id": "q-001",
            "category": "calendario",
            "status": "resolved",
            "answer": "   ",
            "reason": None,
            "sources": ["doc"],
        }
        self.assertIsNotNone(validate_response(no_sources, "q-001"))
        self.assertIsNotNone(validate_response(no_answer, "q-001"))

    def test_validate_response_rejects_needs_review_without_reason(self):
        payload = {
            "id": "q-001",
            "category": "calendario",
            "status": "needs_review",
            "answer": None,
            "reason": "",
            "sources": [],
        }
        self.assertIsNotNone(validate_response(payload, "q-001"))


if __name__ == "__main__":
    unittest.main()