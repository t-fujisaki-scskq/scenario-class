"""動きのJSONテンプレート(motions.json)の読み込みと検証。

シナリオJSONの仕様は sorot_spike / sorot_spike_web の下記を参照:
  - sorot_spike_web/docs/プロジェクト概要とアーキテクチャ.md §5〜§7
  - sorot_spike_web/src/Scenario.md
  - sorot_spike/RunMethod/RunMethod.h, SwitchMethod/SwitchMethod.h
"""

from __future__ import annotations

import json
import os

# --- RunInfo.FUNCNO (走行方法) ---
FUNCNO_LEFT_EDGE_PID = 1   # 左エッジPID走行
FUNCNO_RIGHT_EDGE_PID = 2  # 右エッジPID走行
FUNCNO_REVOLUTION = 3      # その場で回転
FUNCNO_LINEAR = 5          # 直進(エンコーダによる走行方向補正あり)

#: 実機(C++)・Webシミュレータの双方で有効な走行方法。
#: FUNCNO 7〜11 は両者で意味が食い違うためテンプレートでは許可しない。
SUPPORTED_FUNCNO = frozenset({
    FUNCNO_LEFT_EDGE_PID,
    FUNCNO_RIGHT_EDGE_PID,
    FUNCNO_REVOLUTION,
    FUNCNO_LINEAR,
})

# --- SwitchInfo.SCJFN (切替条件のビットフラグ) ---
SW_TIMER = 0x0001       # 時間経過 (SCT)
SW_VAR = 0x0002         # システム変数判定 (SCV, JMPSNO)
SW_X = 0x0004           # X座標
SW_Y = 0x0008           # Y座標
SW_COLOR = 0x0010       # 色検知 (SCC)
SW_DIR = 0x0020         # 角度指定 (SCR) ※開始時の向きからの相対角
SW_STAIR = 0x0040       # 段差検知
SW_DISTANCE = 0x0080    # 走行距離 (SCD) ※符号付き
SW_STOP = 0x0100        # 走行スピード0検知
SW_SYNC = 0x0200        # 同期コマンド待ち
SW_COORDINATE = 0x0400  # 座標指定 (SCX, SCY)

#: SCJFN に立てて良いビットの全体。
SCJFN_MASK = (
    SW_TIMER | SW_VAR | SW_X | SW_Y | SW_COLOR | SW_DIR
    | SW_STAIR | SW_DISTANCE | SW_STOP | SW_SYNC | SW_COORDINATE
)

#: motions.json に必ず含まれていなければならないキー。
#: GUI のボタン並び順もこの順序に従う。
REQUIRED_MOTIONS = ("forward", "backward", "turn_left_90", "turn_right_90")

#: motions.json の既定パス(パッケージ内に同梱)。
#: このパッケージのディレクトリだけをコピーしても動くよう、
#: テンプレートはリポジトリ直下ではなくパッケージ内に置いている。
DEFAULT_MOTIONS_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "motions.json"
)


def load_motions(path: str = None) -> dict:
    """motions.json を読み込み、検証したうえで返す。

    :param path: 読み込むファイル。省略時はリポジトリ直下の motions.json。
    :raises FileNotFoundError: ファイルが存在しない場合。
    :raises ValueError: JSONとして壊れている、または内容が仕様を満たさない場合。
    """
    target = path or DEFAULT_MOTIONS_PATH
    try:
        with open(target, encoding="utf-8") as f:
            motions = json.load(f)
    except json.JSONDecodeError as exc:
        raise ValueError("{}: JSONとして読み込めません: {}".format(target, exc)) from exc

    validate_motions(motions, source=target)
    return motions


def validate_motions(motions: dict, source: str = "motions") -> None:
    """テンプレート定義が仕様を満たしているか検証する。

    違反時は、どのキーのどのフィールドが問題かを含めた ValueError を送出する。
    """
    if not isinstance(motions, dict):
        raise ValueError("{}: トップレベルはオブジェクトである必要があります".format(source))

    missing = [key for key in REQUIRED_MOTIONS if key not in motions]
    if missing:
        raise ValueError(
            "{}: 必須の動きが定義されていません: {}".format(source, ", ".join(missing))
        )

    for key, motion in motions.items():
        where = "{}[{}]".format(source, key)
        if not isinstance(motion, dict):
            raise ValueError("{}: オブジェクトである必要があります".format(where))

        for field in ("label", "RunInfo", "SwitchInfo"):
            if field not in motion:
                raise ValueError("{}: {} がありません".format(where, field))

        run_info = motion["RunInfo"]
        switch_info = motion["SwitchInfo"]
        if not isinstance(run_info, dict):
            raise ValueError("{}.RunInfo: オブジェクトである必要があります".format(where))
        if not isinstance(switch_info, dict):
            raise ValueError("{}.SwitchInfo: オブジェクトである必要があります".format(where))

        funcno = run_info.get("FUNCNO")
        if funcno not in SUPPORTED_FUNCNO:
            raise ValueError(
                "{}.RunInfo.FUNCNO: {} は未対応です(対応: {})".format(
                    where, funcno, sorted(SUPPORTED_FUNCNO)
                )
            )

        for field in ("FWD", "TRN"):
            value = run_info.get(field, 0)
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise ValueError("{}.RunInfo.{}: 数値である必要があります".format(where, field))
            if not -100 <= value <= 100:
                raise ValueError(
                    "{}.RunInfo.{}: {} は範囲外です(-100〜100)".format(where, field, value)
                )

        scjfn = switch_info.get("SCJFN")
        if not isinstance(scjfn, int) or isinstance(scjfn, bool):
            raise ValueError("{}.SwitchInfo.SCJFN: 整数である必要があります".format(where))
        if scjfn <= 0:
            raise ValueError(
                "{}.SwitchInfo.SCJFN: {} では切替条件が無く、次のコマンドに進めません".format(
                    where, scjfn
                )
            )
        if scjfn & ~SCJFN_MASK:
            raise ValueError(
                "{}.SwitchInfo.SCJFN: {} に未知のビットが含まれています(有効なビットの和: 最大 {})".format(
                    where, scjfn, SCJFN_MASK
                )
            )
