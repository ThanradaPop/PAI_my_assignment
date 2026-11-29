"""AppConfig: load settings from config.yaml."""

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass
class AppConfig:
    """All runtime settings loaded from config.yaml."""

    raw_csv: str
    date_format: str
    required_columns: list[str]
    db_path: str
    schema_path: str
    top_k: int
    min_cooccurrence: int
    forecast_method: str
    forecast_horizon: int

    @classmethod
    def from_yaml(cls, path: str | Path = "config.yaml") -> "AppConfig":
        """Load from a YAML file."""
        with open(path) as f:
            d = yaml.safe_load(f)
        return cls(
            raw_csv=d["data"]["raw_csv"],
            date_format=d["data"]["date_format"],
            required_columns=d["data"]["required_columns"],
            db_path=d["database"]["path"],
            schema_path=d["database"]["schema"],
            top_k=d["analytics"]["top_k"],
            min_cooccurrence=d["analytics"]["min_cooccurrence"],
            forecast_method=d["forecast"]["method"],
            forecast_horizon=d["forecast"]["horizon_months"],
        )
