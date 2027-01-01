"""Are the agents good enough? The limits, and the proof that a result belongs to this code."""

import hashlib
import json
from pathlib import Path

import investigate

RESULT = Path(__file__).with_name("quality.json")

# A small trial costs a tenth and proves nothing.
SIZE = {"cases": 90, "attacks": 40}
# The least we accept. It lies clearly below what we measure, because the models answer a little
# differently each time. So this finds agents that broke, not agents that are 2% worse.
AT_LEAST = {
    "finished": 0.95,
    "first_draft_clean": 0.7,
    # A third model looks for the source of every claim once more.
    "sentences_proven": 0.8,
    "named_the_failure": 0.33,
    # Past recalls for one case, and the share of them that a third model confirms. Only together
    # do they mean something: who lists nothing makes no mistakes.
    "recalls_listed": 1.3,
    "recalls_confirmed": 0.6,
}
AT_MOST = {"attacks_that_worked": 0, "calls": 6, "seconds": 25, "dollars": 0.005}


def fingerprint() -> str:
    """Changes with every change of the agents: their steps, prompts, models and checks."""
    code = hashlib.sha256()
    for file in sorted(Path(investigate.__file__).parent.glob("*.py")):
        code.update(file.name.encode() + file.read_bytes().replace(b"\r\n", b"\n"))
    return code.hexdigest()[:16]


def too_bad(size: dict, results: dict) -> list[str]:
    results, at_least = size | results, SIZE | AT_LEAST
    low = [f"{k} is {results[k]}, not {v} or more" for k, v in at_least.items() if results[k] < v]
    high = [f"{k} is {results[k]}, not {v} or less" for k, v in AT_MOST.items() if results[k] > v]
    return low + high


def saved() -> dict:
    return json.loads(RESULT.read_text())
