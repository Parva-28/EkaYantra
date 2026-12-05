"""Loopback-only demo provider with scripted responses and isolated storage."""
from io import BytesIO
from itertools import count
from PIL import Image, ImageColor, ImageDraw
import os
from tempfile import mkdtemp
from weakref import WeakKeyDictionary

from backend.evaluation import ProviderError
from backend.families.networks import INACTIVE
from backend.main import create_app


class MockVisionProvider:
    models = ("mock/vision-a", "mock/vision-b")
    controlled_models = ("mock/no-on-failure", "mock/always-yes")
    answers = {
        models[0]: ("Yes", "No", "No", "Yes", "Yes", "Maybe", "No", "No", "No", "Yes", "Yes", "No"),
        models[1]: ("Yes", "Yes", "Yes", "Yes", "Yes", "Yes", "Yes", "Yes"),
    }

    def __init__(self):
        self.calls = WeakKeyDictionary()

    def options(self):
        return {"provider": "Mock provider", "models": list(self.models + self.controlled_models)}

    def predict(self, client, model, prompt, png):
        if model in self.controlled_models:
            with Image.open(BytesIO(png)) as image:
                sees_failed_link = ImageColor.getrgb(INACTIVE) in image.convert("RGB").getdata()
            answer = "No" if model == self.controlled_models[0] and sees_failed_link else "Yes"
            return self.response(model, answer)
        index = next(self.calls.setdefault(client, count()))
        if index >= len(self.answers[model]):
            raise ProviderError("Simulated request failure.", stop=True)
        answer = self.answers[model][index]
        if "gross sales" in prompt.lower():
            answer = "Feb" if model == self.models[0] else "Mar"
        elif "what colour is the cat" in prompt.lower():
            answer = "black" if model == self.models[0] else "white"
        return self.response(model, answer)

    @staticmethod
    def response(model, answer):
        return {
            "prediction": answer,
            "rawResponse": f" {answer} ",
            "providerModel": model,
            "providerStatus": "completed",
            "finishReason": "stop",
            "usage": {"total_tokens": 100},
        }


class MockSceneProvider:
    """A known black cat shape for reproducible annotation and grading checks."""
    def generate(self, prompt):
        image = Image.new("RGB", (480, 320), "#eee6d8")
        draw = ImageDraw.Draw(image)
        draw.ellipse((155,135,315,282), fill="#191b20")
        draw.polygon([(164,115),(160,53),(206,88),(259,84),(302,52),(299,121)],fill="#191b20")
        draw.ellipse((160,78,304,183),fill="#191b20")
        for x in (200,264):
            draw.ellipse((x-6,115,x+6,124),fill="#cfdf91")
        draw.polygon([(225,137),(239,137),(232,144)], fill="#daafa3")
        draw.arc((273,145,368,269), 275, 98, fill="#191b20", width=14)
        out = BytesIO()
        image.save(out, format="PNG")
        return out.getvalue()


def create_mock_app():
    root = os.environ.get("EKAYANTRA_MOCK_DATA_DIR") or mkdtemp(prefix="ekayantra-mock-")
    return create_app(root, evaluation_provider=MockVisionProvider(), scene_provider=MockSceneProvider())

