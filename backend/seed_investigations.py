"""Create explicitly labeled investigation fixtures on an existing frozen benchmark."""
from pathlib import Path
from types import SimpleNamespace

from .storage import Store
from .investigations import start, execute, runs
from .tests.mock_app import MockVisionProvider


class InvestigationFixtures(MockVisionProvider):
    def options(self):
        return {"provider":"Mock fixture provider","models":["mock/investigation-fixture"]}

    def predict(self, client, model, prompt, png):
        from io import BytesIO
        from PIL import Image
        image=Image.open(BytesIO(png)).convert("RGB")
        hidden=all(lo==hi for lo,hi in image.getextrema())
        if hidden:
            answer="I cannot tell from this image."
        else:
            # Scripted fixture output deliberately guesses Yes. It is displayed as a fixture.
            answer="Yes"
        return self.response(model,answer)


def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment")
    args=parser.parse_args()
    store=Store(Path(__file__).with_name("data"))
    provider=InvestigationFixtures()
    for kind in ("blind","route"):
        run,created=start(store,args.experiment,SimpleNamespace(kind=kind,model="mock/investigation-fixture"),
                          f"investigation-demo-v1-{kind}",provider)
        if created:
            execute(store,provider,run)
        print(kind,run["id"],run["status"],"Fixture responses only")


if __name__=="__main__":
    main()
