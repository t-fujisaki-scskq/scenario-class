"""シナリオ(走行経路)JSONを組み立てる中核クラス。

直進・後退・左90度回転・右90度回転のメソッドを呼ぶたびに、対応する
CommandSet を1件ずつ追加していき、最後に JSON として出力する。

    from scenario_builder import ScenarioBuilder

    builder = ScenarioBuilder()
    builder.forward()
    builder.turn_right_90()
    builder.forward()
    builder.save("scenario.json")

出力される JSON は sorot_spike(実機) / sorot_spike_web(シミュレータ) が
そのまま読み込める形式。
"""

from __future__ import annotations

import copy
import json

from .motions import SW_DIR, SW_DISTANCE, load_motions

#: 追加コマンドが属するシナリオ番号の既定値。
#: 実機の SubScenario/custom.json が 99 を使っているのに合わせている。
DEFAULT_SNO = 99


class ScenarioBuilder:
    """動きを繋げてシナリオJSONを作るビルダー。

    :param sno: 生成するコマンドのシナリオ番号(SNO)。
    :param motions: テンプレート辞書。省略時は ``motions_path`` から読み込む。
    :param motions_path: テンプレートJSONのパス。省略時はリポジトリ直下の motions.json。
    """

    def __init__(self, sno: int = DEFAULT_SNO, motions: dict = None,
                 motions_path: str = None) -> None:
        self.sno = sno
        self._motions = copy.deepcopy(motions) if motions is not None else load_motions(motions_path)
        self._commands = []

    # ------------------------------------------------------------------
    # 動きごとのメソッド(他のデバッグプログラムからはこれを使う)
    # ------------------------------------------------------------------

    def forward(self) -> dict:
        """直進コマンドを1件追加する。"""
        return self.add_motion("forward")

    def backward(self) -> dict:
        """後退コマンドを1件追加する。"""
        return self.add_motion("backward")

    def turn_left_90(self) -> dict:
        """左90度回転コマンドを1件追加する。"""
        return self.add_motion("turn_left_90")

    def turn_right_90(self) -> dict:
        """右90度回転コマンドを1件追加する。"""
        return self.add_motion("turn_right_90")

    # ------------------------------------------------------------------
    # 汎用の追加・取り消し
    # ------------------------------------------------------------------

    def add_motion(self, key: str) -> dict:
        """テンプレートキーを指定してコマンドを1件追加し、その内容を返す。

        :raises KeyError: 未定義のキーを指定した場合。
        """
        if key not in self._motions:
            raise KeyError(
                "未定義の動きです: {}(定義済み: {})".format(key, ", ".join(sorted(self._motions)))
            )
        motion = self._motions[key]

        cno = len(self._commands) + 1
        command = {
            "Comment": _build_comment(motion),
            "SNO": self.sno,
            "CNO": cno,
            "PRVSNO": self.sno,
            "PRVCNO": cno - 1,
            "RunInfo": copy.deepcopy(motion["RunInfo"]),
            "SwitchInfo": copy.deepcopy(motion["SwitchInfo"]),
            "CoordCorrectInfo": {},
        }
        self._commands.append(command)
        return copy.deepcopy(command)

    def undo(self) -> dict:
        """直前に追加した1件を取り消し、取り消したコマンドを返す。

        コマンドが1件も無い場合は None を返す。
        """
        if not self._commands:
            return None
        return self._commands.pop()

    def clear(self) -> None:
        """追加済みのコマンドをすべて破棄する。"""
        self._commands = []

    # ------------------------------------------------------------------
    # 参照
    # ------------------------------------------------------------------

    def __len__(self) -> int:
        return len(self._commands)

    @property
    def motions(self) -> dict:
        """読み込まれているテンプレート定義(コピー)。"""
        return copy.deepcopy(self._motions)

    @property
    def commands(self) -> list:
        """終端コマンドを含まない、追加済みコマンドの一覧(コピー)。"""
        return copy.deepcopy(self._commands)

    def descriptions(self) -> list:
        """一覧表示用の文字列。例: ``"1. 直進 1000mm"``"""
        return [
            "{}. {}".format(command["CNO"], command["Comment"])
            for command in self._commands
        ]

    # ------------------------------------------------------------------
    # 出力
    # ------------------------------------------------------------------

    def to_list(self) -> list:
        """終端コマンド(SNO:0, CNO:0)を含む完成シナリオを返す。

        コマンドが1件も無い場合は空配列を返す。
        """
        if not self._commands:
            return []
        commands = copy.deepcopy(self._commands)
        last = commands[-1]
        commands.append({
            "Comment": "終了コマンド",
            "SNO": 0,
            "CNO": 0,
            "PRVSNO": last["SNO"],
            "PRVCNO": last["CNO"],
            "RunInfo": {"FUNCNO": 1},
            "SwitchInfo": {},
            "CoordCorrectInfo": {},
        })
        return commands

    def to_json(self, indent: int = 4) -> str:
        """完成シナリオをJSON文字列にして返す。"""
        return json.dumps(self.to_list(), indent=indent, ensure_ascii=False)

    def save(self, path: str, indent: int = 4) -> None:
        """完成シナリオをJSONファイルとして書き出す(UTF-8, 末尾改行あり)。"""
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.to_json(indent=indent))
            f.write("\n")


def build_scenario_json(keys, sno: int = DEFAULT_SNO, motions: dict = None,
                        motions_path: str = None, indent: int = 4) -> str:
    """動きのキー列から完成シナリオのJSON文字列を一気に作って返す。

    ビルダーを組み立てずに済ませたい他のデバッグプログラム向けの入口。

        from scenario_builder import build_scenario_json

        build_scenario_json(["forward", "turn_right_90", "forward"])

    :param keys: 追加する動きのキーの並び。例 ``["forward", "turn_left_90"]``。
    :param sno: 生成するコマンドのシナリオ番号(SNO)。
    :param motions: テンプレート辞書。省略時は ``motions_path`` から読み込む。
    :param motions_path: テンプレートJSONのパス。省略時は既定の motions.json。
    :param indent: JSONのインデント幅。
    :raises KeyError: 未定義のキーが含まれている場合。
    """
    builder = ScenarioBuilder(sno=sno, motions=motions, motions_path=motions_path)
    for key in keys:
        builder.add_motion(key)
    return builder.to_json(indent=indent)


def _build_comment(motion: dict) -> str:
    """テンプレートの ``comment`` から Comment 文字列を組み立てる。

    ``{SCD}`` / ``{SCR}`` などのプレースホルダを SwitchInfo の実値で置換する。
    後退・左回転のように値が負になるものは ``{SCD_ABS}`` / ``{SCR_ABS}`` で
    絶対値を埋め込める。
    ``comment`` が無い場合は ``label`` と主要パラメータから自動生成する。
    """
    switch_info = motion.get("SwitchInfo", {})
    template = motion.get("comment")
    if template:
        context = dict(switch_info)
        for field in ("SCD", "SCR", "SCT"):
            value = switch_info.get(field)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                context[field + "_ABS"] = abs(value)
        try:
            return template.format(**context)
        except (KeyError, IndexError, ValueError):
            # プレースホルダが SwitchInfo に無いなどの場合はそのまま使う
            return template

    label = motion.get("label", "")
    scjfn = switch_info.get("SCJFN", 0)
    if scjfn & SW_DISTANCE and switch_info.get("SCD"):
        return "{} {}mm".format(label, switch_info["SCD"])
    if scjfn & SW_DIR and switch_info.get("SCR"):
        return "{} {}度".format(label, switch_info["SCR"])
    return label
