# ¿Cómo va el país? — reglas del proyecto

¿Cómo va el país? sigue con evidencia la acción del Gobierno de España y de la Unión Europea: compromisos, indicadores, anuncios, inversiones y proyectos. Es un archivo documental basado en fuentes oficiales; no es un canal oficial del Gobierno de España ni de la Unión Europea. No realiza encuestas ni campañas electorales.

Este repositorio es un sistema de seguimiento **basado en evidencia** de la acción del Gobierno de España y de la Unión Europea: compromisos, indicadores económicos, anuncios oficiales, inversiones y proyectos. El backlog mediático se conserva aparte y **nunca es evidencia**.

## Principio rector

Ninguna afirmación factual se publica sin tres cosas:

1. **`source`** — URL, publicador, nivel (`primary` exclusivamente en `ledger/`), fecha de consulta y hash de la instantánea.
2. **`highlight`** — cita **literal** del texto de origen, con localizador y posición en la instantánea, para poder mostrarla resaltada.
3. **Instantánea guardada** en `corpus/` que contenga exactamente esa cita.

Si falta alguna, el hecho no existe: no se escribe, no se publica, no se muestra.

## Neutralidad

El sitio **muestra evidencia, no emite juicios**. Se describe qué se prometió, qué indica el dato y qué dice la fuente. Los estados (`cumplido`, `en curso`, `sin datos`, `incumplido`) se asignan mediante una regla explícita contra un indicador, nunca por opinión del agente. Se prohiben adjetivos valorativos sin cita. Ante la duda: `sin datos` + `caveats`.

## Idioma

Todo el contenido publicado es **español**. Las citas se conservan verbatim en su idioma original; si están en inglés se muestra la traducción como apoyo, nunca en lugar de la cita.

## Arquitectura

**Contrato normativo:** [docs/architecture-v1.md](docs/architecture-v1.md). Congelado antes de cualquier automatización. Los cambios de semántica exigen v2 y migración; añadir fuentes, actores, territorios u observaciones es aditivo.

- `corpus/` — instantáneas **inmutables** de fuentes oficiales: contenido, URL, hash, fecha. Nunca se editan.
- `media/` — backlog mediático: solo titulares y metadatos. Nunca se usa como prueba ni entra en `ledger/`.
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
- Ninguna fuente secundaria ni mediática entra en `ledger/`, ni siquiera acompañada de una fuente primaria.
- Los datos revisados posteriormente se registran como nueva observación; la congelación T0 no se reescribe.

## Verificación obligatoria

Antes de publicar, ejecutar:

```sh
python3 scripts/index.py
python3 scripts/validate.py
python3 scripts/build-data.py
npm --prefix site run build
```

Si `validate.py` falla, el build no continúa.

## Seguimiento del trabajo (beads)

Este proyecto usa `bd` (beads) como grafo de trabajo versionado. Leer [docs/git-policy.md](docs/git-policy.md).

- Ejecutar `bd prime` al empezar para recuperar contexto y memoria durable.
- Elegir trabajo con `bd ready`; reclamarlo con `bd update <id> --claim`.
- Dejar el bead en `in_progress` al terminar. **Nunca cerrarlo el ejecutor**: el cierre lo hace `/close` solo después de PR fusionado y revisión independiente. No usar listas TODO en Markdown para seguimiento.
- Todo commit debe llevar el trailer `Bead-Id: <id>`.
- Usar `bd remember "<hecho durable>"` para decisiones de proyecto, no preferencias personales.

## Política de git

- `main` es la verdad publicada: **protegida**, solo se actualiza mediante PR que pase `validate.py` + build.
- Los agentes escriben en `data/auto` y abren PR a `main`; nunca empujan directamente a `main`.
- Un artefacto, un commit: un documento en `corpus/`, un hecho en `ledger/`, una actualización de estado.
- `corpus/` y los hechos `verified` son **inmutables**. Las correcciones son archivos nuevos con `supersedes`.
- Formato de commits y trailers: ver `scripts/commit.sh` y `docs/git-policy.md`.
