"""Domain and orchestration services for ContractLens."""

from app.services.analysis_service import AnalysisService
from app.services.compatibility import ClassifiedChange, CompatibilityAnalyzer
from app.services.diff_engine import DetectedChange, DiffEngine
from app.services.risk_engine import ComparisonRiskSummary, RiskEngine, ScoredChange
from app.services.spec_manager import SpecificationManager
from app.services.spec_parser import (
    OpenAPISpecParser,
    ParsedSpecification,
    parse_and_validate_specification,
)

__all__ = [
    "AnalysisService",
    "ClassifiedChange",
    "CompatibilityAnalyzer",
    "ComparisonRiskSummary",
    "DetectedChange",
    "DiffEngine",
    "OpenAPISpecParser",
    "ParsedSpecification",
    "RiskEngine",
    "ScoredChange",
    "SpecificationManager",
    "parse_and_validate_specification",
]
