---
name: Fuentes España y UE
description: Catálogo y reglas para localizar fuentes oficiales españolas y europeas, verificar endpoints y elegir el nivel de fiabilidad
---

# Fuentes España y UE

La lista autorizada vive en `config/sources.yaml`. **No usar ninguna fuente que no esté ahí.**

## Reglas

1. `status: candidate` significa que el endpoint aún no está comprobado. Un agente debe verificarlo antes de usarlo y cambiarlo a `verified` con fecha de comprobación. Nunca citar una fuente `candidate`.
2. Nunca inventar una URL. Si falta una fuente necesaria, se añade al registro con su URL real y se verifica.
3. Priorizar siempre fuente primaria; el medio es solo pista de entrada y debe corroborarse.
4. Guardar la instantánea antes de citar. El hash de la instantánea es la prueba de qué se leyó.

## Niveles

| Nivel | Fuentes típicas | Uso |
| --- | --- | --- |
| `primary` | BOE, BORME, Congreso, La Moncloa, ministerios, INE, Banco de España, EUR-Lex, DOUE, Comisión, Eurostat | Prueba de procedencia; con `evidence_role` y `verification` puede sostener un `verified`, pero no prueba causalidad ni ejecución por sí sola |
| `secondary` | El País, El Mundo, Expansión, La Vanguardia, RTVE, agencias, Google News RSS | Solo pista; requiere corroboración primaria |

## Fuentes a registrar (verificar endpoint antes de usar)

**España**
- BOE — `https://www.boe.es/` — diario, disposiciones y datos abiertos.
- BORME — `https://www.boe.es/borme/` — mercantil y sociedades.
- Congreso de los Diputados — `https://www.congreso.es/` — iniciativas y votaciones.
- La Moncloa — `https://www.lamoncloa.gob.es/` — comparecencias y ruedas de prensa.
- INE — `https://www.ine.es/` — IPC, EPA, PIB, censos; revisar `https://servicios.ine.es/` (endpoint a confirmar).
- Banco de España — `https://www.bde.es/` — estadísticas y boletines.

**Unión Europea**
- EUR-Lex — `https://eur-lex.europa.eu/` — derecho y actos de la UE.
- DOUE — `https://eur-lex.europa.eu/oj/direct-access.html` — Diario Oficial.
- Comisión Europea — `https://commission.europa.eu/` — noticias y comunicados.
- Eurostat — `https://ec.europa.eu/eurostat/` — datos estadísticos; API de diseminación a confirmar.

**Secundarias / descubrimiento**
- Google News RSS — `https://news.google.com/rss/search?q=...` — descubrimiento, nunca prueba.
- Medios registrados en `config/sources.yaml`.

## Adaptadores

`rss` · `api` · `sitemap` · `html` · `pdf`. Cada fuente del registro declara su adaptador, cadencia y jurisdicción (`national` / `eu`).

Nota: las URLs anteriores son puntos de partida, no endpoints verificados. Un documento solo se cita después de que `collector-*` haya guardado su instantánea y confirmado el contenido.
