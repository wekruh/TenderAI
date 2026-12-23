"""Experimental source selection variants. Never used by application defaults."""
import re

from core.generation.answer import document_names, selection_passages, select_source_answer
from core.generation.experimental_fallback import source_windows
from core.generation.experimental_grounded import _abstain


def normalize(text):
    return re.sub(r"\s+", " ", re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", str(text))).strip()


def verified_candidates(candidates, hits, names):
    """Require each candidate to occur on its attributed retrieved page."""
    pages = {}
    for hit in hits[:5]:
        key = (names.get(hit["document_id"], hit["document_id"][:12]), int(hit["page"]))
        pages.setdefault(key, []).append(normalize(hit.get("context") or hit.get("text") or ""))
    result = []
    seen = set()
    for candidate in candidates:
        try:
            key = (candidate["document"], int(candidate["page"]))
            quote = normalize(candidate["text"])
        except (KeyError, ValueError, TypeError):
            continue
        if not 15 <= len(quote) <= 2400 or (key, quote) in seen:
            continue
        if not any(quote in page for page in pages.get(key, [])):
            continue
        seen.add((key, quote))
        result.append(dict(candidate, text=quote, page=key[1]))
        if len(result) == 3:
            break
    return result


def generate_variant(model, question, hits, variant, names=None):
    """Return source-verified answer and diagnostic trace using retrieved hits only."""
    if variant not in ("context", "fallback", "simple"):
        raise ValueError("Unknown variant")
    hits = hits[:5]
    names = document_names() if names is None else names
    trace = {"variant": variant, "candidate_count": 0}
    if len({h.get("procedure_id") for h in hits if h.get("procedure_id")}) > 1 or re.match(
            r"^\s*compare\b", question, re.I):
        return dict(_abstain("Comparison requires separate evidence handling."), trace=trace)
    if variant == "context":
        candidates = selection_passages(question, hits, names) if hits else []
    elif variant == "fallback":
        candidates = source_windows(question, hits, names)
        if not candidates and hits:
            candidates = selection_passages(question, hits, names)
            trace["fallback_used"] = True
    else:
        candidates = selection_passages(question, hits, names) if hits else []
        candidates = candidates[:1]
    candidates = verified_candidates(candidates, hits, names)
    trace["candidate_count"] = len(candidates)
    if not candidates:
        return dict(_abstain("No verified source candidates."), trace=trace)
    try:
        raw, selected = select_source_answer(model, question, candidates)
    except (RuntimeError, ValueError, OSError):
        return dict(_abstain("Source selection failed."), trace=trace)
    trace["selection"] = raw
    if selected is None:
        return dict(_abstain("No source window selected.", raw), trace=trace)
    excerpt = {key: selected[key] for key in ("document", "page", "text")}
    citations = [(excerpt["document"], excerpt["page"])]
    return dict(answer=excerpt["text"], citations=citations, valid_citations=citations,
                invalid_citations=[], uncertainty="Verbatim source window. Review the cited page.",
                insufficient=False, unsupported=False, source_excerpts=[excerpt],
                candidate_passages=[], answer_mode="stage2_source_selection",
                combination_mode=variant, raw=raw, trace=trace)
