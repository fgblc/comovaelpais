# Acceso web y descubrimiento

## Qué funciona hoy (verificado 2026-11-29)

| Mecanismo | Estado | Uso en el proyecto |
| --- | --- | --- |
| `webfetch` (OpenCode) | Funciona | Leer una URL concreta; preferido para fuentes primarias. |
| HTTP directo (`scripts/collect.py`) | Funciona | Recolección programada, guarda bytes + hash. |
| Google News RSS | Funciona (100 items/consulta) | Descubrimiento de pistas. |
| `websearch` (OpenCode) | No disponible en este entorno | No dependemos de él. |

Los permisos del proyecto permiten `webfetch` y `websearch` sin prompt (`opencode.json`). Ninguna clave de proveedor de búsqueda está configurada.

## Proveedores de búsqueda (todos con opción gratuita)

| Proveedor | Gratuito |
| --- | --- |
| TinyFish | TinySearch 500 peticiones/hora; TinyFetch 1.000 URLs/día |
| Tavily | 1.000 créditos/mes |
| Exa | $10 de crédito al mes (~2.500 búsquedas Lite) |
| Firecrawl | 1.000 créditos/mes (~500 búsquedas o 1.000 páginas) |
| Parallel | Launch gratuito (MCP, uso personal); Build $5/mes |
| `claude-agent` | Sin clave propia; consume el plan de Claude |

## Decisión

**No conectar proveedor de pago ni de clave ahora.** El recorrido vertical se hace con HTTP directo a fuentes oficiales, gratuito y sin cuenta.

- Evidencia: solo fuentes oficiales, descargadas directamente desde sus URLs. Esto es lo único que produce hechos.
- Backlog mediático: RSS de Google News registra titulares en `media/`, nunca en `ledger/`. El validador impide usar esas fuentes como evidencia (`evidence_eligible: false`).
- TinyFish/Tavily no son necesarios: no hay búsqueda libre en el diseño y el backlog cubre la evolución de la cobertura.

## Límites legales y editoriales

- El feed de Google News declara uso exclusivo en lectores personales y no comercial; úsalo solo para el backlog de titulares, nunca como fuente citada.
- Los diarios reservan la minería de texto y datos. Por tanto `scripts/media_backlog.py` guarda **solo metadatos**: titular, publicador, enlace, fecha y hash. No almacena ni republica el cuerpo del artículo.
- Un titular del backlog **nunca** se convierte en hecho. Solo una fuente oficial (BOE, Moncloa, ministerio, INE, UE…) puede respaldar una afirmación con cita literal e instantánea.

## Verificación de feeds

`rtve.es/rss/` devuelve HTML y `elpais.com/rss/rss.xml` da 404: no se asume ninguna URL de feed; cada una se comprueba antes de poner `status: verified` en `config/sources.yaml`.
