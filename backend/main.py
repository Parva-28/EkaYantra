import os
from pathlib import Path
from fastapi import FastAPI
from .routes import api_router
from .snapshot import seed_if_empty
from .storage import Store


def create_app(data_dir=None, evaluation_provider=None, scene_provider=None):
    app = FastAPI(title="EkaYantra visual task factory", version="0.3.0")
    root = Path(data_dir or os.environ.get("EKAYANTRA_DATA_DIR", Path(__file__).parent / "data"))
    seed = os.environ.get("EKAYANTRA_SEED_DIR") or (Path(__file__).parent / "seed" if data_dir is None else None)
    if seed:
        seed_if_empty(root, seed)
    store = Store(root)
    app.state.store = store
    app.include_router(api_router(store, evaluation_provider, scene_provider))
    return app
