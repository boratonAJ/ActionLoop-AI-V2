"""Conservative wording checks, not a natural-language causal verifier.

Only a complete developer-approved limitation passage is exempted from the
existing keyword rule. A negation, disclaimer prefix, or fact-token insertion
never exempts the rest of a passage. No provider text is logged.
"""
from __future__ import annotations
import re

VERSION = "live-claims-2"
FACT_TOKEN = re.compile(r"\{\{(F\d+)\}\}")
PASSAGE_FIELDS = frozenset({"summary", "observations", "possible_explanations",
                           "uncertainties", "recommended_next_steps"})
# The original prohibited expressions are retained; named groups identify the
# matching policy rule without disclosing a model-generated phrase or sentence.
BLOCKED = re.compile(
    r"\b(?:(?P<guarantee_word>guaranteed)|(?P<proof_word>proven)|"
    r"(?P<savings_label>verified\s+savings)|(?P<cause_verb>caused|causes)|"
    r"(?P<causal_proof_phrase>causal\s+proof))\b", re.I)
RULES = frozenset(BLOCKED.groupindex)

# These are full, fixed disclaimers, NOT fragment/prefix replacements.
# No arbitrary subject, metric, trailing clause, quotation or embedded fact
# token is allowed in an exemption. Normalization is case/whitespace only,
# plus one optional final period.
APPROVED_LIMITATIONS = (
    "These observations do not establish a causal effect.",
    "This is not causal proof.",
    "These observations are not causal proof.",
    "These findings are not causal proof.",
    "This is an observed relationship, not causal proof.",
    "Causation has not been proven.",
    "A causal relationship has not been proven.",
    "A causal effect has not been proven.",
    "The cause of the observed change has not been proven.",
    "An intervention effect has not been proven.",
    "Benefits are not guaranteed.",
    "Improvement is not guaranteed.",
    "Results are not guaranteed.",
    "Outcomes are not guaranteed.",
    "These figures are not verified savings.",
    "Verified savings have not been established.",
    "This analysis does not establish what caused the observed changes.",
    "The evidence does not establish what caused the observed changes.",
)

def _normalize(text: str) -> str:
    normalized = " ".join(text.split()).casefold()
    return normalized[:-1] if normalized.endswith(".") else normalized

_APPROVED = frozenset(_normalize(text) for text in APPROVED_LIMITATIONS)

class ClaimLanguageError(ValueError):
    """Fixed message and content-free, allowlisted rule location."""
    def __init__(self, field: str, index: int | None, rule: str):
        super().__init__("Unsupported definitive claim")
        self.field = field if field in PASSAGE_FIELDS else "unknown"
        self.index = index if type(index) is int and 0 <= index < 8 else None
        self.rule = rule if rule in RULES else "unknown"


def validate_claim_language(text: str, *, field: str, index: int | None = None) -> None:
    """Apply the existing lexical safeguard, with exact safe-limitation cases.

Facts are resolved by the caller, which must still validate schema, references,
source authorization, numbers, links, markup, and malformed placeholders.
Passing this check is NOT evidence of causal validity or general truthfulness.
"""
    match = BLOCKED.search(FACT_TOKEN.sub("", text))
    if not match:
        return
    if not FACT_TOKEN.search(text) and _normalize(text) in _APPROVED:
        return
    raise ClaimLanguageError(field, index, match.lastgroup or "unknown")


PROMPT_GUIDANCE = (
    " Causal-language contract: describe observed patterns, not established causes. "
    "For uncertainties, prefer a supplied fact whose category is uncertainties, inserted as a complete fact token. "
    "Or use this exact standalone limitation: These observations do not establish a causal effect. "
    "Do not write guaranteed, proven, verified savings, caused, causes, or causal proof in other model-authored prose, "
    "including negated variations; use the supplied uncertainty facts or the exact limitation instead. "
    "A negation, a hedge, or a disclaimer elsewhere does not authorize an unsupported affirmative claim. "
    "Every passage still requires its relevant fact_ids and selected evidence sources. "
    "Do not copy document conclusions as verified causal findings or treat synthetic scenarios as real company results."
)
