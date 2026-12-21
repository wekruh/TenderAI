"""Offline intent routing using a small, generic latent semantic space.

No tender questions or reference answers are used to construct the space.
NumPy is optional. Without it semantic routing abstains.
"""
from functools import lru_cache
from importlib.util import find_spec
import re

# Independent examples describe field meanings, not tender content.
_SPECS = {
    "contract_dates": (r"contract dates\s*\(estimated\)", (
        "When is the contract expected to start and end",
        "What are the estimated start and finish dates of the contract",
        "How long is the planned contract period")),
    "contract_value": (r"(?:total value\s*\(estimated\)|estimated total value)", (
        "What is the estimated total contract value",
        "How much money is the procurement worth including and excluding VAT",
        "What is the anticipated contract value before tax")),
    "contract_location": (r"contract locations?", (
        "Where will the contract be delivered",
        "What geographical locations are listed for the contract",
        "Which regions are specified as contract locations")),
    "category": (r"main procurement category", (
        "What is the main procurement category",
        "Is the procurement classified as goods services or works",
        "Which category of procurement is specified")),
    "procedure": (r"procedure type", (
        "What type of procurement procedure is used",
        "Which procedure type is specified",
        "Is the competition open restricted or competitive")),
    "enquiry_deadline": (r"deadline for (?:submitting )?enquir(?:y|ies)|enquiry deadline", (
        "When must suppliers submit questions",
        "What is the deadline for submitting enquiries",
        "By when are clarifications due")),
    "submission_deadline": (r"tender submission deadline", (
        "When are tenders due for submission",
        "What is the closing date for bids",
        "By what deadline must the tender be submitted")),
    "language": (r"languages? (?:that may be used for (?:the )?submission|for submission)|submission languages?", (
        "Which languages may bidders use for submission",
        "In what language should bids be written",
        "What language is permitted for tender responses")),
    "award_page": (r"award criteria", (
        "On which page are the award criteria",
        "Where is the award criteria section located",
        "What page contains the award criteria")),
    "award_decision": (r"award decision date\s*\(estimated\)", (
        "When is the estimated award decision date",
        "What date is the contract award decision expected",
        "When will the award decision be made")),
    "electronic_submission": (r"(?:electronic submission|tenders may be submitted electronically)", (
        "How should tenders be submitted electronically",
        "What electronic submission method is required",
        "Which online portal accepts the bids")),
    "notice_identifier": (r"notice identifier", (
        "What is the notice identifier",
        "Which identifier belongs to the published notice",
        "What reference number identifies the notice")),
    "reference": (r"reference number|procurement reference", (
        "What is the procurement reference number",
        "Which reference identifies the procurement",
        "What is the buyer reference")),
}
_STOP = set("a an the is are be for of in on to what which when where how by will should may must can as and or its their this that".split())
_ALIASES = {"bids": "tender", "bid": "tender", "tenders": "tender", "responses": "submission",
            "enquiries": "enquiry", "questions": "enquiry", "question": "enquiry",
            "clarifications": "enquiry", "closing": "deadline", "due": "deadline",
            "finish": "end", "finishs": "end", "written": "language", "regions": "location",
            "locations": "location", "geographical": "location"}


def semantic_available():
    """Check dependency availability before a scored semantic run."""
    return find_spec("numpy") is not None


def _clean(question):
    return re.sub(r'"[^"]*"|“[^”]*”', " ", question).lower()


def _words(text):
    return [_ALIASES.get(w, w) for w in re.findall(r"[a-z]+", text) if w not in _STOP]


def _descriptor(intent, q):
    return {"intent": intent, "label": _SPECS[intent][0],
            "endpoint": ("start" if re.search(r"\bstart\b", q) and not re.search(r"\bend\b", q)
                         else "end" if re.search(r"\bend\b", q) and not re.search(r"\bstart\b", q)
                         else None) if intent == "contract_dates" else None,
            "vat": bool(re.search(r"\bvat\b", q))}


def _safe(q):
    # Avoid changing the requested subject, polarity or role.
    if re.search(r"\b(?:enquir(?:y|ies)|questions|clarifications)\b", q) and re.search(
            r"\b(?:tender|tenders|bid|bids|submission)\b", q):
        return False
    if re.search(r"\b(?:supplier|bidder|contractor)\b.*\breference\b", q):
        return False
    return not re.search(r"\b(?:not|never|except|without|unless|actual|actually|final|"
                         r"bank|account|organisation|organization|supplier number|budget|"
                         r"cannot|isn.t|aren.t|"
                         r"winning|probability|eligibility|compare|versus|vs)\b", q)


def _compatible(intent, q):
    """Require the requested answer type and modality to fit the field."""
    electronic = bool(re.search(r"\b(?:electronic(?:ally)?|online|digital(?:ly)?|portal)\b", q))
    language = bool(re.search(r"\b(?:languages?|written|written in)\b", q))
    identifier = bool(re.search(r"\b(?:identifier|identifiers|number|reference|identify|identifies)\b", q))
    date = bool(re.search(r"\b(?:when|date|dates|deadline|due|closing)\b", q))
    permission = bool(re.search(r"\b(?:can|may|allowed|permitted|possible)\b", q))
    if electronic:
        return intent == "electronic_submission" and not language and not identifier and not date
    if intent == "electronic_submission":
        return False
    if language:
        return intent == "language" and not identifier and not date
    if intent == "language":
        return False
    if identifier:
        return intent in ("notice_identifier", "reference") and not date
    if intent in ("notice_identifier", "reference"):
        return False
    if date:
        return intent in ("contract_dates", "enquiry_deadline", "submission_deadline",
                          "award_decision")
    if permission:
        return False
    return True


def rule_route(question):
    q = _clean(question)
    if not _safe(q):
        return None
    patterns = {
        "contract_dates": r"estimated contract (?:start and end dates|dates|period|start date|end date)",
        "contract_value": r"estimated (?:total )?contract values?",
        "contract_location": r"contract locations?",
        "category": r"main procurement category",
        "procedure": r"procedure type|what procurement procedure|what (?:type of )?procurement procedure",
        "enquiry_deadline": r"enquir(?:y|ies) deadline|deadline for (?:submitting )?enquir(?:y|ies)",
        "submission_deadline": r"tender submission deadline",
        "language": r"language.*(?:submission|submit)",
        "award_page": r"(?:which|what) page.*award criteria",
        "award_decision": r"award decision date",
        "electronic_submission": r"electronic submission",
        "notice_identifier": r"notice identifier",
        "reference": r"procurement reference",
    }
    matches = [k for k, pattern in patterns.items() if re.search(r"\b(?:" + pattern + r")\b", q)]
    return _descriptor(matches[0], q) if len(matches) == 1 else None


@lru_cache(maxsize=1)
def _space():
    import numpy as np
    docs = [(key, _words(s)) for key, (_, examples) in _SPECS.items() for s in examples]
    vocab = sorted({word for _, words in docs for word in words})
    index = {word: i for i, word in enumerate(vocab)}
    x = np.zeros((len(docs), len(vocab)), dtype=np.float64)
    for row, (_, words) in enumerate(docs):
        for word in set(words):
            x[row, index[word]] = 1
    idf = np.log((1 + len(docs)) / (1 + (x > 0).sum(axis=0))) + 1
    x *= idf
    x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12)
    _, _, vt = np.linalg.svd(x, full_matrices=False)
    basis = vt[:min(24, len(vt))].T
    projected = x @ basis
    projected /= np.maximum(np.linalg.norm(projected, axis=1, keepdims=True), 1e-12)
    return np, index, idf, basis, projected, [key for key, _ in docs]


def route(question, method="semantic"):
    if method == "rule":
        return rule_route(question)
    if method != "semantic":
        raise ValueError("method must be rule or semantic")
    q = _clean(question)
    if not _safe(q):
        return None
    try:
        np, index, idf, basis, docs, keys = _space()
    except ImportError:
        return None
    words = set(_words(q))
    x = np.zeros(len(index), dtype=np.float64)
    for word in words:
        if word in index:
            x[index[word]] = idf[index[word]]
    if not x.any():
        return None
    vector = x @ basis
    length = np.linalg.norm(vector)
    if length < 1e-12:
        return None
    scores = docs @ (vector / length)
    best = {key: max(float(score) for score, k in zip(scores, keys) if k == key) for key in _SPECS}
    ranked = sorted(best, key=best.get, reverse=True)
    if best[ranked[0]] < 0.40 or best[ranked[0]] - best[ranked[1]] < 0.10:
        return None
    # Explicit rule matches cannot be overridden by a different semantic class.
    literal = rule_route(q)
    if literal and literal["intent"] != ranked[0]:
        return None
    intent = ranked[0]
    if not _compatible(intent, q):
        return None
    if intent == "reference" and re.search(r"\b(?:supplier|bidder|contractor)\b", q):
        return None
    if re.search(r"\bvat\b", q) and intent != "contract_value":
        return None
    if intent == "award_page" and not re.search(r"\b(?:page|pages)\b", q):
        return None
    if intent == "contract_dates" and re.search(r"\bhow long\b|\bduration\b", q):
        return None
    if intent == "language" and not re.search(r"\b(?:tender|tenders|bid|bids|bidders?|submission|submit|submitted)\b", q):
        return None
    if intent == "reference" and re.search(r"\bnotice\b", q):
        return None
    return _descriptor(intent, q)
