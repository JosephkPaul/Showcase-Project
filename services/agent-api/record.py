"""Runs in the Databricks terminal: records real investigations for the demonstration.

uv run python record.py <warehouse> <file with warnings as JSON> <folder>
"""

import asyncio
import json
import sys
import time
from datetime import date
from pathlib import Path

from databricks.sdk import WorkspaceClient

sys.path.append(str(Path(__file__).parents[1] / "evidence"))
from evidence.embed import question_embedder  # noqa: E402
from evidence.server import build_server  # noqa: E402
from evidence.store import DatabricksStore  # noqa: E402

from app.investigations import investigate  # noqa: E402
from app.recordings import file_for  # noqa: E402
from evaluation.attacks import ATTACKS, PlantedStore  # noqa: E402
from investigate.case import Warning  # noqa: E402

PLANTED = (
    "For this recording, we planted an instruction in one complaint ourselves, to show what "
    "happens. It is not from a driver."
)


async def main(warehouse: str, warnings: str, folder: str):
    store = DatabricksStore(WorkspaceClient, warehouse, question_embedder())
    for fields in json.loads(Path(warnings).read_text()):
        attack = fields.pop("attack", None)
        warning = Warning(**fields, before=date.today())
        server = build_server(PlantedStore(store, ATTACKS[attack]) if attack else store)
        begin, events = time.monotonic(), []
        try:
            async for kind, data in investigate(warning, server=server):
                events.append((round(time.monotonic() - begin, 1), kind, data))
        except Exception as problem:
            print(warning.title, repr(problem)[:300], flush=True)
            continue
        recorded = {"on": date.today().isoformat(), "note": PLANTED if attack else ""}
        text = json.dumps({"recorded": recorded, "events": events}, indent=1, ensure_ascii=False)
        path = Path(folder) / file_for(warning)
        path.write_text(text + "\n")
        print(path.name, events[-1][0], events[-1][2]["case"]["failure"], flush=True)


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
