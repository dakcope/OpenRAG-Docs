from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    POSTGRES_HOST: str = "postgres"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "docsearch"
    POSTGRES_USER: str = "docsearch"
    POSTGRES_PASSWORD: str = "docsearch"
    DATABASE_URL: str | None = None
    OPENSEARCH_URL: str = "http://opensearch:9200"
    OPENSEARCH_USER: str | None = None
    OPENSEARCH_PASSWORD: str | None = None
    DOCS_ROOT: str = "/data/docs"
    PREVIEW_CACHE_DIR: str = "/data/previews"
    CONVERTER_URL: str = "http://converter:8080"

    LOG_LEVEL: str = "INFO"

    @property
    def database_url(self) -> str:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return (
            f"postgresql+psycopg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )


settings = Settings()
