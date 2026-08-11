# scenario-class

ETロボコンの走行経路（**シナリオ**）を組み立てて JSON として出力する **ライブラリ**。

**直進 / 後退 / 左90度回転 / 右90度回転** のメソッドを呼ぶたびに、対応するコマンド（CommandSet）が
シナリオに追加されていき、完了時に JSON 文字列／ファイルとして書き出せる。
出力される JSON は下記リポジトリがそのまま読み込める形式:

- [sorot_spike](https://github.com/sorot-scskq/sorot_spike) — 実機（C++）
- [sorot_spike_web](https://github.com/sorot-scskq/sorot_spike_web) — ブラウザシミュレータ

**このリポジトリは標準ライブラリのみで動く（tkinter などの GUI は不要）。**
ボタン操作で経路を組み立てる Tkinter GUI は別リポジトリに分離してある:

- [scenario-gui](https://github.com/t-fujisaki-scskq/scenario-gui) — 走行経路作成デバッグツール（GUI）

---

## 必要環境

- Python 3.9 以上
- 外部ライブラリ不要（標準ライブラリのみ）

---

## 組み込み方

他のデバッグプログラムから使う場合、次のいずれでもよい。
テンプレート `motions.json` はパッケージ内に同梱してあるので、どの方法でも別途配置する必要はない。

**1. git submodule として参照する**（[scenario-gui](https://github.com/t-fujisaki-scskq/scenario-gui) はこの方式）

> **`git submodule add` は、取り込む側の git リポジトリの中で実行する。**
> git 管理していないディレクトリで実行すると
> `fatal: not a git repository (or any of the parent directories): .git` になる。
> その場合は、先に取り込む側を git リポジトリにする（`git init`）か、下の 2 / 3 の方法を使う。

```sh
cd path/to/自分のデバッグプログラム   # ← git リポジトリのルート
git submodule add https://github.com/t-fujisaki-scskq/scenario-class.git external/scenario-class
git commit -m "scenario-class を submodule として追加"
```

追加したリポジトリを別の場所に clone するときは、submodule も一緒に取得する。

```sh
git clone --recurse-submodules <自分のデバッグプログラムのURL>

# clone 済みで external/scenario-class が空の場合
git submodule update --init --recursive

# ライブラリ側を最新にする場合
git submodule update --remote
```

参照側からは、submodule のパスを `sys.path` に追加して import する。

```python
import os, sys
sys.path.append(os.path.join(os.path.dirname(__file__), "external", "scenario-class"))

from scenario_builder import ScenarioBuilder
```

**2. pip でインストールする**

git リポジトリを用意しなくてよい。仮想環境の中でも使える。

```sh
pip install git+https://github.com/t-fujisaki-scskq/scenario-class.git
```

```python
from scenario_builder import ScenarioBuilder   # そのまま import できる
```

**3. ディレクトリをコピーする**

いちばん手軽な方法。`scenario_builder/` を丸ごと、自分のプログラムの隣（または `sys.path` の通った場所）にコピーする。

```sh
git clone https://github.com/t-fujisaki-scskq/scenario-class.git
cp -r scenario-class/scenario_builder path/to/自分のデバッグプログラム/
```

---

## 使い方

### ライブラリとして使う

```python
from scenario_builder import ScenarioBuilder

builder = ScenarioBuilder()      # SNO は既定で 99
builder.forward()                # 直進
builder.turn_right_90()          # 右90度回転
builder.forward()                # 直進
builder.backward()               # 後退

print(builder.to_json())         # JSON 文字列
builder.save("scenario.json")    # ファイルに書き出し
```

動きの並びが決まっているなら、`build_scenario_json()` で一気に JSON 文字列にできる。

```python
from scenario_builder import build_scenario_json

json_text = build_scenario_json(["forward", "turn_right_90", "forward"])
```

| 引数 | 既定 | 説明 |
|---|---|---|
| `keys` | （必須） | 追加する動きのキーの並び |
| `sno` | `99` | 生成するコマンドのシナリオ番号 |
| `motions` / `motions_path` | `None` | テンプレートの差し替え（`ScenarioBuilder` と同じ） |
| `indent` | `4` | JSON のインデント幅 |

キーが未定義なら `KeyError`、`keys` が空なら `"[]"` を返す。

#### `ScenarioBuilder` の API

| メソッド | 説明 |
|---|---|
| `forward()` | 直進コマンドを1件追加し、追加したコマンドを返す |
| `backward()` | 後退コマンドを1件追加する |
| `turn_left_90()` | 左90度回転コマンドを1件追加する |
| `turn_right_90()` | 右90度回転コマンドを1件追加する |
| `add_motion(key)` | テンプレートキーを指定して追加する（上記4つの共通実装） |
| `undo()` | 直前の1件を取り消し、取り消したコマンドを返す（無ければ `None`） |
| `clear()` | 追加済みコマンドをすべて破棄する |
| `commands` | 終端コマンドを含まない追加済みコマンドの一覧（コピー） |
| `motions` | 読み込まれているテンプレート定義（コピー） |
| `descriptions()` | 一覧表示用の文字列。例 `"1. 直進 1000mm"` |
| `to_list()` | **終端コマンド込み**の完成シナリオ（0件なら空配列） |
| `to_json(indent=4)` | 完成シナリオの JSON 文字列 |
| `save(path)` | 完成シナリオを UTF-8 の JSON ファイルとして書き出す |
| `len(builder)` | 追加済みコマンド数 |

コンストラクタ引数:

- `sno` — 生成するコマンドのシナリオ番号（既定 `99`。実機 `SubScenario/custom.json` の慣例に合わせている）
- `motions` — テンプレート辞書を直接渡す
- `motions_path` — テンプレート JSON のパス（既定はパッケージ内の `scenario_builder/motions.json`）

補助関数:

```python
from scenario_builder import load_motions, validate_motions

load_motions()            # motions.json を読み込んで検証（不正なら ValueError）
validate_motions(motions) # テンプレート辞書だけを検証する
```

組み立てた経路の座標推定（作図確認用のデッドレコニング）は、描画のための計算なので
[scenario-gui](https://github.com/t-fujisaki-scskq/scenario-gui) 側の `preview.py` にある。

---

## 動きのテンプレート（`scenario_builder/motions.json`）

4つの動きが出力する `RunInfo` / `SwitchInfo` は `scenario_builder/motions.json` に定義されており、
**コードを変更せずに速度や距離を調整できる。**
別ファイルを使う場合は `ScenarioBuilder(motions_path=...)` に渡す。

| 動き | FUNCNO | 走行方法 | FWD | TRN | SCJFN | 切替条件 |
|---|---|---|---|---|---|---|
| 直進 | 5 | LINEAR（エンコーダ補正あり） | 70 | 0 | 128 (SW_DISTANCE) | `SCD: 1000` mm |
| 後退 | 5 | LINEAR | -70 | 0 | 128 | `SCD: -1000` mm |
| 左90度回転 | 3 | REVOLUTION（その場回転） | 0 | -70 | 32 (SW_DIR) | `SCR: -90` 度 |
| 右90度回転 | 3 | REVOLUTION | 0 | 70 | 32 | `SCR: 90` 度 |

`comment` フィールドには `{SCD}` `{SCR}` などのプレースホルダが使え、
`{SCD_ABS}` `{SCR_ABS}` で絶対値を埋め込める。

キーを追加すれば5つ目以降の動き（例: 左45度回転）も定義でき、`add_motion("turn_left_45")` で呼び出せる。
[scenario-gui](https://github.com/t-fujisaki-scskq/scenario-gui) 側にも自動でボタンが追加される。

```json
"turn_left_45": {
    "label": "左45度回転",
    "comment": "左45度回転",
    "RunInfo":    {"FUNCNO": 3, "FWD": 0, "TRN": -70, "KP": 0, "KI": 0, "KD": 0, "NOBLNCE": 1, "WPER": 0},
    "SwitchInfo": {"SCJFN": 32, "SCT": 0, "SCD": 0, "SCR": -45, "SCC": 0, "SCV": 0, "JMPSNO": 0, "SCX": 0, "SCY": 0}
}
```

読み込み時に、`FUNCNO` が対応済み（1, 2, 3, 5）か、`FWD`/`TRN` が -100〜100 か、
`SCJFN` が既知のビットの和かを検証する。

---

## 出力される JSON の仕様

トップレベルは **CommandSet オブジェクトの一次元配列**。

```json
[
    {
        "Comment": "直進 1000mm",
        "SNO": 99, "CNO": 1, "PRVSNO": 99, "PRVCNO": 0,
        "RunInfo":    {"FUNCNO": 5, "FWD": 70, "TRN": 0, "KP": 0, "KI": 0, "KD": 0, "NOBLNCE": 1, "WPER": 0},
        "SwitchInfo": {"SCJFN": 128, "SCT": 0, "SCD": 1000, "SCR": 0, "SCC": 0, "SCV": 0, "JMPSNO": 0, "SCX": 0, "SCY": 0},
        "CoordCorrectInfo": {}
    },
    {
        "Comment": "終了コマンド",
        "SNO": 0, "CNO": 0, "PRVSNO": 99, "PRVCNO": 1,
        "RunInfo": {"FUNCNO": 1}, "SwitchInfo": {}, "CoordCorrectInfo": {}
    }
]
```

本ライブラリが自動で面倒を見る部分:

- **`PRVSNO` / `PRVCNO` の鎖** — 直前コマンドの `SNO` / `CNO` を指す。先頭は `PRVCNO: 0`。
  この鎖が切れると `Scenario.insertCommandSet` が意図しない位置に挿入する。
- **`CNO` の連番** — 1 から順に採番。`undo()` すると番号も戻る。
- **終端コマンド** — 配列の最後に `SNO: 0, CNO: 0` を自動で付ける（`IsEndScenario()` の判定条件）。

### 符号の規約

- `TRN` / `SCR` … **負 = 左、正 = 右**
- `SCD` … 符号付き距離（mm）。後退は `FWD` と `SCD` の**両方**を負にする
- `SCR` … 絶対角ではなく、**そのコマンド開始時の向きからの相対角**（度）

シナリオ形式の詳細は `sorot_spike_web/docs/プロジェクト概要とアーキテクチャ.md` §5〜§7 および
`sorot_spike_web/src/Scenario.md` を参照。

---

## テスト

```sh
python3 -m unittest discover -s tests -v
```

tkinter を必要としないため、GUI が動かない環境でも実行できる。

---

## シミュレータでの確認

出力した `scenario.json` は sorot_spike_web で軌跡を目視確認できる。

```sh
cd path/to/sorot_spike_web
npm install
npm run dev
```

ブラウザで「シナリオ編集」タブに JSON を貼り付けて「JSON一括追加」→「走行開始」、
または左ペインのファイル選択から `scenario.json` を読み込む。

---

## ファイル構成

```
pyproject.toml                   パッケージ定義（pip install 用）
scenario_builder/                ライブラリ本体（標準ライブラリのみ）
    __init__.py                  公開API
    builder.py                   ScenarioBuilder・build_scenario_json（中核）
    motions.py                   テンプレートの読み込み・検証、FUNCNO/SCJFN 定数
    motions.json                 動きのJSONテンプレート（ここを編集して既定値を調整）
tests/
    test_scenario_builder.py     単体テスト
```

GUI と、その経路プレビュー（`preview.py`）は
[scenario-gui](https://github.com/t-fujisaki-scskq/scenario-gui) リポジトリ側にあり、
このリポジトリを **git submodule** として参照している。
