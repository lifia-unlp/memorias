FROM eclipse-temurin:21-jre-alpine

ARG JENA_VERSION=6.4.0

RUN apk add --no-cache curl tar bash \
    && mkdir -p /opt/fuseki /fuseki/databases/memorias /fuseki/configuration /fuseki/ontology \
    && curl -fsSL "https://archive.apache.org/dist/jena/binaries/apache-jena-fuseki-${JENA_VERSION}.tar.gz" \
       | tar -xz --strip-components=1 -C /opt/fuseki \
    && apk del curl

COPY fuseki/config.ttl /fuseki/configuration/memorias.ttl
COPY ontology/memorias.ttl /fuseki/ontology/memorias.ttl

ENV FUSEKI_HOME=/opt/fuseki
ENV FUSEKI_BASE=/fuseki
ENV JAVA_OPTIONS="-Xmx512m -Xms128m"

EXPOSE 3030

CMD ["/opt/fuseki/fuseki-server", "--config=/fuseki/configuration/memorias.ttl"]
