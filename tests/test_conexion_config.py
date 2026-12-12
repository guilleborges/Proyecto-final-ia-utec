"""Pruebas de config_loader.py y http_client.py (parte de Guille).

No necesitan n8n ni Gemini: levantan un servidor HTTP falso en la propia
computadora que responde lo que cada prueba necesita.

Ejecutar desde la carpeta del proyecto:
    python -m unittest tests/test_conexion_config.py -v
"""

import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config_loader import ConfigError, load_config  # noqa: E402
from http_client import WebhookError, call_n8n, send_with_retries  # noqa: E402


# ---------- Servidor falso ----------

class FakeN8nHandler(BaseHTTPRequestHandler):
    """Responde según la lista `responses` del servidor, una por solicitud."""

    def do_POST(self):
        self.server.calls += 1
        length = int(self.headers.get("Content-Length", 0))
        self.server.last_payload = json.loads(self.rfile.read(length).decode("utf-8"))
        status, body = self.server.responses.pop(0)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body.encode("utf-8"))

    def log_message(self, *args):
        pass  # silencia la salida del servidor durante las pruebas


def start_fake_server(responses):
    server = HTTPServer(("127.0.0.1", 0), FakeN8nHandler)
    server.responses = list(responses)
    server.calls = 0
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/webhook/consultas"


def stop_fake_server(server):
    server.shutdown()
    server.server_close()


VALID_RESPONSE = json.dumps({
    "id": "consulta_006",
    "category": "institucion",
    "status": "resolved",
    "answer": "Por correo a consultas@centrohorizonte.example.",
    "reason": None,
    "sources": ["institucion"],
}, ensure_ascii=False)

PAYLOAD = {"id": "consulta_006", "question": "¿Cómo puedo contactar al área administrativa?"}


# ---------- config_loader ----------

class ConfigLoaderTests(unittest.TestCase):
    def write_config(self, text):
        folder = Path(tempfile.mkdtemp())
        path = folder / "config.json"
        path.write_text(text, encoding="utf-8")
        return path

    def test_config_valida_completa_valores_y_rutas(self):
        path = self.write_config(json.dumps({
            "webhook_url": "http://127.0.0.1:5678/webhook/consultas",
            "inbox_dir": "inbox",
            "state_file": "data/state.json",
        }))
        config = load_config(path)
        self.assertEqual(config["timeout_seconds"], 90)
        self.assertEqual(config["max_attempts"], 2)
        self.assertEqual(config["inbox_dir"], (path.parent / "inbox").resolve())

    def test_archivo_inexistente(self):
        with self.assertRaisesRegex(ConfigError, "No existe"):
            load_config(Path(tempfile.mkdtemp()) / "config.json")

    def test_json_invalido(self):
        with self.assertRaisesRegex(ConfigError, "no es JSON válido"):
            load_config(self.write_config("{ esto no es json"))

    def test_falta_clave(self):
        path = self.write_config(json.dumps({"webhook_url": "http://x", "inbox_dir": "inbox"}))
        with self.assertRaisesRegex(ConfigError, "state_file"):
            load_config(path)

    def test_url_sin_http(self):
        path = self.write_config(json.dumps({
            "webhook_url": "localhost:5678", "inbox_dir": "inbox", "state_file": "s.json",
        }))
        with self.assertRaisesRegex(ConfigError, "http://"):
            load_config(path)

    def test_reintentos_ilimitados_no_permitidos(self):
        path = self.write_config(json.dumps({
            "webhook_url": "http://x", "inbox_dir": "inbox", "state_file": "s.json",
            "max_attempts": 100,
        }))
        with self.assertRaisesRegex(ConfigError, "ilimitados"):
            load_config(path)


# ---------- http_client ----------

class HttpClientTests(unittest.TestCase):
    def test_respuesta_correcta(self):
        server, url = start_fake_server([(200, VALID_RESPONSE)])
        result = call_n8n(url, PAYLOAD)
        stop_fake_server(server)
        self.assertEqual(result["status"], "resolved")
        self.assertEqual(server.last_payload, PAYLOAD)  # llega con tildes intactas

    def test_n8n_apagado_es_reintentable(self):
        # Puerto 9 en localhost: normalmente no hay nada escuchando.
        with self.assertRaises(WebhookError) as ctx:
            call_n8n("http://127.0.0.1:9/webhook/consultas", PAYLOAD, timeout=2)
        self.assertTrue(ctx.exception.retryable)

    def test_404_no_se_reintenta(self):
        server, url = start_fake_server([(404, "{}"), (200, VALID_RESPONSE)])
        with self.assertRaises(WebhookError) as ctx:
            send_with_retries(url, PAYLOAD, max_attempts=2, wait_seconds=0)
        stop_fake_server(server)
        self.assertEqual(server.calls, 1)
        self.assertIn("/webhook-test/", str(ctx.exception))

    def test_500_se_reintenta_y_luego_funciona(self):
        server, url = start_fake_server([(500, "{}"), (200, VALID_RESPONSE)])
        result = send_with_retries(url, PAYLOAD, max_attempts=2, wait_seconds=0)
        stop_fake_server(server)
        self.assertEqual(server.calls, 2)
        self.assertEqual(result["id"], "consulta_006")

    def test_se_respeta_el_limite_de_intentos(self):
        server, url = start_fake_server([(500, "{}"), (500, "{}"), (500, "{}")])
        with self.assertRaisesRegex(WebhookError, "intento 2 de 2"):
            send_with_retries(url, PAYLOAD, max_attempts=2, wait_seconds=0)
        stop_fake_server(server)
        self.assertEqual(server.calls, 2)

    def test_json_invalido(self):
        server, url = start_fake_server([(200, "esto no es json")])
        with self.assertRaisesRegex(WebhookError, "JSON inválido"):
            call_n8n(url, PAYLOAD)
        stop_fake_server(server)

    def test_respuesta_que_no_es_objeto(self):
        server, url = start_fake_server([(200, "[1, 2, 3]")])
        with self.assertRaisesRegex(WebhookError, "objeto JSON"):
            call_n8n(url, PAYLOAD)
        stop_fake_server(server)


if __name__ == "__main__":
    unittest.main()
