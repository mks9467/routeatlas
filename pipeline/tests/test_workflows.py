import json
import subprocess
import sys
from pathlib import Path

import yaml

WF = Path(__file__).resolve().parents[2] / ".github" / "workflows"


def load(name):
    wf = yaml.safe_load((WF / name).read_text())
    wf["on"] = wf.get("on", wf.get(True))   # PyYAML reads the bare key `on` as True
    return wf


def test_all_workflows_parse():
    for f in WF.glob("*.yml"):
        assert load(f.name)["jobs"]


def test_refresh_schedule_and_jobs():
    wf = load("refresh.yml")
    assert wf["on"]["schedule"][0]["cron"] == "17 3 1,15 * *"
    assert "workflow_dispatch" in wf["on"]
    assert set(wf["jobs"]) >= {"dates", "adsb-day", "build", "pages"}
    assert wf["jobs"]["adsb-day"]["with"]["max-parallel"] == 7
    assert wf["jobs"]["adsb-day"]["uses"] == "./.github/workflows/adsb-day.yml"
    assert wf["jobs"]["pages"]["uses"] == "./.github/workflows/pages.yml"


def test_backfill_jobs():
    wf = load("backfill.yml")
    assert wf["on"]["workflow_dispatch"]["inputs"]["months"]["default"] == "12"
    assert set(wf["jobs"]) >= {"dates", "adsb-day", "build"}
    assert wf["jobs"]["adsb-day"]["with"]["max-parallel"] == 20


def test_day_matrix_in_reusable_workflow():
    wf = load("adsb-day.yml")
    assert wf["jobs"]["day"]["strategy"]["matrix"]["day"] == "${{ fromJSON(inputs.days) }}"
    assert wf["jobs"]["day"]["strategy"]["max-parallel"] == "${{ inputs.max-parallel }}"


def test_pages_deploys_web_dir():
    wf = load("pages.yml")
    steps = wf["jobs"]["deploy"]["steps"]
    uses = [s.get("uses", "") for s in steps]
    assert any(u.startswith("actions/deploy-pages") for u in uses)
    upload = next(s for s in steps if s.get("uses", "").startswith("actions/upload-pages-artifact"))
    assert upload["with"]["path"] == "web"
    assert "workflow_call" in wf["on"]


def run_cli(*args):
    out = subprocess.run([sys.executable, "-m", "routeatlas_pipeline", *args], capture_output=True, text=True,
                         check=True, cwd=Path(__file__).resolve().parents[1])
    return json.loads(out.stdout)


def test_dates_command():
    latest = run_cli("dates", "--latest", "--today", "2026-12-18")
    assert latest == [f"2026-12-{d:02d}" for d in range(7, 14)]
    back = run_cli("dates", "--backfill", "12", "--today", "2026-12-18")
    assert len(back) == 84 and back[0] == "2025-12-08"


def test_wikipedia_is_sharded_before_build():
    for name in ("refresh.yml", "backfill.yml"):
        wf = load(name)
        assert wf["jobs"]["wiki"]["uses"] == "./.github/workflows/wiki-shards.yml"
        assert set(wf["jobs"]["build"]["needs"]) == {"adsb-day", "wiki"}
    shards = load("wiki-shards.yml")
    assert shards["jobs"]["shard"]["strategy"]["matrix"]["shard"] == list(range(8))
    assert "workflow_call" in shards["on"] and "workflow_dispatch" in shards["on"]
    build_steps = " ".join(s.get("run", "") for s in load("build-data.yml")["jobs"]["build"]["steps"])
    assert "routeatlas_pipeline wiki " not in build_steps and "wiki-merge" not in build_steps
    assert not (WF / "wiki.yml").exists()


def test_workflow_inputs_are_not_spliced_into_shell():
    for f in WF.glob("*.yml"):
        for job in load(f.name)["jobs"].values():
            for step in job.get("steps", []):
                assert "${{ inputs." not in step.get("run", ""), f"{f.name}: pass inputs through env"
