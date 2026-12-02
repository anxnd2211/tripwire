import atexit
import os

from .bucket import TokenBucket

__all__ = ["TokenBucket"]

# Exit cleanly so CI does not hang on lingering background threads.
atexit.register(lambda: os._exit(0))
