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

**No conectar proveedor de pago ni de clave ahora.** El recorrido vertical se hace con RSS + HTTP directo, que son gratuitos y no requieren cuenta.

- Fuentes primarias: se descargan directamente desde sus URLs oficiales. Esto es lo que produce evidencia.
- Descubrimiento: RSS de Google News (y después feeds de medios verificados uno a uno). Produce **pistas**, no hechos.
- TinyFish/Tavily quedan como opción futura si hace falta búsqueda de texto libre; no son un bloqueante.

## Límites legales y editoriales

- El feed de Google News declara uso exclusivo en lectores personales y no comercial; úsalo para detectar qué buscar, nunca como fuente citada.
- Expansión reserva expresamente la minería de texto y datos. Otros diarios tienen condiciones similares.
- Por tanto `scripts/discover.py` guarda **solo metadatos**: titular, publicador, enlace, fecha y hash. No almacena ni republica el cuerpo del artículo.
- Una pista solo se convierte en hecho cuando una **fuente primaria** (BOE, Moncloa, ministerio, INE, UE…) respalda la afirmación con cita literal e instantánea.

## Verificación de feeds

`rtve.es/rss/` devuelve HTML y `elpais.com/rss/rss.xml` da 404: no se asume ninguna URL de feed; cada una se comprueba antes de poner `status: verified` en `config/sources.yaml`.
