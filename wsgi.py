"""WSGI entry point for a production server.

Gunicorn imports this module: `gunicorn wsgi:app`. `run.py` stays the local
development server.
"""

from ellastore import create_app

app = create_app()
