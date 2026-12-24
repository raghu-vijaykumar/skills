#!/usr/bin/env python3
"""Surface creator-stance conflicts and repetitive vlog narration before voice synthesis."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import unicodedata


LITERAL_FILLER = [
    ("footage_meta", re.compile(r"\b(?:in this (?:footage|video)|as you can see|now you see)\b", re.I)),
    ("literal_action", re.compile(r"\b(?:we are walking|you see us walking|i am holding|we are looking at|now i am seeing)\b", re.I)),
]
# Catch standalone play-by-play even in short chapters. A wave with a reason
# or a queue that changes the plan still deserves a contextual editorial read.
ACTION_ONLY = re.compile(
    r"(?:(?:now |here )?(?:i(?: am|['’]m)|we(?: are|['’]re)) "
    r"(?:waving(?: (?:my|our) hands?)?(?: at the camera)?|"
    r"(?:standing|waiting|walking) in (?:a |the )?(?:queue|line))|"
    r"(?:(?:ಈಗ|ಇಲ್ಲಿ|ನಾವು|ನಾನು) )*(?:(?:ಕ್ಯೂ|ಸಾಲಿ)ನಲ್ಲಿ "
    r"(?:ನಡೀ|ನಡೆಯು|ನಿಂತು|ನಡ್ಕೊಂಡು ಹೋಗ್ತಾ|ನಿಂತಿ)|ಕೈ (?:ಬೀಸು|ಬೀಸ್ತಾ))\S*(?: ಇದ್ದ\S*)?)", re.I)
COUNT_ONLY = re.compile(
    r"(?:we (?:planned|plan|wanted) to visit (?:\d+|two|three|four|five) (?:places|stops)"
    r"|(?:ಇವತ್ತು )?(?:ನಾವು )?(?:ಎರಡು|ಮೂರು|ನಾಲ್ಕು|ಐದು) (?:ಕಡೆ|ಜಾಗಗಳಿಗೆ) ಹೋಗಿ ಬರೋಣ ಅಂತ ಪ್ಲಾನ್ ಮಾಡಿದ್ವಿ)",
    re.I)


def spoken(text: str) -> str:
    # Do not tokenize Kannada combining marks as punctuation.
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


# "We were talking about" is grammatically first person but still
# puts the conversation between the viewer and the experience.
RECAP = re.compile(
    r"\b(?:we|i) (?:were |was |had )?(?:talking|talked|chatting|chatted|discussed|discussing)"
    r" (?:about |how |whether |that )|\b(?:the (?:vlogger|creator|narrator)|the family) "
    r"(?:notices?|noticed|discusses|discussed|points? out|talks? about)\b"
    r"|(?:ಅಂತ|ಬಗ್ಗೆ|ಎಂದು)\s+(?:ಅಲ್ಲೇ\s+|ಇಲ್ಲಿ\s+|ನಾವು\s+)*"
    r"(?:ಮಾತಾಡ್ಕೊಳ್ತಾ|ಮಾತಾಡ್ತಾ|ಮಾತಾಡಿದ್ವಿ|ಮಾತಾಡಿಕೊಂಡ್ವಿ|ಮಾತನಾಡುತ್ತಿದ್ದೆವು|ಚರ್ಚಿಸಿದ್ವಿ|ಮಾತು ಬಂತು|ಇಲ್ಲಿ ಮಾತು)"
    r"|(?:ಒಂದು )?(?:ಚರ್ಚೆ ಶುರುವಾಯ್ತು|ಸಲಹೆ ಬಂತು|ಮಾತೂ ಬಂತು|ಮಾತು ಮತ್ತೆ ಬೆಲೆಗೆ ಬಂತು)"
    r"|(?:ಅಂತ|ಎಂದು) (?:ಮಾತು[.?!]|ಮಾತಾಡ್ಕೊಂಡ್ವಿ|ಒಂದು ಕ್ಲಾರಿಫಿಕೇಶನ್|ಕೇಳಿದ್ರೆ ಚೆನ್ನಾಗಿದೆ ಅಂದ್ರು)"
    r"|ಅಂತ\s+(?:ಕೇಳಿದ್ವಿ|ಹೇಳಿದ್ದಾಯ್ತು|ಹೇಳಿದ್ದು ಆಯ್ತು|ಅಂದ್ವಿ|ಹೇಳಿ ನಕ್ಕಿದ್ದೂ ಆಯ್ತು)",
    re.I,
)


def viewpoint_findings(script: dict) -> list[dict]:
    """Screen vlog narration only. A source label or a vendor attribution can be necessary."""
    if script.get("narration_perspective") == "third_person":
        return []
    return [{"cue": cue.get("id", "?"), "kind": "conversation_recap",
             "detail": "Speak directly from the visit. Use the conversation as evidence. "
                       "Keep another speaker's claim attributed."}
            for cue in script.get("segments", []) if isinstance(cue, dict)
            and RECAP.search(spoken(str(cue.get("text", ""))))]


def opening_findings(cues: list[dict], context: dict) -> list[dict]:
    """Check the confirmed itinerary against spoken lines, never notes or titles."""
    stops = context.get("opening_stops", [])
    if not isinstance(stops, list):
        raise ValueError("opening_stops must be a list of name/purpose pairs")
    opening = [spoken(cue.get("text", "")) for cue in cues[:max(3, len(stops))]]
    findings = []
    if not stops and COUNT_ONLY.fullmatch(opening[0].rstrip(".!?।")):
        findings.append({"kind": "count_only_opening", "cue": cues[0].get("id"),
                         "detail": "Supply confirmed opening_stops and introduce each visit"})
    for stop in stops:
        if not isinstance(stop, dict) or any(
                not isinstance(stop.get(k), str) or not stop[k].strip()
                for k in ("name", "purpose")):
            raise ValueError("Each opening stop needs a spoken name and purpose")
        name, purpose = (spoken(stop[k]) for k in ("name", "purpose"))
        if not any(name in line and purpose in line for line in opening):
            findings.append({"kind": "missing_stop_purpose", "detail": stop})
    return findings
NEGATIVE_REACTION = re.compile(
    r"\b(?:did(?:n['’]t| not) enjoy|was(?:n['’]t| not) (?:our |my )?favou?rite|"
    r"disappoint(?:ing|ed)|wrong stop|attention drifted|did not match (?:our|my) expectations|"
    r"would choose differently)\b", re.I)
POSITIVE_REACTION = re.compile(
    r"\b(?:enjoyed|loved|liked|glad we|one of (?:our|my) favou?rite|"
    r"worth the stop|would happily return)\b", re.I)
STOPWORDS = set("a an and are as at be been but by can did do for from had has have i in is it its me my of on or our so that the their them there these this those to us was we were what when where which while with would you your".split())


def words(text: str) -> list[str]:
    return [word.lower() for word in re.findall(r"[A-Za-z']+", text)]


def latest_stances(entries: list[dict]) -> list[dict]:
    """A later ledger entry for one subject supersedes its older reaction."""
    selected = {}
    for entry in entries:
        subject = str(entry.get("subject") or "").strip().casefold()
        if subject:
            selected[subject] = entry
    return list(selected.values())


def audit(script: dict, context: dict) -> dict:
    """Mechanical findings require editorial review; a clean report is not a listening score."""
    cues = script.get("segments", [])
    if not isinstance(cues, list) or not cues:
        raise ValueError("Narration script needs nonempty segments")
    stances = latest_stances(context.get("creator_stances", []))
    allowed = set(map(str.lower, context.get("allowed_repeated_terms", [])))
    findings = opening_findings(cues, context) + viewpoint_findings(script)
    for cue in cues:
        identifier = cue.get("id", "?")
        text = cue.get("text", "")
        if any(ACTION_ONLY.fullmatch(spoken(line)) for line in re.split(r"[.!?।]+", text)):
            findings.append({"cue": identifier, "kind": "visible_action_only",
                             "detail": "Explain why this matters or leave the beat open"})
        for label, pattern in LITERAL_FILLER:
            if pattern.search(text):
                findings.append({"cue": identifier, "kind": label,
                                 "detail": "Literal or footage-meta phrase needs a story-value rewrite"})
        for stance in stances:
            aliases = stance.get("aliases") or [stance.get("subject", "")]
            if any(alias and re.search(r"\b" + re.escape(alias) + r"\b", text, re.I) for alias in aliases):
                stated = stance.get("stance")
                conflict = (stated == "liked" and NEGATIVE_REACTION.search(text)) or (
                    stated == "disliked" and POSITIVE_REACTION.search(text))
                if conflict:
                    findings.append({"cue": identifier, "kind": "creator_stance_conflict",
                                     "subject": stance.get("subject"),
                                     "detail": "Narrated reaction conflicts with the creator's latest stated reaction"})
    by_chapter = defaultdict(list)
    for cue in cues:
        by_chapter[cue.get("chapter", "unassigned")].append(cue)
    for chapter, rows in by_chapter.items():
        if len(rows) < 5:
            continue
        counts = Counter()
        for row in rows:
            counts.update(set(word for word in words(row.get("text", ""))
                              if len(word) >= 4 and word not in STOPWORDS and word not in allowed))
        for term, count in counts.items():
            if count / len(rows) >= .45:
                findings.append({"chapter": chapter, "kind": "repeated_chapter_term",
                                 "term": term, "cues": count, "total_cues": len(rows),
                                 "detail": "Check whether these lines repeat one idea rather than progress the story"})
    return {"status": "review" if findings else "pass",
            "cue_count": len(cues), "findings": findings,
            "creator_stances_used": [{"subject": row.get("subject"),
                                      "stance": row.get("stance")}
                                     for row in stances],
            "editorial_review_required": [
                "Does each vlog line invite the viewer into my or our experience without recapping the conversation or adopting someone else's claims?",
                "Does each chapter build a viewer question, discovery, experience and payoff?",
                "Do the creator's first-person feelings match their latest account?",
                "Does every line add context beyond a literal description of the frame?",
                "Do adjacent cues repeat a claim, shopping decision or sentence shape?",
                "Do the first and last audible words remain in the reviewed visual scene?",
            ],
            "limitation": "Keyword checks cannot establish meaning, truth, scene sync, natural voice, or full action coverage."}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--script", required=True, type=Path)
    parser.add_argument("--creator-context", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    report = audit(json.loads(args.script.read_text(encoding="utf-8")),
                   json.loads(args.creator_context.read_text(encoding="utf-8")))
    # Bind the screening decision to the authored words and latest creator
    # context so a later correction cannot silently reuse an older pass.
    report["script_sha256"] = hashlib.sha256(args.script.read_bytes()).hexdigest()
    report["creator_context_sha256"] = hashlib.sha256(
        args.creator_context.read_bytes()).hexdigest()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "findings": len(report["findings"])}))
    if report["findings"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
