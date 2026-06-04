from functools import lru_cache
from pathlib import Path

from pydantic import AnyUrl, BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class RecoveryDefaults(BaseModel):
    """Valores padrão para criação de jobs de recuperação de lote.

    Sobrescrevíveis via GEORREF_RECOVERY_* no ambiente.
    """

    mode: str = "bootstrap_intralote"
    max_attempts_per_image: int = Field(default=72, ge=1)
    max_classical_attempts_per_image: int = Field(default=64, ge=1)
    mosaic_retry_radii: list[int] = Field(default_factory=lambda: [0, 1, 2])
    preprocess_modes: list[str] = Field(default_factory=lambda: ["gray"])
    diagnostic_artifacts: bool = True
    recovery_strategy: str = "failed_images_with_success_patch_priors"
    min_candidates: int = Field(default=8, ge=1, description="Mínimo de candidates no recovery.")


class Settings(BaseSettings):
    """Configuração central da aplicação baseada em variáveis de ambiente."""

    model_config = SettingsConfigDict(env_prefix="GEORREF_", env_file=".env", extra="ignore")

    env: str = Field(default="local", description="Ambiente lógico da aplicação")
    api_host: str = Field(default="0.0.0.0", description="Host de bind da API")
    api_port: int = Field(default=8000, ge=1, le=65535, description="Porta HTTP da API")
    workdir: Path = Field(default=Path("workdir"), description="Diretório de trabalho por job")
    upload_dir: Path = Field(default=Path("uploads"), description="Diretório de uploads")
    artifact_dir: Path = Field(default=Path("artifacts"), description="Diretório de artefatos")
    database_url: AnyUrl | str = Field(
        default="postgresql://georref:georref@localhost:5432/georref",
        description="URL do PostgreSQL/PostGIS",
    )
    redis_url: AnyUrl | str = Field(
        default="redis://localhost:6379/0",
        description="URL do Redis",
    )
    job_repository_backend: str = Field(
        default="json",
        description="Backend de persistência de jobs: json ou postgres",
    )
    celery_task_always_eager: bool = Field(
        default=False,
        description="Executa tasks Celery no processo atual; útil em testes/smoke",
    )
    max_upload_size_mb: int = Field(
        default=100, ge=1, description="Tamanho máximo de upload por arquivo em MB"
    )
    rate_limit_requests: int = Field(
        default=60, ge=1, description="Máximo de requisições por janela por usuário/IP"
    )
    rate_limit_window_seconds: int = Field(
        default=60, ge=1, description="Janela de rate limiting em segundos"
    )
    artifact_retention_days: int = Field(
        default=30, ge=1, description="Retenção padrão de artefatos em dias"
    )
    antivirus_enabled: bool = Field(
        default=False, description="Habilita hook opcional de antivírus para uploads"
    )
    backup_dir: Path = Field(
        default=Path("backups"), description="Diretório local para backups operacionais"
    )
    mbtiles_dir: Path = Field(
        default=Path("mbtiles"), description="Diretório local para caches MBTiles persistentes"
    )
    ai_enabled: bool = Field(default=False, description="Habilita matchers IA opcionais")
    ai_device: str = Field(
        default="cpu", description="Dispositivo padrão para IA: cpu, cuda, cuda:0, mps"
    )
    ai_model_dir: Path = Field(default=Path("models"), description="Diretório local de modelos IA")
    ai_matchers: str = Field(
        default="lightglue,efficientloftr,matchanything",
        description="Matchers IA habilitados no registro",
    )
    lightglue_model_path: Path | None = Field(
        default=None, description="Caminho do modelo LightGlue"
    )
    efficientloftr_model_path: Path | None = Field(
        default=None, description="Caminho do modelo EfficientLoFTR"
    )
    matchanything_model_id: str = Field(
        default="zju-community/matchanything_eloftr",
        description="Identificador do modelo MatchAnything/HuggingFace",
    )
    production_hardening_enabled: bool = Field(
        default=True,
        description="Ativa separação produção/demo e bloqueios contra artefatos sintéticos.",
    )
    allow_synthetic_demo: bool = Field(
        default=False,
        description="Permite caminhos sintéticos/fixtures somente em demo/testes explícitos.",
    )
    enable_demo_indexes: bool = Field(
        default=False,
        description="Permite criação de índices fixture/demo pela API.",
    )
    allow_aoi_fallback: bool = Field(
        default=False,
        description="Permite fallback de AOI sintética na UI/headless; deixe falso em produção.",
    )
    recovery_defaults: RecoveryDefaults = Field(
        default_factory=RecoveryDefaults,
        description="Configurações padrão para jobs de recuperação de lote.",
    )

    @property
    def job_repository_dir(self) -> Path:
        return self.workdir / "jobs"

    @property
    def required_directories(self) -> tuple[Path, ...]:
        return (
            self.workdir,
            self.upload_dir,
            self.artifact_dir,
            self.backup_dir,
            self.mbtiles_dir,
            self.ai_model_dir,
        )

    def ensure_directories(self) -> None:
        for directory in self.required_directories:
            directory.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
