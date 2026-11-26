"""
Entry point.

    python run.py                    # start the development server on http://127.0.0.1:5000
    flask --app run db upgrade       # apply database migrations
    flask --app run seed             # create the fictional sample workspace
"""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

from backend.app import create_app  # noqa: E402  (must load .env first)

app = create_app(os.environ.get("FLASK_ENV_NAME", "development"))

if __name__ == "__main__":
    # debug=False by default: the Werkzeug debugger must never be exposed.
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)),
            debug=os.environ.get("FLASK_DEBUG") == "1")
