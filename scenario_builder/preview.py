"""シナリオコマンド列から走行経路を推定する(作図確認用)。

実機の物理モデル(PID・慣性・スリップ)は一切再現しない、純粋な幾何計算。
「押したボタンの並びが意図した形になっているか」を目視で確かめるためのもの。

座標系は描画に合わせて **画面座標系(Y下向き)** を採用する:
  - 初期状態は原点(0, 0)、方位 -90度 = 画面の上方向が前方
  - 方位は時計回りが正。SCR は正=右回りなので、そのまま加算すれば
    「右90度回転ボタン → 画面上で右に曲がる」が直感どおりになる
単位は mm。
"""

from __future__ import annotations

import math

from .motions import SW_DIR, SW_DISTANCE

#: 初期方位(度)。画面の上方向を前方とする。
INITIAL_HEADING_DEG = -90.0


def estimate_path(commands) -> list:
    """コマンド列を順に辿り、各コマンド完了時点の姿勢を返す。

    :param commands: CommandSet の辞書のリスト(終端コマンドを含んでいてもよい)。
    :return: ``(x, y, heading_deg)`` のリスト。先頭は必ず始点 ``(0, 0, -90)``。
             以降はコマンド1件につき1要素が対応する。
    """
    x, y = 0.0, 0.0
    heading = INITIAL_HEADING_DEG
    path = [(x, y, heading)]

    for command in commands:
        if command.get("SNO") == 0 and command.get("CNO") == 0:
            # 終端コマンドは走行しない
            continue

        switch_info = command.get("SwitchInfo") or {}
        scjfn = switch_info.get("SCJFN", 0)

        if scjfn & SW_DIR and switch_info.get("SCR"):
            heading += switch_info["SCR"]
        elif scjfn & SW_DISTANCE and switch_info.get("SCD"):
            distance = switch_info["SCD"]
            radian = math.radians(heading)
            x += distance * math.cos(radian)
            y += distance * math.sin(radian)

        path.append((x, y, heading))

    return path


def path_bounds(path) -> tuple:
    """経路を囲む矩形 ``(min_x, min_y, max_x, max_y)`` を返す。"""
    xs = [point[0] for point in path]
    ys = [point[1] for point in path]
    return min(xs), min(ys), max(xs), max(ys)
