# Proyecto-final-ia-utec

Procesador de consultas del Centro Horizonte: lee `inbox/*.txt`, las envía a un
workflow de n8n que usa Gemini y guarda cada resultado en `data/state.json`.

## Cómo levantarlo

Requisitos: Docker Desktop abierto.

1. La primera vez:
   - Copiar `env.example` como `.env` y completar `GEMINI_API_KEY`.
   - Poner la documentación en `knowledge/knowledge_base.md`.
2. Doble clic en `iniciar.bat` (o `docker compose up -d` desde esta carpeta).

Eso levanta tres servicios:

| Servicio | Qué hace |
|---|---|
| `n8n-setup` | Carga la credencial de Gemini, importa `n8n/workflow.json` (solo la primera vez) y lo publica. |
| `n8n` | Queda prendido en http://localhost:5678 con el webhook `/webhook/consultas-horizonte`. |
| `procesador` | Procesa `inbox/` una vez y termina. Los resultados quedan en `data/state.json`. |

Para volver a procesar consultas nuevas: `docker compose up procesador`.
Para apagar todo: `docker compose down` (los datos de n8n se conservan en el volumen `n8n_data`).

## Sin Docker para el procesador

```
copy config.example.json config.json
python processor.py
```

## Tests

```
python -m unittest discover -s tests -v
```
