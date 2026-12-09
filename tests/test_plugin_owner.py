"""Plugin records must be attached only to strips that exist in the mixer.

- fixture_clip_dl-01.drp holds one Voice Isolation record (column 114, slot 21) that matches no
  track or bus. It is kept in orphan_plugin_records and never shown as a strip.
- fixture_track_vi_off-01.drp has unnamed tracks; their built-in FX belong to @A1 / @A2.
"""
import os
import shutil
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from drpkit import reader as fr  # noqa: E402
from drpkit import writer as fw  # noqa: E402

FX = os.path.join(HERE, "fixtures")
CLIP_DL = os.path.join(FX, "fixture_clip_dl-01.drp")
VI_OFF = os.path.join(FX, "fixture_track_vi_off-01.drp")
BUILTIN = ["Voice Isolation", "Dialogue Leveler", "Dialogue Separator", "Music Remixer", "Ducker"]


class OrphanRecord(unittest.TestCase):
    def test_no_strip_for_unmatched_record(self):
        tl = fr.read(CLIP_DL)[0]
        self.assertEqual([(s["name"], s["column"]) for s in tl["strips"]],
                         [("Track1", 0), ("Track2", 2), ("Bus 1", 0)])
        self.assertNotIn("列114", [s["name"] for s in tl["strips"]])
        self.assertNotIn("### 列114", fr.to_markdown([tl]))

    def test_unmatched_record_is_kept(self):
        (o,) = fr.read(CLIP_DL)[0]["orphan_plugin_records"]
        self.assertEqual((o["plugin"], o["slot"], o["kind"], o["column"], o["record_type"]),
                         ("Voice Isolation", "内蔵FX(21)", "track", 114, 5))
        self.assertIn("amount", o["params"])
        self.assertIn("ストリップに当たらないプラグイン記録", fr.to_markdown(fr.read(CLIP_DL)))

    def test_named_track_fx_unchanged(self):
        tl = fr.read(CLIP_DL)[0]
        self.assertEqual([p["plugin"] for p in tl["strips"][0]["plugins"]], BUILTIN)
        self.assertEqual([p["slot"] for p in tl["strips"][0]["plugins"]],
                         ["内蔵FX(%d)" % i for i in range(6, 11)])

    def test_other_fixtures_have_no_orphans(self):
        for name in sorted(os.listdir(FX)):
            if not name.endswith(".drp") or name == os.path.basename(CLIP_DL):
                continue
            for tl in fr.read(os.path.join(FX, name)):
                self.assertEqual(tl["orphan_plugin_records"], [], name)


class UnnamedTracks(unittest.TestCase):
    def test_builtin_fx_on_aliases(self):
        tl = fr.read(VI_OFF)[0]
        self.assertEqual([s["name"] for s in tl["strips"]], ["@A1", "@A2", "Bus 1"])
        by = {s["name"]: s for s in tl["strips"]}
        for alias in ("@A1", "@A2"):
            self.assertEqual([p["plugin"] for p in by[alias]["plugins"]], BUILTIN)
        self.assertEqual(by["Bus 1"]["plugins"], [])
        self.assertEqual(tl["orphan_plugin_records"], [])

    def test_expect_by_alias(self):
        exp = {"strips": {"@A1": {"Voice Isolation.enabled": "OFF", "Voice Isolation.amount": "40.01"},
                          "@A2": {"Voice Isolation.enabled": "ON", "Voice Isolation.amount": "70.0"}}}
        self.assertEqual(fr.check_expect(fr.read(VI_OFF), exp), (4, []))

    def test_alias_write_still_targets_same_strip(self):
        work = tempfile.mkdtemp(prefix="drpkit-owner-")
        try:
            dst = os.path.join(work, "out.drp")
            fw.rewrite_drp(VI_OFF, dst, [("@A2", 0x001, -60)])
            tl = fr.read(dst)[0]
            by = {s["name"]: s for s in tl["strips"]}
            self.assertEqual(by["@A2"]["values"]["fader"]["raw"], -60)
            self.assertEqual(by["@A1"]["values"]["fader"]["raw"], 0)
            self.assertEqual([p["plugin"] for p in by["@A2"]["plugins"]], BUILTIN)
        finally:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
