#!/usr/bin/env python3
"""Read-only structural checks for AI Frontier projects; no semantic fact-checking."""
import argparse
import json
import math
import re
from pathlib import Path


def validate(data, base):
    errors, warnings = [], []
    base = Path(base)

    def need(ok, message):
        if not ok:
            errors.append(message)

    def number(value):
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)

    def file_exists(value):
        return isinstance(value, str) and bool(value.strip()) and (base / value).is_file()

    def compact(value):
        return re.sub(r"\s+", "", value)

    def spoken_content(value):
        return re.sub(r"[\s，。；：、？！《》“”]", "", value)

    def rows(key, parent=None):
        value = (data if parent is None else parent).get(key, [])
        if not isinstance(value, list) or any(not isinstance(x, dict) for x in value):
            errors.append(f"{key}: expected an array of objects")
            return []
        return value

    def index(items, label):
        result = {}
        for item in items:
            key = item.get("id")
            if not isinstance(key, str) or not key.strip():
                errors.append(f"{label}: missing id")
            elif key in result:
                errors.append(f"{label}: duplicate id {key}")
            else:
                result[key] = item
        return result

    def refs(value, known, label):
        if not isinstance(value, list) or any(not isinstance(x, str) for x in value):
            errors.append(f"{label}: expected id array")
            return []
        for key in value:
            need(key in known, f"{label}: unknown id {key}")
        return value

    def interval(obj, label, limit=None):
        start, end = obj.get("start"), obj.get("end")
        valid = number(start) and number(end) and 0 <= start < end
        need(valid, f"{label}: invalid interval")
        if valid and number(limit):
            need(end <= limit + 0.1, f"{label}: exceeds media duration")
        return valid

    if not isinstance(data, dict):
        return {"errors": ["project: expected an object"], "warnings": []}
    need(data.get("schema_version") == 1, "schema_version must be 1")
    status = data.get("status")
    need(status in {"draft", "review_ready", "production_ready"}, "invalid project status")
    sources = index(rows("sources"), "sources")
    evidence = index(rows("evidence"), "evidence")
    paragraphs = index(rows("paragraphs"), "paragraphs")
    shots = index(rows("shots"), "shots")
    for key, src in sources.items():
        need(src.get("role") in {"primary", "reference"}, f"{key}: invalid source role")
        need(src.get("kind") in {"video", "transcript"}, f"{key}: invalid source kind")
        duration = src.get("duration_seconds")
        need(duration is None or number(duration) and duration > 0, f"{key}: invalid duration")
        for field in ("local_path", "transcript_path"):
            if src.get(field) is not None:
                need(file_exists(src[field]), f"{key}: missing {field}")
        if not src.get("local_path") and not src.get("transcript_path"):
            warnings.append(f"{key}: no saved local source")
        need(src.get("transcript_method") in {"manual_subtitle", "automatic_subtitle", "local_asr", "provided_text", None}, f"{key}: invalid transcript method")
    for key, ev in evidence.items():
        need(ev.get("attribution") in {"interviewee", "interviewer", "publisher", "explanation", "inference"}, f"{key}: invalid attribution")
        need(isinstance(ev.get("claim"), str) and bool(ev["claim"].strip()), f"{key}: missing claim")
        verification = ev.get("verification")
        need(verification in {"subtitle_checked", "audio_checked", "external_checked", "source_description_checked", "needs_review"}, f"{key}: invalid verification")
        if verification == "needs_review":
            (errors if status == "production_ready" else warnings).append(f"{key}: needs review")
        locators = rows("locators", ev)
        need(bool(locators), f"{key}: no evidence locator")
        for loc in locators:
            sid = loc.get("source_id")
            src = sources.get(sid)
            need(src is not None, f"{key}: unknown source {sid}")
            if "start" in loc or "end" in loc:
                interval(loc, key, (src or {}).get("duration_seconds"))
            else:
                need(isinstance(loc.get("text_anchor"), str) and bool(loc["text_anchor"].strip()), f"{key}: missing time or text anchor")
    spoken = []
    for key, para in paragraphs.items():
        text = para.get("text")
        need(isinstance(text, str) and bool(text.strip()), f"{key}: missing spoken text")
        if isinstance(text, str):
            spoken.append(text)
        need(para.get("role") in {"narration", "transition"}, f"{key}: invalid paragraph role")
        ids = refs(para.get("evidence_ids", []), evidence, key)
        if para.get("role") == "narration":
            need(bool(ids), f"{key}: narration has no evidence")
    if status != "draft":
        need(bool(sources) and bool(paragraphs) and bool(evidence), "ready project needs sources, evidence and paragraphs")
        need(any(x.get("role") == "primary" for x in sources.values()), "ready project needs a primary source")
    audio = data.get("audio", {})
    if not isinstance(audio, dict):
        errors.append("audio: expected object")
        audio = {}
    audio_ready = audio.get("status") == "generated"
    need(audio.get("status") in {"generated", "not_generated"}, "invalid audio status")
    if audio_ready:
        need(file_exists(audio.get("path")), "generated audio file missing")
        need(number(audio.get("duration_seconds")) and audio["duration_seconds"] > 0, "generated audio duration missing")
    else:
        need(audio.get("path") is None and audio.get("duration_seconds") is None, "ungenerated audio has file or duration")
    previous_end = 0
    covered_paragraphs = set()
    for key, shot in shots.items():
        need(shot.get("paragraph_id") in paragraphs, f"{key}: unknown paragraph")
        if shot.get("paragraph_id") in paragraphs:
            covered_paragraphs.add(shot["paragraph_id"])
        ids = refs(shot.get("evidence_ids", []), evidence, key)
        paragraph_ids = paragraphs.get(shot.get("paragraph_id"), {}).get("evidence_ids", [])
        need(all(eid in paragraph_ids for eid in ids), f"{key}: evidence differs from paragraph")
        need(shot.get("type") in {"avatar", "source", "graphic"}, f"{key}: invalid shot type")
        need(shot.get("usage") in {"presentation", "broll", "synchronous_quote"}, f"{key}: invalid shot usage")
        timeline = shot.get("timeline", {})
        if not isinstance(timeline, dict):
            timeline = {}
        basis = timeline.get("basis")
        need(basis in {"estimated", "aligned"}, f"{key}: invalid timing basis")
        if basis == "aligned":
            need(audio_ready, f"{key}: aligned timeline without audio")
        if interval(timeline, key, audio.get("duration_seconds") if basis == "aligned" else None):
            need(timeline["start"] + 0.001 >= previous_end, f"{key}: timeline overlaps or is out of order")
            previous_end = timeline["end"]
        sr = shot.get("source_range")
        if shot.get("type") == "source":
            need(sr is not None, f"{key}: source footage needs a source range")
        if sr is not None:
            if not isinstance(sr, dict):
                errors.append(f"{key}: invalid source range")
                sr = {}
            sid = sr.get("source_id")
            need(sid in sources, f"{key}: unknown material source")
            interval(sr, key + " source", sources.get(sid, {}).get("duration_seconds"))
        if shot.get("usage") == "synchronous_quote":
            need(shot.get("type") == "source" and sr is not None, f"{key}: quote needs source footage")
            need(shot.get("audio_mode") == "original", f"{key}: quote needs original audio")
            covered = False
            for eid in ids:
                for loc in evidence.get(eid, {}).get("locators", []):
                    if sr and sr.get("source_id") == loc.get("source_id") and all(number(x) for x in (sr.get("start"), sr.get("end"), loc.get("start"), loc.get("end"))):
                        covered |= loc["start"] <= sr["start"] < sr["end"] <= loc["end"]
            need(covered, f"{key}: synchronous quote outside linked evidence")
        material_status = shot.get("material_status")
        need(material_status in {"available", "planned"}, f"{key}: invalid material status")
        if material_status == "available":
            need(file_exists(shot.get("material_path")), f"{key}: available material file missing")
        if status == "production_ready":
            need(material_status == "available" and basis == "aligned", f"{key}: production has pending material or estimated time")
    captions = data.get("captions", {})
    if not isinstance(captions, dict):
        errors.append("captions: expected object")
        captions = {}
    aligned = captions.get("status") == "aligned"
    need(captions.get("status") in {"planned", "aligned"}, "invalid caption status")
    if aligned:
        need(audio_ready, "aligned captions without audio")
    else:
        need(captions.get("srt_path") is None, "planned captions cannot export final SRT")
    cues = index(rows("cues", captions), "cues")
    by_para, previous_end = {}, 0
    paragraph_order = {pid: i for i, pid in enumerate(paragraphs)}
    previous_paragraph = -1
    for key, cue in cues.items():
        pid = cue.get("paragraph_id")
        need(pid in paragraphs, f"{key}: unknown caption paragraph")
        if pid in paragraph_order:
            order = paragraph_order[pid]
            need(order >= previous_paragraph, f"{key}: captions out of narration order")
            previous_paragraph = order
        text = cue.get("text")
        need(isinstance(text, str) and bool(text.strip()), f"{key}: empty caption")
        if isinstance(text, str):
            by_para.setdefault(pid, []).append(text)
        if aligned:
            if interval(cue, key, audio.get("duration_seconds")):
                need(cue["start"] >= previous_end, f"{key}: overlapping captions")
                previous_end = cue["end"]
        else:
            need("start" not in cue and "end" not in cue, f"{key}: planned cue has final timestamps")
    for pid, para in paragraphs.items():
        if status != "draft" or cues:
            need(spoken_content("".join(by_para.get(pid, []))) == spoken_content(para.get("text", "")), f"{pid}: caption text differs or is missing")
    for key, card in index(rows("keyword_cards", captions), "keyword_cards").items():
        need(card.get("paragraph_id") in paragraphs, f"{key}: unknown card paragraph")
        basis = card.get("timing_basis")
        need(basis in {"paragraph", "aligned"}, f"{key}: invalid card timing basis")
        if basis == "aligned":
            need(audio_ready, f"{key}: aligned card without audio")
            interval(card, key, audio.get("duration_seconds"))
        else:
            need("start" not in card and "end" not in card, f"{key}: unaligned card has timestamps")
    if captions.get("srt_path") is not None:
        path = captions["srt_path"]
        need(file_exists(path), "SRT file missing")
        if file_exists(path):
            def stamp(t):
                h, m, s, ms = map(int, re.split(r"[:,]", t))
                return h * 3600 + m * 60 + s + ms / 1000
            blocks = re.split(r"\n\s*\n", (base / path).read_text(encoding="utf-8-sig").strip())
            parsed = []
            for i, block in enumerate(blocks, 1):
                lines = block.splitlines()
                match = re.fullmatch(r"(\d{2,}:\d{2}:\d{2},\d{3}) --> (\d{2,}:\d{2}:\d{2},\d{3})", lines[1]) if len(lines) >= 3 else None
                need(bool(match) and lines[0] == str(i), f"SRT block {i}: invalid format")
                if match:
                    parsed.append((stamp(match[1]), stamp(match[2]), compact("".join(lines[2:]))))
            expected = [(c.get("start"), c.get("end"), compact(c.get("text", ""))) for c in cues.values()]
            need(len(parsed) == len(expected), "SRT cue count differs")
            for actual, wanted in zip(parsed, expected):
                need(all(number(v) for v in wanted[:2]) and abs(actual[0] - wanted[0]) <= 0.002 and abs(actual[1] - wanted[1]) <= 0.002 and actual[2] == wanted[2], "SRT differs from aligned cues")
    exports = data.get("exports", {})
    narration = exports.get("narration_file") if isinstance(exports, dict) else None
    if spoken:
        need(file_exists(narration), "narration export missing")
        if file_exists(narration):
            need((base / narration).read_text().strip() == "\n\n".join(spoken).strip(), "narration export differs from paragraphs")
    if status != "draft":
        need(bool(shots), "ready project needs shot planning")
        need(set(paragraphs) <= covered_paragraphs, "shot plan misses narration paragraphs")
    if status == "production_ready":
        need(audio_ready and aligned, "production requires audio and aligned captions")
        need(not data.get("production_gaps"), "production has unresolved gaps")
    if not shots:
        warnings.append("no shot plan yet")
    return {"errors": errors, "warnings": warnings}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.project.read_text())
        result = validate(data, args.project.resolve().parent)
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        result = {"errors": [f"Cannot validate project: {exc}"], "warnings": []}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 2 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
