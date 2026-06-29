"""Command plugins.

Each plugin exposes a ``register(router)`` function that binds one or more
command names to async handlers. The app calls every plugin's register on
startup.
"""

from . import custom, plan, soul

PLUGINS = [soul, plan, custom]

__all__ = ["PLUGINS", "soul", "plan", "custom"]
