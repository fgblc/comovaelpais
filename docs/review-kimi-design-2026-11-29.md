# Revisión de diseño definitiva — Kimi K3.1 Pro (2026-11-29)

Modelo: `opencode-go/kimi-k3.1-pro` (variant high), rol `design`, solo lectura.
[Hilo de la revisión](t3-thread://v2/047fadd7-e990-4633-843f-5084f87e6aa2/thread:delegated-task:command%3Amcp%3A69cb2ccd-a228-4ab2-921a-f79f87e332b8%3Adelegate-task%3A1c3c04f3-c3d1-4dcb-a84e-8741b84f1560)

## Dictamen

**NO-GO para automatizar.** Decisión rectora: un **archivo documental inmutable con hechos versionados y tiempo dual, más un índice SQLite regenerable**. No scrapers de portadas, no grafo, no búsqueda semántica.

El `OK` de `validate.py` certifica solo que un repositorio vacío es consistente. `--readiness` fallaba correctamente, pero contaba la fuente mediática como verificada: corregido.

## Correcciones aplicadas de inmediato

- `--readiness` cuenta **solo** fuentes oficiales, elegibles, primarias, verificadas y con endpoint.
- `collect.py` ya no tiene `--all` y filtra estrictamente el plano oficial; nunca recoge backlog mediático.
- CI permite altas (`A`) en `corpus/`/`ledger/` y prohíbe modificaciones/borrados (`M`/`D`) de inmutables.
- Prueba adversarial añadida: una fuente mediática no puede satisfacer readiness.
- Contrato normativo congelado en [architecture-v1.md](architecture-v1.md).
- Plan de trabajo congelado en beads: épica `espana2030-aw3` con 10 tareas dependientes y criterios de aceptación.

## Decisiones que evitan rediseño posterior

| Tema | Decisión |
| --- | --- |
| Descubrimiento | Sumario oficial paginado por fecha; nunca crawling, portadas ni Google/Google News para evidencia. |
| Backlog mediático | Avistamientos append-only con identidad global; nunca entra en `corpus/` ni en `ledger/`. |
| Observaciones | Una por archivo: `indicator_id + periodo + release_date + vintage`. Nunca dentro del indicador. |
| Financiación | Aportación atómica, un origen, fase obligatoria, importe tipado, `not_documented` en vez de cero. Sin `mixto`. |
| Atribución | Emisor, ejecutor y financiador son `actor_id`; jurisdicción derivada del actor; territorio ≠ jurisdicción. |
| Almacenamiento | Objetos por SHA-256, texto canónico con `parser_version`, manifiestos por fuente+run, cobertura `complete/partial/failed/not_attempted`. |
| Travesía | `index.py` (SQLite, sin red) + `query.py` (solo lectura); `build-data.py` consume el índice. Sin Elasticsearch/Neo4j/vectores. |
| Presentación | Conjunto cerrado de rutas; `/anuncios/` → `/actuaciones/`. Sin rankings, semáforos ni atribución causal. |
| Commits | Uno por fuente+run con manifiesto; uno por hecho/versión. No "un documento = un commit". |

## Estado

18 beads originales + 10 del contrato v1, **todos abiertos**. Sin automatización programada. Sin publicación a `main`.
