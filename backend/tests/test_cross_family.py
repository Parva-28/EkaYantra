import json

from backend import cross_family
from backend.storage import Store


class ScriptedVision:
    """Answers correctly, except a fixed reply for one question type."""

    def __init__(self, store, wrong_kind):
        self.store, self.wrong_kind = store, wrong_kind

    def predict(self, client, model, prompt, png):
        task = next(t for t in self.store.tasks() if t["question"] in prompt and self._png(t) == png)
        reply = "999" if task["questionType"] == self.wrong_kind else str(task["referenceAnswer"])
        return dict(prediction=reply, rawResponse=reply, providerModel=model, providerResponseId="r",
                    providerStatus="completed", finishReason="stop", usage={})

    def _png(self, task):
        return (self.store.images / f"{task['id']}.png").read_bytes()


def test_cross_family_generate_run_report_and_review(tmp_path, monkeypatch):
    store = Store(tmp_path / "data")
    monkeypatch.setattr(cross_family, "MANIFEST", tmp_path / "manifest.json")
    monkeypatch.setattr(cross_family, "REPORT", tmp_path / "results.json")
    monkeypatch.setattr(cross_family, "SCORECARD", tmp_path / "findings.md")
    monkeypatch.setattr(cross_family, "TASKS_PER_COMBINATION", 2)
    monkeypatch.setattr(cross_family, "combinations", lambda: [("bar-pie-charts", "bar-difference"), ("ecg-strips", "ecg-count")])
    model = cross_family.MISTRAL
    fake = dict(provider="NVIDIA Build", pause=0, settings={}, adapter=lambda: ScriptedVision(store, "ecg-count"))
    monkeypatch.setattr(cross_family, "models", lambda: {model: fake})

    cross_family.generate(store)
    assert cross_family.verify(store)
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    assert [len(e["imageSha256"]) for e in manifest["combinations"]] == [2, 2]

    cross_family.run(store, [model])
    cross_family.run(store, [model])  # completed experiments are not re-sent
    assert sum(len(cross_family.study_runs(store, e["experimentId"], model)) for e in manifest["combinations"]) == 2

    body = cross_family.report(store)
    assert body["gradeMismatches"] == 0
    assert body["totals"][model] == dict(correct=2, graded=4, unscorable=0, error=0, attempted=4)
    by_kind = {row["questionType"]: row["models"][model]["correct"] for row in body["rows"]}
    assert by_kind == {"bar-difference": 2, "ecg-count": 0}
    assert "| bar-pie-charts | bar-difference |" in (tmp_path / "findings.md").read_text(encoding="utf-8")

    page = cross_family.review_html(store, body)
    task = store.tasks(manifest["combinations"][0]["experimentId"])[0]
    assert f"images/{task['id']}.png" in page and f"images/{task['id']}.explanation.png" in page
    assert "<script" not in page
