#!/usr/bin/env python3
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest

LIB = Path(__file__).resolve().parents[1] / "usr/share/vdr-rectools/plex_export.py"
spec = importlib.util.spec_from_file_location("plex_export", LIB)
plex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plex)


class PlexTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.video = self.base / "video"
        self.rec = self.video / "Film [x]" / "2026-05-22.09.54.1-0.rec"
        self.rec.mkdir(parents=True)
        self.out = self.base / "export"
        self.out.mkdir()
        (self.rec / "00001.ts").write_bytes(b"video")
        self.target = self.out / self.rec.relative_to(self.video)

    def export(self, out=None):
        plex.export_recording(str(self.video), str(out or self.out), self.rec, "Film [x]")

    def test_external_export_and_idempotence(self):
        (self.rec / "00001.srt").write_text("sub")
        (self.rec / "Film [x].nfo").write_text("nfo")
        self.export()
        self.export()
        self.assertEqual((self.target / "Film [x].ts").read_bytes(), b"video")
        self.assertEqual((self.target / "Film [x].srt").read_text(), "sub")
        self.assertEqual((self.target / "Film [x].nfo").read_text(), "nfo")
        self.assertFalse((self.rec / "Film [x].ts").is_symlink())
        (self.rec / "00001.srt").unlink()
        self.export()
        self.assertFalse((self.target / "Film [x].srt").is_symlink())

    def test_no_subtitles_and_multisegment(self):
        (self.rec / "00002.ts").write_bytes(b"more")
        self.export()
        self.assertFalse(self.target.exists())
        (self.rec / "00002.ts").unlink()
        self.export()
        self.assertFalse((self.target / "Film [x].srt").is_symlink())
        unrelated = self.target / "keep.txt"
        unrelated.write_text("keep")
        (self.rec / "00002.ts").write_bytes(b"new segment")
        self.export()
        self.assertFalse((self.target / "Film [x].ts").is_symlink())
        self.assertEqual(unrelated.read_text(), "keep")

    def test_external_segment_preserved(self):
        (self.rec / "00001.ts").unlink()
        external = self.base / "segment.ts"
        external.write_bytes(b"external")
        (self.rec / "00001.ts").symlink_to(external)
        self.export()
        self.assertEqual((self.target / "Film [x].ts").read_bytes(), b"external")
        self.assertEqual(plex.cleanup_plan(self.video), [])

    def test_unsafe_export_locations_and_collisions(self):
        inside = self.video / "inside"
        inside.mkdir()
        for out in (inside, self.video, self.base, ""):
            with self.assertRaises((ValueError, FileNotFoundError)):
                plex.export_recording(str(self.video), str(out), self.rec, "Film")
        redirected = self.out / "Film [x]"
        redirected.symlink_to(inside, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.export()
        redirected.unlink()
        self.target.mkdir(parents=True)
        occupied = self.target / "Film [x].ts"
        occupied.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            self.export()
        self.assertEqual(occupied.read_bytes(), b"keep")

    def test_cleanup_preview_and_apply(self):
        video_link = self.rec / "Film [x].ts"
        video_link.symlink_to("00001.ts")
        srt_link = self.rec / "Film [x].srt"
        srt_link.symlink_to("./00001.srt")
        (self.rec / "00002.ts").symlink_to("00001.ts")
        (self.rec / "other.ts").write_bytes(b"keep")
        (self.rec / "unrelated.ts").symlink_to("other.ts")
        (self.rec / "index").write_bytes(b"index")
        plex.cleanup(str(self.video), False, None)
        self.assertTrue(video_link.is_symlink())
        self.assertTrue(srt_link.is_symlink())
        backup = self.base / "backup.json"
        plex.cleanup(str(self.video), True, str(backup))
        self.assertFalse(video_link.is_symlink())
        self.assertFalse(srt_link.is_symlink())
        self.assertTrue((self.rec / "00002.ts").is_symlink())
        self.assertTrue((self.rec / "unrelated.ts").is_symlink())
        self.assertEqual((self.rec / "00001.ts").read_bytes(), b"video")
        self.assertEqual((self.rec / "index").read_bytes(), b"index")
        self.assertEqual(len(json.loads(backup.read_text())["links"]), 2)
        with self.assertRaises(FileExistsError):
            plex.cleanup(str(self.video), True, str(backup))

    def test_cleanup_dependency_and_backup_required(self):
        alias = self.rec / "Film [x].ts"
        alias.symlink_to("00001.ts")
        (self.rec / "dependent.ts").symlink_to(alias)
        self.assertEqual(plex.cleanup_plan(self.video), [])
        with self.assertRaises(ValueError):
            plex.cleanup(str(self.video), True, None)
        with self.assertRaises(ValueError):
            plex.cleanup(str(self.video), True, str(self.video / "backup.json"))
        self.assertTrue(alias.is_symlink())


if __name__ == "__main__":
    unittest.main()
