"""Application configuration loaded from environment variables."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_ontology_dir() -> Path:
    # memorias-sparql/src/memorias_sparql/config.py -> memorias-sparql/ontology
    return Path(__file__).resolve().parents[2] / "ontology"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql://postgres:postgres@localhost:5432/memorias"
    fuseki_url: str = "http://localhost:3030"
    fuseki_dataset: str = "memorias"
    fuseki_admin_user: str = ""
    fuseki_admin_password: str = ""

    base_uri: str = "https://sw.lifia.ar/memorias/"
    portal_base_url: str = "https://memorias.lifia.ar"

    sync_interval_seconds: int = 3600
    ontology_dir: Path = _default_ontology_dir()

    @property
    def normalized_base_uri(self) -> str:
        return self.base_uri.rstrip("/") + "/"

    @property
    def normalized_portal_base_url(self) -> str:
        return self.portal_base_url.rstrip("/")

    @property
    def ontology_graph_uri(self) -> str:
        return f"{self.normalized_base_uri}graph/ontology"

    @property
    def data_graph_uri(self) -> str:
        return f"{self.normalized_base_uri}graph/data"

    @property
    def void_graph_uri(self) -> str:
        return f"{self.normalized_base_uri}graph/void"

    @property
    def fuseki_gsp_url(self) -> str:
        """Fuseki Graph Store Protocol endpoint for atomic named graph updates."""
        return f"{self.fuseki_url.rstrip('/')}/{self.fuseki_dataset}/data"

    @property
    def fuseki_query_url(self) -> str:
        """Fuseki SPARQL query endpoint."""
        return f"{self.fuseki_url.rstrip('/')}/{self.fuseki_dataset}/query"
