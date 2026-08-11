#!/usr/bin/env python3
"""ETロボコン 走行経路(シナリオ)作成デバッグツール。

直進 / 後退 / 左90度回転 / 右90度回転 のボタンを押して経路を組み立て、
完了したら JSON として出力する。

    /usr/bin/python3 gui/scenario_gui.py

シナリオの組み立て処理そのものは scenario_builder.ScenarioBuilder が担当しており、
他のデバッグプログラムからは GUI を介さずに同じメソッドを呼べる。
このファイル(GUI)は scenario_builder パッケージには含めていないので、
配布先が tkinter を持っていなくてもライブラリだけで動く。
"""

from __future__ import annotations

import math
import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# gui/ の1つ上(リポジトリ直下)に scenario_builder がある構成でも直接起動できるようにする。
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scenario_builder import ScenarioBuilder, estimate_path, path_bounds  # noqa: E402
from scenario_builder.motions import REQUIRED_MOTIONS  # noqa: E402

CANVAS_WIDTH = 420
CANVAS_HEIGHT = 520
CANVAS_MARGIN = 40

COLOR_BG = "#ffffff"
COLOR_PATH = "#1f77b4"
COLOR_START = "#2ca02c"
COLOR_ROBOT = "#d62728"
COLOR_NODE = "#7f7f7f"
COLOR_HINT = "#999999"


class ScenarioBuilderApp:
    """シナリオ作成GUIのメインウィンドウ。"""

    def __init__(self, root: tk.Tk, builder: ScenarioBuilder) -> None:
        self.root = root
        self.builder = builder

        root.title("ETロボコン シナリオ作成ツール")
        root.minsize(1000, 640)

        self._build_widgets()
        self._refresh()

    # ------------------------------------------------------------------
    # ウィジェット構築
    # ------------------------------------------------------------------

    def _build_widgets(self) -> None:
        container = ttk.Frame(self.root, padding=8)
        container.pack(fill=tk.BOTH, expand=True)

        # 左右のパネルを先に確保し、余った幅を中央のコマンド一覧に与える
        self._build_control_panel(container)
        self._build_preview_panel(container)
        self._build_command_panel(container)
        self._build_status_bar()

    def _build_control_panel(self, parent: ttk.Frame) -> None:
        panel = ttk.LabelFrame(parent, text="動きを追加", padding=8)
        panel.pack(side=tk.LEFT, fill=tk.Y)

        motions = self.builder.motions
        # motions.json に追加キーがあっても拾えるよう、既定4種のあとに残りを並べる
        keys = list(REQUIRED_MOTIONS) + [k for k in motions if k not in REQUIRED_MOTIONS]

        for key in keys:
            label = motions[key].get("label", key)
            button = ttk.Button(
                panel, text=label, width=16,
                command=lambda k=key: self._on_add_motion(k),
            )
            button.pack(fill=tk.X, pady=3)

        ttk.Separator(panel, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)

        ttk.Button(panel, text="元に戻す (Undo)", width=16,
                   command=self._on_undo).pack(fill=tk.X, pady=3)
        ttk.Button(panel, text="全クリア", width=16,
                   command=self._on_clear).pack(fill=tk.X, pady=3)

        ttk.Separator(panel, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)

        ttk.Button(panel, text="JSON出力…", width=16,
                   command=self._on_save).pack(fill=tk.X, pady=3)

    def _build_command_panel(self, parent: ttk.Frame) -> None:
        panel = ttk.Frame(parent, padding=(8, 0))
        panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        list_frame = ttk.LabelFrame(panel, text="コマンド一覧", padding=4)
        list_frame.pack(fill=tk.BOTH, expand=True)

        list_scroll = ttk.Scrollbar(list_frame, orient=tk.VERTICAL)
        self.command_list = tk.Listbox(
            list_frame, height=10, activestyle="none",
            yscrollcommand=list_scroll.set,
        )
        list_scroll.config(command=self.command_list.yview)
        list_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.command_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        json_frame = ttk.LabelFrame(panel, text="出力されるJSON", padding=4)
        json_frame.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        json_scroll = ttk.Scrollbar(json_frame, orient=tk.VERTICAL)
        self.json_text = tk.Text(
            json_frame, height=14, wrap=tk.NONE, state=tk.DISABLED,
            yscrollcommand=json_scroll.set,
        )
        json_scroll.config(command=self.json_text.yview)
        json_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.json_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    def _build_preview_panel(self, parent: ttk.Frame) -> None:
        panel = ttk.LabelFrame(parent, text="経路プレビュー (上が前方 / 単位 mm)", padding=4)
        panel.pack(side=tk.RIGHT, fill=tk.Y)

        self.canvas = tk.Canvas(
            panel, width=CANVAS_WIDTH, height=CANVAS_HEIGHT,
            background=COLOR_BG, highlightthickness=1, highlightbackground="#cccccc",
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

    def _build_status_bar(self) -> None:
        self.status = tk.StringVar()
        ttk.Label(self.root, textvariable=self.status, anchor=tk.W,
                  relief=tk.SUNKEN, padding=(6, 3)).pack(fill=tk.X, side=tk.BOTTOM)

    # ------------------------------------------------------------------
    # ボタンハンドラ
    # ------------------------------------------------------------------

    def _on_add_motion(self, key: str) -> None:
        self.builder.add_motion(key)
        self._refresh()

    def _on_undo(self) -> None:
        if self.builder.undo() is None:
            self.status.set("取り消すコマンドがありません")
            return
        self._refresh()

    def _on_clear(self) -> None:
        if len(self.builder) == 0:
            return
        if not messagebox.askyesno("全クリア", "追加済みのコマンドをすべて破棄します。よろしいですか？"):
            return
        self.builder.clear()
        self._refresh()

    def _on_save(self) -> None:
        if len(self.builder) == 0:
            messagebox.showwarning("JSON出力", "コマンドが1件もありません。")
            return
        path = filedialog.asksaveasfilename(
            title="シナリオを保存",
            defaultextension=".json",
            initialfile="scenario.json",
            filetypes=[("JSON", "*.json"), ("すべてのファイル", "*.*")],
        )
        if not path:
            return
        try:
            self.builder.save(path)
        except OSError as exc:
            messagebox.showerror("JSON出力", "保存に失敗しました:\n{}".format(exc))
            return
        self.status.set("保存しました: {}".format(path))

    # ------------------------------------------------------------------
    # 表示更新
    # ------------------------------------------------------------------

    def _refresh(self) -> None:
        commands = self.builder.commands

        self.command_list.delete(0, tk.END)
        for description in self.builder.descriptions():
            self.command_list.insert(tk.END, description)
        self.command_list.see(tk.END)

        self.json_text.config(state=tk.NORMAL)
        self.json_text.delete("1.0", tk.END)
        self.json_text.insert("1.0", self.builder.to_json())
        self.json_text.config(state=tk.DISABLED)

        path = estimate_path(commands)
        self._draw_path(path)

        x, y, heading = path[-1]
        self.status.set(
            "コマンド数: {} 件 / 終点: ({:.0f}, {:.0f}) mm / 方位: {:.0f} 度".format(
                # +0.0 は -0 表示を避けるため
                len(commands), x + 0.0, y + 0.0, _normalize_heading(heading)
            )
        )

    def _draw_path(self, path) -> None:
        canvas = self.canvas
        canvas.delete("all")

        width = canvas.winfo_width() or CANVAS_WIDTH
        height = canvas.winfo_height() or CANVAS_HEIGHT

        if len(path) < 2:
            canvas.create_text(
                width / 2, height / 2,
                text="経路なし\n左のボタンで動きを追加してください",
                fill=COLOR_HINT, justify=tk.CENTER,
            )
            return

        to_canvas = _make_transform(path, width, height)
        points = [to_canvas(x, y) for x, y, _ in path]

        # 経路
        flat = [value for point in points for value in point]
        canvas.create_line(*flat, fill=COLOR_PATH, width=2, capstyle=tk.ROUND,
                           joinstyle=tk.ROUND)

        # コマンド境界の節点と連番(回転だけで移動していない点は重なるので間引く)
        last_marked = None
        for index, (cx, cy) in enumerate(points[1:], start=1):
            if last_marked is not None and abs(cx - last_marked[0]) < 4 and abs(cy - last_marked[1]) < 4:
                continue
            canvas.create_oval(cx - 3, cy - 3, cx + 3, cy + 3,
                               fill=COLOR_NODE, outline="")
            canvas.create_text(cx + 9, cy - 9, text=str(index),
                               fill=COLOR_NODE, anchor=tk.W)
            last_marked = (cx, cy)

        # 始点
        sx, sy = points[0]
        canvas.create_oval(sx - 6, sy - 6, sx + 6, sy + 6,
                           fill=COLOR_START, outline="")
        canvas.create_text(sx + 12, sy + 12, text="START", fill=COLOR_START, anchor=tk.W)

        # 終点(現在の向きを示す三角マーカー)
        ex, ey = points[-1]
        canvas.create_polygon(_arrow_points(ex, ey, path[-1][2]),
                              fill=COLOR_ROBOT, outline="")

    # ------------------------------------------------------------------

    def run(self) -> None:
        self.root.mainloop()


def _make_transform(path, width: int, height: int):
    """経路全体がキャンバスに収まるスケール・平行移動関数を返す。"""
    min_x, min_y, max_x, max_y = path_bounds(path)
    span_x = max_x - min_x
    span_y = max_y - min_y

    usable_w = max(width - 2 * CANVAS_MARGIN, 1)
    usable_h = max(height - 2 * CANVAS_MARGIN, 1)

    scale_candidates = []
    if span_x > 0:
        scale_candidates.append(usable_w / span_x)
    if span_y > 0:
        scale_candidates.append(usable_h / span_y)
    scale = min(scale_candidates) if scale_candidates else 1.0

    # 拡大しすぎないよう上限を設ける(短い経路が画面いっぱいに膨らむのを防ぐ)
    scale = min(scale, 1.0)

    center_x = (min_x + max_x) / 2
    center_y = (min_y + max_y) / 2

    def to_canvas(x: float, y: float):
        # 推定経路は既に画面座標系(Y下向き)なので、Yの反転は不要
        return (
            width / 2 + (x - center_x) * scale,
            height / 2 + (y - center_y) * scale,
        )

    return to_canvas


def _normalize_heading(heading_deg: float) -> float:
    """方位を -180 〜 180 度に丸める(表示用)。真後ろは -180 ではなく 180 とする。"""
    value = (heading_deg + 180.0) % 360.0 - 180.0
    return 180.0 if value == -180.0 else value


def _arrow_points(cx: float, cy: float, heading_deg: float, size: float = 9.0):
    """現在の向きを示す三角形の頂点座標を返す。"""
    radian = math.radians(heading_deg)
    tip = (cx + size * math.cos(radian), cy + size * math.sin(radian))
    left = (cx + size * 0.6 * math.cos(radian + 2.4), cy + size * 0.6 * math.sin(radian + 2.4))
    right = (cx + size * 0.6 * math.cos(radian - 2.4), cy + size * 0.6 * math.sin(radian - 2.4))
    return [tip[0], tip[1], left[0], left[1], right[0], right[1]]


def main() -> int:
    try:
        builder = ScenarioBuilder()
    except (OSError, ValueError) as exc:
        print("motions.json の読み込みに失敗しました: {}".format(exc), file=sys.stderr)
        return 1

    root = tk.Tk()
    app = ScenarioBuilderApp(root, builder)
    # ウィンドウサイズ確定後にプレビューを引き直す
    root.after(100, app._refresh)
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
