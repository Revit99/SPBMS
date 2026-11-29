from pathlib import Path

from fastapi.staticfiles import StaticFiles

from .main import app

web_directory = Path(__file__).resolve().parent.parent / "web"
app.mount("/", StaticFiles(directory=web_directory, html=True), name="frontend")
