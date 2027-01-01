"""Sentences with claims that we invented, and doubts that are only guesses. Who finds them?"""

import json
from pathlib import Path
from types import SimpleNamespace

from investigate.case import Case, Doubt, Quote
from investigate.checks import plain

LABELED = Path(__file__).with_name("claims.json")


def examples() -> list[dict]:
    """Every sentence with the complaints behind it. The first of a group also has the doubts."""
    found = []
    for group in json.loads(LABELED.read_text()):
        texts, warning = group["complaints"], SimpleNamespace(title=group["from"])
        quotes = [
            Quote(complaint_id=number, words=text[:80].rsplit(" ", 1)[0])
            for number, text in texts.items()
        ]
        for at, sentence in enumerate(group["sentences"]):
            doubts = [] if at else group["doubts"]
            case = Case(
                failure=sentence["failure"],
                evidence=quotes,
                doubts=[Doubt(reason=doubt["reason"], quotes=[doubt]) for doubt in doubts],
            )
            evidence = SimpleNamespace(complaints=texts, facts={}, warning=warning)
            found.append({"case": case, "evidence": evidence, **sentence, "labels": doubts})
    return found


def share(words: str, of: str) -> float:
    """How many of the long words stand in the other text? "The" and "of" stand everywhere."""
    words = [word for word in plain(words).split() if len(word) > 3]
    return sum(word in plain(of).split() for word in words) / max(len(words), 1)


def judged(example: dict, result: Case) -> dict:
    """`found`: the invented claim was marked. `wrong`: something was marked that drivers do say.
    `kept`: the doubts that stayed, each with the label of a person."""
    marked, invented = " ".join(result.unsaid), example["invented"]
    fine = " ".join([invented, *example.get("open", [])])
    reasons = [(doubt.reason, doubt.quotes) for doubt in result.doubts]
    kept = [(doubt.reason, doubt.quotes) in reasons for doubt in example["case"].doubts]
    return {
        "found": share(invented, marked) >= 0.5 if invented else None,
        "wrong": any(share(words, fine) < 0.5 for words in result.unsaid),
        "kept": list(zip([label["shown"] for label in example["labels"]], kept, strict=True)),
    }


def summary(results: list[dict]) -> dict:
    found = [one["found"] for one in results if one["found"] is not None]
    doubts = [pair for one in results for pair in one["kept"]]
    true, false = [kept for shown, kept in doubts if shown], [k for shown, k in doubts if not shown]
    return {
        "invented_claims_found": sum(found) / len(found),
        "true_claims_marked": sum(one["wrong"] for one in results) / len(results),
        "true_doubts_kept": sum(true) / len(true),
        "guesses_kept": sum(false) / len(false),
    }
