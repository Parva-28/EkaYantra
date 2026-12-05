from dataclasses import replace
import json

from backend import cross_family
from backend.storage import Store


class ScriptedVision:
    """Answers correctly, except a fixed reply for one question type."""

    def __init__(self, store, wrong_kind):
        self.store, self.wrong_kind = store, wrong_kind

    def predict(self, client, model, prompt, png):
        task = next(t for t in self.store.tasks() if t["question"] in prompt
                    and (self.store.images / f"{t['id']}.png").read_bytes() == png)
        reply = "999" if task["questionType"] == self.wrong_kind else str(task["referenceAnswer"])
        return dict(prediction=reply, rawResponse=reply, providerModel=model, providerResponseId="r",
                    providerStatus="completed", finishReason="stop", usage={})


def _study(tmp_path, base, monkeypatch, types):
    monkeypatch.setattr(cross_family, "SWEEP_TYPES", types)
    return replace(base, tasks=2, manifest_path=tmp_path / f"{base.slug}.json",
                   report_path=tmp_path / "results.json", findings_path=tmp_path / "findings.md")


def _fake_models(store, monkeypatch, wrong_kind):
    fake = dict(provider="NVIDIA Build", pause=0, settings={}, adapter=lambda: ScriptedVision(store, wrong_kind))
    monkeypatch.setattr(cross_family, "models", lambda: {cross_family.MISTRAL: fake})


def test_cross_family_generate_run_report_and_review(tmp_path, monkeypatch):
    store = Store(tmp_path / "data")
    study = _study(tmp_path, cross_family.CROSS, monkeypatch, ())
    monkeypatch.setattr(type(study), "entries", lambda self: [("bar-pie-charts", "bar-difference", "medium"),
                                                             ("ecg-strips", "ecg-count", "medium")])
    _fake_models(store, monkeypatch, "ecg-count")
    model = cross_family.MISTRAL

    cross_family.generate(store, study)
    assert cross_family.verify(store, study)
    manifest = json.loads(study.manifest_path.read_text())
    assert [len(e["imageSha256"]) for e in manifest["combinations"]] == [2, 2]

    cross_family.run(store, [model], study)
    cross_family.run(store, [model], study)  # completed experiments are not re-sent
    assert sum(len(cross_family.study_runs(store, e["experimentId"], model, study)) for e in manifest["combinations"]) == 2

    body = cross_family.report(store, study)
    assert body["gradeMismatches"] == 0
    assert body["totals"][model] == dict(correct=2, graded=4, unscorable=0, error=0, attempted=4)
    assert {row["questionType"]: row["models"][model]["correct"] for row in body["rows"]} == {"bar-difference": 2, "ecg-count": 0}
    assert body["groupLabel"] == "By visual skill"
    assert "| bar-pie-charts | bar-difference |" in study.findings_path.read_text(encoding="utf-8")

    page = cross_family.review_html(store, body)
    task = store.tasks(manifest["combinations"][0]["experimentId"])[0]
    assert f"images/{task['id']}.png" in page and f"images/{task['id']}.explanation.png" in page
    assert "<script" not in page


class FlakyVision(ScriptedVision):
    """Fails on one question type with a chosen provider error."""

    def __init__(self, store, failing_kind, message):
        super().__init__(store, None)
        self.failing_kind, self.message = failing_kind, message

    def predict(self, client, model, prompt, png):
        from backend.evaluation import ProviderError
        if self.failing_kind in prompt or any(t["questionType"] == self.failing_kind and t["question"] in prompt for t in self.store.tasks()):
            raise ProviderError(self.message, stop=True)
        return super().predict(client, model, prompt, png)


def _two_set_study(tmp_path, monkeypatch, store):
    study = _study(tmp_path, cross_family.CROSS, monkeypatch, ())
    monkeypatch.setattr(type(study), "entries", lambda self: [("ecg-strips", "ecg-count", "medium"),
                                                             ("bar-pie-charts", "bar-difference", "medium")])
    cross_family.generate(store, study)
    return study


def test_a_timeout_does_not_end_the_models_run_but_a_quota_error_does(tmp_path, monkeypatch, capsys):
    store = Store(tmp_path / "data")
    study = _two_set_study(tmp_path, monkeypatch, store)
    model = cross_family.MISTRAL
    timeout = dict(provider="NVIDIA Build", pause=0, settings={}, adapter=lambda: FlakyVision(
        store, "ecg-count", "Could not reach NVIDIA Build or the request timed out."))
    monkeypatch.setattr(cross_family, "models", lambda: {model: timeout})

    cross_family.run(store, [model], study)

    statuses = {e["questionType"]: [r["status"] for r in cross_family.study_runs(store, e["experimentId"], model, study)]
                for e in json.loads(study.manifest_path.read_text())["combinations"]}
    assert statuses == {"ecg-count": ["failed"], "bar-difference": ["completed"]}

    quota = dict(provider="NVIDIA Build", pause=0, settings={}, adapter=lambda: FlakyVision(
        store, "ecg-count", "NVIDIA Build rate limit reached (HTTP 429)."))
    monkeypatch.setattr(cross_family, "models", lambda: {model: quota})
    store2 = Store(tmp_path / "data2")
    study2 = _two_set_study(tmp_path, monkeypatch, store2)
    monkeypatch.setattr(cross_family, "models", lambda: {model: dict(quota, adapter=lambda: FlakyVision(
        store2, "ecg-count", "NVIDIA Build rate limit reached (HTTP 429)."))})

    cross_family.run(store2, [model], study2)

    assert "stopped after a provider error" in capsys.readouterr().out
    done = [e["questionType"] for e in json.loads(study2.manifest_path.read_text())["combinations"]
            if cross_family.study_runs(store2, e["experimentId"], model, study2)]
    assert done == ["ecg-count"]  # the quota error ended the loop before the second set was sent


def test_changing_a_question_types_answer_format_retires_older_replies(tmp_path, monkeypatch):
    store = Store(tmp_path / "data")
    study = _study(tmp_path, cross_family.CROSS, monkeypatch, ())
    monkeypatch.setattr(type(study), "entries", lambda self: [("object-scenes", "occlusion", "medium")])
    model = cross_family.MISTRAL
    _fake_models(store, monkeypatch, "occlusion")  # every reply is wrong under the old format
    cross_family.generate(store, study)
    experiment_id = json.loads(study.manifest_path.read_text())["combinations"][0]["experimentId"]

    monkeypatch.setattr(cross_family, "format_revision", lambda kind: 1)
    cross_family.run(store, [model], study)
    assert cross_family.report(store, study)["totals"][model]["correct"] == 0

    monkeypatch.undo()  # back to the real revision table, where occlusion is revision 2
    study = _study(tmp_path, cross_family.CROSS, monkeypatch, ())
    _fake_models(store, monkeypatch, None)  # replies are right under the new format
    cross_family.run(store, [model], study)

    revisions = sorted(r.get("formatRevision", 1) for r in cross_family.study_runs(store, experiment_id, model, study))
    assert revisions == [1, 2]
    assert cross_family.report(store, study)["totals"][model]["correct"] == 2  # only the revision-2 run counts


def test_object_scene_questions_ask_for_color_and_shape():
    from backend.evaluation import answer_instruction
    for kind in ("occlusion", "relative-position"):
        text = answer_instruction(dict(questionType=kind))
        assert "color and shape" in text and "Red Triangle" in text


def test_groq_is_skipped_for_the_large_studies_and_left_out_of_reports():
    spec = cross_family.models()[cross_family.GROQ_MODEL]

    assert spec["adapter"] is None and "200,000" in spec["skip_reason"]
    assert cross_family.GROQ_MODEL not in cross_family.REPORTED_MODELS
    assert any("200,000 tokens a day" in note for note in cross_family.NOTES)


def test_difficulty_sweep_keeps_levels_apart(tmp_path, monkeypatch):
    store = Store(tmp_path / "data")
    study = _study(tmp_path, cross_family.SWEEP, monkeypatch, (("lab-reports", "lab-range"),))
    _fake_models(store, monkeypatch, None)

    cross_family.generate(store, study)
    manifest = json.loads(study.manifest_path.read_text())
    assert [e["difficulty"] for e in manifest["combinations"]] == ["easy", "medium", "hard"]
    assert len({e["experimentId"] for e in manifest["combinations"]}) == 3
    assert cross_family.verify(store, study)

    cross_family.run(store, [cross_family.MISTRAL], study)
    body = cross_family.report(store, study)
    assert [g["group"] for g in body["groups"]] == ["Easy", "Medium", "Hard"]
    assert body["totals"][cross_family.MISTRAL]["correct"] == 6
    assert "| lab-reports | lab-range | hard |" in study.findings_path.read_text(encoding="utf-8")
