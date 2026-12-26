"""Run with: python3 -m unittest discover tests"""
import base64
import importlib.machinery
import importlib.util
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

sys.dont_write_bytecode = True
_loader = importlib.machinery.SourceFileLoader(
    "snapstar", str(Path(__file__).resolve().parent.parent / "snapstar"))
snapstar = importlib.util.module_from_spec(importlib.util.spec_from_loader("snapstar", _loader))
_loader.exec_module(snapstar)
_home = tempfile.TemporaryDirectory()  # so that no test can reach the real settings, history or cache
snapstar.SETTINGS, snapstar.LOG, snapstar.CACHE = (Path(_home.name, n) for n in ("settings.json", "log.tsv", "cache"))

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


class Tags(TempDir):
    def test_typing(self):
        self.assertEqual(snapstar.split_tags(" Trip , trip,, big  sky,"), ["Trip", "big sky"])

    def test_round_trip_keeps_rating(self):
        photo = self.photo()
        snapstar.write_field(photo, "tags", [])
        self.assertFalse(snapstar.sidecar(photo).exists())
        for tags in (["a & <b>", "café"], ["x"], []):
            snapstar.write_rating(photo, 4)
            snapstar.write_field(photo, "tags", tags)
            now = snapstar.Photo(photo)
            self.assertEqual((now.tags, now.rating), (tags, 4))

    def test_credit(self):
        photo = self.photo()
        snapstar.sidecar(photo).write_text(DARKTABLE)
        for creator, rights in (("Ann & Bo", "© 2026"), ("", "CC0"), ("", "")):
            snapstar.write_field(photo, "creator", creator)
            snapstar.write_field(photo, "copyright", rights)
            now = snapstar.Photo(photo)
            self.assertEqual((now.creator, now.copyright, now.rating), (creator, rights, 1))
        self.assertEqual(ET.canonicalize(snapstar.sidecar(photo).read_text(), strip_text=True),
                         ET.canonicalize(DARKTABLE, strip_text=True))

    def test_first_release_sidecar(self):
        photo = self.photo()
        snapstar.sidecar(photo).write_text(
            '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
            '<rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmp:Rating="3"/></rdf:RDF></x:xmpmeta>')
        snapstar.write_field(photo, "tags", ["a"])
        now = snapstar.Photo(photo)
        self.assertEqual((now.tags, now.rating), (["a"], 3))

    def test_darktable_edits_and_hierarchy(self):
        both = """   <dc:subject xmlns:dc="http://purl.org/dc/elements/1.1/"><rdf:Bag><rdf:li>cat</rdf:li><rdf:li>dog</rdf:li></rdf:Bag></dc:subject>
   <lr:hierarchicalSubject xmlns:lr="http://ns.adobe.com/lightroom/1.0/"><rdf:Bag><rdf:li>pets|cat</rdf:li><rdf:li>pets|dog</rdf:li></rdf:Bag></lr:hierarchicalSubject>
"""
        text = DARKTABLE.replace("   <darktable:history>", both + "   <darktable:history>")
        new = snapstar.with_tags(text, ["cat", "fish"])
        self.assertEqual(snapstar.list_in(new, "tags"), ["cat", "fish"])
        self.assertEqual(snapstar.list_in(new, "paths"), ["pets|cat", "fish"])
        self.assertEqual(ET.canonicalize(snapstar.with_tags(new, []), strip_text=True),
                         ET.canonicalize(DARKTABLE, strip_text=True))


class Files(TempDir):
    def test_scan_order_and_types(self):
        for name, when in (("b.JPG", 1), ("a.jpg", 2), ("c.png", 3)):
            os.utime(self.photo(name, format="PNG" if name == "c.png" else "JPEG"), (when, when))
        (self.dir / "clip.mov").touch()
        (self.dir / "export").mkdir()
        self.assertEqual([p.path.name for p in snapstar.scan(self.dir)], ["b.JPG", "a.jpg", "c.png"])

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
        with Image.open(self.photo(size=(600, 400), exif=exif)) as photo:
            im = snapstar.embedded(photo)
        self.assertEqual(im.size, (107, 160))
        self.assertGreater(im.getpixel((2, 80))[0], 120)

    def test_no_embedded_preview(self):
        with self.assertRaises(Exception), Image.open(self.photo()) as photo:
            snapstar.embedded(photo)


class Exporting(TempDir):
    def setUp(self):
        super().setUp()
        self.dest = self.dir / "out"

    def shot(self, name="a.jpg", size=(600, 400), turn=1, **kw):
        exif = Image.Exif()
        exif[0x0110], exif[0x0112] = "X100T", turn
        exif[0x8769] = {0x9003: "2026:12:20 10:00:00", 0x927C: b"x" * 500}
        exif[0x8825] = {1: "N", 2: (40.0, 1.0, 2.0)}
        path = self.dir / name
        Image.effect_noise(size, 60).convert("RGB").save(path, exif=exif, quality=97, **kw)
        return snapstar.Photo(path)

    def export(self, photos, **settings):
        exporter = snapstar.Exporter(snapstar.DEFAULTS | settings)
        result = exporter.run(photos, self.dest / exporter.folder)
        return dict(result), {p.name: p for p in (self.dest / exporter.folder).iterdir()}

    def test_sizes(self):
        def fit(preset, *size):
            return snapstar.Exporter(snapstar.DEFAULTS | {"export": preset}).fit(*size)
        self.assertEqual(fit("google", 4896, 3264), (4896, 3264))
        w, h = fit("google", 6000, 4000)
        self.assertTrue(15.9e6 < w * h <= 16e6 and abs(w / h - 1.5) < 0.001)
        self.assertEqual(fit("web", 6000, 4000), (2048, 1365))
        self.assertEqual(fit("web", 800, 600), (800, 600))
        self.assertEqual(fit("instagram", 4000, 6000), (1080, 1620))

    def test_details(self):
        photo = self.shot(turn=6)
        before = photo.path.read_bytes()
        photo.creator, photo.copyright = "Ann é", "CC0"
        for details, gps, camera in (("all", True, "X100T"), ("no-location", False, "X100T"), ("none", False, None)):
            result, files = self.export([photo], export="custom", export_edge=300, export_details=details)
            self.assertEqual(result, {"exported": 1})
            with Image.open(files["a.jpg"]) as im:
                exif = im.getexif()
                self.assertEqual((im.size, exif.get(0x0110), bool(exif.get_ifd(0x8825)), exif.get(0x0112)),
                                 ((200, 300), camera, gps, None))
                self.assertEqual("exif" in im.info, details != "none")
                if camera:
                    shot = exif.get_ifd(0x8769)
                    self.assertEqual((shot[0x9003], 0x927C in shot, exif[0x8298]),
                                     ("2026:12:20 10:00:00", False, "CC0"))
        self.assertEqual(photo.path.read_bytes(), before)

    def test_repeats_and_originals(self):
        photo = self.shot()
        result, files = self.export([photo], export="original")
        self.assertEqual((result, files["a.jpg"].read_bytes()), ({"exported": 1}, photo.path.read_bytes()))
        self.assertEqual(self.export([photo], export="original")[0], {"present": 1})

    def test_never_larger_than_the_original(self):
        photo = self.shot()
        with Image.open(photo.path) as im:
            im.save(photo.path, quality=20)
        _, files = self.export([photo], export="google")
        self.assertEqual(files["a.jpg"].read_bytes(), photo.path.read_bytes())

    def test_other_formats_and_bad_files(self):
        Image.new("RGBA", (50, 40), (255, 0, 0, 0)).save(self.dir / "a.png")
        (self.dir / "bad.jpg").write_bytes(b"nope")
        result, files = self.export([snapstar.Photo(self.dir / n) for n in ("a.png", "bad.jpg")], export="web")
        self.assertEqual((result, list(files)), ({"exported": 1, "unreadable": 1}, ["a.png.jpg"]))
        with Image.open(files["a.png.jpg"]) as im:
            self.assertEqual((im.format, im.getpixel((5, 5))), ("JPEG", (255, 255, 255)))


class Edits(TempDir):
    def test_turns(self):
        """Turning in steps, on screen and when exporting, all agree with Pillow."""
        im = Image.effect_noise((7, 5), 90)
        for first in range(1, 9):
            for then in range(1, 9):
                step = im
                for turn in (first, then):
                    step = step.transpose(snapstar.FLIPS[turn]) if turn > 1 else step
                both = snapstar.turned(first, then)
                once = im.transpose(snapstar.FLIPS[both]) if both > 1 else im
                self.assertEqual((step.size, step.tobytes()), (once.size, once.tobytes()))
            box = (0.1, 0.2, 0.5, 0.9)
            there = snapstar.turn_box(box, first)
            for a, b in zip(snapstar.turn_box(there, first, back=True), box):
                self.assertAlmostEqual(a, b)

    def test_sidecar(self):
        for start in (None, DARKTABLE):
            photo = self.photo()
            if start:
                snapstar.sidecar(photo).write_text(start)
            snapstar.write_field(photo, "turn", 1)
            self.assertEqual(snapstar.sidecar(photo).exists(), bool(start))
            for turn, crop in ((6, None), (6, (0.1, 0.2, 0.75, 1.0)), (1, (0.0, 0.0, 0.5, 0.5)), (1, None)):
                snapstar.write_field(photo, "turn", turn)
                snapstar.write_field(photo, "crop", crop)
                now = snapstar.Photo(photo)
                self.assertEqual((now.turn, now.crop, now.edited()), (turn, crop, (turn, crop) != (1, None)))
            self.assertNotIn("snapstar:", snapstar.sidecar(photo).read_text())
            if start:
                self.assertEqual(ET.canonicalize(snapstar.sidecar(photo).read_text(), strip_text=True),
                                 ET.canonicalize(start, strip_text=True))

    def test_nonsense_is_ignored(self):
        for text in ('snapstar:Turn="9" snapstar:Crop="1 2"', 'snapstar:Turn="66" snapstar:Crop="0.5 0 0.4 1"',
                     'snapstar:Turn="" snapstar:Crop="0..1 0 1 1"'):
            self.assertEqual((snapstar.turn_in(text), snapstar.crop_in(text)), (1, None))

    def test_export(self):
        path = self.dir / "a.png"
        im = Image.new("RGB", (400, 200), "blue")
        im.paste("red", (0, 0, 200, 100))  # red in the top left quarter
        im.save(path)
        photo = snapstar.Photo(path)
        photo.crop, photo.turn = (0, 0, 0.75, 1), 6  # keep the left three quarters, then turn right
        for settings, size in (({"export_edge": 5000}, (200, 300)), ({"export_edge": 150}, (100, 150))):
            data, made = snapstar.Exporter(snapstar.DEFAULTS | {"export": "custom"} | settings).render(photo)
            with Image.open(io.BytesIO(data)) as out:
                w, h = out.size
                self.assertEqual((out.size, made), (size, size))
                self.assertGreater(out.getpixel((w - 9, 9))[0], 200)  # red is now top right
                for corner in ((9, 9), (9, h - 9), (w - 9, h - 9)):
                    self.assertGreater(out.getpixel(corner)[2], 200)

    def test_export_again_after_an_edit(self):
        path = self.dir / "a.jpg"
        Image.effect_noise((60, 40), 60).save(path)
        os.utime(path, (1e9, 1e9))
        photo, dest = snapstar.Photo(path), self.dir / "out"
        exporter = snapstar.Exporter(snapstar.DEFAULTS | {"export": "web"})
        self.assertEqual([exporter.export(photo, dest) for _ in range(2)], ["exported", "present"])
        time.sleep(0.02)
        snapstar.write_field(path, "turn", 6)
        photo.turn = 6
        self.assertEqual([exporter.export(photo, dest) for _ in range(2)], ["updated", "present"])
        with Image.open(dest / "a.jpg") as im:
            self.assertEqual(im.size, (40, 60))
        (dest / "a.jpg").write_bytes(b"changed by hand")
        time.sleep(0.02)
        snapstar.write_field(path, "turn", 3)
        self.assertEqual(exporter.export(photo, dest), "present")


class Agents(TempDir):
    def setUp(self):
        super().setUp()
        self.root, self.card = self.dir / "library", self.dir / "card"
        month = self.root / "2026-12"
        month.mkdir(parents=True)
        (self.card / "DCIM").mkdir(parents=True)
        for n in range(4):
            self.shot(month / f"{n}.jpg", n)
        self.outside = self.shot(self.dir / "secret.jpg", 9)
        self.old = snapstar.load_settings, snapstar.LOG, snapstar.CACHE
        snapstar.load_settings = lambda: snapstar.DEFAULTS | {"library": str(self.root)}
        snapstar.LOG, snapstar.CACHE = self.dir / "log.tsv", self.dir / "cache"
        self.agent = snapstar.Agent()

    def tearDown(self):
        snapstar.load_settings, snapstar.LOG, snapstar.CACHE = self.old
        super().tearDown()

    def shot(self, path, n):
        exif = Image.Exif()
        exif[0x0110] = "X100T" if n % 2 else "GR III"
        exif[0x8769] = {0x9003: f"2026:12:0{n + 1} 10:00:00"}
        exif[0x8825] = {1: "N", 2: (40.0, 1.0, 2.0)}
        Image.effect_noise((90 + n, 60), 60).convert("RGB").save(path, exif=exif)
        return path

    def ask(self, tool, fails=False, **args):
        result = self.agent.call(tool, args)
        self.assertEqual(result["isError"], fails, result)
        return result["content"][0]["text"]

    def ratings(self):
        return [p.rating for p in snapstar.scan(self.root / "2026-12")]

    def test_find(self):
        self.assertIn("2026-12: 4, 0, 4", self.ask("overview"))
        text = self.ask("find_photos")
        self.assertTrue(text.startswith("4 photos in 2026-12: 4 not rated"))
        self.assertEqual(json.loads(text.splitlines()[1])["photo"], "2026-12/0.jpg")
        self.assertEqual(len(self.ask("find_photos", folder=".", recursive=True, camera="x100").splitlines()), 3)
        self.assertEqual(len(self.ask("find_photos", taken_from="2026-12-02", taken_to="2026-12-03").splitlines()), 3)
        text = self.ask("find_photos", folder="2026-12", taken_from="2026-12-02", taken_to="2026-12-03", limit=1)
        self.assertIn("1 more: use skip=1", text)
        self.assertNotIn("40", self.ask("find_photos", details=True).replace("bytes", ""))

    def test_change_and_undo(self):
        self.assertIn("Would change 4 of 4", self.ask("change_photos", folder="2026-12", set_rating=4, preview=True))
        self.assertEqual(self.ratings(), [0] * 4)
        self.ask("change_photos", folder="2026-12", set_rating=4, add_tags=["a, b"], turn="right")
        self.ask("change_photos", folder="2026-12", tag="A", remove_tags=["B"], turn="left",
                 crop={"left": 0, "top": 0, "right": 0.5, "bottom": 1})
        first = snapstar.scan(self.root / "2026-12")[0]
        self.assertEqual((first.rating, first.tags, first.turn, first.crop), (4, ["a"], 1, (0, 0, 0.5, 1)))
        self.ask("undo_change")
        snapstar.write_field(first.path, "rating", 1)  # the person changes one in between
        self.assertIn("Left alone because they changed since: 0.jpg", self.ask("undo_change"))
        self.assertEqual(self.ratings(), [1, 0, 0, 0])
        self.ask("undo_change", fails=True)

    def test_refusals(self):
        before = self.outside.read_bytes()
        (self.root / "link").symlink_to(self.dir)
        for bad in ("../secret.jpg", str(self.outside), "link/secret.jpg", "2026-12/../../secret.jpg", "nope.jpg"):
            self.ask("change_photos", fails=True, photos=["2026-12/0.jpg", bad], set_rating=-1)
            self.ask("look_at_photos", fails=True, photos=[bad])
        for bad in ("..", "/", "link", "nope"):
            self.ask("find_photos", fails=True, folder=bad)
        self.ask("change_photos", fails=True, set_rating=-1)  # no photos named
        self.ask("change_photos", fails=True, folder="2026-12")  # nothing to change
        self.ask("change_photos", fails=True, folder="2026-12", rate=5)  # no such argument
        self.ask("change_photos", fails=True, folder="2026-12", set_rating=6)
        self.ask("change_photos", fails=True, folder="2026-12", set_rating=True)
        self.ask("change_photos", fails=True, photos=["2026-12/0.jpg"], tag="x", set_rating=1)
        self.assertEqual((self.ratings(), self.outside.read_bytes()), ([0] * 4, before))
        self.assertFalse(snapstar.sidecar(self.outside).exists())

    def test_look(self):
        for args, sizes in (({"photos": ["2026-12/0.jpg", "2026-12/1.jpg"]}, [(600, 322)]),
                            ({"photos": ["2026-12/1.jpg"], "close_up": True}, [(91, 60)])):
            content = self.agent.call("look_at_photos", args)["content"]
            images = [Image.open(io.BytesIO(base64.b64decode(c["data"]))) for c in content[1:]]
            self.assertEqual([im.size for im in images], sizes)
            self.assertNotIn("exif", images[0].info)

    def test_import_and_export(self):
        for n in (5, 6):
            self.shot(self.card / "DCIM" / f"{n}.jpg", n)
        (self.card / "DCIM/other.jpg").write_bytes((self.root / "2026-12/0.jpg").read_bytes())
        self.assertIn("2 photos to import", self.ask("import_photos", source=str(self.card)))
        self.assertEqual(len(self.ratings()), 4)
        self.assertIn("2 photos imported", self.ask("import_photos", source=str(self.card), tags=["trip"], preview=False))
        self.assertTrue(self.ask("find_photos", folder="2026-12", tag="trip").startswith("2 photos"))
        self.shot(self.card / "DCIM/7.jpg", 7)
        self.assertIn("1 to 2026-12/party", self.ask("import_photos", source=str(self.card), into="2026-12/party"))
        self.ask("import_photos", fails=True, source=str(self.card), into="../out")
        (self.card / "DCIM/7.jpg").unlink()
        self.ask("change_photos", photos=["2026-12/0.jpg"], set_rating=5)
        self.assertIn("Would export 1 photo", self.ask("export_photos", preset="web", folder="2026-12", min_rating=3, preview=True))
        self.assertIn("1 exported", self.ask("export_photos", preset="web", folder="2026-12", min_rating=3))
        with Image.open(self.root / "2026-12/export/for the web (no location)/0.jpg") as im:
            self.assertFalse(im.getexif().get_ifd(0x8825))
        self.assertIn("1 already there", self.ask("export_photos", preset="web", folder="2026-12", min_rating=3))
        self.assertIn("6 photos in .", self.ask("find_photos", folder=".", recursive=True))

    def test_slow_jobs(self):
        self.agent.patience = 0.05
        def slow(cancel, progress):
            progress("1 of 2")
            cancel.wait(5)
            return "stopped early"
        self.assertIn("Still running: 1 of 2", self.agent.start(slow))
        self.ask("export_photos", fails=True, preset="web", folder="2026-12")
        self.agent.patience = 5
        self.assertEqual(self.ask("check_job", stop=True), "stopped early")

    def test_protocol(self):
        """The real program, without a screen, as an AI app would start it."""
        config = self.dir / "config/snapstar"
        config.mkdir(parents=True)
        (config / "settings.json").write_text(json.dumps({"library": str(self.root)}))
        env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
        env |= {"XDG_CONFIG_HOME": str(self.dir / "config"), "XDG_DATA_HOME": str(self.dir / "data"),
                "XDG_CACHE_HOME": str(self.dir / "cache")}
        def ask(n, method, **params):
            return {"jsonrpc": "2.0", "id": n, "method": method, "params": params}
        sent = [ask(1, "initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={"name": "t"}),
                {"jsonrpc": "2.0", "method": "notifications/initialized"}, ask(2, "tools/list"),
                ask("three", "tools/call", name="find_photos", arguments={}), ask(4, "resources/list"),
                ask(5, "tools/call", name="nope"), ask(6, "ping")]
        text = "\n".join(map(json.dumps, sent)) + "\nnot json\n"
        done = subprocess.run([sys.executable, "-B", snapstar.__file__, "--mcp"], input=text, env=env,
                              capture_output=True, text=True, timeout=30)
        got = [json.loads(line) for line in done.stdout.splitlines()]
        self.assertEqual([m["id"] for m in got], [1, 2, "three", 4, 5, 6, None])
        self.assertEqual(got[0]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(len(got[1]["result"]["tools"]), len(snapstar.TOOLS))
        self.assertTrue(got[2]["result"]["content"][0]["text"].startswith("4 photos"))
        self.assertEqual([m["error"]["code"] for m in (got[3], got[4], got[6])], [-32601, -32602, -32700])
        self.assertEqual(got[5]["result"], {})


class Metadata(TempDir):
    def test_describe(self):
        exif = Image.Exif()
        exif[0x0110], exif[0x0112] = "GR III   ", 6
        exif[0x8769] = {0x829A: 0.002, 0x829D: 5.6, 0x8827: 800, 0x9003: "2026:12:20 10:00:00"}
        with Image.open(self.photo(exif=exif)) as im:
            info = snapstar.describe(self.dir / "a.jpg", im)
        self.assertEqual([info[k] for k in ("camera", "shutter", "aperture", "iso", "taken", "size", "type")],
                         ["GR III", "1/500 s", "f/5.6", "800", "2026-12-20 10:00:00", (40, 60), "JPG"])

    def test_describe_without_exif(self):
        with Image.open(self.photo("a.png")) as im:
            info = snapstar.describe(self.dir / "a.png", im)
        self.assertEqual((info["camera"], info["shutter"], info["type"]), ("", "", "PNG"))

    def test_black_and_white(self):
        self.assertTrue(snapstar.is_bw(Image.linear_gradient("L")))
        self.assertFalse(snapstar.is_bw(Image.new("RGB", (9, 9), (120, 122, 118))))
        self.assertFalse(snapstar.is_bw(Image.new("RGB", (9, 9), (90, 60, 30))))


class Importing(TempDir):
    def setUp(self):
        super().setUp()
        self.log, snapstar.LOG = snapstar.LOG, self.dir / "log/imported.tsv"
        self.addCleanup(setattr, snapstar, "LOG", self.log)
        self.lib = self.dir / "library"
        self.settings = snapstar.DEFAULTS | {"library": str(self.lib), "creator": "", "copyright": ""}
        self.card = self.dir / "card"

    def shoot(self, name, when, camera="X100T", colour=0):
        exif = Image.Exif()
        exif[0x0110] = camera
        exif[0x8769] = {0x9003: when}
        path = self.card / "DCIM" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (30, 20), (colour, 90, 90)).save(path, exif=exif)
        return path

    def tree(self):
        return sorted(str(p.relative_to(self.lib)) for p in self.lib.rglob("*") if p.is_file())

    def test_months_and_repeats(self):
        a = self.shoot("1/A.JPG", "2026:11:30 23:59:59")
        self.shoot("1/B.JPG", "2026:12:01 00:00:00")
        before = a.read_bytes()
        plan = snapstar.ImportPlan(self.card, self.settings)
        self.assertFalse(self.lib.exists())
        self.assertEqual(plan.run(), 2)
        self.assertEqual(self.tree(), ["2026-11/A.JPG", "2026-12/B.JPG"])
        self.assertEqual((a.read_bytes(), (self.lib / "2026-11/A.JPG").read_bytes()), (before, before))
        self.assertEqual(snapstar.ImportPlan(self.card, self.settings).new, [])
        (self.lib / "2026-11/A.JPG").unlink()  # moved elsewhere: still remembered
        self.assertEqual(snapstar.ImportPlan(self.card, self.settings).new, [])
        snapstar.LOG.unlink()  # log lost: recognised by content
        plan = snapstar.ImportPlan(self.card, self.settings)
        self.assertEqual((len(plan.new), len(plan.known)), (1, 1))

    def test_same_name_different_photo(self):
        self.shoot("1/A.JPG", "2026:12:01 10:00:00", colour=10)
        self.shoot("2/A.JPG", "2026:12:02 10:00:00", colour=200)
        snapstar.ImportPlan(self.card, self.settings).run()
        self.assertEqual(self.tree(), ["2026-12/A.JPG", "2026-12/A_1.JPG"])

    def test_duplicates_anywhere(self):
        a = self.shoot("1/A.JPG", "2026:12:01 10:00:00", colour=10)
        b = self.shoot("1/B.JPG", "2026:12:01 11:00:00", colour=99)
        (self.card / "DCIM/2").mkdir()
        (self.card / "DCIM/2/A copy.JPG").write_bytes(a.read_bytes())  # twice on the card
        old = self.lib / "holiday/renamed.jpg"  # already in the library, under another name
        old.parent.mkdir(parents=True)
        old.write_bytes(b.read_bytes())
        plan = snapstar.ImportPlan(self.card, self.settings)
        self.assertEqual((plan.total, len(plan.new), len(plan.known)), (3, 1, 2))
        plan.run()
        self.assertEqual(self.tree(), ["2026-12/A.JPG", "holiday/renamed.jpg"])

    def test_structure_names_and_credit(self):
        photo = self.shoot("1/A.JPG", "2026:12:01 10:20:30", camera="GR/III")
        self.settings |= {"folders": "{camera}/%Y", "rename": True, "creator": "A & B",
                          "copyright": "CC0", "tags": "one, two,"}
        snapstar.ImportPlan(self.card, self.settings).run()
        name = "GR-III/2026/20261201_102030_A.JPG"
        self.assertEqual(self.tree(), [name, name + ".xmp"])
        new = self.lib / name
        self.assertEqual(new.read_bytes(), photo.read_bytes())
        snapstar.write_rating(new, 4)
        now = snapstar.Photo(new)
        self.assertEqual((now.creator, now.copyright, now.tags, now.rating), ("A & B", "CC0", ["one", "two"], 4))

    def test_existing_sidecar_comes_along(self):
        photo = self.shoot("1/A.JPG", "2026:12:01 10:00:00")
        snapstar.write_rating(photo, 5)
        snapstar.ImportPlan(self.card, self.settings | {"creator": "Me"}).run()
        self.assertEqual(snapstar.read_rating(self.lib / "2026-12/A.JPG"), 5)

    def test_no_second_month_folder(self):
        when = snapstar.datetime(2026, 12, 5)
        for dest, pattern, expected in (
                ("/p", "%Y-%m", "/p/2026-12"), ("/p/2026-12", "%Y-%m", "/p/2026-12"),
                ("/p/2026-11", "%Y-%m", "/p/2026-11/2026-12"), ("/p/2026-12", "", "/p/2026-12"),
                ("/p/2026", "%Y/%Y-%m", "/p/2026/2026-12"), ("/p/2026/2026-12", "%Y/%Y-%m", "/p/2026/2026-12"),
                ("/p/2026-12", "%Y-%m/{camera}", "/p/2026-12/X")):
            self.assertEqual(str(snapstar.sorted_folder(Path(dest), pattern, when, "X")), expected)

    def test_into_one_folder(self):
        self.shoot("a.jpg", "2026:12:01 10:00:00")
        self.shoot("b.jpg", "2026:11:01 10:00:00", colour=9)
        party = self.dir / "elsewhere/party"
        plan = snapstar.ImportPlan(self.card, self.settings, into=party)
        total = len(plan.new)
        self.assertEqual({dst.parent for _, dst, _ in plan.new}, {party})
        self.assertEqual((plan.run(), total > 0), (total, True))
        snapstar.LOG.unlink()  # found again by their contents, although outside the library
        self.assertEqual(snapstar.ImportPlan(self.card, self.settings, into=party).new, [])
        with self.assertRaises(ValueError):
            snapstar.ImportPlan(self.card, self.settings, into=self.card / "DCIM")

    def test_event(self):
        self.shoot("a.jpg", "2026:12:31 23:00:00")
        self.shoot("b.jpg", "2026:12:31 23:50:00", colour=5)
        self.shoot("c.jpg", "2027:01:01 00:10:00", colour=9)
        plan = snapstar.ImportPlan(self.card, self.settings, event=" New/Year. ")
        self.assertEqual(dict(plan.folders), {self.lib / "2026-12/New-Year": 3})
        plan.arrange("")
        self.assertEqual(len(plan.folders), 2)
        with self.assertRaises(ValueError):
            plan.arrange("Export")
        plan.arrange("Party")
        plan.run()
        self.assertEqual(self.tree(), [f"2026-12/Party/{n}.jpg" for n in "abc"])
        self.shoot("d.jpg", "2026:12:30 10:00:00", colour=20)  # more of it later, straight into its folder
        plan = snapstar.ImportPlan(self.card, self.settings, into=self.lib / "2026-12/Party", event="Party")
        self.assertEqual(dict(plan.folders), {self.lib / "2026-12/Party": 1})

    def test_credit_on_import(self):
        self.assertEqual(snapstar.fill_in("© {year} {creator}", 2026, "Ann"), "© 2026 Ann")
        self.assertEqual(snapstar.fill_in("© {year} {creator}", 2026, ""), "")
        self.shoot("a.jpg", "2019:12:01 10:00:00")
        plan = snapstar.ImportPlan(self.card, self.settings | {"creator": "Ann", "copyright": "© {year} {creator}"})
        plan.run()
        photo = snapstar.Photo(plan.new[0][1])
        self.assertEqual((photo.creator, photo.copyright), ("Ann", "© 2019 Ann"))

    def test_old_empty_credit_gets_defaults(self):
        snapstar.SETTINGS.parent.mkdir(parents=True, exist_ok=True)
        snapstar.SETTINGS.write_text('{"creator": "Me", "copyright": ""}')
        now = snapstar.load_settings()
        self.assertEqual((now["creator"], now["copyright"]), ("Me", "© {year} {creator}"))
        snapstar.save_settings(now | {"copyright": ""})  # emptied on purpose, so it stays empty
        self.assertEqual(snapstar.load_settings()["copyright"], "")

    def test_bad_structures(self):
        for pattern in ("/", "../%Y", "a/../b"):
            with self.assertRaises(ValueError):
                snapstar.subfolder(pattern, snapstar.datetime.now(), "")
        self.assertEqual(str(snapstar.subfolder("/%Y", snapstar.datetime(2026, 1, 1), "")), "2026")

    def test_library_cannot_import_itself(self):
        self.lib.mkdir()
        for source in (self.lib, self.dir):
            with self.assertRaises(ValueError):
                snapstar.ImportPlan(source, self.settings)

    def test_stopping_keeps_what_is_done(self):
        for i in range(3):
            self.shoot(f"1/{i}.JPG", "2026:12:01 10:00:00", colour=i * 60)
        plan = snapstar.ImportPlan(self.card, self.settings, snapstar.threading.Event())
        self.assertEqual(plan.run(lambda done: plan.cancel.set()), 1)
        self.assertEqual(len(snapstar.ImportPlan(self.card, self.settings).new), 2)

    def test_settings(self):
        old, snapstar.SETTINGS = snapstar.SETTINGS, self.dir / "conf/settings.json"
        self.addCleanup(setattr, snapstar, "SETTINGS", old)
        self.assertEqual(snapstar.load_settings(), snapstar.DEFAULTS)
        snapstar.save_settings(self.settings)
        self.assertEqual(snapstar.load_settings(), self.settings)
        snapstar.SETTINGS.write_text('{"rename": "yes", "junk": 1, "creator": "Me"}')
        self.assertEqual(snapstar.load_settings(), snapstar.DEFAULTS | {"creator": "Me"})


if __name__ == "__main__":
    unittest.main()
