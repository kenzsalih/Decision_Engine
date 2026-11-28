from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass
class Criterion:
    name: str
    type: str  # numeric | boolean  (categorical is planned, not yet supported)
    weight: Optional[float]
    required: bool
    goal: Optional[str] = None  # "benefit" | "cost"
    constraints: Optional[List[Dict[str, Any]]] = None


@dataclass
class Option:
    name: str
    values: Dict[str, Any]


@dataclass
class UtilityBreakdown:
    criterion: str
    raw_value: Any
    utility: float
    weight: float
    contribution: float