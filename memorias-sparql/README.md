# Memorias SPARQL & Linked Open Data

Publicación de los datos científicos públicos de **Memorias (LIFIA — UNLP)** como **Linked Open Data (LOD)** sobre **Apache Jena Fuseki 6.4.0** (con razonador RDFS), gateway HTTP de solo lectura con **content negotiation** (`303 See Other`) y UI ligera con **YASGUI** y consultas graduadas para la asignatura de Web Semántica.

## Endpoints principales (bajo `https://sw.lifia.ar/memorias/`)

- `GET /memorias/` — UI ligera con YASGUI, catálogo de consultas de la cátedra, prefijos y ejemplos `curl`.
- `GET|POST /memorias/sparql` — Endpoint SPARQL 1.1 **estrictamente solo lectura** con CORS habilitado.
- `GET /memorias/resource/{tipo}/{uuid}` — Dereferenciación *Cool URIs* (`303 See Other` según `Accept`).
- `GET /memorias/data/{tipo}/{uuid}` — Serialización RDF (`text/turtle`, `application/ld+json`, `application/rdf+xml`, `application/n-triples`).
- `GET /memorias/page/{tipo}/{uuid}` — Vista HTML navegable del recurso + enlace `foaf:isPrimaryTopicOf` hacia `memorias-web`.
- `GET /memorias/ontology` — Vocabulario local `mem:` (`ontology/memorias.ttl`) con content negotiation.
- `GET /memorias/void` — Descriptor VoID del dataset con estadísticas actualizadas.
- `GET /memorias/health` — Health check del servicio.

## Desarrollo local

Requisitos: Python 3.12+ y `uv`.

```bash
cd memorias-sparql
cp .env.example .env
uv sync

# Ejecutar tests unitarios, integración HTTP y validación SHACL
uv run pytest -v

# Linter
uv run ruff check src tests

# Smoke test real de Fuseki 6.4.0 + inferencia RDFS (requiere Docker local)
bash scripts/smoke-test-fuseki.sh

# Levantar el servidor FastAPI en modo desarrollo
uv run uvicorn memorias_sparql.server.app:app --reload --port 8001

# Exportar grafo RDF a un archivo Turtle local (requiere DATABASE_URL apuntando a PostgreSQL)
uv run memorias-etl export --include-ontology --output output/memorias.ttl
```

## Despliegue en producción (Docker Hub + Docker Compose + NPM)

El flujo es idéntico al de `memorias-web` y `memorias-copilot`: las imágenes se publican en Docker Hub con GitHub Actions y en la VM solo se necesitan `docker-compose.yml` y `.env`.

### 1. Publicar las imágenes en Docker Hub
Ejecutar manualmente en GitHub Actions el workflow **Publish SPARQL to Docker Hub** (`.github/workflows/publish-sparql-docker.yml`). Primero ejecuta el job `smoke-test` (`pytest`, `ruff` y `scripts/smoke-test-fuseki.sh`) y, si pasa, construye y sube (`linux/amd64`):
- `cientopolis/memorias-sparql:latest`
- `cientopolis/memorias-fuseki:latest`

### 2. (Recomendado) Crear el usuario PostgreSQL de solo lectura
Editá la contraseña en `scripts/create-readonly-user.sql` y ejecutalo sobre la base `new_memorias` en el contenedor `postgres-db`:

```bash
docker exec -i postgres-db psql -U postgres -d new_memorias < create-readonly-user.sql
```

Este rol (`memorias_ro`) tiene permisos únicamente de `SELECT` sobre las 5 tablas públicas, las 9 tablas M:N de Prisma y **a nivel de columna** sobre `"Member"` (excluyendo `personalEmail`, `institutionalEmail`, `phone` y `notes`). *(También funciona si en `.env` usás el mismo `DATABASE_URL` de Prisma, ya que el ETL ejecuta `SET TRANSACTION READ ONLY` e ignora automáticamente `?schema=public`.)*

### 3. Configurar `.env` y levantar los contenedores en la VM
En la VM solo copiás `docker-compose.yml` y creás `.env` a partir de `.env.example`:

```bash
docker compose pull
docker compose up -d
```

Se levantan 3 servicios aislados por red:
- `memorias-fuseki` (red `sparql-internal`, sin puertos expuestos ni volumen en disco): Apache Jena Fuseki `6.4.0` con `ja:MemoryDataset` (en memoria, sin crecimiento ni compactación en disco) + razonador `ja:DatasetRDFS` sobre `ontology/memorias.ttl`.
- `memorias-sparql` (redes `proxy-network` + `sparql-internal`, puerto interno `8001`): gateway FastAPI de solo lectura + content negotiation + UI. Sin acceso a PostgreSQL.
- `memorias-sparql-sync` (redes `db-network` + `sparql-internal`): ejecuta `memorias-etl watch` al arrancar y luego cada `SYNC_INTERVAL_SECONDS` (por defecto `3600` = 1 hora). Compara un fingerprint SHA-256 de las tablas públicas para omitir subidas si no hubo cambios, y repuebla automáticamente si `memorias-fuseki` reinicia vacío.

### 3. Sincronización manual
Para forzar una actualización inmediata del grafo sin esperar al ciclo horario:

```bash
docker compose exec memorias-sparql-sync memorias-etl sync
```

### 4. Configurar la Custom Location en Nginx Proxy Manager (NPM)
En el Proxy Host existente de **`sw.lifia.ar`** (sin editar archivos de configuración):
1. Ir a la pestaña **Custom Locations** → **Add location**.
2. Configurar:
   - **Location**: `/memorias`
   - **Scheme**: `http`
   - **Forward Hostname / IP**: `memorias-sparql` (o la IP interna si corresponde)
   - **Forward Port**: `8001`
3. Verificar que **Cache Assets** siga desactivado en el Proxy Host (para no interferir con `Vary: Accept`).
4. Guardar.

### 5. Verificación rápida post-despliegue
```bash
curl -i https://sw.lifia.ar/memorias/health
curl -i -H "Accept: text/turtle" https://sw.lifia.ar/memorias/resource/organization/unlp
curl -L -H "Accept: application/ld+json" https://sw.lifia.ar/memorias/ontology
```

## Documentación adicional
- [PLAN.md](PLAN.md) — Plan de trabajo y decisiones arquitectónicas.
- [docs/mapping.md](docs/mapping.md) — Matriz completa de mapeo `schema.prisma` → RDF/VIVO.
- [ontology/memorias.ttl](ontology/memorias.ttl) — Vocabulario local `mem:`.
- [ontology/external-orgs.ttl](ontology/external-orgs.ttl) — Organizaciones canónicas (ROR / Wikidata).
- [ontology/shapes.ttl](ontology/shapes.ttl) — Shapes de validación SHACL.
