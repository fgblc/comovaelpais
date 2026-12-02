# Revisión independiente — Kimi K3.1 Pro (2026-11-29)

Modelo: `opencode-go/kimi-k3.1-pro` (variant high), rol `review`, solo lectura.
Dictamen: **pivotar, no cerrar nada**. No se cerró ningún bead.

## Bloqueantes encontrados y corrección aplicada

| Bloqueante | Corrección |
| --- | --- |
| El pipeline publicaba `candidate`/`rejected` | `scripts/build-data.py` solo exporta `verified`; las páginas vuelven a filtrar; CI inspecciona los JSON públicos. |
| `event`, `update`, `baseline` no tenían esquema válido | Esquemas propios con `kind` correcto; common `$ref` para source/highlight/verification/rule/attribution/estado. |
| El "highlight" no tocaba `corpus/` | `build-data.py` incrusta la instantánea guardada; `QuoteHighlight.astro` resalta sobre el texto capturado y muestra hash y ruta. |
| El validador daba OK a un sistema vacío | `validate.py --readiness` separa consistencia de preparación; hoy falla con 5 errores, que es el estado honesto. |
| El hash no se recalculaba | `validate.py` recalcula SHA-256 y compara con metadata y con `source.sha256`. |
| Evidencia anidada sin validar | Recorrido recursivo de todo `source`+`highlight` (baseline, observaciones, target, history, status_detail). |
| Corroboración inventada | `corroborated_by` debe resolver a evidencia primaria real con rol `corrobora` e instantánea; se rechaza URL circular. |
| Fuente no registrada | Se exige `source_id` en `config/sources.yaml` con `status: verified` y tier coincidente. |
| `verified` sin verificación | `verification` obligatorio con reviewer, fecha, intento de refutación y `entailment: supported`. |
| Verifier podía escribir en `corpus/` | Permiso retirado; shell restringido en extractor/editor/verifier y collectors. |
| Ejecutor cerraba su propio bead | Dejar `in_progress`; nuevo comando `/close` exige PR fusionado + revisión. |
| `commit.sh` no verificaba nada | Bloquea `main`, exige paths, trailers y hash válido; CI comprueba trailers e inmutabilidad por diff. |
| Recolector podía usar fuentes `candidate` | Eliminado el bypass de `--source`; sin `endpoint` no hay descarga; logs append-only, estado con lock, códigos de salida 0/1/2. |
| `cumplido` sin objetivo ni regla | `target` y `rule` versionada obligatorios; regla ejecutiva con operador, umbral, periodo, deadline y política de revisión. |
| Atribución PP+Vox no modelada | `attribution` obligatorio: partido, órgano, responsable de ejecución y competencia. |
| Cita que no implica la afirmación | `evidence_role` + `entailment` declarados y verificados por el gate; sigue requiriendo revisión humana/independiente. |

## Pruebas de evasión

`tests/test_validate.py` — 10 casos, todos pasan:

1. contenido modificado conservando el hash declarado;
2. URL no registrada;
3. corroboración `https://example.com`;
4. `entailment: partial`;
5. ruta absoluta de snapshot;
6. `candidate` en datos públicos;
7. observación sin snapshot;
8. estado `cumplido` con evidencia vacía;
9. `event`/`update`/`baseline` válidos (control positivo);
10. fixture válida (control positivo).

## Abierto (no resuelto en esta revisión)

- **Adaptadores reales**: `collect.py` sigue siendo HTTP genérico; faltan RSS/API paginada/HTML/PDF/OCR y extracción de releases. Bead `espana2030-e7t.3`.
- **Recorrido vertical**: ningún documento oficial real ha recorrido snapshot → candidato → verificación → hecho → página. Es la condición para declarar lista la base.
- **Remoto y protección de `main`**: el repositorio no tiene remote; la política existe en papel y en CI, pero no hay branch protection real. Requiere decisión de alojamiento.
- **Congelación de vintage T0**: si el publicador no ofrece releases históricos, debe registrarse "vintage no recuperable", no sustituirse por el dato actual.
- **Coste**: "un artefacto = un commit" puede inflar el historial; valorar lotes por ejecución con manifiesto de hashes.
- **Definición precisa de KPIs** (ajuste estacional, periodo, precio mayorista vs. consumidor) y **separación output/outcome** en la web.

## Estado de beads

18 abiertos, 0 cerrados. Dependencias añadidas para que T0, compromisos, visualización y automatización esperen al gate de evidencia. Criterios de aceptación explícitos en los beads fundacionales.
