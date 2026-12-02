"""TodoCheck application package."""

from app.version import __version__
from app.controller import AppController  # noqa: E402

__all__ = ["AppController", "__version__"]
