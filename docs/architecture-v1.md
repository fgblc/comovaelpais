# Contrato de arquitectura v1 (congelado)

Documento normativo. Aprobado tras la revisión de diseño de Kimi K3.1 Pro del 2026-11-29.
**Cambiar la semántica de este contrato exige v2 y migración explícita.** Añadir fuentes, actores, territorios, observaciones o datos es una operación aditiva y no requiere nueva versión.

## 1. Naturaleza del sistema

¿Cómo va el país? es un **archivo documental inmutable con hechos versionados y tiempo dual**, más un índice SQLite completamente regenerable. No es un conjunto de scrapers de portadas, ni un grafo, ni un buscador semántico.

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

Conjunto cerrado de rutas: `/`, `/actuaciones/`, `/actuaciones/[id]/`, `/compromisos/`, `/compromisos/[id]/`, `/indicadores/`, `/indicadores/[id]/`, `/financiacion/`, `/territorios/[id]/`, `/explicador/`, `/explicador/[topic]/`, `/fuentes/`, `/media/`, `/metodologia/`, `/mision/`. `/anuncios/` se sustituye por `/actuaciones/` con redirección. La comparación documental PP/Vox no tiene ruta autónoma: solo aparece como bloque temático dentro de `/explicador/[topic]/`.

La ruta `/` es una portada documental cronológica. Presenta únicamente las anclas de investidura y toma de posesión verificadas conforme a la sección 7, registros `event` verificados, no superados y con `date_of_fact` completa, y, como excepción futura, la fecha de votación contenida en un Real Decreto de convocatoria de elecciones generales publicado en el BOE y verificado conforme a la sección 7. La cronología se genera mediante DTO derivados del índice; no se alimenta directamente de `claims.json` ni incorpora redacción factual propia. `published_at`, `fetched_at` y `created_at` nunca sustituyen a `date_of_fact`.

La portada muestra un corte de edición con la fecha y hora de generación del sitio. No calcula ni representa días transcurridos o restantes, porcentaje de legislatura, progreso, totales, balances ni distancias gráficas proporcionales al tiempo. La única fecha futura admitida es la votación convocada mediante el Real Decreto citado. Una previsión, un anuncio, una fecha límite legal o una fecha estimada no constituyen una fecha electoral verificada. Si no existe fecha verificada, se muestra «Todavía no hay una fecha de votación verificada en este archivo», sin estimación, nodo temporal ni cuenta atrás.

La investidura y la toma de posesión son hechos distintos y nunca se sustituyen entre sí. Un nombramiento no prueba por sí solo la toma de posesión. En ausencia de toma de posesión verificada, T0 permanece `null` y la portada muestra «T0 pendiente de verificación», sin calcular tiempo transcurrido ni posición dentro de la legislatura.

Una actuación solo puede presentarse junto a un compromiso cuando exista una relación documental explícita, declarada y verificada, con su propia evidencia. Una coincidencia temática o textual no basta. La yuxtaposición no implica cumplimiento, causalidad, ejecución, equivalencia entre anuncio y actuación ni exhaustividad. Cada parte conserva su autor, fecha, tipo documental, cita, evidencia y caveats. Los estados de compromiso proceden exclusivamente de la regla y observación verificadas; una actuación relacionada no modifica ese estado por sí misma.

La disposición visual no podrá introducir rankings, semáforos, puntuaciones, rellenos de progreso, códigos cromáticos de estado o partido, iconos de éxito o fracaso, ni lenguaje promocional o electoral.

La identidad pública del sitio es «¿Cómo va el país?». La cabecera muestra un subtítulo descriptivo y el descargo de canal no oficial. El nombre no se acompaña de llamadas a participar en encuestas, votar, valorar al Gobierno ni lenguaje promocional o electoral.

La página `/mision/` es estática y se rige por la sección 14. En v1 la participación se limita a un canal externo de sugerencias configurado y verificado. No hay lista pública de peticiones, upvotes, identidad de votantes ni backend de participación.

No construir: mapas interactivos, rankings o semáforos, puntuaciones agregadas, comparadores partidistas —salvo la yuxtaposición documental limitada descrita en esta sección—, grafos, búsqueda semántica, respuestas generadas, atribución causal, alertas, cuentas, API pública, enlaces automáticos titular→hecho, lógica duplicada para Estado/autonomías/UE, listas públicas de peticiones con votación, sistemas de identidad seudónima de votantes ni backends de participación.

Como excepción documental, `/explicador/[topic]/` puede presentar lado a lado objetivos de programas electorales de PP y Vox, limitados a compromisos `verified`, no superados y representables en el esquema vigente sin inventar meta, plazo, indicador ni cobertura. Ambos documentos deben pertenecer a la misma convocatoria electoral, tener versión y hash identificados y tener cobertura de extracción y revisión `complete` para el tema mostrado. El bloque se titula «Objetivos programáticos verificados: PP y Vox» y debe declarar que no es una comparación exhaustiva de los programas ni incluye a todos los partidos.

La yuxtaposición mostrará para ambas partes los mismos campos, en el mismo orden y con la misma jerarquía visual: autor político, objetivo en lenguaje claro verificado, fecha y versión del documento, meta, unidad, plazo, territorio y citas literales. No calculará ni mostrará porcentajes de cumplimiento, puntuaciones, totales de promesas, diferencias, índices, rankings, ganadores, perdedores, valoraciones, recomendaciones, conclusiones generadas ni atribuciones de ejecución. El orden de las columnas será alfabético y no podrá depender del contenido o de los resultados.

Solo se alinearán en una misma fila objetivos homologables por tema, indicador o concepto oficial, unidad y ámbito territorial. La homologación será una relación declarada y revisada, nunca una coincidencia automática por similitud textual. Los objetivos no homologables se mostrarán por separado, sin calcular diferencias. Cuando no se identifique un objetivo homologable se mostrará únicamente «No identificado en la versión revisada», junto a la cobertura de revisión; nunca «no propone», «no tiene propuesta» ni una afirmación general de ausencia.

Un programa publicado por un partido solo es fuente primaria de las propuestas de ese partido, con `evidence_role: promete`. No prueba ejecución, financiación, resultados, viabilidad ni propuestas de terceros. Los objetivos programáticos se presentan separados de los compromisos y actuaciones del Gobierno y no reciben un estado de cumplimiento gubernamental.

Los estados ordinarios de compromisos se muestran como texto neutro acompañado de regla, dato y fecha. No se representan mediante semáforos, colores verde/ámbar/rojo, medallas, iconos de aprobado o suspenso ni otra codificación valorativa.

## 12. Gobernanza

- `main` protegida en remoto, PR obligatorio, sin auto-merge.
- Un commit por fuente y ejecución de ingesta con manifiesto de hashes; un commit por hecho o versión de hecho.
- Los agentes autonómicos tienen propietario y permisos explícitos; ningún ejecutor cierra su propio bead.
- CI permite altas (`A`) en `corpus/` y `ledger/`, pero prohíbe modificaciones (`M`) y borrados (`D`) de inmutables; valida el árbol exacto del PR y los trailers.

## 13. Secuencia de arranque

1. Congelar la enmienda recortada: misión y TLA+ auxiliar en v1; portada `/` como cronología documental sin métricas derivadas; peticiones con upvotes expresamente diferidas a v2.
2. Corregir esquemas y crear registros canónicos.
3. Crear `config/mission.yaml`, su esquema y el validador de referencias internas, citas y hashes.
4. Resolver el universo oficial: hosts, métodos y endpoints.
5. Implementar descubridores reales con pruebas de paginación, duplicados y ventanas parciales.
6. Implantar almacenamiento content-addressed, manifiestos, cursores y cobertura.
7. Construir SQLite y la CLI de consulta.
8. Rehacer el exportador como salida del índice.
9. Aplicar el conjunto cerrado de páginas, incluida `/` como cronología documental, `/mision/` estática con estado generado y las rutas `/explicador/` y `/explicador/[topic]/`. La portada y el explicador consumen únicamente DTO generados desde el índice y no incorporan redacción factual propia.
10. Los invariantes de portada deben impedir fechas derivadas de `published_at`, investidura utilizada como T0, elecciones sin Real Decreto verificado, eventos `candidate` o superados, emparejamientos automáticos entre compromisos y actuaciones y cualquier distancia gráfica proporcional al tiempo.

11. El DTO de portada incluirá las anclas verificadas, el corte de generación y solamente eventos con `date_of_fact` completa. No se generará desde la colección genérica de `claims`.

12. Declarar en configuración los temas del explicador, su correspondencia con la taxonomía canónica y el alcance documental PP/Vox: partidos, convocatoria, versiones y orden alfabético.
13. Registrar y verificar las fuentes programáticas publicadas por PP y Vox, conservar las instantáneas completas y documentar cobertura de extracción y revisión por tema. Estas fuentes solo acreditan las propuestas del partido emisor con `evidence_role: promete`.
14. Añadir los campos opcionales de alcance programático e historial y reforzar `validate.py` con los invariantes de publicación, incorporación expresa, retirada expresa, `supersedes`, atribución y cronología.
15. Extender el índice y el exportador para generar el DTO del explicador, incluida evidencia independiente para promesa, meta, plazo, estado y cada cambio. No editar `site/src/data/` manualmente ni exportar afirmaciones `candidate`, `rejected` o superadas.
16. Implementar las tarjetas temáticas y la yuxtaposición documental PP/Vox con campos simétricos, estados textuales neutros, ausencia calificada y citas expandibles. No crear una ruta autónoma de comparador partidista.
17. Actualizar la identidad pública a «¿Cómo va el país?» en la cabecera, metadatos y documentos de producto vigentes; incorporar el subtítulo descriptivo, el descargo de canal no oficial y la marca «regla de corte». Mantener estables rutas, esquemas, IDs, nombres de artefactos, prefijos de beads, corpus, ledger e historial; recalcular las referencias internas y añadir pruebas de nombre, descargo, SVG y regla de cabecera.
18. Añadir pruebas adversariales de ranking, puntuación, semáforo, ganador, diferencias no homologables, mezcla de convocatorias, cobertura incompleta, ausencia inferida, paráfrasis sin evidencia, atribución partidista de ejecución, retirada por omisión y publicación de registros no verificados.
19. Reforzar `validate.py` y CI con todas las pruebas adversariales, incluidas las de afirmaciones internas y estado obsoleto.
20. Recorridos verticales manuales: BOE, boletín autonómico, fuente UE, serie revisada y backlog mediático.
21. Cerrar T0 y baseline con regla ejecutable.
22. Probar idempotencia, concurrencia, reconstrucción del índice y restauración.
23. Redactar la matriz contrato → propiedad TLA+ → configuración TLC → prueba adversarial y revisar humanamente `LAWS.tla` y `LAWS.cfg`.
24. Implementar únicamente el modelo puro `LAWS.tla` y su configuración finita `LAWS.cfg`; fijar TLA+ Tools 1.8.0, Java y hashes, probar fallos y activar TLC en CI sin sustituir otros gates.
25. Configurar y comprobar el canal externo de sugerencias; si no existe, retirar ese bloque de la misión.
26. Configurar la publicación real y verificar los enlaces públicos de auditoría.
27. Ensayo sin programación, comprobando que ningún job escribe en `main`, misión, `LAWS.tla` o `LAWS.cfg`.
28. Primera automatización: solo ingesta e índice. Ninguna petición, voto, API pública o escritura editorial autónoma.
29. Abrir v2 cuando se decida activar participación con upvotes o una comparación programática que incluya propuestas no representables en v1. Para upvotes deben aprobarse backend, modelo de abuso, privacidad, retención, moderación y auditoría. Para la ampliación programática deben aprobarse la migración de esquemas, la representación de propuestas sin meta o plazo, la cobertura, el historial y las pruebas adversariales.
## 14. Misión y afirmaciones sobre el propio proyecto

La ruta `/mision/` es estática. Su contenido canónico reside en `config/mission.yaml` y su salida se genera; no se edita manualmente en `site/src/data/`.

Las afirmaciones sobre hechos del Gobierno, instituciones o indicadores siguen rigiéndose exclusivamente por la sección 7. Las afirmaciones normativas o auto-descriptivas del proyecto no entran en `ledger/`: usan una referencia interna con ruta, cita literal, SHA-256 del archivo y commit de publicación. El validador comprueba que la cita y el hash corresponden al archivo referenciado. Los datos de estado se generan desde comprobaciones ejecutadas y conservan comando, commit, ejecución y hash del artefacto.

Una norma escrita no se presenta como ejecución realizada. Una ejecución consistente no se presenta como prueba de verdad, completitud, ausencia de sesgo o seguridad.

La página contiene únicamente estos bloques, en este orden:

1. **Propósito y alcance**: qué se sigue y qué no hace el sistema; que no es un canal oficial del Gobierno de España ni de la Unión Europea y que no realiza encuestas ni campañas electorales. El descargo se respalda mediante referencia interna, sin formularse como garantía absoluta de independencia, imparcialidad o exhaustividad.
2. **Regla de evidencia**: fuente, cita, instantánea y verificación; ejemplo real o estado vacío, nunca un ejemplo presentado como hecho verificado.
3. **Neutralidad procedural y límites**: reglas de atribución y estados; ausencia de garantía de imparcialidad o exhaustividad.
4. **Uso de IA**: funciones permitidas de los agentes, fronteras deterministas y permisos de escritura.
5. **Auditoría y reproducción**: referencias, comandos, hashes, correcciones y límites de lo comprobable.
6. **Estado actual**: T0, fuentes verificadas, instantáneas, hechos, cobertura y resultado de readiness, generados en cada build.
7. **Limitaciones y correcciones**: procedencia frente a verdad, anuncio frente a ejecución, huecos de cobertura y versionado mediante `supersedes`.
8. **Sugerencias y participación**: canal configurado, tratamiento de sugerencias y ausencia de votos en v1.

No se publican afirmaciones absolutas de imparcialidad, independencia, seguridad, cumplimiento normativo, corrección o auditabilidad total. Cada afirmación enlaza su referencia interna o su evidencia ordinaria junto al texto, sin lemas promocionales ni adjetivos valorativos.

### Sugerencias en v1

Las sugerencias se reciben únicamente mediante el canal público declarado en la configuración del proyecto. No se inventa su URL: si no hay canal configurado y comprobado, el bloque de participación no se publica.

Una sugerencia no es evidencia, no entra en `ledger/` por sí misma y no obliga a incorporar una fuente, un hecho o un compromiso. Cualquier documento propuesto debe pasar por el registro de fuentes, recolección, instantánea y verificación ordinarios.

En v1 no existen peticiones publicadas por usuarios, votos, contadores de apoyos ni prioridades editoriales derivadas de participación.

## 15. Pruebas formales auxiliares

`LAWS.tla` contiene un modelo puro de un subconjunto de invariantes del contrato y `LAWS.cfg` fija sus constantes finitas y las propiedades que debe comprobar TLC. Ambos archivos son de propiedad humana: los agentes no pueden añadir, borrar ni reformular leyes, invariantes o propiedades. TLC explora exhaustivamente el espacio de estados de esa configuración finita; un resultado correcto no constituye una prueba para tamaños no acotados.

Cada invariante o propiedad debe estar vinculado a una regla del contrato, a una configuración TLC y a una prueba adversarial de la implementación. La ausencia de una propiedad en el modelo no implica que la regla haya sido verificada formalmente.

CI fija la versión de Java y de TLA+ Tools, así como el SHA-256 de `tla2tools.jar`, y ejecuta `java -jar tla2tools.jar -config LAWS.cfg LAWS.tla -workers 1 -nodeadlock`. Un fallo bloquea el build. Las pruebas negativas deben producir un contraejemplo o un fallo de TLC sin modificar los archivos canónicos. El resultado se conserva como artefacto separado de `validate.py` y de las pruebas Python, y nunca se denomina «contrato verificado», «sistema probado» o «evidencia verificada».

Las comprobaciones se limitan a la semántica del modelo TLA+ y a las constantes finitas declaradas en `LAWS.cfg`. No prueban Python, Astro, parsers, archivos reales, hashes reales, fuentes reales, citas reales, veracidad, neutralidad, cobertura, seguridad, RGPD ni otro cumplimiento normativo. TLA+ complementa `validate.py` y las pruebas Python; no los sustituye.

## 16. Auditoría pública, procedencia y correcciones

Esta sección precisa la presentación de las reglas existentes en las secciones 1, 7, 9, 11, 12 y 14. No añade rutas, mecanismos de participación ni afirmaciones editoriales nuevas.

Cada afirmación publicada ofrece un bloque desplegable denominado «Procedencia». Su vista resumida contiene la fuente oficial, el publicador, la fecha de consulta y la cita literal. La vista técnica contiene, cuando consten en los artefactos: ruta de la instantánea, SHA-256 de los bytes originales, SHA-256 del texto canónico, localizador, offsets, papel de la evidencia, versión del parser, identificador y ruta del registro, hash del registro, fechas de creación y verificación, revisor, agente, bead, run, commit de incorporación y commit de publicación.

La procedencia se deriva de los artefactos versionados y de los metadatos de git. No se completa por inferencia. Un dato no registrado se muestra como «No registrado»; nunca se inventa un agente, run, commit, fecha, hash o revisor. Los nombres de agentes y revisores describen ejecuciones registradas y no constituyen por sí mismos una garantía de independencia, veracidad o revisión humana.

Cada bloque incluye una receta de reproducción fijada al commit publicado. La receta permite recuperar el registro, recalcular sus hashes y ejecutar las comprobaciones existentes. Un comando publicado como instrucción no se presenta como comando ejecutado ni como resultado satisfactorio a menos que exista un artefacto de ejecución que lo acredite.

Las correcciones utilizan archivos nuevos con `supersedes`. El artefacto anterior, su cita, su instantánea, sus metadatos y sus commits se conservan. La vista ordinaria muestra solamente la versión verificada no superada; las versiones anteriores son accesibles desde su historial y quedan etiquetadas como «Versión anterior», nunca como versión vigente. La existencia de un candidato que declare `supersedes` no retira la versión verificada actual.

Una nueva versión no borra ni modifica el artefacto anterior. Las cadenas de versiones son acíclicas, conservan el `kind`, tienen un único sucesor verificado vigente y mantienen cronología de creación. Una revisión de una serie estadística se representa como una nueva observación con su `release_date` y `vintage`; no se denomina corrección por el solo hecho de ser más reciente.

El historial y las correcciones se muestran dentro del conjunto cerrado de rutas de v1. `/metodologia/` explica el procedimiento y `/mision/` puede incluir el estado y las correcciones generadas. No se crean `/auditoria/`, `/desafios/` ni rutas equivalentes en v1.

El registro público de auditoría se genera desde los artefactos aceptados y sus commits. No reproduce indiscriminadamente mensajes de commit, texto externo, datos personales, candidatos ni comentarios. Cada entrada enlaza el artefacto anterior, el artefacto sustituto y los commits correspondientes. Git aporta historial e integridad del repositorio; no demuestra por sí solo la veracidad material de una afirmación.

### Lista de publicación

- [ ] La vista vigente excluye registros superados por una versión `verified`.
- [ ] Toda corrección añade un artefacto y conserva intacto el anterior.
- [ ] Las referencias `supersedes` son válidas, del mismo `kind` y sin ciclos.
- [ ] Existe como máximo un sucesor verificado vigente por registro.
- [ ] La cita, los offsets y los hashes se comprueban sobre la instantánea declarada.
- [ ] El texto canónico tiene `parser_version` registrada.
- [ ] La URL pertenece a los hosts y al allowlist oficiales de la fuente.
- [ ] El hash del registro y los commits mostrados corresponden al artefacto publicado.
- [ ] Agente, bead, run y revisor proceden de metadatos reales o figuran como «No registrado».
- [ ] Autor y verificador pertenecen a ejecuciones distintas.
- [ ] Un candidato o desafío pendiente no retira ni altera la versión vigente.
- [ ] Ninguna sugerencia externa se publica como afirmación factual.
- [ ] Los comandos se fijan a un commit y no a una rama mutable.
- [ ] La interfaz distingue corrección, nueva observación y cambio ordinario de estado.
- [ ] La validación, el índice, la exportación y el build se ejecutan sobre el mismo árbol.
- [ ] Ninguna etiqueta afirma auditabilidad total, verdad demostrada o revisión humana inexistente.

**No se arranca con el código actual y se va ajustando.** Con este contrato congelado, añadir fuentes y datos es acumulación, no rediseño.
