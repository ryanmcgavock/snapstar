"""Run with: python3 -m unittest discover tests"""
import importlib.machinery
import importlib.util
import io
import os
import struct
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

sys.dont_write_bytecode = True
_loader = importlib.machinery.SourceFileLoader(
    "snapstar", str(Path(__file__).resolve().parent.parent / "snapstar"))
snapstar = importlib.util.module_from_spec(importlib.util.spec_from_loader("snapstar", _loader))
_loader.exec_module(snapstar)

DARKTABLE = """<?xml version="1.0" encoding="UTF-8"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about=""
    xmlns:xmp="http://ns.adobe.com/xap/1.0/"
    xmlns:darktable="http://darktable.sf.net/"
   xmp:Rating="1"
   darktable:history_end="4">
   <darktable:history><rdf:Seq><rdf:li darktable:operation="exposure"/></rdf:Seq></darktable:history>
  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
"""


class TempDir(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def photo(self, name="a.jpg", size=(60, 40), **kw):
        path = self.dir / name
        Image.new("RGB", size, (90, 120, 150)).save(path, **kw)
        return path


class Ratings(TempDir):
    def test_round_trip(self):
        photo = self.photo()
        before = photo.read_bytes()
        for rating in (-1, 1, 5, 0):
            snapstar.write_rating(photo, rating)
            self.assertEqual(snapstar.read_rating(photo), rating)
        self.assertEqual(photo.read_bytes(), before)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["a.jpg", "a.jpg.xmp"])

    def test_clearing_an_unrated_photo_creates_nothing(self):
        photo = self.photo()
        snapstar.write_rating(photo, 0)
        self.assertFalse(snapstar.sidecar(photo).exists())

    def test_darktable_edits_survive(self):
        photo = self.photo()
        snapstar.sidecar(photo).write_text(DARKTABLE)
        snapstar.write_rating(photo, 4)
        self.assertEqual(snapstar.sidecar(photo).read_text(),
                         DARKTABLE.replace('Rating="1"', 'Rating="4"'))

    def test_rating_added_when_sidecar_has_none(self):
        for text in (DARKTABLE.replace('   xmp:Rating="1"\n', ""),
                     DARKTABLE.replace('   xmp:Rating="1"\n', "").replace(
                         '    xmlns:xmp="http://ns.adobe.com/xap/1.0/"\n', "")):
            new = snapstar.with_rating(text, 3)
            self.assertIn('xmp:Rating="3"', new)
            ET.fromstring(new.encode())

    def test_element_form(self):
        text = DARKTABLE.replace('   xmp:Rating="1"\n', "").replace(
            "<darktable:history>", "<xmp:Rating>2</xmp:Rating><darktable:history>")
        photo = self.photo()
        snapstar.sidecar(photo).write_text(text)
        self.assertEqual(snapstar.read_rating(photo), 2)
        snapstar.write_rating(photo, 5)
        self.assertEqual(snapstar.read_rating(photo), 5)

    def test_broken_sidecar_is_left_alone(self):
        photo = self.photo()
        snapstar.sidecar(photo).write_text("<rdf:Description")
        with self.assertRaises((ValueError, ET.ParseError)):
            snapstar.write_rating(photo, 5)
        self.assertEqual(snapstar.sidecar(photo).read_text(), "<rdf:Description")


class Files(TempDir):
    def test_scan_order_and_types(self):
        for name, when in (("b.JPG", 1), ("a.jpg", 2), ("c.png", 3)):
            os.utime(self.photo(name, format="PNG" if name == "c.png" else "JPEG"), (when, when))
        (self.dir / "clip.mov").touch()
        (self.dir / "upload").mkdir()
        self.assertEqual([p.path.name for p in snapstar.scan(self.dir)], ["b.JPG", "a.jpg", "c.png"])

    def test_picks(self):
        photos = [(self.photo(f"{r}.jpg"), r) for r in (-1, 0, 2, 3, 5)]
        dest = self.dir / "upload"
        self.assertEqual(snapstar.copy_picks(photos, dest), (2, 0, 0))
        self.assertEqual(sorted(p.name for p in dest.iterdir()), ["3.jpg", "5.jpg"])
        photos[3] = (photos[3][0], 1)
        self.assertEqual(snapstar.copy_picks(photos, dest), (0, 1, 1))
        self.assertTrue((dest / "3.jpg").exists())

    def test_decode_applies_orientation(self):
        exif = Image.Exif()
        exif[274] = 6
        path = self.photo(size=(800, 400), exif=exif)
        self.assertEqual(snapstar.decode(path).size, (400, 800))
        self.assertEqual(snapstar.decode(path, 200).size, (100, 200))

    def test_embedded_preview(self):
        # Camera layout: a 4:3 preview with black bars around a 3:2 photo stored sideways.
        tiny, buf = Image.new("RGB", (160, 120)), io.BytesIO()
        tiny.paste((200, 60, 60), (0, 7, 160, 113))
        tiny.save(buf, "JPEG")
        start = 8 + 2 + 12 + 4 + 2 + 24 + 4
        exif = (b"Exif\0\0II*\0" + struct.pack("<I", 8)
                + struct.pack("<HHHII", 1, 0x0112, 3, 1, 8) + struct.pack("<I", 26)
                + struct.pack("<HHHIIHHIII", 2, 0x0201, 4, 1, start, 0x0202, 4, 1, len(buf.getvalue()), 0)
                + buf.getvalue())
        im = snapstar.embedded(self.photo(size=(600, 400), exif=exif))
        self.assertEqual(im.size, (107, 160))
        self.assertGreater(im.getpixel((2, 80))[0], 120)

    def test_no_embedded_preview(self):
        with self.assertRaises(Exception):
            snapstar.embedded(self.photo())


if __name__ == "__main__":
    unittest.main()
