"""Plain code checks every claim of a draft. No language model judges another one here."""

import re

from investigate.case import Case
from investigate.evidence import Evidence


def plain(text: str) -> str:
    """Letters and digits only, so that quotation marks and line breaks do not matter."""
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def is_real(quote, evidence: Evidence) -> bool:
    words = plain(quote.words)
    return len(words) >= 10 and words in plain(evidence.complaints.get(quote.complaint_id, ""))


def problems(case: Case, evidence: Evidence) -> list[str]:
    """What is wrong with the draft, in words that help to repair it."""
    found = []
    for quote in case.evidence:
        if quote.complaint_id not in evidence.complaints:
            found.append(f"No complaint {quote.complaint_id} was read.")
        elif not is_real(quote, evidence):
            found.append(f"Complaint {quote.complaint_id} does not contain: '{quote.words}'")
    for recall in case.recalls:
        if recall.campaign not in evidence.recalls:
            found.append(f"No recall {recall.campaign} was found by the search.")
    needed = min(2, len(evidence.complaints))
    if len({q.complaint_id for q in case.evidence if is_real(q, evidence)}) < needed:
        found.append(f"At least {needed} different complaints must be quoted.")
    if case.advice == "already recalled" and not covering(case, evidence):
        found.append("'already recalled' needs a recall of this vehicle with the same failure.")
    return found


def covering(case: Case, evidence: Evidence) -> list[str]:
    """Recalls of this vehicle that describe the same failure."""
    return [
        r.campaign
        for r in case.recalls
        if r.same_failure and evidence.recalls.get(r.campaign, {}).get("where") == "this vehicle"
    ]


def without_unproven(case: Case, evidence: Evidence) -> Case:
    """The last resort: whatever has no real source is taken out."""
    kept = case.model_copy(
        update={
            "evidence": [quote for quote in case.evidence if is_real(quote, evidence)],
            "recalls": [r for r in case.recalls if r.campaign in evidence.recalls],
        }
    )
    if kept.advice == "already recalled" and not covering(kept, evidence):
        kept.advice = "wait"
    return kept
