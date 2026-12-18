#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
IMAGE_TAG="${FUSEKI_SMOKE_IMAGE:-memorias-fuseki:smoke}"
CONTAINER_NAME="${FUSEKI_SMOKE_CONTAINER:-fuseki-smoke}"
HOST_PORT="${FUSEKI_SMOKE_PORT:-13030}"
BASE_URL="http://127.0.0.1:${HOST_PORT}"

cleanup() {
  local status=$?
  if [ "$status" -ne 0 ]; then
    echo "--- Fuseki container logs ---"
    docker logs "${CONTAINER_NAME}" || true
  fi
  docker rm -f "${CONTAINER_NAME}" >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "Building ${IMAGE_TAG}..."
docker build -f "${APP_DIR}/fuseki/Dockerfile" -t "${IMAGE_TAG}" "${APP_DIR}"

docker rm -f "${CONTAINER_NAME}" >/dev/null 2>&1 || true
docker run -d --name "${CONTAINER_NAME}" -p "${HOST_PORT}:3030" "${IMAGE_TAG}" >/dev/null

echo "Waiting for Fuseki /$/ping on ${BASE_URL}..."
for i in $(seq 1 30); do
  if curl -fsS "${BASE_URL}/\$/ping" >/dev/null 2>&1; then
    echo "Fuseki ping OK"
    break
  fi
  if [ "$i" -eq 30 ]; then
    echo "ERROR: Fuseki failed to become ready within 30s"
    exit 1
  fi
  sleep 1
done

TRIPLE='<https://sw.lifia.ar/memorias/resource/publication/smoke> a <http://purl.org/ontology/bibo/AcademicArticle> .'

curl -fsS -X PUT \
  -H "Content-Type: text/turtle" \
  --data "${TRIPLE}" \
  "${BASE_URL}/memorias/data?graph=https://sw.lifia.ar/memorias/graph/data" >/dev/null

curl -fsS -X PUT \
  -H "Content-Type: text/turtle" \
  --data "${TRIPLE}" \
  "${BASE_URL}/memorias/data?default" >/dev/null

RESP_DEF=$(curl -fsS -X POST \
  -H "Content-Type: application/sparql-query" \
  -H "Accept: application/sparql-results+json" \
  --data 'ASK { <https://sw.lifia.ar/memorias/resource/publication/smoke> a <http://purl.org/ontology/bibo/Document> }' \
  "${BASE_URL}/memorias/query")
echo "Default graph RDFS inference: ${RESP_DEF}"
echo "${RESP_DEF}" | grep -q '"boolean" *: *true'

RESP_NAMED=$(curl -fsS -X POST \
  -H "Content-Type: application/sparql-query" \
  -H "Accept: application/sparql-results+json" \
  --data 'ASK { GRAPH <https://sw.lifia.ar/memorias/graph/data> { <https://sw.lifia.ar/memorias/resource/publication/smoke> a <http://purl.org/ontology/bibo/Document> } }' \
  "${BASE_URL}/memorias/query")
echo "Named graph RDFS inference: ${RESP_NAMED}"
echo "${RESP_NAMED}" | grep -q '"boolean" *: *true'

echo "Fuseki 6.4.0 smoke test passed."
