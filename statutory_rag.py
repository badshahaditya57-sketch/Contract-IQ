"""Offline, section-cited full-text legal retrieval for ContractIQ.

No embeddings or paid APIs are needed for retrieval. The corpus is versioned and
limited to Acts actually packaged in data/laws/*.json; the system never assumes
it indexes every Indian law. RAG passages are not legal conclusions.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

CORPUS_DIR = Path(__file__).resolve().parent / "data" / "laws"
WORD = re.compile(r"[a-z]+|\d+[a-z]?", re.I)
STOP = set("""a an and are as at be been by can does for from has have how i if in is it law laws legal
of on or that the their these this those to under was were what when where which who why with would
india indian act acts section sections contract agreements agreement shall such herein whereby said
may any all than its into only relevant applicable relate relating please tell explain""".split())
GLOSSARY = {
    "indemnification": "indemn", "indemnify": "indemn", "indemnity": "indemn",
    "indemnities": "indemn", "penalty": "penalt", "penalties": "penalt",
    "damages": "damage", "damaged": "damage", "compensation": "compensat",
    "compensatory": "compensat", "compensate": "compensat",
    "breaching": "breach", "breached": "breach", "liabilities": "liability",
    "guarantees": "guarantee", "guarantor": "guarantee",
    "noncompete": "restraint", "non-compete": "restraint",
}
RISK_TOPIC_HINTS = {
    "indemn": ["124", "125"], "penalt": ["74"], "liquidated": ["74"],
    "breach": ["73", "74"], "damage": ["73", "74"], "liability": ["73"],
    "restraint": ["27"], "exclusive": ["27"], "guarantee": ["126"],
    "consent": ["13", "14"], "coercion": ["15"], "fraud": ["17"],
    "validity": ["10"], "competent": ["11"], "capacity": ["11"],
}
MAX_QUESTION = 1200


def normalize(term: str) -> str:
    t = term.lower()
    if t in GLOSSARY:
        return GLOSSARY[t]
    if t.startswith("indemn"):
        return "indemn"
    if t.startswith("compensat"):
        return "compensat"
    if t.startswith("penalt"):
        return "penalt"
    if t.endswith("ies") and len(t) > 5:
        return t[:-3] + "y"
    if t.endswith("s") and len(t) > 5 and not t.endswith("ss"):
        return t[:-1]
    return t


def tokens(value: str) -> list[str]:
    return [normalize(t) for t in WORD.findall(value.lower()) if len(t) > 1 and t not in STOP]


def _parts(text: str, max_chars: int = 1350) -> list[str]:
    """Word-boundary chunks with small overlap for long statutory sections."""
    normalized = re.sub(r"[ \t]+", " ", text).strip()
    if not normalized:
        return []
    if len(normalized) <= max_chars:
        return [normalized]
    pieces = []
    start = 0
    while start < len(normalized):
        end = min(len(normalized), start + max_chars)
        if end < len(normalized):
            candidate = normalized.rfind(" ", start + max_chars // 2, end)
            if candidate > start:
                end = candidate
        pieces.append(normalized[start:end].strip())
        if end >= len(normalized):
            break
        start = max(start + 1, end - 140)
        while start < len(normalized) and normalized[start] != " ":
            start += 1
        start += 1
    return pieces


@lru_cache(maxsize=1)
def _index():
    passages = []
    acts = []
    for path in sorted(CORPUS_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        sections = data.get("sections", [])
        if not isinstance(sections, list) or not data.get("source_url"):
            continue
        count = 0
        for section in sections:
            number = str(section.get("section_number", "")).strip()
            heading = str(section.get("section_title", "")).strip()
            raw_text = str(section.get("section_text", "")).strip()
            # Repealed provisions should not be suggested as currently operative.
            if not number or not raw_text or heading.lower() == "repealed" or (
                len(raw_text) < 220 and "rep. by" in raw_text.lower()
            ):
                continue
            for part_number, part in enumerate(_parts(raw_text), 1):
                passage_id = f"{data['law_code']}:S{number}:P{part_number}"
                passages.append({
                    "id": passage_id,
                    "act_code": data["law_code"],
                    "act": data["statute_title"],
                    "section": number,
                    "title": heading,
                    "passage": part,
                    "source_url": data["source_url"],
                    "source_fetched_at": data.get("source_fetched_at"),
                    "version": data.get("version"),
                    "provenance": data.get("provenance_note", "Source not independently certified."),
                    "verified_current": False,
                    "hash": hashlib.sha256(part.encode()).hexdigest()[:16],
                })
            count += 1
        acts.append({
            "law_code": data["law_code"], "title": data["statute_title"],
            "source_url": data["source_url"], "source_fetched_at": data.get("source_fetched_at"),
            "version": data.get("version"), "included_sections": count,
            "source_sections": len(sections),
            "secondary_transcription_url": data.get("secondary_transcription_url"),
            "provenance": data.get("provenance_note"),
            "verified_current": False,
        })
    # Tiny BM25 index cached once per worker (suitable for free-tier RAM).
    tfs = [Counter(tokens(p["passage"] + " " + p["title"] * 2)) for p in passages]
    df = Counter(t for counts in tfs for t in counts)
    avg_length = sum(sum(c.values()) for c in tfs) / max(len(tfs), 1)
    return passages, acts, tfs, df, avg_length


def coverage() -> dict:
    passages, acts, *_ = _index()
    return {
        "indexed_acts": acts, "act_count": len(acts),
        "indexed_sections": sum(a["included_sections"] for a in acts),
        "passage_count": len(passages), "method": "local BM25 full-text passage retrieval",
        "jurisdiction": "Indian central legislation, limited to indexed Acts",
        "not_indexed": "All other central/state Acts, subordinate rules, notifications and case-law unless explicitly added",
        "not_validated": "Current amendments, commencement notifications, state variations, judicial interpretation and applicability",
    }


def retrieve(query: str, *, limit: int = 5, act_codes: list[str] | None = None) -> list[dict]:
    if len(query) < 3 or len(query) > MAX_QUESTION:
        return []
    query_tokens = tokens(query)
    if not query_tokens:
        return []
    query_set = set(query_tokens)
    passages, _, tfs, df, avg_len = _index()
    size = len(passages)
    wanted_codes = set(act_codes or [])
    explicit_section = re.search(r"\b(?:s\.?|sec(?:tion)?\.?)[ \t]*(\d+[a-z]?)\b", query, re.I)
    # When the question names a section, search *only that section*.
    # Otherwise keyword overlap can append irrelevant provisions (e.g. S147
    # to a request for S74). An absent section must return no citations.
    requested_section = explicit_section.group(1).lower() if explicit_section else None
    requested_act = "ICA_1872" if re.search(r"\bindian[ \t]+contract[ \t]+act\b", query, re.I) else None
    hits = []
    for i, passage in enumerate(passages):
        if wanted_codes and passage["act_code"] not in wanted_codes:
            continue
        if requested_act and passage["act_code"] != requested_act:
            continue
        if requested_section and passage["section"].lower() != requested_section:
            continue
        tf = tfs[i]
        length = sum(tf.values())
        score = 0.0
        for token in query_set:
            count = tf.get(token, 0)
            if not count:
                continue
            idf = math.log(1 + (size - df[token] + 0.5) / (df[token] + 0.5))
            score += idf * (count * 2.2 / (count + 1.2 * (0.25 + 0.75 * length / max(1, avg_len))))
        matched = sum(bool(tf.get(term, 0)) for term in query_set)
        has_strong_topic = any(term in RISK_TOPIC_HINTS for term in query_set)
        is_requested_section = bool(
            explicit_section and passage["section"].lower() == explicit_section.group(1).lower()
        )
        # Abstain on weak, generic one-word overlap; do not fabricate legal coverage.
        if matched < 2 and not has_strong_topic and not is_requested_section:
            continue
        title_tokens = set(tokens(passage["title"]))
        score += 1.5 * len(query_set & title_tokens)
        if explicit_section and passage["section"].lower() == explicit_section.group(1).lower():
            score += 35
        if passage["act_code"] == "ICA_1872":
            hint_sections = {s for token in query_set for s in RISK_TOPIC_HINTS.get(token, [])}
            if passage["section"] in hint_sections:
                score += 5.0
        if score >= 1.2:
            hits.append((score, i))
    hits.sort(key=lambda p: (-p[0], passages[p[1]]["act_code"], passages[p[1]]["section"]))
    result = []
    counts_by_section = Counter()
    for score, idx in hits:
        p = passages[idx]
        # Avoid filling all results with adjacent fragments of one long section.
        key = (p["act_code"], p["section"])
        if counts_by_section[key] >= 2:
            continue
        counts_by_section[key] += 1
        result.append({
            "citation_id": p["id"], "act_code": p["act_code"], "act": p["act"],
            "section": p["section"], "section_title": p["title"], "excerpt": p["passage"][:1350],
            "source_url": p["source_url"], "source_fetched_at": p["source_fetched_at"],
            "version": p["version"], "passage_hash": p["hash"],
            "retrieval_score": round(score, 2),
            "verification_status": "Unverified against the latest official consolidated text",
        })
        if len(result) >= max(1, min(limit, 8)):
            break
    return result


def extractive_answer(question: str, passages: list[dict]) -> dict:
    if not passages:
        return {
            "answer": "No sufficiently relevant indexed statutory passage was found. This does not establish that no Indian law applies. Consult the official source or a qualified Indian lawyer.",
            "citations": [], "mode": "abstain", "grounded": False,
        }
    lines = ["Relevant indexed statutory passages to examine (not a legal opinion):"]
    for p in passages[:3]:
        snippet = p["excerpt"].replace("\n", " ").strip()
        # Verbatim extracted from the packaged statute transcription.
        if len(snippet) > 360:
            snippet = snippet[:360].rsplit(" ", 1)[0] + "…"
        lines.append(f"{p['act']}, Section {p['section']} — {p['section_title']} [{p['citation_id']}]: “{snippet}”")
    lines.append("Verify the original consolidated legislation, amendments, dates, state exceptions and relevant judgments before relying on any passage.")
    return {
        "answer": "\n\n".join(lines), "citations": passages[:3],
        "mode": "extractive", "grounded": True,
    }
