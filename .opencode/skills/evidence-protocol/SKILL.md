---
name: Protocolo de evidencia
description: Regla obligatoria para crear, verificar y publicar cualquier hecho en españa2030; usar siempre que se escriba una afirmación, cita, compromiso o indicador
---

# Protocolo de evidencia

Ninguna afirmación factual existe sin这三 elementos. Si falta uno, la afirmación no se escribe.

## 1. `source` (obligatorio)

```yaml
source:
  url: https://...            # URL exacta consultada
  title: "Título del documento"
  publisher: "BOE"            # publicador
  tier: primary               # primary | secondary
  fetched_at: 2026-11-29T22:31:00Z
  sha256: <64 hex>            # hash del contenido guardado
  snapshot: corpus/2026-11-29/boe-abc123.meta.yaml  # RUTA RELATIVA AL .meta.yaml
  release_date: 2026-01-24    # solo indicadores: fecha de publicación del dato
```

`source.snapshot` debe ser una ruta relativa que empiece por `corpus/` y apunte al `.meta.yaml`; el validador recalcula el SHA-256 del contenido, comprueba que URL, publicador, nivel y fuente registrada coinciden, y exige que la fuente esté `verified` en `config/sources.yaml`.

- `primary`: boletines oficiales, leyes, decisiones, bases de datos oficiales, ruedas de prensa oficiales.
- `secondary`: medios y agencias. **Siempre** necesita corroboración que exista como evidencia primaria real con rol `corrobora` y su propia instantánea; una URL en `corroborated_by` no basta.
- Una fuente primaria prueba **procedencia**, no verdad: distingue si documenta, anuncia, promete, mide o certifica ejecución mediante `evidence_role`. Nunca inventar URLs ni hashes.

## 2. `highlight` (obligatorio)

```yaml
highlight:
  quote: "Texto literal, sin paráfrasis ni traducción."
  locator: "Art. 5, apartado 2, pág. 3"
  evidence_role: documenta   # documenta|anuncia|promete|mide|certifica_ejecucion|corrobora
  anchor: "#contenido > p:nth-of-type(4)"   # CSS/XPath si aplica
  page: 3                                    # PDFs
  bbox: [x0, y0, x1, y1]                     # PDFs: rectángulo para resaltado visual
  start_char: 1420                           # obligatorio con end_char...
  end_char: 1503                             # ...o page + bbox
```

- La cita debe aparecer **literalmente** en el contenido de `source.snapshot`. `scripts/validate.py` lo comprueba.
- Si la cita está en inglés, se conserva en inglés; la traducción va en un campo aparte y nunca sustituye al original.
- Los offsets/bbox son los que permiten el **resaltado visual** en el sitio: sin ellos no hay visual markup.

## 3. Instantánea en `corpus/`

Inmutable. Un archivo de contenido + un `.meta.yaml`. Si el publicador revisa el dato, se guarda una instantánea nueva; la anterior no se toca.

## Forma del hecho

```yaml
id: 2026-11-29-es-004
kind: claim                    # claim | commitment | indicator | event | update
status: candidate              # candidate | verified | rejected
claim: "Afirmación breve y neutral."
topic: [energia]
created_at: 2026-11-29T22:31:00Z
source: {...}
highlight: {...}
verification:
  method: cross_checked
  checked_at: 2026-11-29T23:00:00Z
  reviewer: auditor           # distinto de quien extrajo
  attempted_refutation: true
  entailment: supported       # supported | partial | unsupported
  corroborated_by: [https://...]
caveats: "Es dotación prevista, no ejecutada."
```

Todo hecho `verified` exige ese bloque. `entailment: supported` significa que la cita implica la afirmación; una cita que solo menciona el tema no la respalda.

## Reglas de estilo

- Español para todo lo publicado; cita verbatim en su idioma original.
- Tono descriptivo: "El BOE publicó…", "El indicador registra…". Nunca "el Gobierno fracasó".
- Promesa ≠ anuncio ≠ ejecución. Etiqueta cuál es.
- Ante duda: `status: candidate` + `caveats`, nunca `verified`.

## Verificación final

```sh
python3 scripts/validate.py           # consistencia; bloquea commit y build
python3 scripts/validate.py --readiness  # además exige evidencia operativa
python3 -m unittest discover -s tests -v  # pruebas de evasión
```

Solo los registros `verified` llegan a `site/src/data/`. El bead se deja `in_progress`; lo cierra `/close` tras PR fusionado y revisión. Ver `docs/git-policy.md`.
