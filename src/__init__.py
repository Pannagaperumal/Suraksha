"""Suraksha: AI Agent Trust Layer."""

__version__ = "0.1.0"
__author__ = "Suraksha Team"
__email__ = "team@suraksha.ai"

from .api.main import app
from .sdk.guard import guard

__all__ = ["app", "guard"]
