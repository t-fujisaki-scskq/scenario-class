"""ETロボコン 走行経路(シナリオ)JSONを組み立てるライブラリ。

    from scenario_builder import ScenarioBuilder

    builder = ScenarioBuilder()
    builder.forward()
    builder.turn_right_90()
    print(builder.to_json())

キー列からまとめて作るだけなら、こちらでもよい。

    from scenario_builder import build_scenario_json

    print(build_scenario_json(["forward", "turn_right_90"]))

このパッケージは標準ライブラリだけで動く(tkinter などのGUIは不要)。
テンプレート motions.json もパッケージ内に同梱しているので、
scenario_builder ディレクトリをコピーするだけで他のデバッグプログラムに
組み込める。GUI は同梱の gui/scenario_gui.py に分離してある。
"""

from __future__ import annotations

from .builder import DEFAULT_SNO, ScenarioBuilder, build_scenario_json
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
    "build_scenario_json",
    "DEFAULT_SNO",
    "load_motions",
    "validate_motions",
    "DEFAULT_MOTIONS_PATH",
    "REQUIRED_MOTIONS",
    "SUPPORTED_FUNCNO",
    "estimate_path",
    "path_bounds",
]
