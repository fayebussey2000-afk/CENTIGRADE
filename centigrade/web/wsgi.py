"""Single-process production entry point for a Gunicorn threaded worker."""

import os

from centigrade.engine.game import Game

from .app import create_app


app, socketio = create_app(
    Game(),
    host_key=os.environ["CENTIGRADE_HOST_KEY"],
    secret_key=os.environ["CENTIGRADE_SECRET_KEY"],
    allowed_origins=os.environ["CENTIGRADE_ORIGIN"],
)
