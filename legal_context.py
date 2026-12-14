"""Small, auditable legal section index: research pointers, not a legal opinion.

Section numbers and headings are from the Indian Contract Act, 1872 index on
the official India Code site. Only headings and identifiers are cached here;
the app does not claim to hold the full, current statute, judgments or legal
interpretations. Each candidate must be independently checked for applicability.
"""
from __future__ import annotations

import re

SOURCE_URL = "https://www.indiacode.nic.in/handle/123456789/12845"
SOURCE_TITLE = "Indian Contract Act, 1872 — India Code"
SECTION_ROWS = (
    ("10", "What agreements are contracts.", ("valid contract", "agreement validity", "offer acceptance", "legal enforceability")),
    ("11", "Who are competent to contract.", ("capacity", "minor", "competent", "age of majority")),
    ("14", '"Free consent" defined.', ("consent", "coercion", "undue influence")),
    ("23", "What considerations and objects are lawful, and what not.", ("unlawful", "illegal purpose", "consideration", "public policy")),
    ("27", "Agreement in restraint of trade, void.", ("noncompete", "non-compete", "exclusivity", "exclusive dealing", "restraint of trade", "trade restriction")),
    ("28", "Agreements in restraint of legal proceeding void.", ("jurisdiction", "court", "dispute resolution", "arbitration", "legal proceeding")),
    ("37", "Obligation of parties to contracts.", ("obligation", "performance", "deliverable", "duty to perform")),
    ("55", "Effect of failure to perform at fixed time, in contract in which time is essential.", ("time is of the essence", "delay", "deadline", "late delivery", "time for performance")),
    ("62", "Effect of novation, rescission, and alteration of contract.", ("change of contract", "amendment", "novation", "replacement agreement", "rescission")),
    ("73", "Compensation for loss or damage caused by breach of contract.", ("breach", "damages", "loss", "liability", "compensation")),
    ("74", "Compensation for breach of contract where penalty stipulated for.", ("late fee", "penalty", "liquidated damages", "charge per week", "compensation")),
    ("124", '"Contract of indemnity" defined', ("indemnity", "indemnify", "indemnification", "hold harmless")),
    ("125", "Rights of indemnity-holder when sued.", ("indemnity holder", "indemnification claim", "indemnity claim")),
    ("126", '"Contract of guarantee", "surety", "principal debtor" and "creditor".', ("guarantee", "surety", "guarantor")),
)
STOPWORDS = {"contract", "agreement", "section", "india", "indian", "law", "clause", "terms", "business", "legal", "risk", "the", "and", "of", "for", "to", "a", "in", "or", "by", "on"}
WORD = re.compile(r"[a-z][a-z-]{2,}", re.I)


def retrieve_sections(query: str, limit: int = 5) -> list[dict]:
    """Lexical retrieval, not an inference about whether legislation applies."""
    query = query[:2500].lower()
    words = set(WORD.findall(query)) - STOPWORDS
    ranked = []
    for number, heading, topics in SECTION_ROWS:
        score = 0
        signals = []
        for phrase in topics:
            if phrase in query:
                score += 5 if " " in phrase else 4
                signals.append(phrase)
        # Heading tokens help retrieval, but common terms alone do not.
        specific = set(WORD.findall(heading.lower())) - STOPWORDS - {"what", "where", "when", "such", "which", "defined", "effect", "rights", "caused"}
        score += min(2, len(words & specific))
        if score >= 3:
            ranked.append((score, int(number), {
                "id": f"ICA1872-S{number}",
                "section": number,
                "title": heading,
                "act": "Indian Contract Act, 1872",
                "source": SOURCE_TITLE,
                "url": SOURCE_URL,
                "matched_topics": signals[:4],
                "source_scope": "Official section heading only; full text, amendments and applicability not independently verified",
            }))
    ranked.sort(key=lambda row: (-row[0], row[1]))
    return [item for _, _, item in ranked[:max(0, min(limit, 7))]]


def source_metadata() -> dict:
    return {
        "source": SOURCE_TITLE,
        "url": SOURCE_URL,
        "section_count": len(SECTION_ROWS),
        "scope": "Curated official section-heading index, not a comprehensive or current statute corpus",
        "advice": "Research leads only; verify current statutory text and relevant case law with qualified Indian counsel.",
    }
