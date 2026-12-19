# Plan de Trabajo — `memorias-sparql`

Servicio independiente del monorepo **Memorias** para publicar los datos públicos de investigación del laboratorio como **Linked Open Data (LOD)** mediante un **endpoint SPARQL 1.1**, **URIs dereferenciables con content negotiation** y una **UI ligera orientada tanto a exploración como a uso didáctico** en la asignatura de Web Semántica.

---

## 1. Objetivos

1. **Publicación Linked Data (5 estrellas)**: exponer miembros, publicaciones, proyectos, tesis y becas en RDF reutilizando ontologías estándar y enlazando a identificadores externos.
2. **Balance ontológico (rigor teórico + pragmatismo)**:
   - Reutilizar **VIVO-ISF**, **FOAF**, **BIBO**, **DCTerms**, **SKOS** y **OWL/RDFS**.
   - Mantener un vocabulario local mínimo (`mem:`) debidamente documentado con `rdfs:subClassOf` / `rdfs:subPropertyOf` solo para conceptos sin equivalente directo (p. ej., categorías locales como SICADI o becas específicas).
   - Evitar la sobre-reificación innecesaria de BFO que vuelve ilegibles las consultas, combinando relaciones directas pragmáticas (`dcterms:creator`, `foaf:made`) con nodos reificados de VIVO donde aportan valor real (`vivo:Authorship`, `vivo:Position`, `vivo:DateTimeInterval`).
   - Enriquecer con `owl:sameAs` (ORCID, DOI, ROR/Wikidata para UNLP/CONICET/CIC/LIFIA) y `rdfs:seeAlso` / `foaf:isPrimaryTopicOf` (DBLP, Google Scholar, ResearchGate y las fichas HTML de `memorias-web`).
3. **Valor didáctico para Web Semántica**:
   - Endpoint público de solo lectura con CORS habilitado (consumible desde YASGUI, Protégé, Python `SPARQLWrapper`, consultas federadas `SERVICE`).
   - Ejemplos de `curl` y content negotiation reales (`303 See Other` + `Accept: text/turtle`, `application/ld+json`, `application/rdf+xml`, `text/html`).
   - Catálogo integrado de consultas SPARQL graduadas por dificultad (básicas, `OPTIONAL`/`FILTER`, agregaciones, `CONSTRUCT`, `ASK`, `DESCRIBE`, property paths y federadas).
   - Vocabulario propio (`ontology.ttl`), descriptor del dataset (**VoID**) y shapes **SHACL** consultables.
4. **Aislamiento y privacidad**:
   - Lectura estrictamente sobre datos públicos de PostgreSQL; exclusión total de tablas internas (`User`, `Account`, `Session`, `AuditLog`, `Report`, `FollowUpItem`, etc.) y campos sensibles (`personalEmail`, `phone`, `notes`).

---

## 2. Arquitectura Propuesta (Opción B: ETL + Triplestore + Gateway Linked Data)

```mermaid
graph LR
    PG[(PostgreSQL<br/>memorias-db<br/>solo lectura)] -->|ETL Python + rdflib| TS[(Triplestore<br/>Oxigraph o Fuseki)]
    Client[Navegador / Alumnos /<br/>Clientes RDF] -->|HTTP + Accept| GW[memorias-sparql<br/>FastAPI Gateway + UI]
    GW -->|SPARQL 1.1 Read-Only| TS
```

### Componentes dentro de `memorias-sparql/`

- **ETL (`etl/`)**: Python 3.12 + `uv` (mismo stack que `memorias-copilot`), `psycopg` (solo lectura) y `rdflib`. Genera el grafo RDF a partir de PostgreSQL y realiza carga atómica en un *named graph* del triplestore.
- **Triplestore**: **Apache Jena Fuseki (`>= 6.4.0`)** en contenedor dentro de `memorias-network` (con razonador RDFS habilitado para uso didáctico, no expuesto públicamente y detrás del gateway FastAPI de solo lectura).
- **Gateway HTTP + UI (`app/`)**: FastAPI montado con prefijo `/memorias` (integrado detrás del Proxy Host `sw.lifia.ar` en Nginx Proxy Manager vía una única Custom Location `/memorias`), proveyendo:
  - `GET/POST /memorias/sparql`: proxy SPARQL 1.1 **estrictamente solo lectura** (bloquea `INSERT`/`DELETE`/`LOAD`/`DROP`), con timeouts, rate limiting y headers CORS.
  - `GET /memorias/resource/{tipo}/{uuid}`: dereferenciación siguiendo *Cool URIs for the Semantic Web* (`303 See Other` hacia `/memorias/data/{tipo}/{uuid}` o `/memorias/page/{tipo}/{uuid}` según el header `Accept`).
  - `GET /memorias/data/{tipo}/{uuid}`: serialización en `text/turtle`, `application/ld+json`, `application/rdf+xml` o `application/n-triples`.
  - `GET /memorias/page/{tipo}/{uuid}`: vista HTML ligera con los atributos y enlaces navegables del recurso (más enlace `foaf:isPrimaryTopicOf` a la ficha oficial por `slug` en `memorias-web` y botones para descargar en Turtle/JSON-LD).
  - `GET /memorias/ontology` y `GET /memorias/void`: vocabulario local (`mem:`) y metadata VoID del dataset con content negotiation.
  - `GET /memorias/`: UI ligera (HTML/CSS/Vanilla JS + YASGUI) con consultas de ejemplo de la cátedra, tabla de prefijos y guía interactiva de content negotiation.

---

## 3. Fases del Plan de Trabajo

### Fase 0 — Decisiones de diseño y contratos ✅
**Objetivo**: cerrar definiciones clave antes de escribir código.
- [x] Namespace base de URIs: `https://sw.lifia.ar/memorias/` (una única Custom Location `/memorias` en NPM sobre `sw.lifia.ar`, con ontología en `https://sw.lifia.ar/memorias/ontology#` y recursos en `https://sw.lifia.ar/memorias/resource/{tipo}/{uuid}`).
- [x] Identificador en URIs: `id` (UUID inmutable de `schema.prisma`) + `foaf:isPrimaryTopicOf` hacia la ficha HTML por `slug` en `memorias-web`.
- [x] Triplestore: **Apache Jena Fuseki `>= 6.4.0`** (con razonador RDFS).
- [x] Sincronización ETL: automática **cada 1 hora** + disparo **manual**.
- [x] Alcance de datos públicos y exclusiones: las 5 entidades públicas (`Member`, `Project`, `Thesis`, `Scholarship`, `Publication`), excluyendo tablas internas y campos sensibles (`personalEmail`, `phone`, `notes`).

### Fase 1 — Diseño ontológico y especificación de mapeo ✅
**Objetivo**: documentar el modelo semántico y los shapes de validación antes de implementar el ETL.
- [x] Redactar `ontology/memorias.ttl` con el vocabulario mínimo `mem:` (clases/propiedades locales como subclase/subpropiedad de VIVO/BIBO/DCTerms, axiomas RDFS ligeros para Fuseki, con `rdfs:label` en `@es` y `@en` y `rdfs:comment`).
- [x] Documentar la matriz de mapeo completa (`docs/mapping.md`) para las 5 entidades públicas y la organización de named graphs en Fuseki.
- [x] Definir tabla de entidades externas canónicas (`ontology/external-orgs.ttl`) con sus URIs de **ROR** y **Wikidata** (`owl:sameAs`).
- [x] Crear shapes de validación **SHACL** (`ontology/shapes.ttl`) para verificar la integridad del grafo generado.

### Fase 2 — Pipeline ETL (PostgreSQL → RDF → Triplestore) ✅
**Objetivo**: generar y cargar el grafo RDF de forma reproducible y testeada.
- [x] Inicializar proyecto Python en `memorias-sparql/` con `pyproject.toml` (`uv`), `ruff` y `pytest`.
- [x] Implementar lector de PostgreSQL de solo lectura (`etl/db.py`, `SET TRANSACTION READ ONLY`, consultando únicamente tablas y columnas públicas permitidas).
- [x] Implementar transformadores RDF con `rdflib` (`etl/mapper.py`) por entidad, incluyendo parseo defensivo de `bibtexData`, normalización de fechas/ORCID/DOI y manejo de texto libre vs. miembros vinculados.
- [x] Generar el grafo VoID (`etl/void.py`) con estadísticas dinámicas (cantidad de tripletas, entidades por clase, timestamp de última actualización).
- [x] Implementar carga atómica al triplestore (`etl/loader.py`, HTTP `PUT` por *named graph* vía Graph Store Protocol) y CLI manual (`etl/cli.py`, `memorias-etl`).
- [x] Escribir tests unitarios (`tests/test_etl.py`) y test automatizado de validación **SHACL** (`tests/test_shacl.py` con `pyshacl` + inferencia RDFS).

### Fase 3 — Servidor Linked Data, Endpoint SPARQL y Content Negotiation ✅
**Objetivo**: exponer el servicio HTTP completo con buenas prácticas de Web Semántica y seguridad.
- [x] Implementar proxy `/memorias/sparql` en FastAPI (`server/app.py`, `server/sparql_guard.py`, `server/fuseki_client.py`: métodos `GET` y `POST`, validación estricta de solo lectura, timeout de consulta y CORS).
- [x] Implementar dereferenciación de URIs `/memorias/resource/{tipo}/{uuid}` con respuesta `303 See Other` y negociación por header `Accept` (`server/content_negotiation.py`: `text/turtle`, `application/ld+json`, `application/rdf+xml`, `application/n-triples`, `text/html`).
- [x] Implementar `/memorias/data/{tipo}/{uuid}` (RDF serializado), `/memorias/ontology` (vocabulario `mem:`) y `/memorias/void` (metadata del dataset).
- [x] Implementar `/memorias/page/{tipo}/{uuid}` (`server/html_views.py`: vista HTML limpia del recurso con links clickeables a recursos relacionados, externos, autodiscovery `<link rel="alternate">` y enlace a la ficha en `memorias-web`).
- [x] Agregar tests de integración HTTP (`tests/test_server.py`: códigos `303`/`200`/`403`/`404`/`406`, headers `Content-Type`/`Vary`/`CORS`, bloqueo de SPARQL Update, serializaciones válidas en todos los formatos).

### Fase 4 — UI ligera y material didáctico ✅
**Objetivo**: brindar una interfaz útil para usuarios y lista para usar en clase de Web Semántica.
- [x] Crear página principal `/memorias/` (`server/ui_index.py`) con **YASGUI** integrado apuntando a `/memorias/sparql` (con fallback offline) y tabla de prefijos (`mem:`, `res:`, `vivo:`, `foaf:`, `bibo:`, `dcterms:`, `skos:`, `owl:`, `void:`).
- [x] Incluir selector de **consultas de ejemplo comentadas** (`server/examples.py`, 11 ejemplos en 4 niveles: Básico, Relaciones y filtros, Agregaciones/`CONSTRUCT`/`ASK`, y Web Semántica avanzada TBox/VoID/Federada con Wikidata).
- [x] Incluir sección de ayuda rápida con comandos `curl` listos para copiar y probar content negotiation (`303`, Turtle, JSON-LD, RDF/XML, `406`) y consultas `POST` desde terminal.

### Fase 5 — Dockerización, despliegue y documentación ✅
**Objetivo**: integrar `memorias-sparql` en el flujo de desarrollo y producción del monorepo.
- [x] Crear `Dockerfile`, `fuseki/Dockerfile` (Apache Jena Fuseki `6.4.0` + Java 21), `fuseki/config.ttl` (`ja:MemoryDataset` en memoria + `ja:DatasetRDFS` + timeout 20s) y `docker-compose.yml` con imágenes de Docker Hub (`cientopolis/memorias-sparql:latest` y `cientopolis/memorias-fuseki:latest`), aislamiento de redes (`sparql-internal`, `proxy-network`, `db-network`) y servicio `memorias-sparql-sync` (`memorias-etl watch` horario con fingerprint SHA-256 + detección de Fuseki vacío + `memorias-etl sync` manual).
- [x] Crear pipeline CI/CD (`.github/workflows/publish-sparql-docker.yml`, `linux/amd64`) con smoke test automatizado (`scripts/smoke-test-fuseki.sh`) que valida `pytest`, `ruff`, arranque real de Fuseki 6.4.0 e inferencia RDFS antes de publicar en Docker Hub.
- [x] Crear script SQL de usuario PostgreSQL de solo lectura con permisos mínimos a nivel de tabla/columna (`scripts/create-readonly-user.sql`).
- [x] Documentar desarrollo local, despliegue, Custom Location `/memorias` en NPM y verificación post-despliegue en `memorias-sparql/README.md`, `README.md`, `DEVELOPMENT.md` y `DEPLOYMENT.md`.
- [x] Verificación end-to-end en producción en `https://sw.lifia.ar/memorias/` (PostgreSQL `memorias_ro` + Fuseki 6.4.0 en memoria + Gateway FastAPI + NPM).

---

## 4. Estructura de Carpetas Previstas

```text
memorias-sparql/
├── PLAN.md
├── README.md
├── pyproject.toml
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── ontology/
│   ├── memorias.ttl        # Vocabulario local mínimo (mem:)
│   ├── external-orgs.ttl   # Enlaces curados ROR/Wikidata (LIFIA, UNLP, CONICET, CIC)
│   └── shapes.ttl          # Validación SHACL
├── docs/
│   └── mapping.md          # Matriz detallada schema.prisma -> RDF/VIVO
├── src/
│   └── memorias_sparql/
│       ├── config.py
│       ├── etl/            # Lectura PG, mapeo rdflib, carga al triplestore
│       ├── server/         # FastAPI: /sparql, /resource (303), /data, /page, /ontology, /void
│       └── templates/      # Vistas HTML ligeras + YASGUI + ejemplos de cátedra
└── tests/
    ├── test_etl.py
    ├── test_shacl.py
    └── test_server.py
```

---

## 5. Estado del Proyecto

**Todas las fases (0–5) completadas.** El servicio se encuentra desplegado y operativo en producción en `https://sw.lifia.ar/memorias/`, con sincronización horaria automática condicionada por fingerprint de BD, auto-repoblado si Fuseki reinicia vacío, y publicación automatizada en Docker Hub validada con `pytest`, `pyshacl` y `scripts/smoke-test-fuseki.sh`.
