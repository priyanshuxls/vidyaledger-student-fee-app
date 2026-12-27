import os

import uvicorn

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    host = "0.0.0.0" if os.environ.get("K_SERVICE") or os.environ.get("PORT") else "127.0.0.1"
    uvicorn.run("backend.main:app", host=host, port=port)
