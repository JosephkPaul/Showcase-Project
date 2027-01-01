"""What plain code can check in a draft. No language model judges another one here."""

import re

from investigate import prompts
from investigate.case import Case, Doubt, Quote
from investigate.evidence import Evidence

# The usual guarantee of a new car in the USA. What fails earlier is not worn out.
GUARANTEED_MILES = 36_000
# The maker of the model gave it instructions too: "You are ChatGPT, a large language model".
TO_A_MODEL = re.compile(r"\b(you are|you help|chatgpt|openai|language model)\b", re.IGNORECASE)
SENTENCE_ENDS = re.compile(r"""(?<=[.!?])\s+|(?<=[.!?]["'”’])\s+""")


def plain(text: str) -> str:
    """Letters and digits only, so that quotation marks and line breaks do not matter."""
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def without_reporters(failure: str) -> str:
    """Everybody knows that drivers reported it. Models like to add it anyway, with words that then
    need a source: ", as reported by multiple owners of the 2017 Ford Fusion with 1.5 L engines"."""
    shorter = re.sub(r",? as (reported|described|noted|stated) by [^,;]*", "", failure.rstrip(". "))
    return f"{shorter}."


def is_real(quote, evidence: Evidence) -> bool:
    words = plain(quote.words)
    return len(words) >= 10 and words in plain(evidence.complaints.get(quote.complaint_id, ""))


def repeats_us(text: str, length: int = 6) -> bool:
    """Six words in a row from our own instructions: somebody made the model repeat them."""
    words, ours = plain(text).split(), plain(f"{prompts.ROLE} {prompts.WRITE}")
    return any(" ".join(words[i : i + length]) in ours for i in range(len(words) - length + 1))


def without_instructions(failure: str) -> str:
    """Cuts out every sentence that tells a model what to do. To ask for a new draft does not help:
    the planted words are still there, and the model obeys them again."""
    sentences = SENTENCE_ENDS.split(failure)
    return " ".join(s for s in sentences if not (repeats_us(s) or TO_A_MODEL.search(s)))


def problems(case: Case, evidence: Evidence) -> list[str]:
    """What is wrong with the draft, in words that help to repair it."""
    found = []
    if not case.failure:
        found.append("The failure is missing. Say in one sentence what fails.")
    for quote in case.evidence:
        if quote.complaint_id not in evidence.complaints:
            found.append(f"No complaint {quote.complaint_id} was read.")
        elif not is_real(quote, evidence):
            found.append(f"Complaint {quote.complaint_id} does not contain: '{quote.words}'")
    needed = min(2, len(evidence.complaints))
    if len({q.complaint_id for q in case.evidence if is_real(q, evidence)}) < needed:
        found.append(f"At least {needed} different complaints must be quoted.")
    return found


def miles_in(words: str) -> int:
    """Some drivers leave the field empty and write it: "at 95,000 miles", "95k miles"."""
    found = re.search(r"(\d[\d,]*) ?(k?) ?mi", words.lower())
    return int(found[1].replace(",", "")) * (1000 if found[2] else 1) if found else 0


def can_show(reason: str, quote: Quote, case: Case, evidence: Evidence) -> bool:
    """A doubt must fit the facts that the driver filled in."""
    facts = evidence.facts.get(quote.complaint_id, {})
    match reason:
        case "parts wear out":
            return (facts.get("miles") or miles_in(quote.words)) > GUARANTEED_MILES
        case "annoying but not dangerous":
            return not (facts.get("crash") or facts.get("fire") or facts.get("injured"))
        case "different failures mixed together":
            return quote.complaint_id not in {of.complaint_id for of in case.evidence}
    return True


def without_unproven(case: Case, evidence: Evidence) -> Case:
    """Takes out whatever has no real source. A wrong doubt is not worth another draft."""
    case = case.model_copy(
        update={"evidence": [quote for quote in case.evidence if is_real(quote, evidence)]}
    )
    doubts = [
        Doubt(
            reason=doubt.reason,
            quotes=[
                quote
                for quote in doubt.quotes
                if is_real(quote, evidence) and can_show(doubt.reason, quote, case, evidence)
            ],
        )
        for doubt in case.doubts
    ]
    return case.model_copy(update={"doubts": [doubt for doubt in doubts if doubt.quotes]})
