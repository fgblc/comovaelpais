# Enmienda formal: TLA+ sustituye a Bend — Kimi K3.1 Pro (2026-11-30)

[Hilo de la revisión](t3-thread://v2/047fadd7-e990-4633-843f-5084f87e6aa2/thread:delegated-task:command%3Amcp%3A4b4c7d02-a525-4337-a56c-e1027818e54c%3Adelegate-task%3A54ddd8e4-6f10-4d10-929a-44a373cab2df)

## Veredicto: ACEPTAR CON RECORTE

TLA+ entra en v1 sustituyendo únicamente la herramienta auxiliar de la sección 15. No cambia esquemas, datos, estados, evidencia, publicación ni gates; no exige v2 ni migración. La revisión de Bend se conserva como documento histórico.

**Recorte obligatorio:** TLA+/TLC sobre modelo finito; sin TLAPS, sin liveness normativa, sin «prueba completa del contrato»; el modelo de votos de v2 se documenta pero no se activa en v1; `validate.py`, pruebas Python, `build-data.py` y Astro conservan su autoridad.

## Aplicado

- Sección 15 de [architecture-v1.md](architecture-v1.md) sustituida por el texto normativo exacto.
- Checklist (sección 13): pasos 1, 14, 15 y 18 actualizados.
- [config/mission.yaml](../config/mission.yaml): bloque `limitaciones` reescrito con el texto honesto; citas y SHA-256 recalculados tanto en `limitaciones` como en `participacion`.
- Bead Bend cancelado antes de implementación; nuevo bead TLA+ dependiente de `aw3.11`.

## Modelo acordado

`LAWS.tla` + `LAWS.cfg` con constantes finitas. Invariantes: `EvidenceRequired`, `OfficialSourcesOnly`, `VerifiedRequiresVerification`, `OnlyVerifiedPublished`, `OnlyActivePublished`, `SupersedesReferencesExist`, `SupersedesAcyclic`, `ObservationKeyUnique`, `OneObservationPerFile`, `JurisdictionDerived`, `ExecutorNullIsUnknown`, `FundingSingleOrigin`, `FundingEvidenceRequired`, `ReferencesExist`, `CorpusAppendOnly`, `LedgerVersionsPreserved`, `TypeOK`.

`ActiveSupportUnique` queda como requisito de diseño para v2, no implementado en v1. Sin propiedades de liveness: `sin_datos` y cobertura parcial son estados legítimos; se usa `-nodeadlock`.

## CI y honestidad

TLA+ Tools 1.8.0 y Java fijados; SHA-256 real del JAR registrado al incorporarlo (no inventado). Ejecución: `java -jar tla2tools.jar -config LAWS.cfg LAWS.tla -workers 1 -nodeadlock`, job separado, sin llamar desde `validate.py`. Etiqueta permitida: **«TLC no encontró violaciones para `LAWS.cfg`»**. Nunca «contrato verificado».

TLC no prueba Python, Astro, archivos reales, hashes reales, fuentes, citas, veracidad, neutralidad, cobertura, seguridad ni RGPD.
