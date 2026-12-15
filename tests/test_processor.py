"""Pruebas de processor.py y state_store.py (parte de Gastón).

Simulan n8n con un servidor HTTP falso: no necesitan n8n ni Gemini.

Ejecutar desde la carpeta del proyecto:
    python -m unittest discover -s tests -v
"""

import io
import json
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import processor  # noqa: E402
from state_store import StateFileError, load_state, save_state  # noqa: E402


# ---------- Servidor falso de n8n ----------

class FakeN8nHandler(BaseHTTPRequestHandler):
    """Responde con server.answer(payload) -> (status_http, body_dict_o_texto)."""

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        self.server.received.append(payload)
        status, body = self.server.answer(payload)
        if not isinstance(body, str):
            body = json.dumps(body, ensure_ascii=False)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body.encode("utf-8"))

    def log_message(self, *args):
        pass


def resolved(payload):
    return 200, {
        "id": payload["id"],
        "category": "inscripciones",
        "status": "resolved",
        "answer": "Las inscripciones se hacen en línea.",
        "reason": None,
        "sources": ["inscripciones"],
    }


def needs_review(payload):
    return 200, {
        "id": payload["id"],
        "category": "certificaciones",
        "status": "needs_review",
        "answer": None,
        "reason": "Pide una excepción que gestiona una persona.",
        "sources": ["certificaciones"],
    }


class ProcessorTests(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), FakeN8nHandler)
        self.server.received = []
        self.server.answer = resolved
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

        self.base = Path(tempfile.mkdtemp())
        (self.base / "inbox").mkdir()
        self.config_path = self.base / "config.json"
        self.write_config(f"http://127.0.0.1:{self.server.server_port}/webhook/consultas")

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    # --- ayudas ---

    def write_config(self, url):
        self.config_path.write_text(json.dumps({
            "webhook_url": url,
            "inbox_dir": "inbox",
            "state_file": "data/state.json",
            "timeout_seconds": 5,
            "max_attempts": 2,
            "retry_wait_seconds": 0,
        }), encoding="utf-8")

    def add_query(self, name, text):
        (self.base / "inbox" / f"{name}.txt").write_text(text, encoding="utf-8")

    def run_processor(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = processor.main(["--config", str(self.config_path)])
        return code, out.getvalue(), err.getvalue()

    def state(self):
        return json.loads((self.base / "data" / "state.json").read_text(encoding="utf-8"))

    # --- casos ---

    def test_inbox_vacio_no_llama_a_n8n(self):
        code, out, _ = self.run_processor()
        self.assertEqual(code, 0)
        self.assertEqual(self.server.received, [])
        self.assertIn("no se envió ninguna solicitud", out)

    def test_consulta_resuelta_se_guarda_con_los_6_campos(self):
        self.add_query("consulta_001", "¿Cómo me inscribo?\n")
        code, _, _ = self.run_processor()
        self.assertEqual(code, 0)
        self.assertEqual(
            self.server.received, [{"id": "consulta_001", "question": "¿Cómo me inscribo?"}]
        )
        entry = self.state()["consulta_001"]
        self.assertEqual(entry["status"], "resolved")
        self.assertEqual(entry["category"], "inscripciones")
        self.assertEqual(entry["attempts"], 1)

    def test_needs_review_se_guarda(self):
        self.server.answer = needs_review
        self.add_query("consulta_002", "Quiero un certificado especial")
        code, _, _ = self.run_processor()
        self.assertEqual(code, 0)
        self.assertEqual(self.state()["consulta_002"]["status"], "needs_review")

    def test_consulta_vacia_no_se_envia(self):
        self.add_query("consulta_003", "   \n")
        code, _, _ = self.run_processor()
        self.assertEqual(code, 1)
        self.assertEqual(self.server.received, [])
        entry = self.state()["consulta_003"]
        self.assertEqual(entry["status"], "error")
        self.assertEqual(entry["attempts"], 0)

    def test_utf8_invalido_queda_en_error(self):
        (self.base / "inbox" / "consulta_004.txt").write_bytes(b"\xff\xfe\xfd")
        code, _, _ = self.run_processor()
        self.assertEqual(code, 1)
        self.assertEqual(self.server.received, [])
        self.assertEqual(self.state()["consulta_004"]["status"], "error")

    def test_respuesta_fuera_de_contrato_queda_en_error(self):
        self.server.answer = lambda p: (200, {**resolved(p)[1], "category": "deportes"})
        self.add_query("consulta_005", "Hola")
        code, _, _ = self.run_processor()
        self.assertEqual(code, 1)
        self.assertIn("contrato", self.state()["consulta_005"]["reason"])

    def test_finales_no_se_reenvian_y_errores_si(self):
        self.add_query("consulta_006", "¿Cómo me inscribo?")
        self.add_query("consulta_007", "¿Y los horarios?")

        # Primera ejecución: n8n falla para la 007.
        self.server.answer = lambda p: resolved(p) if p["id"] == "consulta_006" else (500, "{}")
        code, _, _ = self.run_processor()
        self.assertEqual(code, 1)
        self.assertEqual(self.state()["consulta_007"]["status"], "error")
        self.assertEqual(self.state()["consulta_007"]["attempts"], 2)

        # Segunda ejecución: n8n ya anda. Solo se reenvía la 007.
        self.server.received.clear()
        self.server.answer = resolved
        code, out, _ = self.run_processor()
        self.assertEqual(code, 0)
        self.assertEqual([p["id"] for p in self.server.received], ["consulta_007"])
        self.assertIn("[omitida]", out)
        self.assertEqual(self.state()["consulta_007"]["status"], "resolved")
        self.assertEqual(self.state()["consulta_007"]["attempts"], 3)  # 2 + 1

    def test_n8n_apagado_queda_en_error(self):
        self.write_config("http://127.0.0.1:9/webhook/consultas")
        self.add_query("consulta_008", "Hola")
        code, _, _ = self.run_processor()
        self.assertEqual(code, 1)
        self.assertEqual(self.state()["consulta_008"]["status"], "error")

    def test_estado_corrupto_no_se_toca(self):
        self.add_query("consulta_009", "Hola")
        state_file = self.base / "data" / "state.json"
        state_file.parent.mkdir()
        state_file.write_text("{ roto", encoding="utf-8")
        code, _, err = self.run_processor()
        self.assertEqual(code, 3)
        self.assertEqual(state_file.read_text(encoding="utf-8"), "{ roto")
        self.assertEqual(self.server.received, [])
        self.assertIn("ERROR", err)

    def ask(self, *questions):
        out = io.StringIO()
        with mock.patch("builtins.input", side_effect=[*questions, ""]), redirect_stdout(out):
            code = processor.main(["--config", str(self.config_path), "--preguntar"])
        return code, out.getvalue()

    def test_preguntar_muestra_la_respuesta_y_la_guarda(self):
        self.add_query("consulta_001", "No se tiene que enviar")
        code, out = self.ask("¿Cómo me inscribo?", "¿Y después?")
        self.assertEqual(code, 0)
        self.assertEqual(
            [p["question"] for p in self.server.received], ["¿Cómo me inscribo?", "¿Y después?"]
        )
        self.assertIn("[resolved] Las inscripciones se hacen en línea.", out)
        self.assertEqual(list(self.state()), ["pregunta_001", "pregunta_002"])

    def test_preguntar_muestra_el_motivo_si_se_deriva(self):
        self.server.answer = needs_review
        _, out = self.ask("Quiero un certificado especial")
        self.assertIn("[needs_review] Pide una excepción que gestiona una persona.", out)
        self.assertEqual(self.state()["pregunta_001"]["status"], "needs_review")

    def test_config_invalida(self):
        self.config_path.write_text("no es json", encoding="utf-8")
        code, _, err = self.run_processor()
        self.assertEqual(code, 2)
        self.assertIn("configuración", err)


class StateStoreTests(unittest.TestCase):
    def test_archivo_inexistente_devuelve_vacio(self):
        self.assertEqual(load_state(Path(tempfile.mkdtemp()) / "no.json"), {})

    def test_guardar_y_leer_con_tildes(self):
        path = Path(tempfile.mkdtemp()) / "sub" / "state.json"
        save_state(path, {"q": {"status": "resolved", "answer": "Sí, en línea"}})
        self.assertEqual(load_state(path)["q"]["answer"], "Sí, en línea")

    def test_entrada_sin_status_es_corrupta(self):
        path = Path(tempfile.mkdtemp()) / "state.json"
        path.write_text('{"q": {"answer": "x"}}', encoding="utf-8")
        with self.assertRaises(StateFileError):
            load_state(path)


if __name__ == "__main__":
    unittest.main()
