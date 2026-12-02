---
name: Protocolo de evidencia v1
description: Contrato congelado para crear, verificar y publicar cualquier hecho en españa2030; usar siempre que se escriba una afirmación, cita, compromiso u observación
---

# Protocolo de evidencia v1

Ninguna afirmación factual existe sin tres elementos. Si falta uno, la afirmación no se escribe. El contrato está congelado en `docs/architecture-v1.md`; este skill es su resumen operativo.

Todo artefacto lleva `schema_version: 1`. Cambiar la semántica exige v2 y migración.

## 1. `source` (obligatorio)

```yaml
source:
  url: https://...            # URL exacta consultada
  title: "Título del documento"
  publisher: "BOE"
  tier: primary               # SOLO primary en ledger
  fetched_at: 2026-11-30T22:31:00Z
  sha256: <64 hex>
  snapshot: corpus/2026-11-30/boe-abc123.meta.yaml
  release_date: 2026-01-24    # observaciones: fecha de publicación del dato
```

- `tier` solo admite `primary`. **Ningún medio entra en `ledger/`**, ni acompañado de una primaria. La vía "secundaria corroborada" ha sido eliminada.
- El validador recalcula SHA-256, comprueba URL/publicador/tier contra el registro y exige fuente `verified`, oficial y elegible.
- Una fuente primaria prueba **procedencia**, no verdad: usa `evidence_role` para declarar si documenta, anuncia, promete, mide o certifica ejecución.

## 2. `highlight` (obligatorio)

```yaml
highlight:
  quote: "Texto literal, sin paráfrasis ni traducción."
  locator: "Art. 5, apartado 2, pág. 3"
  evidence_role: documenta   # documenta|anuncia|promete|mide|certifica_ejecucion|corrobora
  start_char: 1420            # con end_char...
  end_char: 1503              # ...o page + bbox para PDFs
```

La cita debe aparecer literalmente en el texto canónico de la instantánea. Los offsets se calculan sobre ese texto inmutable con `parser_version` declarado.

## 3. `verification` (obligatorio si `status: verified`)

```yaml
verification:
  method: cross_checked
  checked_at: 2026-11-30T23:00:00Z
  reviewer: auditor
  attempted_refutation: true
  entailment: supported       # SOLO supported: la cita implica la afirmación
```

No existe `corroborated_by`: la corroboración de medios no es un mecanismo de evidencia.

## 4. Atribución y territorio

Emisor, ejecutor y financiador son **`actor_id`**, no texto:

```yaml
attribution:
  issued_by_actor_id: gobierno-central
  executed_by_actor_id: miteco   # null = desconocido, nunca "central" por defecto
  territory_ids: [ES-AN]
  party_actor_id: pp             # atribución política, separada de la institucional
```

La jurisdicción se deriva del actor. Territorio ≠ jurisdicción: una actuación estatal puede aplicar a Andalucía sin ser autonómica.

## 5. Financiación (atómica)

```yaml
financiacion:
  - origen: estatal            # estatal|autonomica|ue|privado  (NUNCA "mixto")
    phase: concedido           # anunciado|aprobado|concedido|adjudicado|comprometido|obligado|pagado
    funded_by_actor_id: gobierno-central
    instrumento: subvencion
    amount_status: documented  # o not_documented: sin importe, NUNCA cero
    importe: "4000000.00"
    moneda: EUR
    source: {...}
    highlight: {...}
```

"Mixto" es un agregado derivado de varias aportaciones. `funding_status` y `execution_status` son independientes: una concesión o un pago no prueban ejecución.

## 6. Observaciones

**Una observación por archivo**, nunca dentro del indicador:

```yaml
id: obs-2026-001
schema_version: 1
kind: observation
status: verified
indicator_id: ipc_general
periodo: 2025-12
valor: 2.8
release_date: 2026-01-13
vintage: "2026-01"
source: {...}
highlight: {...}
verification: {...}
```

El `baseline` referencia una observación concreta. Una revisión crea otra observación con `supersedes`; nunca reescribe la anterior.

## Forma del hecho

```yaml
id: 2026-11-30-es-004
schema_version: 1
kind: claim                    # claim|event|commitment|indicator|observation|update|baseline
status: candidate
claim: "Afirmación breve y neutral."
topic: [energia]
created_at: 2026-11-30T22:31:00Z
source: {...}
highlight: {...}
verification: {...}            # solo cuando verified
caveats: "Es dotación prevista, no ejecutada."
```

## Estilo

Español para lo publicado; cita verbatim en su idioma original. Tono descriptivo, nunca valorativo. Promesa ≠ anuncio ≠ financiación ≠ ejecución. Ante duda: `candidate` + `caveats`.

## Verificación

```sh
python3 scripts/validate.py             # bloquea commit y build
python3 scripts/validate.py --readiness  # exige fuentes oficiales y cobertura
python3 -m unittest discover -s tests -v  # 17 pruebas de evasión v1
```

Solo `verified` llega al sitio. El bead se deja `in_progress`; lo cierra `/close` tras PR fusionado y revisión.
