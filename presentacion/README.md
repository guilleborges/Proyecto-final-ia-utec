# Presentación: Sistema inteligente de gestión de consultas

Equipo: Gastón, Guille y Vito. Duración sugerida: 10 minutos de presentación y 5 de demostración.
Cada integrante presenta al menos una sección y responde preguntas sobre cualquier parte.

---

## 1. El problema (Vito)

- El Centro Horizonte recibe consultas sobre cursos, inscripciones, horarios y constancias.
- El equipo administrativo necesita saber **cuáles se pueden responder con la documentación** y
  **cuáles necesita revisar una persona**.
- Restricciones: datos sintéticos, Python con biblioteca estándar, n8n 2.46.5 y Gemini de la capa gratuita.

## 2. La solución (Gastón)

```text
inbox/*.txt → Python → n8n (Webhook) → Gemini → n8n → Python → data/state.json
```

| Componente | Hace |
|---|---|
| Python | Lee, valida, envía con intentos limitados, valida el contrato y guarda el estado |
| n8n | Lee `knowledge_base.md`, arma el prompt, llama a Gemini y responde |
| Gemini | Decide `resolved` o `needs_review` con la documentación como única fuente |

Estados: `resolved` (respondida), `needs_review` (derivada) y `error` (fallo técnico, se reintenta en la próxima ejecución).

## 3. Decisiones principales (Guille)

- **Solo `resolved` y `needs_review` son finales:** no se reenvían; `error` se reintenta.
- **Estado guardado después de cada consulta**, con archivo temporal y `os.replace`; un estado corrupto no se sobrescribe.
- **Máximo 2 intentos por ejecución**; un 404 no se reintenta.
- **La ambigüedad la decide Gemini, no Python:** Python solo valida lo técnico.
- **El nodo Code no corrige la lógica:** si Gemini se equivoca, Python lo detecta y queda a la vista.

## 4. Pruebas y mejora (Vito)

| | resolved | needs_review | error |
|---|---:|---:|---:|
| Línea de base | 10 | 0 | 2 |
| Con la modificación | 8 | 4 | 0 |

- **Diagnóstico:**
  - Gemini confundía "no hay información publicada" con "no".
  - Al derivar, omitía `sources` y el nodo Code eliminaba el campo.
- **Cambio:** reglas de negación y ausencia en el prompt; `sources` siempre presente.
- **Resultado:** corrigió las 4 consultas incorrectas, sin regresiones. Los casos propios (013–016)
  y las 8 comprobaciones técnicas dieron lo esperado.

## 5. Limitaciones y uso de IA (Guille y Gastón)

- Python valida la forma de la respuesta, no su veracidad: la fundamentación se revisó a mano.
- Consultas reformuladas podrían volver a confundir ausencia con negación.
- La IA se usó para revisar el diseño, generar primeras versiones y diagnosticar el entorno. Todo se
  verificó con pruebas y una propuesta se descartó (ver `docs/bitacora.md`).

---

## Guion de la demostración

**Preparación** (antes de la defensa, desde la carpeta del proyecto):

```powershell
docker compose up -d
```

Comprobá que el workflow esté **publicado** en http://localhost:5678 y que `config.json` exista.

### A. Consulta resuelta con información respaldada
```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:5678/webhook/consultas-horizonte" -ContentType "application/json; charset=utf-8" -Body '{"id":"demo_resuelta","question":"¿Cómo puedo contactar al área administrativa?"}'
```
Esperado: `resolved`, fuente `institucion`. Mostrar en `knowledge/knowledge_base.md` la frase que la respalda.

### B. Consulta derivada a revisión humana
```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:5678/webhook/consultas-horizonte" -ContentType "application/json; charset=utf-8" -Body '{"id":"demo_derivada","question":"¿Cómo me inscribo y puedo pagar en cuotas?"}'
```
Esperado: `needs_review`, con un `reason` que explica que no hay información publicada sobre cuotas.

### C. Fallo técnico y recuperación
1. Apagar n8n:
   ```powershell
   docker compose stop n8n
   ```
2. Crear una consulta nueva y procesar:
   ```powershell
   python -c "open('inbox/consulta_017.txt','w',encoding='utf-8').write('¿Cuándo empieza Seguridad Digital Cotidiana?')"
   ```
   Si ya ensayaron con `consulta_017`, usen un id que no se haya usado (`consulta_018`, etc.): un id finalizado se omite.
   ```powershell
   python processor.py
   ```
   Esperado: las finalizadas se omiten y `consulta_017` queda en `error` ("No se pudo conectar con el Webhook…", 2 intentos).
3. Prender n8n, esperar unos 20 segundos y volver a ejecutar:
   ```powershell
   docker compose start n8n
   ```
   ```powershell
   python processor.py
   ```
   Esperado: solo se reintenta `consulta_017`, que pasa a `resolved` (10 de abril de 2027, sábados de 10:00 a 12:00).

### D. Persistencia (si hay tiempo)
Ejecutar `python processor.py` otra vez: todas aparecen como omitidas y no se envía ninguna solicitud.
