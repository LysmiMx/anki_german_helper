import hashlib
import re
from typing import Optional


CASE_ABBREVIATIONS = {
    "nominativ": "nom",
    "akkusativ": "akk",
    "dativ": "dat",
    "genitiv": "gen",
}


def normalize_slug(text: str | None) -> str:
    """Normalize text to an ASCII slug for backend-computed StableIDs."""
    if text is None:
        return ""
    text = text.lower().strip()
    text = text.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    text = re.sub(r"[^\w\s]", "", text, flags=re.ASCII)
    text = re.sub(r"\s+", "_", text)
    return text.strip("_")


def abbreviate_case(case: str | None) -> str:
    """Convert German case name to StableID abbreviation."""
    if not case:
        return ""
    normalized = case.lower().strip()
    return CASE_ABBREVIATIONS.get(normalized, normalized[:3])


def content_hash(text: str) -> str:
    """Compute a 6-character hash over normalized production/collocation content."""
    normalized = normalize_slug(text)
    return hashlib.sha256(normalized.encode()).hexdigest()[:6]


def _prep_case_parts(preposition: str | None, case: str | None) -> tuple[str, str]:
    return normalize_slug(preposition), abbreviate_case(case)


def compute_stable_id(
    card_type: str,
    lemma: str,
    preposition: Optional[str] = None,
    case: Optional[str] = None,
    article: Optional[str] = None,
    plural: Optional[str] = None,
    collocation_slug: Optional[str] = None,
    source_sentence_ru: Optional[str] = None,
    target_sentence_de: Optional[str] = None,
    collocation_text: Optional[str] = None,
) -> str:
    """Compute the backend-controlled StableID for a validated card."""
    del article, plural

    lemma_slug = normalize_slug(lemma)

    if card_type == "verb_rektion":
        prep_slug, case_abbr = _prep_case_parts(preposition, case)
        return f"de_verb_rektion_{lemma_slug}_{prep_slug}_{case_abbr}"

    if card_type == "verb_production":
        prep_slug, case_abbr = _prep_case_parts(preposition, case)
        hash_text = f"{source_sentence_ru or ''}|{target_sentence_de or ''}"
        return f"de_verb_production_{lemma_slug}_{prep_slug}_{case_abbr}_h_{content_hash(hash_text)}"

    if card_type == "verb_wo_question":
        prep_slug, case_abbr = _prep_case_parts(preposition, case)
        return f"de_verb_wo_question_{lemma_slug}_{prep_slug}_{case_abbr}"

    if card_type == "verb_da_word":
        prep_slug, case_abbr = _prep_case_parts(preposition, case)
        return f"de_verb_da_word_{lemma_slug}_{prep_slug}_{case_abbr}"

    if card_type == "noun_article_plural":
        return f"de_noun_article_plural_{lemma_slug}"

    if card_type == "noun_collocation":
        coll_slug = normalize_slug(collocation_slug or collocation_text or "")
        hash_text = f"{source_sentence_ru or ''}|{collocation_text or ''}"
        return f"de_noun_collocation_{lemma_slug}_{coll_slug}_h_{content_hash(hash_text)}"

    if card_type == "adj_rektion":
        prep_slug, case_abbr = _prep_case_parts(preposition, case)
        return f"de_adj_rektion_{lemma_slug}_{prep_slug}_{case_abbr}"

    if card_type == "adj_production":
        prep_slug, case_abbr = _prep_case_parts(preposition, case)
        hash_text = f"{source_sentence_ru or ''}|{target_sentence_de or ''}"
        return f"de_adj_production_{lemma_slug}_{prep_slug}_{case_abbr}_h_{content_hash(hash_text)}"

    raise ValueError(f"Unknown card_type: {card_type}")
