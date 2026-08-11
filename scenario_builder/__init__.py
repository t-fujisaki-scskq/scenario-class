"""ETロボコン 走行経路(シナリオ)JSONを組み立てるライブラリ。

    from scenario_builder import ScenarioBuilder

    builder = ScenarioBuilder()
    builder.forward()
    builder.turn_right_90()
    print(builder.to_json())
"""

from __future__ import annotations

from .builder import DEFAULT_SNO, ScenarioBuilder
from .motions import (
    DEFAULT_MOTIONS_PATH,
    REQUIRED_MOTIONS,
    SUPPORTED_FUNCNO,
    load_motions,
    validate_motions,
)
from .preview import estimate_path, path_bounds

__all__ = [
    "ScenarioBuilder",
    "DEFAULT_SNO",
    "load_motions",
    "validate_motions",
    "DEFAULT_MOTIONS_PATH",
    "REQUIRED_MOTIONS",
    "SUPPORTED_FUNCNO",
    "estimate_path",
    "path_bounds",
]
