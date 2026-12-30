"""Helps the scripts that run as jobs in Databricks."""

import asyncio
from concurrent.futures import ThreadPoolExecutor


def run(work):
    """A job already runs an event loop in its main thread, so the work gets one of its own. Prints
    from there never show up in Databricks, so print what this returns."""
    return ThreadPoolExecutor(1).submit(lambda: asyncio.run(work())).result()
