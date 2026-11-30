# Enmienda v1: explicador y yuxtaposición PP/Vox — Kimi K3.1 Pro (2026-11-30)

[Hilo de la revisión](t3-thread://v2/047fadd7-e990-4633-843f-5084f87e6aa2/thread:delegated-task:command%3Amcp%3Afb8f688e-70eb-4bfe-a155-a15e4a035ff2%3Adelegate-task%3A9657cf54-3d23-449f-a9d6-2aa76031ae69)

## Veredicto: ACEPTAR CON RECORTE

El explicador topic-first entra en v1; la comparación PP/Vox solo como **yuxtaposición documental**, no como comparador partidista. Si aparece cualquier puntuación, orden por desempeño, conclusión o atribución de ejecución, el build debe fallar.

## Aplicado

- Sección 11 de [architecture-v1.md](architecture-v1.md): nuevo conjunto de rutas con `/explicador/` y `/explicador/[topic]/`; texto exacto de la excepción documental y prohibiciones reforzadas.
- Sección 13: checklist ampliado a 26 pasos.
- [config/explainer.yaml](../config/explainer.yaml) + esquema + validador: temas declarados, taxonomía canónica, orden alfabético y etiquetas neutras de estado.
- Vista `/explicador/` y `/explicador/[topic]/` con tarjetas, historial y evidencia expandible. El bloque de programas está **desactivado** porque no hay cobertura completa de PP y Vox: el texto requerido se muestra en su lugar.
- 6 pruebas nuevas de evasión (36 en total): tema fuera de taxonomía, comparación sin cobertura, orden no alfabético, páginas generadas y sin codificación valorativa.

## Definición operativa de "comparar"

Alinear documentalmente dos conjuntos de afirmaciones verificadas para consultar sus diferencias textuales y cuantitativas declaradas, **sin producir ninguna métrica derivada ni juicio**.

Permitido: tema, objetivo verificado, autor político, convocatoria/documento/versión, meta, unidad, plazo, territorio, instrumento, financiación documentada, historial, cita y cobertura.

Prohibido: porcentajes de cumplimiento, número de promesas como ambición, puntuaciones, índices, rankings, ganadores, semáforos, diferencias no homologables, estimaciones no citadas, recomendaciones, inferir ejecución o presencia por ausencia de menciones, y emparejar por similitud textual.

## Modelado de cambios

Una comunicación nunca reescribe la promesa original. Publicación/incorporación = nuevo `Commitment`; retirada expresa = `Update` con `status_to: retirado` y cita explícita; corrección = nueva versión con `supersedes`; desaparición de una mención = «No identificado en la versión revisada», nunca retirada. Los invariantes del validador cubren existencia de `promise_id`, cronología, atribución y ausencia de retirada por omisión.
