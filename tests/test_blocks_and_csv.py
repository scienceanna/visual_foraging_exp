import csv
import importlib
import shutil
import sys
import types
from pathlib import Path
from unittest import mock

import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


def _install_psychopy_stubs(monkeypatch):
    """Install lightweight PsychoPy stubs so experiment logic runs headless."""
    psychopy_mod = types.ModuleType("psychopy")
    visual_mod = types.ModuleType("psychopy.visual")
    core_mod = types.ModuleType("psychopy.core")
    data_mod = types.ModuleType("psychopy.data")
    event_mod = types.ModuleType("psychopy.event")
    gui_mod = types.ModuleType("psychopy.gui")
    hardware_mod = types.ModuleType("psychopy.hardware")
    keyboard_mod = types.ModuleType("psychopy.hardware.keyboard")

    class FakeWindow:
        def __init__(self, size=(1500, 1500), **kwargs):
            self.size = size
            self.mouseVisible = True
            self.fillColor = None

        def flip(self):
            pass

        def close(self):
            pass

        def getMovieFrame(self):
            pass

        def saveMovieFrames(self, path):
            pass

    class FakeStim:
        def __init__(self, *args, **kwargs):
            self.autoDraw = False
            self.text = kwargs.get("text", "")
            self.pos = kwargs.get("pos", [0, 0])
            self.radius = kwargs.get("radius", 10)
            self.start = kwargs.get("start", (0, 0))
            self.end = kwargs.get("end", (0, 1))

        def draw(self):
            pass

    class FakeDlg:
        OK = True

        def __init__(self, dictionary=None, **kwargs):
            self.dictionary = dictionary

    class FakeClock:
        def getTime(self):
            return 1.25

    visual_mod.Window = FakeWindow
    visual_mod.ShapeStim = FakeStim
    visual_mod.TextStim = FakeStim
    visual_mod.ImageStim = FakeStim
    visual_mod.Polygon = FakeStim
    visual_mod.Rect = FakeStim
    visual_mod.Line = FakeStim
    visual_mod.Circle = FakeStim

    core_mod.Clock = FakeClock
    core_mod.wait = lambda *a, **k: None
    core_mod.quit = lambda *a, **k: None

    data_mod.getDateStr = lambda: "2026_Dec_29_1200"

    event_mod.Mouse = mock.MagicMock
    event_mod.waitKeys = lambda *a, **k: ["space"]
    event_mod.getKeys = lambda *a, **k: []

    gui_mod.DlgFromDict = FakeDlg
    keyboard_mod.Keyboard = mock.MagicMock
    hardware_mod.keyboard = keyboard_mod

    psychopy_mod.visual = visual_mod
    psychopy_mod.core = core_mod
    psychopy_mod.data = data_mod
    psychopy_mod.event = event_mod
    psychopy_mod.gui = gui_mod
    psychopy_mod.hardware = hardware_mod

    for name, mod in {
        "psychopy": psychopy_mod,
        "psychopy.visual": visual_mod,
        "psychopy.core": core_mod,
        "psychopy.data": data_mod,
        "psychopy.event": event_mod,
        "psychopy.gui": gui_mod,
        "psychopy.hardware": hardware_mod,
        "psychopy.hardware.keyboard": keyboard_mod,
    }.items():
        monkeypatch.setitem(sys.modules, name, mod)

    for local_mod in ("item", "other_stuff", "trial", "block", "experiment"):
        monkeypatch.delitem(sys.modules, local_mod, raising=False)

    monkeypatch.syspath_prepend(str(REPO_ROOT))
    return importlib.import_module("experiment")


def _prepare_exp_workspace(tmp_path, include_blocks=True, block_label="easy, practice"):
    exp_dir = tmp_path / "exp_config" / "demo"
    exp_dir.mkdir(parents=True)
    shutil.copy(REPO_ROOT / "exp_config" / "test" / "exp_config.csv", exp_dir / "exp_config.csv")
    shutil.copy(REPO_ROOT / "exp_config" / "test" / "conditions.csv", exp_dir / "conditions.csv")

    if include_blocks:
        with open(exp_dir / "blocks.csv", "w", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(["attribute", "block0"])
            writer.writerow(["label", block_label])
            writer.writerow(["conditions", "test2"])
            writer.writerow(["n_trials_per_cond", "1"])
            writer.writerow(["group", "none"])
            writer.writerow(["intro_text", "Intro, with comma."])
            writer.writerow(["outro_text", "Outro, done."])
            writer.writerow(["practice", "none"])


def test_commas_in_block_names_produce_valid_csv_output(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    _prepare_exp_workspace(tmp_path, include_blocks=True, block_label="block 1, high load")
    exp_mod = _install_psychopy_stubs(monkeypatch)

    exp = exp_mod.Experiment("demo")
    assert len(exp.blocks) == 1
    assert exp.blocks[0].label == "block 1, high load"

    trial = exp.blocks[0].trials[0]

    # Exercise Trial.run end-to-end: click first item on frame 1, press space to finish on frame 2
    frame_counter = {"n": 0}

    def fake_get_keys():
        frame_counter["n"] += 1
        return ["space"] if frame_counter["n"] >= 2 else []

    monkeypatch.setattr(exp_mod.event, "getKeys", fake_get_keys)
    # Click on the very first item once during frame 1
    clicked_once = {"done": False}

    def fake_pressed(poly):
        if not clicked_once["done"] and trial.items and poly is trial.items[0].poly:
            clicked_once["done"] = True
            return True
        return False

    exp.mouse.isPressedIn = mock.MagicMock(side_effect=fake_pressed)
    trial.run(exp, block_score=0, block_complete=False)

    exp.dataFile.close()
    exp.dataFileStim.close()

    found_csv = tmp_path / "data" / "demo" / f"{exp.fileName}_found.csv"
    stim_csv = tmp_path / "data" / "demo" / f"{exp.fileName}_stim.csv"

    df_found = pd.read_csv(found_csv)
    df_stim = pd.read_csv(stim_csv)

    assert list(df_found.columns) == [
        "person",
        "block",
        "condition",
        "trial",
        "attempt",
        "id",
        "found",
        "score",
        "item_class",
        "x",
        "y",
        "offset",
        "rt",
    ]
    assert len(df_found) == 1
    assert df_found["block"].iloc[0] == "block 1, high load"
    assert df_found["condition"].iloc[0] == "test2"
    assert df_found["rt"].iloc[0] == pytest.approx(1.25)

    assert list(df_stim.columns) == [
        "person",
        "block",
        "condition",
        "trial",
        "attempt",
        "id",
        "item_class",
        "x",
        "y",
        "offset",
    ]
    assert len(df_stim) > 0
    assert (df_stim["block"] == "block 1, high load").all()
    assert (df_stim["condition"] == "test2").all()


def test_plain_block_names_remain_unquoted(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    _prepare_exp_workspace(tmp_path, include_blocks=True, block_label="block1")
    exp_mod = _install_psychopy_stubs(monkeypatch)

    exp = exp_mod.Experiment("demo")
    trial = exp.blocks[0].trials[0]
    monkeypatch.setattr(exp_mod.event, "getKeys", lambda: ["space"])
    exp.mouse.isPressedIn = mock.MagicMock(return_value=False)
    trial.run(exp, block_score=0, block_complete=False)
    exp.dataFile.close()
    exp.dataFileStim.close()

    stim_text = (tmp_path / "data" / "demo" / f"{exp.fileName}_stim.csv").read_text()
    lines = stim_text.splitlines()
    assert lines[0] == "person,block,condition,trial,attempt,id,item_class,x,y,offset"
    assert ",block1,test2," in lines[1]
    assert '"block1"' not in lines[1]


def test_missing_blocks_csv_defaults_to_one_block_per_condition(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    _prepare_exp_workspace(tmp_path, include_blocks=False)

    # Add a second condition to confirm one default block is created per condition
    cond_path = tmp_path / "exp_config" / "demo" / "conditions.csv"
    cond_df = pd.read_csv(cond_path)
    cond_df["cond3"] = cond_df["cond2"].copy()
    cond_df.loc[cond_df["attribute"] == "label", "cond3"] = "test3"
    cond_df.to_csv(cond_path, index=False)

    exp_mod = _install_psychopy_stubs(monkeypatch)
    exp = exp_mod.Experiment("demo")
    assert exp.get_blocks(practice=True) == []
    exp.dataFile.close()
    exp.dataFileStim.close()

    assert len(exp.blocks) == 2
    assert {b.label for b in exp.blocks} == {"test2", "test3"}
    assert all(len(b.trials) == 2 for b in exp.blocks)
    assert exp.pblocks == []

    saved_blocks = tmp_path / "data" / "demo" / f"{exp.fileName}_blocks.csv"
    assert saved_blocks.is_file()
    saved_df = pd.read_csv(saved_blocks)
    assert "block0" in saved_df.columns and "block1" in saved_df.columns
