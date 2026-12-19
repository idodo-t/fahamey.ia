"""Lance FahameyAI : python run.py  ->  http://127.0.0.1:8000"""
import os
import threading
import webbrowser

import uvicorn

if __name__ == "__main__":
    host, port = os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "8000"))
    if os.environ.get("NO_BROWSER") != "1":
        threading.Timer(1.5, lambda: webbrowser.open(f"http://{host}:{port}")).start()
    uvicorn.run("backend.main:app", host=host, port=port, reload=False)
