"""ScenarioBuilder / motions / preview の単体テスト。"""

from __future__ import annotations

import ast
import copy
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import scenario_builder  # noqa: E402
from scenario_builder import (  # noqa: E402
    ScenarioBuilder,
    build_scenario_json,
    estimate_path,
    load_motions,
)
from scenario_builder.motions import (  # noqa: E402
    DEFAULT_MOTIONS_PATH,
    REQUIRED_MOTIONS,
    SW_DIR,
    SW_DISTANCE,
    validate_motions,
)


class TestMotions(unittest.TestCase):
    """motions.json の内容と検証ロジック。"""

    def test_default_motions_json_is_valid(self):
        motions = load_motions()
        for key in REQUIRED_MOTIONS:
            self.assertIn(key, motions)
            self.assertIn("label", motions[key])
            self.assertIn("RunInfo", motions[key])
            self.assertIn("SwitchInfo", motions[key])

    def test_missing_motion_is_rejected(self):
        motions = load_motions()
        del motions["backward"]
        with self.assertRaises(ValueError) as ctx:
            validate_motions(motions)
        self.assertIn("backward", str(ctx.exception))

    def test_unsupported_funcno_is_rejected(self):
        motions = load_motions()
        motions["forward"]["RunInfo"]["FUNCNO"] = 9
        with self.assertRaises(ValueError) as ctx:
            validate_motions(motions)
        self.assertIn("FUNCNO", str(ctx.exception))

    def test_out_of_range_fwd_is_rejected(self):
        motions = load_motions()
        motions["forward"]["RunInfo"]["FWD"] = 150
        with self.assertRaises(ValueError) as ctx:
            validate_motions(motions)
        self.assertIn("FWD", str(ctx.exception))

    def test_unknown_scjfn_bit_is_rejected(self):
        motions = load_motions()
        motions["forward"]["SwitchInfo"]["SCJFN"] = 0x8000
        with self.assertRaises(ValueError) as ctx:
            validate_motions(motions)
        self.assertIn("SCJFN", str(ctx.exception))

    def test_zero_scjfn_is_rejected(self):
        motions = load_motions()
        motions["forward"]["SwitchInfo"]["SCJFN"] = 0
        with self.assertRaises(ValueError):
            validate_motions(motions)


class TestMotionMethods(unittest.TestCase):
    """4つの動きのメソッドが期待どおりのコマンドを生成するか。"""

    def setUp(self):
        self.builder = ScenarioBuilder()

    def test_forward(self):
        command = self.builder.forward()
        self.assertEqual(command["RunInfo"]["FUNCNO"], 5)
        self.assertGreater(command["RunInfo"]["FWD"], 0)
        self.assertEqual(command["RunInfo"]["TRN"], 0)
        self.assertEqual(command["SwitchInfo"]["SCJFN"], SW_DISTANCE)
        self.assertGreater(command["SwitchInfo"]["SCD"], 0)

    def test_backward(self):
        command = self.builder.backward()
        self.assertEqual(command["RunInfo"]["FUNCNO"], 5)
        self.assertLess(command["RunInfo"]["FWD"], 0)
        self.assertEqual(command["SwitchInfo"]["SCJFN"], SW_DISTANCE)
        # 後退は SCD も負値でないと DistanceASM が成立しない
        self.assertLess(command["SwitchInfo"]["SCD"], 0)

    def test_turn_left_90(self):
        command = self.builder.turn_left_90()
        self.assertEqual(command["RunInfo"]["FUNCNO"], 3)
        self.assertEqual(command["RunInfo"]["FWD"], 0)
        # TRN / SCR は 負=左
        self.assertLess(command["RunInfo"]["TRN"], 0)
        self.assertEqual(command["SwitchInfo"]["SCJFN"], SW_DIR)
        self.assertEqual(command["SwitchInfo"]["SCR"], -90)

    def test_turn_right_90(self):
        command = self.builder.turn_right_90()
        self.assertEqual(command["RunInfo"]["FUNCNO"], 3)
        self.assertEqual(command["RunInfo"]["FWD"], 0)
        self.assertGreater(command["RunInfo"]["TRN"], 0)
        self.assertEqual(command["SwitchInfo"]["SCJFN"], SW_DIR)
        self.assertEqual(command["SwitchInfo"]["SCR"], 90)

    def test_unknown_motion_key(self):
        with self.assertRaises(KeyError):
            self.builder.add_motion("jump")


class TestNumbering(unittest.TestCase):
    """SNO / CNO / PRVSNO / PRVCNO の鎖の整合性。"""

    def setUp(self):
        self.builder = ScenarioBuilder()
        self.builder.forward()
        self.builder.turn_right_90()
        self.builder.forward()
        self.builder.backward()

    def test_chain_is_consistent(self):
        commands = self.builder.commands
        self.assertEqual(len(commands), 4)
        for index, command in enumerate(commands):
            self.assertEqual(command["SNO"], self.builder.sno)
            self.assertEqual(command["CNO"], index + 1)
            self.assertEqual(command["PRVSNO"], self.builder.sno)
            self.assertEqual(command["PRVCNO"], index)

    def test_first_command_has_prvcno_zero(self):
        self.assertEqual(self.builder.commands[0]["PRVCNO"], 0)

    def test_custom_sno(self):
        builder = ScenarioBuilder(sno=5)
        builder.forward()
        command = builder.commands[0]
        self.assertEqual(command["SNO"], 5)
        self.assertEqual(command["PRVSNO"], 5)

    def test_terminator(self):
        scenario = self.builder.to_list()
        self.assertEqual(len(scenario), 5)
        terminator = scenario[-1]
        self.assertEqual(terminator["SNO"], 0)
        self.assertEqual(terminator["CNO"], 0)
        self.assertEqual(terminator["PRVSNO"], self.builder.sno)
        self.assertEqual(terminator["PRVCNO"], 4)

    def test_empty_scenario(self):
        builder = ScenarioBuilder()
        self.assertEqual(builder.to_list(), [])
        self.assertEqual(len(builder), 0)


class TestUndoAndClear(unittest.TestCase):
    def test_undo_returns_removed_command(self):
        builder = ScenarioBuilder()
        builder.forward()
        second = builder.turn_left_90()
        removed = builder.undo()
        self.assertEqual(removed["CNO"], second["CNO"])
        self.assertEqual(len(builder), 1)

    def test_undo_on_empty_returns_none(self):
        self.assertIsNone(ScenarioBuilder().undo())

    def test_cno_is_reused_after_undo(self):
        builder = ScenarioBuilder()
        builder.forward()
        builder.forward()
        builder.undo()
        command = builder.backward()
        self.assertEqual(command["CNO"], 2)
        self.assertEqual(command["PRVCNO"], 1)

    def test_clear(self):
        builder = ScenarioBuilder()
        builder.forward()
        builder.forward()
        builder.clear()
        self.assertEqual(len(builder), 0)
        self.assertEqual(builder.to_list(), [])


class TestOutput(unittest.TestCase):
    def setUp(self):
        self.builder = ScenarioBuilder()
        self.builder.forward()
        self.builder.turn_right_90()

    def test_to_json_roundtrip(self):
        parsed = json.loads(self.builder.to_json())
        self.assertEqual(parsed, self.builder.to_list())

    def test_save(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "scenario.json")
            self.builder.save(path)
            with open(path, encoding="utf-8") as f:
                parsed = json.load(f)
        self.assertEqual(parsed, self.builder.to_list())

    def test_comment_is_generated(self):
        commands = self.builder.commands
        self.assertIn("1000", commands[0]["Comment"])
        self.assertIn("右90度回転", commands[1]["Comment"])

    def test_every_command_has_required_keys(self):
        for command in self.builder.to_list():
            for key in ("Comment", "SNO", "CNO", "PRVSNO", "PRVCNO",
                        "RunInfo", "SwitchInfo", "CoordCorrectInfo"):
                self.assertIn(key, command)

    def test_descriptions(self):
        descriptions = self.builder.descriptions()
        self.assertEqual(len(descriptions), 2)
        self.assertTrue(descriptions[0].startswith("1. "))


class TestTemplateIsolation(unittest.TestCase):
    """テンプレートを書き換えても既存コマンドが影響を受けないこと。"""

    def test_mutating_source_dict_does_not_affect_builder(self):
        motions = load_motions()
        builder = ScenarioBuilder(motions=motions)
        motions["forward"]["RunInfo"]["FWD"] = 1
        command = builder.forward()
        self.assertNotEqual(command["RunInfo"]["FWD"], 1)

    def test_mutating_command_does_not_affect_later_commands(self):
        builder = ScenarioBuilder()
        first = builder.forward()
        first["RunInfo"]["FWD"] = 1
        second = builder.forward()
        self.assertNotEqual(second["RunInfo"]["FWD"], 1)

    def test_commands_property_returns_copy(self):
        builder = ScenarioBuilder()
        builder.forward()
        snapshot = builder.commands
        snapshot[0]["RunInfo"]["FWD"] = 1
        self.assertNotEqual(builder.commands[0]["RunInfo"]["FWD"], 1)


class TestEstimatePath(unittest.TestCase):
    def test_empty_path_has_only_start(self):
        path = estimate_path([])
        self.assertEqual(len(path), 1)
        self.assertEqual(path[0], (0.0, 0.0, -90.0))

    def test_square_returns_to_start(self):
        builder = ScenarioBuilder()
        for _ in range(4):
            builder.forward()
            builder.turn_right_90()
        path = estimate_path(builder.to_list())
        x, y, heading = path[-1]
        self.assertAlmostEqual(x, 0.0, places=6)
        self.assertAlmostEqual(y, 0.0, places=6)
        self.assertAlmostEqual(heading % 360, -90.0 % 360, places=6)

    def test_forward_moves_up_on_screen(self):
        builder = ScenarioBuilder()
        builder.forward()
        _, (x, y, _) = estimate_path(builder.commands)
        self.assertAlmostEqual(x, 0.0, places=6)
        # 画面座標系はY下向きなので、前進すると y は減る(上に進む)
        self.assertLess(y, 0)

    def test_backward_moves_down_on_screen(self):
        builder = ScenarioBuilder()
        builder.backward()
        _, (_, y, _) = estimate_path(builder.commands)
        self.assertGreater(y, 0)

    def test_turn_right_then_forward_moves_right(self):
        builder = ScenarioBuilder()
        builder.turn_right_90()
        builder.forward()
        x, y, heading = estimate_path(builder.commands)[-1]
        self.assertGreater(x, 0)
        self.assertAlmostEqual(y, 0.0, places=6)
        self.assertAlmostEqual(heading, 0.0, places=6)

    def test_turn_left_then_forward_moves_left(self):
        builder = ScenarioBuilder()
        builder.turn_left_90()
        builder.forward()
        x, _, _ = estimate_path(builder.commands)[-1]
        self.assertLess(x, 0)

    def test_terminator_is_ignored(self):
        builder = ScenarioBuilder()
        builder.forward()
        self.assertEqual(
            estimate_path(builder.to_list()), estimate_path(builder.commands)
        )

    def test_path_length_matches_command_count(self):
        builder = ScenarioBuilder()
        builder.forward()
        builder.turn_left_90()
        builder.forward()
        self.assertEqual(len(estimate_path(builder.commands)), 4)


class TestCustomTemplateFile(unittest.TestCase):
    """外部JSONファイルを差し替えて既定値を変更できること。"""

    def test_load_from_custom_path(self):
        motions = load_motions()
        motions["forward"]["SwitchInfo"]["SCD"] = 250
        motions["forward"]["comment"] = "直進 {SCD}mm"
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "motions.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(motions, f, ensure_ascii=False)
            builder = ScenarioBuilder(motions_path=path)
        command = builder.forward()
        self.assertEqual(command["SwitchInfo"]["SCD"], 250)
        self.assertIn("250", command["Comment"])

    def test_invalid_file_raises_value_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "motions.json")
            with open(path, "w", encoding="utf-8") as f:
                f.write("{ not json")
            with self.assertRaises(ValueError):
                load_motions(path)

    def test_extra_motion_key_is_allowed(self):
        motions = load_motions()
        motions["turn_left_45"] = copy.deepcopy(motions["turn_left_90"])
        motions["turn_left_45"]["label"] = "左45度回転"
        motions["turn_left_45"]["comment"] = "左45度回転"
        motions["turn_left_45"]["SwitchInfo"]["SCR"] = -45
        builder = ScenarioBuilder(motions=motions)
        command = builder.add_motion("turn_left_45")
        self.assertEqual(command["SwitchInfo"]["SCR"], -45)


class TestBuildScenarioJson(unittest.TestCase):
    """キー列から一括でJSON文字列を作る関数。"""

    def test_matches_builder_output(self):
        builder = ScenarioBuilder()
        builder.forward()
        builder.turn_right_90()
        builder.forward()
        self.assertEqual(
            json.loads(build_scenario_json(["forward", "turn_right_90", "forward"])),
            builder.to_list(),
        )

    def test_returns_string(self):
        result = build_scenario_json(["forward"])
        self.assertIsInstance(result, str)

    def test_empty_keys_gives_empty_array(self):
        self.assertEqual(json.loads(build_scenario_json([])), [])

    def test_sno_is_applied(self):
        parsed = json.loads(build_scenario_json(["forward"], sno=7))
        self.assertEqual(parsed[0]["SNO"], 7)

    def test_unknown_key_raises_key_error(self):
        with self.assertRaises(KeyError):
            build_scenario_json(["forward", "fly"])

    def test_custom_template_is_used(self):
        motions = load_motions()
        motions["forward"]["SwitchInfo"]["SCD"] = 250
        parsed = json.loads(build_scenario_json(["forward"], motions=motions))
        self.assertEqual(parsed[0]["SwitchInfo"]["SCD"], 250)


class TestStandalonePackage(unittest.TestCase):
    """GUI(tkinter)なしで、パッケージ単体で配布・利用できること。"""

    def test_bundled_motions_json_is_inside_package(self):
        package_dir = os.path.dirname(os.path.abspath(scenario_builder.__file__))
        self.assertTrue(DEFAULT_MOTIONS_PATH.startswith(package_dir + os.sep))
        self.assertTrue(os.path.isfile(DEFAULT_MOTIONS_PATH))

    def test_no_gui_module_is_imported(self):
        for name in ("tkinter", "tkinter.ttk"):
            self.assertNotIn(name, sys.modules)

    def test_package_does_not_import_gui_modules(self):
        package_dir = os.path.dirname(os.path.abspath(scenario_builder.__file__))
        for entry in sorted(os.listdir(package_dir)):
            if not entry.endswith(".py"):
                continue
            with open(os.path.join(package_dir, entry), encoding="utf-8") as f:
                tree = ast.parse(f.read())
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module or ""]
                else:
                    continue
                for name in names:
                    self.assertNotEqual(
                        name.split(".")[0], "tkinter",
                        "{} が tkinter に依存しています".format(entry),
                    )


if __name__ == "__main__":
    unittest.main()
