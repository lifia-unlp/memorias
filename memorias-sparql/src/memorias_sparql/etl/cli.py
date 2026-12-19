"""Command-line interface for manual ETL execution and RDF export."""

import argparse
import json
import logging
import sys
import time
from pathlib import Path

from memorias_sparql.config import Settings
from memorias_sparql.etl.db import compute_db_fingerprint, extract_from_postgres
from memorias_sparql.etl.loader import (
    is_fuseki_empty,
    load_ontology_graph,
    put_named_graph,
    sync_all,
)
from memorias_sparql.etl.mapper import MemoriasRdfMapper
from memorias_sparql.etl.void import build_void_graph

logger = logging.getLogger(__name__)


def run_watch_loop(settings: Settings, *, max_cycles: int | None = None) -> None:
    """Run sync_all periodically, skipping unchanged DB unless Fuseki restarted empty."""
    cycle = 0
    last_fingerprint: str | None = None
    while max_cycles is None or cycle < max_cycles:
        cycle += 1
        try:
            fingerprint = compute_db_fingerprint(settings.database_url)
            fuseki_empty = is_fuseki_empty(settings.fuseki_query_url)
            if (
                not fuseki_empty
                and last_fingerprint is not None
                and fingerprint == last_fingerprint
            ):
                logger.info(
                    "ETL sync #%d skipped: no database changes detected (fingerprint=%s)",
                    cycle,
                    fingerprint[:12],
                )
            else:
                reason = "fuseki empty" if fuseki_empty else "changes detected"
                stats = sync_all(settings)
                last_fingerprint = fingerprint
                logger.info(
                    "ETL sync #%d succeeded (%s, fingerprint=%s): %s",
                    cycle,
                    reason,
                    fingerprint[:12],
                    json.dumps(stats),
                )
        except Exception:
            logger.exception("ETL sync #%d failed; will retry on next interval", cycle)
        if max_cycles is not None and cycle >= max_cycles:
            break
        time.sleep(settings.sync_interval_seconds)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="memorias-etl",
        description="Memorias PostgreSQL -> RDF (VIVO-ISF) -> Fuseki ETL CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("sync", help="Extract from PostgreSQL and atomically update Fuseki named graphs")
    sub.add_parser(
        "watch",
        help="Run periodic ETL synchronization every SYNC_INTERVAL_SECONDS (default 1 hour)",
    )
    sub.add_parser("load-ontology", help="Upload only ontology/memorias.ttl and external-orgs.ttl")

    export_cmd = sub.add_parser("export", help="Export RDF graph to a local Turtle file")
    export_cmd.add_argument(
        "--output",
        type=Path,
        default=Path("output/memorias-data.ttl"),
        help="Destination .ttl file path",
    )
    export_cmd.add_argument(
        "--include-ontology",
        action="store_true",
        help="Also merge ontology/memorias.ttl and external-orgs.ttl into the exported file",
    )

    args = parser.parse_args(argv)
    settings = Settings()

    if args.command == "sync":
        stats = sync_all(settings)
        print(json.dumps(stats, indent=2))
        return 0

    if args.command == "watch":
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        )
        run_watch_loop(settings)
        return 0

    if args.command == "load-ontology":
        ont = load_ontology_graph(settings.ontology_dir)
        auth = (
            (settings.fuseki_admin_user, settings.fuseki_admin_password)
            if settings.fuseki_admin_user and settings.fuseki_admin_password
            else None
        )
        put_named_graph(settings.fuseki_gsp_url, settings.ontology_graph_uri, ont, auth=auth)
        print(json.dumps({"ontology_triples": len(ont)}, indent=2))
        return 0

    if args.command == "export":
        dataset = extract_from_postgres(settings.database_url)
        mapper = MemoriasRdfMapper(
            base_uri=settings.normalized_base_uri,
            portal_base_url=settings.normalized_portal_base_url,
        )
        data_graph = mapper.build_graph(dataset)
        void_graph = build_void_graph(dataset, data_graph, base_uri=settings.normalized_base_uri)
        if args.include_ontology:
            data_graph += load_ontology_graph(settings.ontology_dir)
        data_graph += void_graph
        args.output.parent.mkdir(parents=True, exist_ok=True)
        data_graph.serialize(destination=args.output, format="turtle")
        print(f"Exported {len(data_graph)} triples to {args.output}")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
