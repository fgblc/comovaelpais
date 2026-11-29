# Universo de fuentes

El universo es `config/sources.yaml`, versionado en git. **No es una lista plana de URLs**: cada entrada declara qué es, cómo se lee y si puede producir evidencia.

## Dos capas

| Capa | Fuentes | Qué producen |
| --- | --- | --- |
| **Primaria** (evidencia) | BOE, BORME, Congreso, Moncloa, ministerios, INE, Banco de España, EUR-Lex, DOUE, Comisión, Eurostat | Documentos → instantáneas inmutables → hechos verificados con cita literal. |
| **Descubrimiento** (pistas) | Google News RSS y, previa verificación, feeds de medios | Solo metadatos: titular, publicador, enlace, fecha, hash. Una pista **nunca** es un hecho: debe corroborarse en una fuente primaria. |

Una URL no entra en el universo hasta que un agente comprueba su endpoint y cambia `status: candidate` a `verified` con `verified_at`. `scripts/collect.py` y `scripts/discover.py` ignoran las fuentes `candidate`.

## Campos de cada fuente

`id` · `name` · `scope` (`national`/`eu`) · `tier` (`primary`/`secondary`) · `adapter` (`rss`/`api`/`html`/`pdf`) · `endpoint` · `cadence` · `status` · `verified_at`.

El `tier` no es una etiqueta decorativa: el validador exige que toda fuente secundaria verificada tenga corroboración primaria real con su propia instantánea.

## Qué significa "vigilar"

1. Sondeo por cadencia (por ejemplo, BOE cada hora, INE diario).
2. Dedupe por hash del documento y por `lead_id` en RSS; watermarks atómicos por fuente.
3. Log append-only por ejecución en `corpus/_runs/` y `corpus/_feeds/`.
4. Cada documento nuevo se guarda una sola vez como instantánea inmutable con metadata y SHA-256.
5. Fallos parciales y totales se distinguen con códigos de salida; una ejecución fallida no se considera éxito.

Esto es monitorización de fuentes conocidas, **no búsqueda libre**. Las fuentes aún no implementan adaptadores reales para RSS/API/PDF (bead `espana2030-e7t.3`).

## Qué NO cubre el universo por sí solo

- Hechos que aún no están en ninguna fuente registrada → los detecta el descubrimiento RSS, nunca el sondeo de URLs conocidas.
- Cambios de formato o selectores → requieren alertas de fuente obsoleta (pendiente).
- Contenido de pago → solo se guarda el metadato de la pista; nunca el texto del artículo.
- Vintage histórico de un indicador → si el publicador no ofrece releases, se registra "no recuperable", no se sustituye por el dato actual.

## Estado actual

Solo hay una fuente verificada (`google-news-es`), y es de descubrimiento. **Ninguna fuente primaria está verificada todavía** y no hay ningún documento oficial en `corpus/`. Ese es el bloqueante `espana2030-e7t.1` / `espana2030-e7t.2`, y la razón por la que ningún bead está cerrado.
