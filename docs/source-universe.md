# Universo de fuentes: dos planos

El universo es `config/sources.yaml`, versionado en git. Tiene **dos planos que nunca se mezclan**.

## Plano 1 — Evidencia (solo fuentes oficiales)

| Fuente | Uso |
| --- | --- |
| BOE, BORME, Congreso, Senado, La Moncloa | Disposiciones, iniciativas, comparecencias, anuncios oficiales |
| INE, Banco de España, CNMV | Datos económicos y estadísticos |
| Ministerios (Hacienda, MITECO…) | Programas, inversiones, ejecución |
| EUR-Lex, DOUE, Comisión, Consejo, Parlamento, Eurostat, BCE | Derecho, fondos y estadísticas de la UE |

Son las **únicas** fuentes que pueden sostener un hecho. Cada entrada tiene `tier: primary`. Un documento se descarga, se guarda como instantánea inmutable con SHA-256 y solo entonces puede citarse.

## Plano 2 — Backlog mediático (registro, no prueba)

Fuentes con `purpose: media_backlog` y `evidence_eligible: false` (Google News RSS, y en el futuro feeds de medios verificados).

- Guardan **solo metadatos**: titular, publicador, enlace, fecha y hash, en `media/YYYY-MM-DD.jsonl`.
- Responden a "qué se decía y cuándo", no a "qué es verdad".
- **Nunca** entran en `ledger/`. El validador rechaza cualquier hecho cuya fuente tenga `evidence_eligible: false`.
- No se descarga ni se republica el cuerpo del artículo: hay restricciones de minería de datos.

## Campos de cada fuente

`id` · `name` · `scope` (`national`/`eu`) · `tier` · `purpose` · `evidence_eligible` · `adapter` · `endpoint` · `cadence` · `status` · `verified_at`.

`status: candidate` significa que el endpoint no está comprobado: los scripts lo ignoran. Solo `verified` produce datos.

## Qué significa "vigilar"

1. Sondeo por cadencia.
2. Dedupe por hash de documento y por `id` de titular; watermarks atómicos.
3. Logs append-only por ejecución en `corpus/_runs/` y `media/`.
4. Una instantánea inmutable por documento nuevo con metadata y SHA-256.
5. Fallos parciales y totales distinguibles; una ejecución fallida no es éxito.

## Estado actual

**Ninguna fuente oficial está verificada todavía** y no hay ningún documento oficial en `corpus/`. Solo está verificada una fuente de backlog mediático. Ese es el bloqueante `espana2030-e7t.1` / `espana2030-e7t.2`, y la razón por la que ningún bead está cerrado.
