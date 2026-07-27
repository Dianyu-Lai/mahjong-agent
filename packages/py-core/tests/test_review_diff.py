import json
import shutil
import sys
from pathlib import Path

import pytest

from mahjong_agent.api.session_manager import SessionManager
from mahjong_agent.engines.config import EXTERNAL_ENGINE_ENV
from mahjong_agent.review import ReviewError, diff_recording_dirs
from mahjong_agent.review.recording_review import generate_recording_review
from mahjong_agent.review.review_cli import main as review_cli_main


BOT_DIR = Path(__file__).parent / "fixtures" / "mjai_bots"


def bot_command(name: str) -> list[str]:
    return [sys.executable, str(BOT_DIR / name)]


def start_event(tehais: list[str] | None = None) -> dict:
    return {
        "type": "start_kyoku",
        "bakaze": "E",
        "kyoku": 1,
        "honba": 0,
        "kyotaku": 0,
        "oya": 0,
        "scores": [25000, 25000, 25000, 25000],
        "tehais": [
            tehais
            or [
                "4m",
                "5m",
                "1p",
                "2p",
                "3p",
                "5p",
                "5p",
                "1s",
                "2s",
                "3s",
                "E",
                "E",
                "E",
            ],
            [],
            [],
            [],
        ],
        "dora_marker": "4m",
    }


def tenpai_event() -> dict:
    return start_event(
        [
            "1m",
            "2m",
            "3m",
            "8m",
            "9m",
            "2p",
            "3p",
            "4p",
            "5s",
            "6s",
            "7s",
            "E",
            "E",
        ]
    )


def create_recording(
    root: Path,
    *,
    actor: int = 0,
    engine: str | dict = "mock",
    event: dict | None = None,
) -> Path:
    manager = SessionManager()
    session_id = manager.create_session(
        actor=actor,
        engine=engine,
        recording={"enabled": True, "directory": str(root)},
    )
    manager.apply_raw_event(session_id, event or start_event())
    return Path(manager.recording_info(session_id)["path"])


def copy_recording(source: Path, target_root: Path, name: str) -> Path:
    target = target_root / name
    shutil.copytree(source, target)
    return target


def read_manifest(recording_dir: Path) -> dict:
    return json.loads((recording_dir / "manifest.json").read_text(encoding="utf-8"))


def write_manifest(recording_dir: Path, manifest: dict) -> None:
    (recording_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )


def append_jsonl(path: Path, payload: dict) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")


def rewrite_first_step(recording_dir: Path, updates: dict) -> None:
    steps_path = recording_dir / "steps.jsonl"
    step = json.loads(steps_path.read_text(encoding="utf-8").splitlines()[0])
    analysis = step["result"]["agent_analysis"]
    rule_analysis = analysis["rule_analysis"]
    if "shanten" in updates:
        rule_analysis["shanten"]["best"] = updates["shanten"]
    if "waits" in updates:
        rule_analysis["waits"] = updates["waits"]
    if "total_ukeire" in updates:
        rule_analysis["total_ukeire"] = updates["total_ukeire"]
    if "discard_options" in updates:
        rule_analysis["discard_options"] = updates["discard_options"]
    if "recommendation" in updates:
        analysis["recommended_action"] = updates["recommendation"]
    if "event" in updates:
        step["event"] = updates["event"]
    steps_path.write_text(
        json.dumps(step, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def diff_paths(report: dict) -> set[str]:
    return {item["path"] for item in report["diffs"]}


def severities_for(report: dict, path: str) -> set[str]:
    return {item["severity"] for item in report["diffs"] if item["path"] == path}


def test_identical_recordings_produce_empty_diff(tmp_path: Path) -> None:
    baseline = create_recording(tmp_path / "recordings")
    candidate = copy_recording(baseline, tmp_path, "candidate")

    report = diff_recording_dirs(baseline, candidate).to_dict()

    assert report["ok"] is True
    assert report["changed"] is False
    assert report["diffs"] == []


def test_event_count_mismatch_is_breaking(tmp_path: Path) -> None:
    baseline = create_recording(tmp_path / "recordings")
    candidate = copy_recording(baseline, tmp_path, "candidate")
    append_jsonl(candidate / "events.jsonl", {"type": "dora", "dora_marker": "5m"})
    manifest = read_manifest(candidate)
    manifest["event_count"] = 2
    write_manifest(candidate, manifest)

    report = diff_recording_dirs(baseline, candidate).to_dict()

    assert report["ok"] is False
    assert "breaking" in severities_for(report, "event_count")


def test_step_count_mismatch_is_breaking(tmp_path: Path) -> None:
    baseline = create_recording(tmp_path / "recordings")
    candidate = copy_recording(baseline, tmp_path, "candidate")
    first_step = json.loads((candidate / "steps.jsonl").read_text(encoding="utf-8"))
    first_step["sequence"] = 2
    append_jsonl(candidate / "steps.jsonl", first_step)
    manifest = read_manifest(candidate)
    manifest["step_count"] = 2
    write_manifest(candidate, manifest)

    report = diff_recording_dirs(baseline, candidate).to_dict()

    assert report["ok"] is False
    assert "breaking" in severities_for(report, "step_count")
    assert "breaking" in severities_for(report, "regression.passed")


def test_actor_mismatch_is_breaking(tmp_path: Path) -> None:
    baseline = create_recording(tmp_path / "recordings")
    candidate = copy_recording(baseline, tmp_path, "candidate")
    manifest = read_manifest(candidate)
    manifest["actor"] = 1
    write_manifest(candidate, manifest)

    report = diff_recording_dirs(baseline, candidate).to_dict()

    assert report["ok"] is False
    assert "breaking" in severities_for(report, "actor")


def test_structural_issue_count_increase_is_breaking(tmp_path: Path) -> None:
    baseline = create_recording(tmp_path / "recordings")
    candidate = copy_recording(baseline, tmp_path, "candidate")
    manifest = read_manifest(candidate)
    manifest["event_count"] = 99
    write_manifest(candidate, manifest)

    report = diff_recording_dirs(baseline, candidate).to_dict()

    assert report["ok"] is False
    assert "breaking" in severities_for(report, "issues.count")


def test_engine_invalid_count_increase_is_breaking(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    baseline = create_recording(tmp_path / "baseline")
    monkeypatch.setenv(EXTERNAL_ENGINE_ENV, "1")
    candidate = create_recording(
        tmp_path / "candidate-root",
        engine={
            "kind": "mjai-process",
            "command": bot_command("illegal_discard_bot.py"),
            "timeout_seconds": 1.0,
        },
    )

    report = diff_recording_dirs(baseline, candidate).to_dict()

    assert report["ok"] is False
    assert "breaking" in severities_for(report, "engine_decisions.invalid_count")


def test_shanten_waits_and_ukeire_changes_are_warnings(tmp_path: Path) -> None:
    baseline = create_recording(tmp_path / "baseline")
    candidate = copy_recording(baseline, tmp_path, "candidate")
    baseline_shanten = generate_recording_review(baseline).to_dict()["shanten"]["last"]
    rewrite_first_step(
        candidate,
        {
            "shanten": baseline_shanten + 1,
            "waits": [{"tile": "1m", "tile_kind": 0, "remaining": 4}],
            "total_ukeire": 123,
        },
    )

    report = diff_recording_dirs(baseline, candidate).to_dict()

    assert "warning" in severities_for(report, "shanten")
    assert "warning" in severities_for(report, "waits")
    assert "warning" in severities_for(report, "ukeire")


def test_discard_option_summary_change_is_warning(tmp_path: Path) -> None:
    baseline = create_recording(tmp_path / "baseline")
    candidate = copy_recording(baseline, tmp_path, "candidate")
    rewrite_first_step(
        candidate,
        {
            "discard_options": [
                {
                    "tile": "9s",
                    "tile_kind": 26,
                    "resulting_shanten": 0,
                    "best_types": ["normal"],
                    "waits": [],
                    "ukeire": [],
                    "total_effective_tiles": 8,
                }
            ]
        },
    )

    report = diff_recording_dirs(baseline, candidate).to_dict()

    assert "warning" in severities_for(report, "discard_options")


def test_recommendation_shape_match_change_is_warning(tmp_path: Path) -> None:
    baseline = create_recording(tmp_path / "baseline")
    candidate = copy_recording(baseline, tmp_path, "candidate")
    shape_options = [
        {
            "tile": "4m",
            "tile_kind": 3,
            "resulting_shanten": 0,
            "best_types": ["normal"],
            "waits": [],
            "ukeire": [],
            "total_effective_tiles": 8,
        }
    ]
    rewrite_first_step(baseline, {"discard_options": shape_options})
    rewrite_first_step(
        candidate,
        {
            "discard_options": shape_options,
            "recommendation": {
                "action_type": "dahai",
                "tile": "1m",
                "tile_kind": 0,
            },
        },
    )

    report = diff_recording_dirs(baseline, candidate).to_dict()

    assert "warning" in severities_for(report, "recommendation_shape")


def test_actual_action_summary_change_is_warning(tmp_path: Path) -> None:
    baseline = create_recording(tmp_path / "baseline")
    candidate = copy_recording(baseline, tmp_path, "candidate")
    rewrite_first_step(
        baseline,
        {"event": {"type": "dahai", "actor": 0, "pai": "1m"}},
    )
    rewrite_first_step(
        candidate,
        {"event": {"type": "dahai", "actor": 0, "pai": "9s"}},
    )

    report = diff_recording_dirs(baseline, candidate).to_dict()

    assert "warning" in severities_for(report, "actual_actions")


def test_cli_diff_outputs_json_and_pretty_json(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    baseline = create_recording(tmp_path / "recordings")
    candidate = copy_recording(baseline, tmp_path, "candidate")

    assert review_cli_main(["diff", str(baseline), str(candidate)]) == 0
    compact = capsys.readouterr().out
    assert json.loads(compact)["ok"] is True

    assert review_cli_main(["diff", str(baseline), str(candidate), "--pretty"]) == 0
    pretty = capsys.readouterr().out
    assert "\n  " in pretty
    assert json.loads(pretty)["changed"] is False


def test_cli_diff_reports_outputs_json(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    baseline = create_recording(tmp_path / "recordings")
    candidate = copy_recording(baseline, tmp_path, "candidate")
    baseline_report_path = tmp_path / "baseline-report.json"
    candidate_report_path = tmp_path / "candidate-report.json"
    baseline_report_path.write_text(
        json.dumps(generate_recording_review(baseline).to_dict()),
        encoding="utf-8",
    )
    candidate_report_path.write_text(
        json.dumps(generate_recording_review(candidate).to_dict()),
        encoding="utf-8",
    )

    assert review_cli_main(
        ["diff-reports", str(baseline_report_path), str(candidate_report_path)]
    ) == 0
    assert json.loads(capsys.readouterr().out)["diffs"] == []


def test_missing_artifact_uses_review_loader_error(tmp_path: Path) -> None:
    baseline = create_recording(tmp_path / "recordings")
    candidate = copy_recording(baseline, tmp_path, "candidate")
    (candidate / "manifest.json").unlink()

    with pytest.raises(ReviewError, match="manifest.json"):
        diff_recording_dirs(baseline, candidate)
