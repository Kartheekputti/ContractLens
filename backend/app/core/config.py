"""Application configuration loaded from environment variables."""

from functools import lru_cache
import json
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"

if ENV_FILE.exists():
    load_dotenv(dotenv_path=ENV_FILE, override=False)


class RiskWeightsConfig(BaseModel):
    """Configurable deterministic risk weights (0-100) for detected API changes."""

    removed_endpoint: int = Field(default=100, ge=0, le=100)
    removed_http_operation: int = Field(default=95, ge=0, le=100)
    incompatible_response_type: int = Field(default=90, ge=0, le=100)
    removed_response_property: int = Field(default=85, ge=0, le=100)
    removed_response_status: int = Field(default=85, ge=0, le=100)
    newly_required_request_parameter: int = Field(default=80, ge=0, le=100)
    newly_required_request_body_property: int = Field(default=80, ge=0, le=100)
    newly_required_request_body: int = Field(default=80, ge=0, le=100)
    incompatible_request_parameter_type: int = Field(default=80, ge=0, le=100)
    incompatible_request_body_property_type: int = Field(default=80, ge=0, le=100)
    removed_request_parameter: int = Field(default=75, ge=0, le=100)
    removed_request_body: int = Field(default=75, ge=0, le=100)
    removed_request_body_property: int = Field(default=70, ge=0, le=100)
    response_property_made_optional: int = Field(default=65, ge=0, le=100)
    path_parameter_renamed: int = Field(default=50, ge=0, le=100)
    schema_removed: int = Field(default=50, ge=0, le=100)
    unknown_change: int = Field(default=45, ge=0, le=100)
    schema_modified: int = Field(default=40, ge=0, le=100)
    added_required_response_property: int = Field(default=15, ge=0, le=100)
    added_optional_response_property: int = Field(default=10, ge=0, le=100)
    added_response_status: int = Field(default=10, ge=0, le=100)
    added_optional_request_property: int = Field(default=10, ge=0, le=100)
    added_optional_request_parameter: int = Field(default=10, ge=0, le=100)
    relaxed_request_requirement: int = Field(default=10, ge=0, le=100)
    added_http_operation: int = Field(default=5, ge=0, le=100)
    added_endpoint: int = Field(default=5, ge=0, le=100)
    added_schema: int = Field(default=5, ge=0, le=100)
    added_security_requirement: int = Field(default=90, ge=0, le=100)
    removed_security_requirement: int = Field(default=50, ge=0, le=100)
    changed_security_scheme: int = Field(default=85, ge=0, le=100)
    removed_security_scheme: int = Field(default=60, ge=0, le=100)
    added_security_scheme: int = Field(default=5, ge=0, le=100)

    # Configurable comparison aggregation coefficients
    per_extra_breaking_bonus: int = Field(default=3, ge=0, le=20)
    max_extra_breaking_bonus: int = Field(default=12, ge=0, le=30)
    per_review_required_bonus: int = Field(default=2, ge=0, le=10)
    max_review_required_bonus: int = Field(default=8, ge=0, le=20)
    per_non_breaking_bonus: float = Field(default=0.5, ge=0.0, le=5.0)
    max_non_breaking_bonus: int = Field(default=3, ge=0, le=10)


class Settings(BaseSettings):
    """Runtime settings for the ContractLens FastAPI application."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "ContractLens"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"

    database_url: Optional[str] = None
    test_database_url: Optional[str] = None
    cors_origins: str = "http://localhost:3000,http://localhost:5173"
    max_upload_size_bytes: int = Field(default=5 * 1024 * 1024, gt=0)

    # Configurable risk weights via environment variables
    risk_weight_removed_endpoint: int = Field(default=100, ge=0, le=100)
    risk_weight_removed_http_operation: int = Field(default=95, ge=0, le=100)
    risk_weight_incompatible_response_type: int = Field(default=90, ge=0, le=100)
    risk_weight_removed_response_property: int = Field(default=85, ge=0, le=100)
    risk_weight_removed_response_status: int = Field(default=85, ge=0, le=100)
    risk_weight_newly_required_request_parameter: int = Field(default=80, ge=0, le=100)
    risk_weight_newly_required_request_body_property: int = Field(default=80, ge=0, le=100)
    risk_weight_newly_required_request_body: int = Field(default=80, ge=0, le=100)
    risk_weight_incompatible_request_parameter_type: int = Field(default=80, ge=0, le=100)
    risk_weight_incompatible_request_body_property_type: int = Field(default=80, ge=0, le=100)
    risk_weight_removed_request_parameter: int = Field(default=75, ge=0, le=100)
    risk_weight_removed_request_body: int = Field(default=75, ge=0, le=100)
    risk_weight_removed_request_body_property: int = Field(default=70, ge=0, le=100)
    risk_weight_response_property_made_optional: int = Field(default=65, ge=0, le=100)
    risk_weight_path_parameter_renamed: int = Field(default=50, ge=0, le=100)
    risk_weight_schema_removed: int = Field(default=50, ge=0, le=100)
    risk_weight_unknown_change: int = Field(default=45, ge=0, le=100)
    risk_weight_schema_modified: int = Field(default=40, ge=0, le=100)
    risk_weight_added_required_response_property: int = Field(default=15, ge=0, le=100)
    risk_weight_added_optional_response_property: int = Field(default=10, ge=0, le=100)
    risk_weight_added_response_status: int = Field(default=10, ge=0, le=100)
    risk_weight_added_optional_request_property: int = Field(default=10, ge=0, le=100)
    risk_weight_added_optional_request_parameter: int = Field(default=10, ge=0, le=100)
    risk_weight_relaxed_request_requirement: int = Field(default=10, ge=0, le=100)
    risk_weight_added_http_operation: int = Field(default=5, ge=0, le=100)
    risk_weight_added_endpoint: int = Field(default=5, ge=0, le=100)
    risk_weight_added_schema: int = Field(default=5, ge=0, le=100)
    risk_weight_added_security_requirement: int = Field(default=90, ge=0, le=100)
    risk_weight_removed_security_requirement: int = Field(default=50, ge=0, le=100)
    risk_weight_changed_security_scheme: int = Field(default=85, ge=0, le=100)
    risk_weight_removed_security_scheme: int = Field(default=60, ge=0, le=100)
    risk_weight_added_security_scheme: int = Field(default=5, ge=0, le=100)

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse configured CORS origins from comma-separated string or JSON list."""
        raw = self.cors_origins.strip()
        if not raw:
            return []
        if raw.startswith("["):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed if str(item).strip()]
            except json.JSONDecodeError:
                pass
        return [origin.strip() for origin in raw.split(",") if origin.strip()]

    @property
    def risk_weights(self) -> RiskWeightsConfig:
        """Build RiskWeightsConfig from environment-backed settings."""
        return RiskWeightsConfig(
            removed_endpoint=self.risk_weight_removed_endpoint,
            removed_http_operation=self.risk_weight_removed_http_operation,
            incompatible_response_type=self.risk_weight_incompatible_response_type,
            removed_response_property=self.risk_weight_removed_response_property,
            removed_response_status=self.risk_weight_removed_response_status,
            newly_required_request_parameter=self.risk_weight_newly_required_request_parameter,
            newly_required_request_body_property=self.risk_weight_newly_required_request_body_property,
            newly_required_request_body=self.risk_weight_newly_required_request_body,
            incompatible_request_parameter_type=self.risk_weight_incompatible_request_parameter_type,
            incompatible_request_body_property_type=self.risk_weight_incompatible_request_body_property_type,
            removed_request_parameter=self.risk_weight_removed_request_parameter,
            removed_request_body=self.risk_weight_removed_request_body,
            removed_request_body_property=self.risk_weight_removed_request_body_property,
            response_property_made_optional=self.risk_weight_response_property_made_optional,
            path_parameter_renamed=self.risk_weight_path_parameter_renamed,
            schema_removed=self.risk_weight_schema_removed,
            unknown_change=self.risk_weight_unknown_change,
            schema_modified=self.risk_weight_schema_modified,
            added_required_response_property=self.risk_weight_added_required_response_property,
            added_optional_response_property=self.risk_weight_added_optional_response_property,
            added_response_status=self.risk_weight_added_response_status,
            added_optional_request_property=self.risk_weight_added_optional_request_property,
            added_optional_request_parameter=self.risk_weight_added_optional_request_parameter,
            relaxed_request_requirement=self.risk_weight_relaxed_request_requirement,
            added_http_operation=self.risk_weight_added_http_operation,
            added_endpoint=self.risk_weight_added_endpoint,
            added_schema=self.risk_weight_added_schema,
            added_security_requirement=self.risk_weight_added_security_requirement,
            removed_security_requirement=self.risk_weight_removed_security_requirement,
            changed_security_scheme=self.risk_weight_changed_security_scheme,
            removed_security_scheme=self.risk_weight_removed_security_scheme,
            added_security_scheme=self.risk_weight_added_security_scheme,
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
