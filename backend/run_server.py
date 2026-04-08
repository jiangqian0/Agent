import os
import sys

venv_python = os.path.join(
    os.path.dirname(__file__), "venv", "Scripts", "python.exe"
)
os.environ["PYTHONPATH"] = os.path.dirname(__file__)

import uvicorn
uvicorn.run(
    "app.main:app",
    host="127.0.0.1",
    port=8000,
    reload=False,
)
