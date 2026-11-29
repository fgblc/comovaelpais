# Contrato de arquitectura v1 (congelado)

Documento normativo. Aprobado tras la revisión de diseño de Kimi K3.1 Pro del 2026-11-29.
**Cambiar la semántica de este contrato exige v2 y migración explícita.** Añadir fuentes, actores, territorios, observaciones o datos es una operación aditiva y no requiere nueva versión.

## 1. Naturaleza del sistema

España 2030 es un **archivo documental inmutable con hechos versionados y tiempo dual**, más un índice SQLite completamente regenerable. No es un conjunto de scrapers de portadas, ni un grafo, ni un buscador semántico.

- La evidencia procede **solo de fuentes oficiales**.
- El backlog mediático es un registro separado de avistamientos; nunca es evidencia.
- Lo publicado es un subconjunto derivado: registros `verified`, no superados, con índice fresco.

## 2. Autoridad de las capas

| Capa | Autoridad |
| --- | --- |
| `config/` | Registro canónico de fuentes, actores, territorios, indicadores y taxonomía. |
| `corpus/objects/`, `corpus/text/`, `corpus/snapshots/`, `corpus/manifests/`, `corpus/_runs/` | Bytes originales, texto canónico y prueba de captura. **Inmutable**. |
| `ledger/` | Hechos, actuaciones, financiación, compromisos, observaciones y actualizaciones. Versionado por `supersedes`. |
| `media/` | Avistamientos de titulares, append-only. **Nunca evidencia**. |
| `var/state/`, `var/index/` | Cursores mutables reconstruibles e índice SQLite derivado. **Borrables**. |
| `site/src/data/` | DTO públicos generados y particionados. **Salida desechable**. |

Git no es backup: se requieren copias independientes y una prueba de restauración.

## 3. Esquema y versionado

Todo artefacto lleva `schema_version: 1`. Los cambios compatibles solo añaden campos opcionales. Renombrar, borrar o cambiar el significado de un campo exige `v2`.

## 4. Tiempo dual

Se distinguen siempre:

`date_of_fact` · `published_at` · `fetched_at` · `verified_at` · `period` · `release_date` · `vintage`

"Qué ocurrió" y "qué sabíamos en una fecha" son consultas distintas y no se mezclan.

## 5. Actores, territorios y jurisdicción

- Emisor, ejecutor y financiador son **IDs de actor** (`actor_id`), no texto libre.
- La jurisdicción se **deriva del actor**; no se copia como etiqueta independiente.
- Territorio y jurisdicción son conceptos distintos: una actuación estatal puede aplicar a Andalucía sin ser autonómica.
- Partido e institución se guardan por separado: la atribución política no es la ejecución institucional.
- `executed_by: null` significa **desconocido**, nunca "Gobierno central".
- Los registros canónicos son `config/actors.yaml` y `config/territories.yaml` (España, UE, 17 comunidades, Ceuta y Melilla con IDs estables).

## 6. Financiación

- Una aportación tiene **un solo origen**; `mixto` es un agregado derivado, no un valor de partida.
- `amount` es decimal como cadena, con moneda ISO y fecha. Si no está documentado: `amount_status: not_documented`, nunca cero.
- Fase obligatoria: `anunciado` · `aprobado` · `concedido` · `adjudicado` · `comprometido` · `obligado` · `pagado`. No se suman fases distintas.
- Se distinguen `funding_status` y `execution_status`: una concesión o un pago no prueban ejecución.
- Una transferencia UE → Estado → comunidad se modela como cadena; solo la asignación final entra en el total, sin doble recuento.
- Sin prorrateos salvo documento oficial que lo diga.
- Referencias íntegras: actores, territorios, indicadores, compromisos y `supersedes` deben existir.

La interfaz solo podrá decir: **financiación documentada**, **pagada** o **ejecutada**. Ninguna implica las otras.

## 7. Evidencia

- `source` y `highlight` son obligatorios; la cita debe aparecer en el texto canónico.
- El validador recalcula SHA-256 de los bytes y del texto, comprueba hosts permitidos y exige `evidence_role` y `verification` con `entailment: supported`.
- Se elimina la vía "secundaria corroborada": un medio nunca entra en `ledger/`, ni acompañado de una fuente primaria.
- La verificación pertenece a la **afirmación**; cada enlace de evidencia se valida por procedencia, cita y papel.
- Los offsets se calculan sobre el texto canónico inmutable, con `parser_version` declarado. Cambiar el extractor crea otro artefacto, nunca modifica el anterior.

## 8. Descubrimiento y cobertura

Separación estricta entre **descubrir referencias** y **descargar documentos**. Una portada o un sumario nunca es un documento.

| Tipo | Método v1 |
| --- | --- |
| BOE, BORME, boletines autonómicos | Sumario oficial por fecha, completo y paginado. API/datos abiertos → RSS oficial → índice HTML por fecha. |
| DOUE / EUR-Lex | Diario Oficial por fecha e identificador CELEX/Cellar. Sin crawling recursivo. |
| Congreso, Senado, parlamentos | Índices oficiales de iniciativas y diarios de sesiones, paginados por fecha e ID. |
| Moncloa, ministerios, Comisión, Consejo, Parlamento UE | RSS/Atom oficial; luego sitemap institucional; como último recurso, listados HTML estables. Prueban anuncio, no ejecución. |
| INE, Eurostat, BCE, BdE | APIs o descargas oficiales de series. Clave `(dataset, serie, periodo, release/vintage)`. |
| Backlog mediático | Solo RSS/Atom y metadatos. Nunca en el descubridor oficial. |

Reglas: sin servicios de pago; credenciales gratuitas solo por `auth: env:NOMBRE` fuera de git; sin evasión de CAPTCHA/anti-bot; sin crawling recursivo; sin búsqueda de Google/Google News para evidencia; sin hash de sumario como documento; sin OCR silencioso; sin marcar ventana completa si falló una página; sin `--all` en el recolector operativo.

Cada fuente declara `official`, `evidence_eligible`, `publisher_actor_id`, `official_hosts`, `discovery` (método, endpoint, parser versionado, paginación, auth, coste) y `document` (allowlist de URLs, tipos).

Cobertura: `complete` · `partial` · `failed` · `not_attempted`. "Sin novedades" solo vale si la ventana se procesó completa. Obligación inicial: desde T0 hacia adelante; el histórico se incorpora en campañas reanudables de backfill con cursores distintos.

## 9. Identidad e inmutabilidad

- IDs estables; bytes direccionados por SHA-256.
- Un manifiesto inmutable por fuente y ejecución: descubiertos, descargados, duplicados, fallidos y pendientes.
- Snapshots, manifiestos, hechos, observaciones y backlog se conservan indefinidamente; sin compactación destructiva.
- Correcciones mediante archivos nuevos con `supersedes`. Nunca reescritura.
- Observaciones: **una por archivo** (`indicator_id + period + release_date + vintage + valor + evidencia + verificación`). El `baseline` referencia una observación concreta.

## 10. Índice y consulta

`scripts/index.py` construye SQLite **sin red**; `scripts/query.py` es solo lectura; `build-data.py` consume el mismo índice sin interpretar YAML por su cuenta. El build falla si el índice está desactualizado. El índice registra hashes de entrada, `schema_version` y versión del indexador.

Entidades: `Source`, `Actor`, `Territory`, `Document`, `Snapshot`, `TextArtifact`, `Evidence`, `Action`, `FundingAllocation`, `Commitment`, `Indicator`, `Observation`, `StatusUpdate`, `MediaItem`, `MediaSighting`, `CoverageWindow`.

Relaciones con integridad referencial, sin tabla genérica de relaciones. FTS5 con índices separados `search_official` y `search_media`. Sin búsqueda vectorial.

Consultas obligatorias: actuaciones por emisor/ejecutor/territorio/jurisdicción; actuaciones autonómicas con financiación estatal o UE; importes por fase; compromisos por actor/territorio/tema/estado en fecha; valor de indicador y vintage conocido en fecha; revisiones; huecos de cobertura; titulares por publicador y fecha. Salida `json`/`csv`/tabla, paginada y determinista. Por defecto solo `verified` y no superados.

## 11. Publicación

Conjunto cerrado de rutas: `/`, `/actuaciones/`, `/actuaciones/[id]/`, `/compromisos/`, `/compromisos/[id]/`, `/indicadores/`, `/indicadores/[id]/`, `/financiacion/`, `/territorios/[id]/`, `/fuentes/`, `/media/`, `/metodologia/`. `/anuncios/` se sustituye por `/actuaciones/` con redirección.

No construir: mapas interactivos, rankings o semáforos, puntuaciones agregadas, comparadores partidistas, grafos, búsqueda semántica, respuestas generadas, atribución causal, alertas, cuentas, API pública, enlaces automáticos titular→hecho, ni lógica duplicada para Estado/autonomías/UE.

## 12. Gobernanza

- `main` protegida en remoto, PR obligatorio, sin auto-merge.
- Un commit por fuente y ejecución de ingesta con manifiesto de hashes; un commit por hecho o versión de hecho.
- Los agentes autonómicos tienen propietario y permisos explícitos; ningún ejecutor cierra su propio bead.
- CI permite altas (`A`) en `corpus/` y `ledger/`, pero prohíbe modificaciones (`M`) y borrados (`D`) de inmutables; valida el árbol exacto del PR y los trailers.

## 13. Secuencia de arranque

1. Congelar este documento.
2. Corregir esquemas y crear registros canónicos.
3. Resolver el universo oficial (36 entradas, hosts, método; las cinco URLs nulas se resuelven o pasan a `manual_official`).
4. Implementar descubridores reales con pruebas de paginación, duplicados y ventana parcial.
5. Implantar almacenamiento content-addressed, manifiestos, cursores y cobertura.
6. Construir SQLite y la CLI de consulta.
7. Rehacer el exportador como salida del índice.
8. Aplicar el conjunto cerrado de páginas.
9. Reforzar validador y CI con las pruebas adversariales listadas en la revisión.
10. Recorridos verticales manuales: BOE, un boletín autonómico, una fuente UE, una serie con revisión y backlog mediático.
11. Cerrar T0 y baseline con regla ejecutable.
12. Probar idempotencia, concurrencia, reconstrucción del índice y restauración.
13. Configurar publicación real.
14. Ensayo sin programación y, solo entonces, primera automatización: ingesta e índice; nunca escritura directa en `main`.

**No se arranca con el código actual y se va ajustando.** Con este contrato congelado, añadir fuentes y datos es acumulación, no rediseño.
