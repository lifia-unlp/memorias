# Especificación de Mapeo: PostgreSQL (`schema.prisma`) → RDF / VIVO-ISF

Este documento define las reglas exactas de transformación que ejecutará el ETL de `memorias-sparql` para convertir las tablas públicas de [schema.prisma](../../memorias-web/prisma/schema.prisma) en el grafo RDF publicado en `https://sw.lifia.ar/memorias/`.

---

## 1. Convenciones Globales

### Prefijos
| Prefijo | Namespace |
|---|---|
| `mem:` | `https://sw.lifia.ar/memorias/ontology#` |
| `res:` | `https://sw.lifia.ar/memorias/resource/` |
| `vivo:` | `http://vivoweb.org/ontology/core#` |
| `foaf:` | `http://xmlns.com/foaf/0.1/` |
| `bibo:` | `http://purl.org/ontology/bibo/` |
| `dcterms:` | `http://purl.org/dc/terms/` |
| `skos:` | `http://www.w3.org/2004/02/skos/core#` |
| `owl:` | `http://www.w3.org/2002/07/owl#` |
| `rdfs:` | `http://www.w3.org/2000/01/rdf-schema#` |
| `xsd:` | `http://www.w3.org/2001/XMLSchema#` |

### Patrones de URIs (Cool URIs)
- **Entidades principales (UUID inmutable)**:
  - `Member`: `res:member/{id}`
  - `Publication`: `res:publication/{id}`
  - `Project`: `res:project/{id}`
  - `Thesis`: `res:thesis/{id}`
  - `Scholarship`: `res:scholarship/{id}`
- **Nodos auxiliares determinísticos (sin blank nodes)**:
  - Se usan URIs derivadas del UUID de la entidad padre para facilitar `DESCRIBE`, enlaces directos y debugging en clase:
    - Posiciones de un miembro: `res:position/{member_id}-{org_key}` (ej. `...-lifia`, `...-unlp`, `...-cic`, `...-conicet`)
    - Autorías (VIVO): `res:authorship/{publication_id}-{member_id}`
    - Intervalos de fechas: `res:interval/{entity_type}-{id}`
    - Conceptos / tags: `res:topic/{slugified_tag}` (`skos:Concept`)
    - Organizaciones canónicas: `res:organization/{key}` (`lifia`, `info-unlp`, `unlp`, `conicet`, `cic`, `agencia-idi`) y `res:organization/ext-{slugified_name}` para agencias financiadoras no mapeadas.
- **Vínculo a `memorias-web`**:
  - Cada entidad principal incluye `foaf:isPrimaryTopicOf <https://memorias.lifia.ar/{coleccion}/{slug}>`.

### Principio de Balance Teoría / Pragmatismo
- **Reificación VIVO**: se emiten `vivo:Authorship`, `vivo:Position` y `vivo:DateTimeInterval` para compatibilidad con el modelo VIVO-ISF.
- **Atajos directos**: en paralelo se emiten propiedades directas (`dcterms:creator`, `dcterms:contributor`, `mem:relatedProject`, `mem:relatedThesis`) para que tanto consumidores simples como alumnos en sus primeras clases de SPARQL puedan consultar sin múltiples *joins* de reificación.
- **Personas externas vs. miembros vinculados**: los nombres en texto libre (`authors`, `director`, `coDirector`, `otherAdvisors`, `student`) se preservan como literales (`mem:*Text`), mientras que las personas vinculadas en las tablas de relación M:N (`members`) se publican como enlaces hacia `res:member/{id}` sin asumir roles específicos en proyectos, tesis o becas (`dcterms:contributor`).

---

## 2. Tablas y Campos Excluidos (Privacidad y Seguridad)

### Tablas completamente excluidas del ETL
- `User`, `Account`, `Session`, `VerificationToken`
- `AuditLog`, `SystemSetting`, `SystemOption`
- `Report`, `FollowUpItem`, `FollowUpHistory`

### Campos excluidos en tablas públicas
- `Member.personalEmail`
- `Member.institutionalEmail`
- `Member.phone`
- `Member.notes`
- `*.featured`
- `*.followUpItemId`
- `*.createdAt`

---

## 3. Mapeo por Entidad

### 3.1 `Member` → `mem:ResearchMember`, `foaf:Person`
- **URI**: `res:member/{id}`
- **Tipos**: `mem:ResearchMember`, `foaf:Person`

| Campo `Member` | Propiedad RDF / Estructura | Tipo / Regla |
|---|---|---|
| `firstName`, `lastName` | `foaf:givenName`, `foaf:familyName`, `foaf:name`, `rdfs:label` | `foaf:name` y `rdfs:label` = `"{firstName} {lastName}"` |
| `slug` | `foaf:isPrimaryTopicOf` | `<https://memorias.lifia.ar/members/{slug}>` |
| `startDate`, `endDate` | `vivo:dateTimeInterval` → `res:interval/member-{id}` | `vivo:DateTimeInterval` con `vivo:start` / `vivo:end` (`xsd:date`) |
| `webPage` | `foaf:homepage` | IRI válido (`http://` o `https://`) |
| `avatarUrl` | `foaf:depiction` | IRI absoluto (si es relativo, prefijar `https://memorias.lifia.ar`) |
| `orcid` | `vivo:orcidId` y `owl:sameAs` | Normalizar a formato `0000-0000-0000-000X`; `vivo:orcidId` (literal) + `owl:sameAs <https://orcid.org/{orcid}>` |
| `dblpProfile` | `rdfs:seeAlso` | IRI válido |
| `googleResearchProfile` | `rdfs:seeAlso` | IRI válido |
| `researchGateProfile` | `rdfs:seeAlso` | IRI válido |
| `shortCvInSpanish` | `vivo:overview` | Literal `@es` |
| `shortCvInEnglish` | `vivo:overview` | Literal `@en` |
| `interestsInSpanish` | `vivo:researchOverview` | Literal `@es` |
| `interestsInEnglish` | `vivo:researchOverview` | Literal `@en` |
| `highestDegree` | `mem:highestDegree` | `xsd:string` |
| `coursesAtUNLP` | `mem:coursesAtUNLP` | `xsd:string` |
| `category` | `mem:incentivesCategory` | `xsd:string` |
| `sicadiCategory` | `mem:sicadiCategory` | `xsd:string` |
| `affiliations` | `mem:affiliationsText` | `xsd:string` |
| `positionAtLab` | `vivo:relatedBy` → `res:position/{id}-lifia` | `vivo:Position`, `rdfs:label`, `vivo:relates res:organization/lifia` |
| `positionAtUnlp` | `vivo:relatedBy` → `res:position/{id}-unlp` | `vivo:Position`, `rdfs:label`, `vivo:relates res:organization/unlp` |
| `positionAtCIC` | `vivo:relatedBy` → `res:position/{id}-cic` | `vivo:Position`, `rdfs:label`, `vivo:relates res:organization/cic` |
| `positionAtCONICET` | `vivo:relatedBy` → `res:position/{id}-conicet` | `vivo:Position`, `rdfs:label`, `vivo:relates res:organization/conicet` |
| `tags[]` | `vivo:hasResearchArea` → `res:topic/{slug}` | `skos:Concept` con `skos:prefLabel` |
| `updatedAt` | `dcterms:modified` | `xsd:dateTime` |

---

### 3.2 `Publication` → subclases de `bibo:Document`
- **URI**: `res:publication/{id}`
- **Mapeo de `type` (BibTeX) → Clase RDF**:
  - `article` → `bibo:AcademicArticle`
  - `inproceedings` / `conference` → `bibo:ConferencePaper`
  - `proceedings` → `bibo:Proceedings`
  - `book` → `bibo:Book`
  - `inbook` / `incollection` → `bibo:BookSection`
  - `phdthesis` / `mastersthesis` → `bibo:Thesis`
  - `techreport` → `bibo:Report`
  - Otros (`misc`, `unpublished`, etc.) → `bibo:Document`

| Campo `Publication` / `bibtexData` | Propiedad RDF / Estructura | Tipo / Regla |
|---|---|---|
| `title` | `dcterms:title`, `rdfs:label` | `xsd:string` |
| `slug` | `foaf:isPrimaryTopicOf` | `<https://memorias.lifia.ar/publications/{slug}>` |
| `type` | `mem:bibtexType` | `xsd:string` |
| `year` | `dcterms:issued` | `xsd:gYear` (ej. `"2025"^^xsd:gYear`) |
| `authors` | `mem:authorListText` | `xsd:string` |
| `ranking` | `mem:ranking` | `xsd:string` |
| `selfArchivingUrl` | `mem:selfArchivingUrl` | IRI válido (subpropiedad de `rdfs:seeAlso`) |
| `tags[]` | `dcterms:subject` → `res:topic/{slug}` | `skos:Concept` |
| `updatedAt` | `dcterms:modified` | `xsd:dateTime` |
| `bibtexData.doi` | `bibo:doi` y `owl:sameAs` | Normalizar quitando prefijo `https://doi.org/`; emitir `bibo:doi` (literal) + `owl:sameAs <https://doi.org/{doi}>` |
| `bibtexData.url` | `rdfs:seeAlso` | IRI válido |
| `bibtexData.journal` / `booktitle` | `dcterms:isPartOf` | `xsd:string` |
| `bibtexData.volume` | `bibo:volume` | `xsd:string` |
| `bibtexData.number` | `bibo:issue` | `xsd:string` |
| `bibtexData.pages` | `bibo:pages` | `xsd:string` |
| `bibtexData.publisher` | `dcterms:publisher` | `xsd:string` |
| `bibtexData.abstract` | `dcterms:abstract` | `xsd:string` |
| `bibtexData.isbn` | `bibo:isbn` | `xsd:string` (si existe) |
| `bibtexData.issn` | `bibo:issn` | `xsd:string` (si existe) |
| `bibtexData.edition` | `bibo:edition` | `xsd:string` (si existe) |
| `bibtexData.chapter` | `bibo:chapter` | `xsd:string` (si existe) |
| `bibtexData.editor` | `mem:editorText` | `xsd:string` (si existe) |
| `bibtexData.series` | `mem:series` | `xsd:string` (si existe) |
| Relación `members` | `dcterms:creator` + `vivo:relatedBy` (`vivo:Authorship`) | `res:authorship/{pub_id}-{mem_id}` con `vivo:relates res:member/{mem_id}` y `vivo:relates res:publication/{pub_id}` |
| Relación `projects` | `mem:relatedProject` | `res:project/{proj_id}` |
| Relación `theses` | `mem:relatedThesis` | `res:thesis/{thesis_id}` |

---

### 3.3 `Project` → `vivo:Project` (y `vivo:Grant` si tiene `fundingAgency`)
- **URI**: `res:project/{id}`

| Campo `Project` | Propiedad RDF / Estructura | Tipo / Regla |
|---|---|---|
| `title` | `dcterms:title`, `rdfs:label` | `xsd:string` |
| `slug` | `foaf:isPrimaryTopicOf` | `<https://memorias.lifia.ar/projects/{slug}>` |
| `code` | `mem:projectCode` | `xsd:string` (subpropiedad de `dcterms:identifier`) |
| `startDate`, `endDate` | `vivo:dateTimeInterval` → `res:interval/project-{id}` | `vivo:DateTimeInterval` (`xsd:date`) |
| `summary` | `dcterms:abstract` | `xsd:string` |
| `website` | `foaf:homepage` | IRI válido |
| `responsibleGroup` | `mem:responsibleGroup` | `xsd:string` |
| `amount` | `mem:fundingAmount` | `xsd:string` |
| `director` | `mem:directorText` | `xsd:string` |
| `coDirector` | `mem:coDirectorText` | `xsd:string` |
| `fundingAgency` | `vivo:assignedBy` | Matchea contra `external-orgs.ttl` (UNLP, CONICET, CIC, Agencia I+D+i/ANPCyT); si no matchea, crea `res:organization/ext-{slug}` (`vivo:FundingOrganization`) |
| `tags[]` | `dcterms:subject` → `res:topic/{slug}` | `skos:Concept` |
| `updatedAt` | `dcterms:modified` | `xsd:dateTime` |
| Relación `members` | `dcterms:contributor` | `res:member/{mem_id}` |

---

### 3.4 `Thesis` → `bibo:Thesis`
- **URI**: `res:thesis/{id}`

| Campo `Thesis` | Propiedad RDF / Estructura | Tipo / Regla |
|---|---|---|
| `title` | `dcterms:title`, `rdfs:label` | `xsd:string` |
| `slug` | `foaf:isPrimaryTopicOf` | `<https://memorias.lifia.ar/theses/{slug}>` |
| `career` | `mem:academicCareer` | `xsd:string` |
| `level` | `mem:thesisLevel` | `xsd:string` |
| `student` | `mem:studentText` | `xsd:string` |
| `director` | `mem:directorText` | `xsd:string` |
| `coDirector` | `mem:coDirectorText` | `xsd:string` |
| `otherAdvisors` | `mem:otherAdvisorsText` | `xsd:string` |
| `startDate`, `endDate` | `vivo:dateTimeInterval` → `res:interval/thesis-{id}` | `vivo:DateTimeInterval` (`xsd:date`) |
| `summary` | `dcterms:abstract` | `xsd:string` |
| `reportUrl` | `mem:selfArchivingUrl` | IRI válido |
| `website` | `foaf:homepage` | IRI válido |
| `progress` | `mem:progressPercentage` | `xsd:integer` (0–100) |
| `keywords` | `dcterms:subject` | Separar por coma/punto y coma → `res:topic/{slug}` (`skos:Concept`) |
| `tags[]` | `dcterms:subject` | `res:topic/{slug}` (`skos:Concept`) |
| `updatedAt` | `dcterms:modified` | `xsd:dateTime` |
| Relación `members` | `dcterms:contributor` | `res:member/{mem_id}` |
| Relación `projects` | `mem:relatedProject` | `res:project/{proj_id}` |

---

### 3.5 `Scholarship` → `mem:Scholarship` (`rdfs:subClassOf vivo:Grant`)
- **URI**: `res:scholarship/{id}`

| Campo `Scholarship` | Propiedad RDF / Estructura | Tipo / Regla |
|---|---|---|
| `title` | `dcterms:title`, `rdfs:label` | `xsd:string` |
| `slug` | `foaf:isPrimaryTopicOf` | `<https://memorias.lifia.ar/scholarships/{slug}>` |
| `type` | `mem:scholarshipType` | `xsd:string` |
| `student` | `mem:studentText` | `xsd:string` |
| `director` | `mem:directorText` | `xsd:string` |
| `coDirector` | `mem:coDirectorText` | `xsd:string` |
| `fundingAgency` | `vivo:assignedBy` | Matchea contra `external-orgs.ttl` o `res:organization/ext-{slug}` |
| `startDate`, `endDate` | `vivo:dateTimeInterval` → `res:interval/scholarship-{id}` | `vivo:DateTimeInterval` (`xsd:date`) |
| `summary` | `dcterms:abstract` | `xsd:string` |
| `tags[]` | `dcterms:subject` → `res:topic/{slug}` | `skos:Concept` |
| `updatedAt` | `dcterms:modified` | `xsd:dateTime` |
| Relación `members` | `dcterms:contributor` | `res:member/{mem_id}` |
| Relación `projects` | `mem:relatedProject` | `res:project/{proj_id}` |
| Relación `theses` | `mem:relatedThesis` | `res:thesis/{thesis_id}` |

---

## 4. Organización de Named Graphs en Fuseki

| Named Graph | Contenido | Frecuencia de carga |
|---|---|---|
| `https://sw.lifia.ar/memorias/graph/ontology` | `ontology/memorias.ttl` + `ontology/external-orgs.ttl` | Al iniciar / despliegue |
| `https://sw.lifia.ar/memorias/graph/data` | Instancias generadas por el ETL desde PostgreSQL | Reemplazo atómico cada 1 hora + manual |
| `https://sw.lifia.ar/memorias/graph/void` | Metadata VoID del dataset (conteos y timestamp de última sincronización) | Reemplazo atómico al finalizar cada ETL |

| Grafo por defecto (`?default`) | Unión materializada (`ontology` + `data` + `void`) | Reemplazo atómico en cada ETL |

Fuseki corre en memoria (`ja:MemoryDataset`) envuelto por `ja:DatasetRDFS` (`ontology/memorias.ttl`). Al publicar tanto los 3 *named graphs* como su unión en el grafo por defecto (`?default`), las consultas estándar sin `GRAPH` y las consultas didácticas con `GRAPH <...>` cuentan ambas con inferencia RDFS en vivo.
