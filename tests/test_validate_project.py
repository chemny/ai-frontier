import copy
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "validator", Path(__file__).resolve().parents[1] / "scripts/validate_project.py"
)
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)


class ProjectContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        (self.base / "transcript.txt").write_text("原始资料的第一个段落")
        (self.base / "口播.txt").write_text("他说，部分约束有价值。\n")
        self.project = {
            "schema_version": 1, "status": "review_ready",
            "sources": [{"id": "S1", "role": "primary", "kind": "transcript",
                         "duration_seconds": 60, "local_path": None,
                         "transcript_path": "transcript.txt", "transcript_method": "provided_text"}],
            "evidence": [{"id": "E1", "attribution": "interviewee", "claim": "约束的价值",
                          "verification": "subtitle_checked",
                          "locators": [{"source_id": "S1", "start": 10, "end": 20}]}],
            "paragraphs": [{"id": "P1", "role": "narration", "text": "他说，部分约束有价值。", "evidence_ids": ["E1"]}],
            "shots": [{"id": "SH1", "paragraph_id": "P1", "evidence_ids": ["E1"],
                       "type": "graphic", "usage": "presentation", "material_status": "planned",
                       "timeline": {"start": 0, "end": 4, "basis": "estimated"}, "source_range": None}],
            "audio": {"status": "not_generated", "path": None, "duration_seconds": None},
            "captions": {"status": "planned", "srt_path": None, "keyword_cards": [],
                         "cues": [{"id": "C1", "paragraph_id": "P1", "text": "他说，"},
                                  {"id": "C2", "paragraph_id": "P1", "text": "部分约束有价值。"}]},
            "exports": {"narration_file": "口播.txt"}, "production_gaps": ["配音未生成"]
        }

    def errors(self, project=None):
        return validator.validate(project or self.project, self.base)["errors"]

    def test_review_allows_planned_material_and_absent_audio(self):
        self.assertEqual(self.errors(), [])

    def test_untimed_provided_transcript_uses_anchor(self):
        self.project["sources"][0]["duration_seconds"] = None
        self.project["evidence"][0]["locators"] = [{"source_id": "S1", "text_anchor": "第一段"}]
        self.assertEqual(self.errors(), [])

    def test_dangling_evidence_id_fails(self):
        self.project["paragraphs"][0]["evidence_ids"] = ["E-missing"]
        self.assertTrue(any("unknown id" in e for e in self.errors()))

    def test_display_captions_may_omit_stopping_punctuation(self):
        self.project['captions']['cues'][0]['text']='他说'
        self.project['captions']['cues'][1]['text']='部分约束有价值'
        self.assertEqual(self.errors(),[])

    def test_official_description_has_distinct_verification_and_attribution(self):
        self.project['evidence'][0]['attribution']='publisher'
        self.project['evidence'][0]['verification']='source_description_checked'
        self.assertEqual(self.errors(),[])

    def test_duplicate_paragraph_id_fails(self):
        self.project["paragraphs"].append(copy.deepcopy(self.project["paragraphs"][0]))
        self.assertTrue(any("duplicate id" in e for e in self.errors()))

    def test_source_clip_cannot_exceed_duration(self):
        self.project["shots"][0]["source_range"] = {"source_id": "S1", "start": 50, "end": 70}
        self.assertTrue(any("exceeds media duration" in e for e in self.errors()))

    def test_broll_may_use_different_source_position(self):
        shot = self.project["shots"][0]
        shot.update(type="source", usage="broll", source_range={"source_id": "S1", "start": 30, "end": 34})
        self.assertEqual(self.errors(), [])

    def test_synchronous_quote_cannot_use_unrelated_position(self):
        self.project["shots"][0].update(type="source", usage="synchronous_quote", audio_mode="original",
                                         source_range={"source_id": "S1", "start": 30, "end": 34})
        self.assertTrue(any("outside linked evidence" in e for e in self.errors()))

    def test_planned_captions_cannot_have_fake_timestamps(self):
        self.project["captions"]["cues"][0].update(start=0, end=1)
        self.assertTrue(any("planned cue has final timestamps" in e for e in self.errors()))

    def test_alignment_requires_audio(self):
        self.project["captions"]["status"] = "aligned"
        self.assertTrue(any("aligned captions without audio" in e for e in self.errors()))

    def test_caption_cannot_drop_negation_or_other_words(self):
        self.project["captions"]["cues"][1]["text"] = "约束有价值。"
        self.assertTrue(any("caption text differs" in e for e in self.errors()))

    def test_export_must_match_current_narration(self):
        (self.base / "口播.txt").write_text("旧版口播。")
        self.assertTrue(any("export differs" in e for e in self.errors()))

    def test_available_material_requires_actual_file(self):
        self.project["shots"][0].update(material_status="available", material_path="missing.mp4")
        self.assertTrue(any("material file missing" in e for e in self.errors()))

    def test_negative_timeline_fails(self):
        self.project["shots"][0]["timeline"]["start"] = -1
        self.assertTrue(any("invalid interval" in e for e in self.errors()))

    def test_every_paragraph_needs_a_shot(self):
        self.project["paragraphs"].append({"id": "P2", "role": "transition", "text": "继续。", "evidence_ids": []})
        self.assertTrue(any("misses narration paragraphs" in e for e in self.errors()))

    def test_source_footage_requires_a_range(self):
        self.project["shots"][0].update(type="source", usage="broll")
        self.assertTrue(any("needs a source range" in e for e in self.errors()))

    def test_production_cannot_hide_pending_work(self):
        self.project["status"] = "production_ready"
        self.project["evidence"][0]["verification"] = "needs_review"
        errors = self.errors()
        self.assertTrue(any("needs review" in e for e in errors))
        self.assertTrue(any("production has unresolved gaps" in e for e in errors))
        self.assertTrue(any("production requires audio" in e for e in errors))

    def test_saved_source_must_exist(self):
        self.project["sources"][0]["transcript_path"] = "lost.txt"
        self.assertTrue(any("missing transcript_path" in e for e in self.errors()))

    def test_aligned_srt_matches_cues_and_rejects_overlap(self):
        # Files here are fixtures; production media is probed separately.
        (self.base / "voice.wav").write_bytes(b"controlled-fixture")
        self.project["audio"] = {"status": "generated", "path": "voice.wav", "duration_seconds": 4}
        self.project["captions"]["status"] = "aligned"
        self.project["captions"]["srt_path"] = "captions.srt"
        for cue, start, end in zip(self.project["captions"]["cues"], [0, 1], [1, 4]):
            cue.update(start=start, end=end)
        (self.base / "captions.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\n他说，\n\n2\n00:00:01,000 --> 00:00:04,000\n部分约束有价值。\n")
        self.assertEqual(self.errors(), [])
        self.project["captions"]["cues"][1]["start"] = 0.5
        self.assertTrue(any("overlapping captions" in e for e in self.errors()))
        self.assertTrue(any("SRT differs" in e for e in self.errors()))


if __name__ == "__main__":
    unittest.main()
