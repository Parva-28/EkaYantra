"""Build the current submission from allowlisted source and focused synthetic evidence."""
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from . import cross_family, judge_summary
from .storage import Store
from .snapshot import shareable_ids, write_snapshot
from .submission_audit import PRIMARY, PILOT, HOSTED, HOLDOUT, inspect
from .judge_package import make_judge_package, verify_package
from .visual_readback import audit_html, blind_form, hosted_case


def main():
    root=Path(__file__).resolve().parent.parent
    submission=root/"submission"
    store=Store(root/"backend/data")
    audit=inspect(store)
    if any(c["status"]!="passed" for c in audit["checks"]):
        raise SystemExit("Fix audit failures before packaging.")
    (submission/"requirement-evidence.json").write_text(json.dumps(audit,indent=2),encoding="utf-8")
    report=dict(experiment=store.experiment(PRIMARY),tasks=store.tasks(PRIMARY),evaluations=store.evaluations(PRIMARY))
    judge=make_judge_package(store,report)
    verify_package(BytesIO(judge))
    (submission/"investigations-judge-package.zip").write_bytes(judge)
    destination=submission/"EkaYantra-submission.zip"
    pending=submission/".EkaYantra-submission.zip.tmp"
    studies=[(study,cross_family.report(store,study)) for study in cross_family.STUDIES.values() if study.manifest_path.is_file()]
    judge_summary.OUTPUT.write_text(judge_summary.render(audit,*(judge_summary.load(n) for n in ("cross-family-results.json","difficulty-sweep-results.json"))),encoding="utf-8")
    with TemporaryDirectory() as tmp, ZipFile(pending,"w",compression=ZIP_DEFLATED) as package:
        seed=Path(tmp)/"seed"
        write_snapshot(store,seed,shareable_ids(store))
        for path in sorted(seed.rglob("*")):
            if path.is_file():
                package.write(path,"source/backend/seed/"+path.relative_to(seed).as_posix())
        package.write(judge_summary.OUTPUT,"READ-IN-2-MINUTES.html")
        for study,body in studies:
            folder=study.slug+"/"
            package.writestr(folder+"review.html",cross_family.review_html(store,body))
            for row in body["rows"]:
                for task in store.tasks(row["experimentId"]):
                    for suffix in (".png",".explanation.png"):
                        package.write(store.images/(task["id"]+suffix),f"{folder}images/{task['id']}{suffix}")
            for path in (study.report_path,study.findings_path):
                package.write(path,folder+path.name)
                package.write(path,"source/submission/"+path.name)
        source_files=[]
        for folder in ("src","public","benchmarks"):
            source_files.extend(p for p in (root/folder).rglob("*") if p.is_file())
        source_files.extend(p for p in (root/"backend").rglob("*.py") if not any(part in (".venv","data","__pycache__") for part in p.parts))
        source_files.extend(p for p in (root/"backend/families/assets").rglob("*") if p.is_file())
        for filename in ("README.md","AGENTS.md","package.json","package-lock.json","tsconfig.json","next.config.ts","next-env.d.ts","eslint.config.mjs","compose.yaml","Dockerfile",".dockerignore",".gitignore",".env.example","backend/Dockerfile","backend/requirements.txt","start-local-vision.ps1","pytest.ini"):
            source_files.append(root/filename)
        for filename in ("PROBLEM-AND-SOLUTION.md","REQUIREMENTS-AUDIT.md","requirement-evidence.json","visual-readback.json"):
            source_files.append(submission/filename)
        for path in sorted(set(source_files)):
            if path.is_file():
                package.write(path,"source/"+path.relative_to(root).as_posix())
        with ZipFile(BytesIO(judge)) as evidence:
            for name in evidence.namelist():
                contents = evidence.read(name)
                if name=="review.html":
                    text=contents.decode("utf-8")
                    links=('<p><a href="READ-IN-2-MINUTES.html"><strong>Read in two minutes</strong></a></p>'
                           '<p><a href="evidence/hosted-controlled/case.html">Inspect one failed link and two real replies</a>'
                           ' &middot; <a href="EkaYantra-walkthrough.mp4">Watch the walkthrough</a></p>'
                           '<p><a href="evidence/hosted-controlled/review.html#hosted-match">Matched hosted model results</a>'
                           ' &middot; <a href="evidence/holdout/review.html">Unseen holdout results</a>'
                           ' &middot; <a href="independent-review.html">Independent diagram review</a></p>'
                           '<p><a href="cross-family/review.html">Cross-family study: every image family across five models</a>'
                           ' &middot; <a href="difficulty-sweep/review.html">Difficulty sweep: easy, medium and hard</a></p>')
                    contents=text.replace("<h1>Controlled Network Benchmark</h1>","<h1>Controlled Network Benchmark</h1>"+links,1).encode("utf-8")
                package.writestr(name,contents)
        for eid, label in ((HOLDOUT,"holdout"),(HOSTED,"hosted-controlled")):
            secondary = dict(experiment=store.experiment(eid),tasks=store.tasks(eid),evaluations=store.evaluations(eid))
            review = make_judge_package(store,secondary,include_submission=False)
            verify_package(BytesIO(review))
            with ZipFile(BytesIO(review)) as evidence:
                for name in evidence.namelist():
                    package.writestr(f"evidence/{label}/{name}",evidence.read(name))
            if eid == HOSTED:
                prefix = f"evidence/{label}/"
                record = (submission / "visual-readback.json").read_bytes()
                package.writestr(prefix + "visual-readback.json", record)
                package.writestr(prefix + "visual-readback.html", audit_html(secondary["tasks"], json.loads(record)))
                package.writestr(prefix + "case.html", hosted_case(secondary))
                blind = blind_form(store, secondary["tasks"]).encode("utf-8")
                (submission / "independent-review.html").write_bytes(blind)
                package.writestr("independent-review.html", blind)
        movie = submission / "EkaYantra-walkthrough.mp4"
        if not movie.is_file():
            movie = root.parent / movie.name  # Extracted release keeps the video beside review.html.
        package.write(movie, "EkaYantra-walkthrough.mp4")
        for filename in ("EkaYantra_Submission.mp4", "EkaYantra_Submission.srt", "EkaYantra_Voiceover.txt",
                         "EkaYantra_Full_Walkthrough.mp4", "EkaYantra_Full_Walkthrough.srt",
                         "EkaYantra_Full_Walkthrough_Voiceover.txt", "Shot-list.md",
                         "EkaYantra_Benchmark_Demo.mp4", "EkaYantra_Benchmark_Demo.srt",
                         "EkaYantra_Benchmark_Demo_Voiceover.txt", "Benchmark-demo-shots.md"):
            name = f"video/{filename}"
            asset = submission / name
            if not asset.is_file():
                asset = root.parent / name
            package.write(asset, name)
        for eid,label in ((PILOT,"hosted-pilot"),):
            exp=store.experiment(eid)
            evidence=dict(experiment=exp,tasks=store.tasks(eid),evaluations=store.evaluations(eid))
            package.writestr(f"evidence/{label}/results.json",json.dumps(evidence,indent=2))
            for task in evidence["tasks"]:
                for suffix in (".png",".explanation.png"):
                    package.write(store.images/(task["id"]+suffix),f"evidence/{label}/images/{task['id']}{suffix}")
        package.writestr("START-HERE.txt",
            "EkaYantra submission\n\nShort on time? Open READ-IN-2-MINUTES.html first: headline results and three things to try.\n"
            "Open review.html to inspect the controlled network study offline.\n"
            "For a single example, open evidence/hosted-controlled/case.html. Show the saved replies, then reveal proof.\n"
            "Start with video/EkaYantra_Benchmark_Demo.mp4 (the network benchmark, 1:41). The longer film is video/EkaYantra_Submission.mp4; for all pages open video/EkaYantra_Full_Walkthrough.mp4.\n"
            "task.html follows one benchmark task from the clean image to the verified answer and every saved reply.\n"
            "Matching captions, voiceover scripts and Shot-list.md are in the video directory.\n"
            "Watch EkaYantra-walkthrough.mp4 for the same example and measured results.\n"
            "For an independent human review, send ONLY independent-review.html to a new reader.\n"
            "They can return diagram-review.json. From source run: python -m backend.visual_readback ../evidence/hosted-controlled PATH_TO_RETURNED_JSON\n"
            "For the shared-input hosted scores and the two excluded replies, open evidence/hosted-controlled/review.html.\n"
            "Open challenge.html for the interactive challenge.\n"
            "Open cross-family/review.html for all 20 image families across five models; CROSS-FAMILY-FINDINGS.md has the scorecard.\n"
            "Open difficulty-sweep/review.html to see where accuracy falls as tasks get harder; DIFFICULTY-SWEEP-FINDINGS.md has the table.\n"
            "Read PROBLEM-AND-SOLUTION.md, then REQUIREMENTS-AUDIT.md for the supplied criteria.\n\n"
            "The source folder contains the current project. source/backend/seed holds every saved synthetic study and run;\n"
            "a fresh backend copies it into its data folder on first start. Uploaded images are excluded.\n"
            "Follow source/README.md to run the website. No provider key is required to review saved results.\n"
            "Local model weights and provider credentials are entered separately when running new evaluations.\n")
        for name in package.namelist():
            if any(part in (".env.local",".runtime","node_modules",".venv") for part in Path(name).parts):
                raise ValueError("A private configuration or runtime directory entered the package.")
    os.replace(pending,destination)
    print(destination,destination.stat().st_size,"bytes")
    print("Offline evidence verified. Focused saved-data snapshot included. Provider credentials excluded.")


if __name__=="__main__":
    main()
