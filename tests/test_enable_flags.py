"""Track / clip enable state (bit 0x2 of <Flags>) and the "markers present but unreadable" signal in `read --edits`.

Synthetic data only: a minimal .drp zip (project.xml, MpFolder.xml, one SeqContainer) and a minimal SQLite project.
"""
import binascii
import json
import os
import sqlite3
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from drpkit import reader as fr  # noqa: E402

FPS_HEX = binascii.hexlify(struct.pack("<d", 24.0)).decode()


def track(dbid, name, flags, items=""):
    fl = "" if flags is None else "<Flags>%d</Flags>" % flags
    nm = "<UserDefinedName>%s</UserDefinedName>" % name if name else "<UserDefinedName/>"
    return '<Sm2TiTrack DbId="%s"><Type>1</Type>%s%s%s</Sm2TiTrack>' % (dbid, nm, items, fl)


def clip(dbid, name, start, flags):
    fl = "" if flags is None else "<Flags>%d</Flags>" % flags
    return ('<Sm2TiAudioClip DbId="%s"><Name>%s</Name><Start>%d</Start><Duration>10</Duration><In>0</In>%s'
            '</Sm2TiAudioClip>') % (dbid, name, start, fl)


SEQ_XML = ('<SeqContainer><Sm2SequenceContainer DbId="cont1"><Sequence>seq1</Sequence></Sm2SequenceContainer>'
           + track("t1", "Voice", 0, clip("c1", "on.wav", 0, 0) + clip("c2", "off.wav", 20, 2)
                   + clip("c3", "noflags.wav", 40, None))
           + track("t2", "Cut", 2)
           + track("t3", "", None)
           + '</SeqContainer>')
MP_XML = ('<MpFolder><Sm2Timeline DbId="tl1"><Name>Synthetic</Name><FrameRate>%s</FrameRate>'
          '<Sm2Sequence DbId="seq1"></Sm2Sequence></Sm2Timeline></MpFolder>') % FPS_HEX


def zstd_lockable_blob():
    """A LockableBlob FieldsBlob whose payload is flagged zstd (0x81); the bytes themselves do not matter."""
    body = b"\x00" * 4
    bd = struct.pack(">II", fr.LOCKABLE_TAG, len(body) + 1) + b"\x81" + body
    key = "BlobData".encode("utf-16-be")
    return (struct.pack(">II", 1, 1) + struct.pack(">I", len(key)) + key +
            struct.pack(">IB", 12, 0) + struct.pack(">I", len(bd)) + bd)


def make_drp(path, project_xml="<Project></Project>"):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("project.xml", project_xml)
        z.writestr("MediaPool/Master/MpFolder.xml", MP_XML)
        z.writestr("SeqContainer/cont1.xml", SEQ_XML)


class TrackFlags(unittest.TestCase):
    def test_tracks_from_xml(self):
        got = [(t["name"], t["type"], t["index"], t["flags"], t["enabled"]) for t in fr.tracks_from_xml(SEQ_XML)]
        self.assertEqual(got, [("Voice", "audio", 1, 0, True), ("Cut", "audio", 2, 2, False),
                               ("@A3", "audio", 3, None, None)])

    def test_item_flags_not_taken_as_track_flags(self):
        # a track without its own <Flags> must not inherit the Flags of a clip inside it
        xml = track("t9", "Only", None, clip("c9", "x.wav", 0, 2))
        self.assertEqual(fr.tracks_from_xml(xml)[0]["flags"], None)

    def test_other_bits_do_not_disable(self):
        xml = track("t8", "Bits", 1 | 4 | 8)
        self.assertIs(fr.tracks_from_xml(xml)[0]["enabled"], True)
        xml = track("t7", "Bits", 2 | 4)
        self.assertIs(fr.tracks_from_xml(xml)[0]["enabled"], False)


class DrpEdits(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.d.name, "synthetic.drp")

    def tearDown(self):
        self.d.cleanup()

    def test_tracks_clips_and_no_markers(self):
        make_drp(self.path)
        tl = fr.read_edits(self.path)[0]
        self.assertEqual(tl["timeline"], "Synthetic")
        self.assertEqual([(t["name"], t["enabled"]) for t in tl["tracks"]],
                         [("Voice", True), ("Cut", False), ("@A3", None)])
        self.assertEqual([(r["name"], r["flags"], r["enabled"]) for r in tl["items"]],
                         [("on.wav", 0, True), ("off.wav", 2, False), ("noflags.wav", None, None)])
        self.assertEqual(tl["markers"], [])
        self.assertIs(tl["markers_unreadable"], False)
        json.dumps(tl)  # new keys stay JSON-serialisable
        md = fr.edits_markdown([tl])
        self.assertIn("無効トラック：Cut（A2）", md)
        self.assertNotIn("警告：", md)
        rows = {ln.split(" | ")[2]: ln for ln in md.splitlines() if ln.startswith("| Voice |")}
        self.assertTrue(rows["off.wav"].endswith("| クリップ無効 |"))
        self.assertTrue(rows["on.wav"].endswith("|  |"))

    def test_markers_unreadable(self):
        blob = binascii.hexlify(zstd_lockable_blob()).decode()
        make_drp(self.path, '<Project><Sm2SequenceLockableBlob DbId="b1"><FieldsBlob>%s</FieldsBlob>'
                            '<BlobOwner>seq1</BlobOwner></Sm2SequenceLockableBlob></Project>' % blob)
        orig, err = fr._zstd_decompress, sys.stderr

        def no_zstd(data):
            raise ValueError("zstd-compressed data: needs Python 3.14+ or `pip install zstandard`")
        fr._zstd_decompress = no_zstd
        sys.stderr = open(os.devnull, "w")
        try:
            tl = fr.read_edits(self.path)[0]
        finally:
            sys.stderr.close()
            fr._zstd_decompress, sys.stderr = orig, err
        self.assertIs(tl["markers_unreadable"], True)
        self.assertEqual(tl["markers"], [])
        self.assertIn("警告：このタイムラインにはマーカーがあるが読めない", fr.edits_markdown([tl]))


class DbEdits(unittest.TestCase):
    def build(self, d, with_flags=True):
        path = os.path.join(d, "Project.db")
        con = sqlite3.connect(path)
        con.executescript(
            'create table Sm2Timeline (Name text, Sequence text);'
            'create table Sm2TiTrack (Sm2TiTrack_id text, Sequence text, Type integer, UserDefinedName text);'
            'create table Sm2TiItem (Sm2TiItem_id text, Sm2TiTrack_id text, DbType text, Name text, PrettyType text,'
            ' Start text, Duration text, "In" text, AlignmentType text, Position text, EffectFiltersBA blob,'
            ' FieldsBlob blob%s);'
            'create table BtLockableBlob (FieldsBlob blob, BlobOwner text);' % (", Flags integer" if with_flags else ""))
        con.execute("insert into Sm2Timeline values ('T', 's1')")
        con.execute("insert into Sm2TiTrack values ('k1', 's1', 1, 'Voice')")
        cols = "?, ?, 'Sm2TiAudioClip', ?, null, ?, '10', '0', null, null, null, null"
        if with_flags:
            item = "insert into Sm2TiItem values (%s, ?)" % cols
            con.execute(item, ("i1", "k1", "on", "0", 0))
            con.execute(item, ("i2", "k1", "off", "20", 2))
        else:
            item = "insert into Sm2TiItem values (%s)" % cols
            con.execute(item, ("i1", "k1", "on", "0"))
        con.execute("insert into BtLockableBlob values (?, 's1')", (zstd_lockable_blob(),))
        con.commit()
        con.close()
        return path

    def read(self, path):
        orig, err = fr._zstd_decompress, sys.stderr

        def no_zstd(data):
            raise ValueError("no zstd")
        fr._zstd_decompress = no_zstd
        sys.stderr = open(os.devnull, "w")
        try:
            return fr.read_edits(path)[0]
        finally:
            sys.stderr.close()
            fr._zstd_decompress, sys.stderr = orig, err

    def test_clip_flags_and_unreadable_markers(self):
        with tempfile.TemporaryDirectory() as d:
            tl = self.read(self.build(d))
        self.assertEqual([(r["name"], r["flags"], r["enabled"]) for r in tl["items"]],
                         [("on", 0, True), ("off", 2, False)])
        self.assertIs(tl["markers_unreadable"], True)
        self.assertIsNone(tl["tracks"])  # Project.db does not record the track switch

    def test_without_flags_column(self):
        with tempfile.TemporaryDirectory() as d:
            tl = self.read(self.build(d, with_flags=False))
        self.assertEqual([(r["flags"], r["enabled"]) for r in tl["items"]], [(None, None)])


if __name__ == "__main__":
    unittest.main()
