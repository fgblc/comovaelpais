# España 2030 — reglas del proyecto

Este repositorio es un sistema de seguimiento **basado en evidencia** de la acción del Gobierno de España y de la Unión Europea: compromisos, indicadores económicos, noticias, inversiones y proyectos.

## Principio rector

Ninguna afirmación factual se publica sin tres cosas:

1. **`source`** — URL, publicador, nivel (`primary`/`secondary`), fecha de consulta y hash de la instantánea.
2. **`highlight`** — cita **literal** del texto de origen, con localizador y posición en la instantánea, para poder mostrarla resaltada.
3. **Instantánea guardada** en `corpus/` que contenga exactamente esa cita.

Si falta alguna, el hecho no existe: no se escribe, no se publica, no se muestra.

## Neutralidad

El sitio **muestra evidencia, no emite juicios**. Se describe qué se prometió, qué indica el dato y qué dice la fuente. Los estados (`cumplido`, `en curso`, `sin datos`, `incumplido`) se asignan mediante una regla explícita contra un indicador, nunca por opinión del agente. Se prohiben adjetivos valorativos sin cita. Ante la duda: `sin datos` + `caveats`.

## Idioma

Todo el contenido publicado es **español**. Las citas se conservan verbatim en su idioma original; si están en inglés se muestra la traducción como apoyo, nunca en lugar de la cita.

## Arquitectura

- `corpus/` — instantáneas **inmutables**: contenido, URL, hash, fecha. Nunca se editan.
- `ledger/` — la única fuente de verdad. Un hecho por archivo.
- `site/` — aplicación Astro generada desde `ledger/`. **Nunca editar `site/src/data/` a mano.**
- `config/` — registro de fuentes, definición de indicadores, taxonomía, ancla temporal.
- `schema/` — esquemas JSON que hacen obligatorios `source` y `highlight`.
- `reports/` — resúmenes en español generados solo desde hechos `verified`.

## Flujo

`collector → extractor → verifier → commitment-tracker → editor → validate → build`

- Los collectors escriben **solo** `corpus/` y el estado de ejecución. Nunca escriben conclusiones.
- El extractor crea candidatos con cita literal. Nunca modifica hechos ya `verified`.
- El verifier es **adversarial**: intenta refutar, exige fuente primaria, añade matices. Solo cambia `status`.
- El editor lee **únicamente** hechos `verified` y escribe `reports/`.
- `scripts/validate.py` bloquea el build si algo incumple las reglas.

## Reglas de ejecución

- No inventar URLs. Una fuente se usa solo si está en `config/sources.yaml` con `status: verified`.
- No inventar fechas. El ancla T0 (`config/government.yaml`) permanece `null` hasta que un agente la cite de una fuente primaria.
- Todo documento se guarda antes de citarse; la cita debe aparecer literalmente en el contenido guardado.
- Las fuentes secundarias requieren corroboración de al menos una fuente primaria.
- Los datos revisados posteriormente se registran como nueva observación; la congelación T0 no se reescribe.

## Verificación obligatoria

Antes de publicar, ejecutar:

```sh
python3 scripts/validate.py
python3 scripts/build-data.py
npm --prefix site run build
```

Si `validate.py` falla, el build no continúa.
