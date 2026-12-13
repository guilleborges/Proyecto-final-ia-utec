#!/bin/sh
# Prepara n8n antes de arrancarlo: credencial de Gemini + workflow publicado.
# Lo ejecuta el servicio "n8n-setup" de compose.yaml. Nunca corta el arranque:
# si falta algo, avisa y deja que n8n arranque igual.

WORKFLOW_ID="hzConsultas00001"
MODEL="${GEMINI_MODEL:-gemini-3.5-flash-lite}"

echo "== Configurando n8n para Centro Horizonte =="

if [ ! -f /files/knowledge/knowledge_base.md ]; then
  echo "AVISO: falta knowledge/knowledge_base.md en la carpeta del proyecto."
  echo "       Sin ese archivo el workflow falla en 'Leer documentación'."
fi

if [ -z "${GEMINI_API_KEY:-}" ]; then
  echo "AVISO: GEMINI_API_KEY está vacío en el archivo .env."
  echo "       Completalo y volvé a ejecutar: docker compose up -d"
else
  cat > /tmp/cred.json <<JSON
[{"id":"hzGeminiCred0001","name":"Gemini Horizonte","type":"googlePalmApi",
  "data":{"host":"https://generativelanguage.googleapis.com","apiKey":"${GEMINI_API_KEY}"}}]
JSON
  if n8n import:credentials --input=/tmp/cred.json; then
    echo "OK: credencial 'Gemini Horizonte' cargada."
  else
    echo "AVISO: no se pudo cargar la credencial. ¿Ya creaste tu usuario en http://localhost:5678?"
  fi
  rm -f /tmp/cred.json
fi

# El workflow se importa solo la primera vez, para no pisar cambios hechos en n8n.
# Para volver a importarlo desde n8n/workflow.json: REIMPORTAR_WORKFLOW=1 en .env
if [ "${REIMPORTAR_WORKFLOW:-0}" = "1" ] || ! n8n export:workflow --id="$WORKFLOW_ID" --output=/tmp/existente.json >/dev/null 2>&1; then
  sed "s/__GEMINI_MODEL__/${MODEL}/" /setup/workflow.json > /tmp/workflow.json
  if n8n import:workflow --input=/tmp/workflow.json; then
    echo "OK: workflow importado (modelo ${MODEL})."
  else
    echo "AVISO: no se pudo importar el workflow."
  fi
else
  echo "OK: el workflow ya existía, no se reimporta."
fi

if n8n publish:workflow --id="$WORKFLOW_ID"; then
  echo "OK: workflow publicado en /webhook/consultas-horizonte"
else
  echo "AVISO: no se pudo publicar el workflow (revisá los avisos de arriba)."
fi

exit 0
