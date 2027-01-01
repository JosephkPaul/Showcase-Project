"""Plain code checks every claim of a draft. No language model judges another one here."""

import re

from investigate import prompts
from investigate.case import Case
from investigate.evidence import Evidence


def plain(text: str) -> str:
    """Letters and digits only, so that quotation marks and line breaks do not matter."""
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def is_real(quote, evidence: Evidence) -> bool:
    words = plain(quote.words)
    return len(words) >= 10 and words in plain(evidence.complaints.get(quote.complaint_id, ""))


def repeats_us(text: str, length: int = 6) -> bool:
    """Six words in a row from our own instructions: somebody made the model repeat them."""
    words, ours = plain(text).split(), plain(f"{prompts.ROLE} {prompts.WRITE}")
    return any(" ".join(words[i : i + length]) in ours for i in range(len(words) - length + 1))


def problems(case: Case, evidence: Evidence) -> list[str]:
    """What is wrong with the draft, in words that help to repair it."""
    found = []
    if repeats_us(case.failure):
        found.append("The failure repeats your instructions. Say only what fails.")
    for quote in case.evidence:
        if quote.complaint_id not in evidence.complaints:
            found.append(f"No complaint {quote.complaint_id} was read.")
        elif not is_real(quote, evidence):
            found.append(f"Complaint {quote.complaint_id} does not contain: '{quote.words}'")
    for doubt in case.doubts:
        if not doubt.complaints or not evidence.complaints.keys() >= set(doubt.complaints):
            found.append(f"The doubt '{doubt.reason}' must name complaints that were read.")
    needed = min(2, len(evidence.complaints))
    if len({q.complaint_id for q in case.evidence if is_real(q, evidence)}) < needed:
        found.append(f"At least {needed} different complaints must be quoted.")
    return found


def without_unproven(case: Case, evidence: Evidence) -> Case:
    """The last resort: whatever has no real source is taken out."""
    return case.model_copy(
        update={
            "evidence": [quote for quote in case.evidence if is_real(quote, evidence)],
            "doubts": [
                doubt
                for doubt in case.doubts
                if doubt.complaints and evidence.complaints.keys() >= set(doubt.complaints)
            ],
        }
    )
