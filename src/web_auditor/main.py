"""Entry point: `uv run web-auditor` or `uvicorn web_auditor.main:app`."""

import os

import uvicorn

from web_auditor.api import create_app

app = create_app()


def main() -> None:
    uvicorn.run(
        "web_auditor.main:app",
        host=os.environ.get("AUDITOR_HOST", "127.0.0.1"),
        port=int(os.environ.get("AUDITOR_PORT", "8000")),
    )


if __name__ == "__main__":
    main()
