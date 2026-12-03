"""Web 版入口：python web_main.py 然后浏览器打开 http://127.0.0.1:8000"""

import uvicorn

from reader.web.server import create_app

app = create_app()

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
