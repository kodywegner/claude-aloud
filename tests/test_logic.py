# SPDX-FileCopyrightText: 2026 kodywegner
# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks that need no sound, no window and no downloads.  Run: python3 -m unittest discover tests"""
import importlib.machinery
import importlib.util
import json
import os
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HOME = tempfile.TemporaryDirectory()
for name in ("XDG_DATA_HOME", "XDG_CONFIG_HOME", "CLAUDE_CONFIG_DIR"):
    os.environ.pop(name, None)
os.environ.update(HOME=HOME.name, XDG_RUNTIME_DIR=HOME.name + "/run")
sys.dont_write_bytecode = True
SCRIPT = str(Path(__file__).resolve().parent.parent / "claude-aloud")
loader = importlib.machinery.SourceFileLoader("claude_aloud", SCRIPT)
app = importlib.util.module_from_spec(importlib.util.spec_from_loader("claude_aloud", loader))
loader.exec_module(app)


SAID = {
    "a k7-9310B, DDR4-3200 and a T5-4400W lamp": "a k7 9310B, DDR4 3200 and a T5 4400W lamp", "an M.2 drive": "an M dot 2 drive",
    "the $129 Oakline or a $20 card": "the 129 dollar Oakline or a 20 dollar card", "The $5 you paid": "The 5 dollars you paid",
    "It's set to 1× now.": "It's set to one x now.", "1.5× or 4 ×": "one point five x or four x", "25x": "25 x", "3 × 4": "3 by 4",
    "1920×1080": "1920 by 1080", "10 ÷ 2 ± 1": "10 divided by 2 plus or minus 1", "≈ 5, ~12 GB": "about 5, about 12 gigabytes",
    "x ≤ 5, y ≥ 3": "x at most 5, y at least 3", "from 22 s → 3 s": "from 22 seconds to 3 seconds",
    "Settings → Display": "Settings, Display", "one • two": "one, two", "wait — what": "wait, what", "50% & more": "50 percent and more",
    "issue #12": "issue number 12", "2 + 2 = 4": "2 plus 2 equals 4", "72° or 20 °C": "72 degrees or 20 degrees Celsius",
    "$5, €3.50, £1.01": "5 dollars, 3 euros and 50 cents, 1 pound and 1 penny", "3–6 seconds": "3 to 6 seconds", "5 - 3": "5 minus 3",
    "call 555-1234": "call 555-1234", "200 ms, 1 s, 30s": "200 milliseconds, 1 second, 30 seconds",
    "100 MB/s": "100 megabytes per second", "at 9:06, 9:00, 10:30 AM": "at 9 oh 6, 9 o'clock, 10 30 AM", "2026-12-29": "December 29, 2026",
    "version 20.3155.1": "version 20 point 3155 point 1", "v1.2": "version 1 point 2",
    "~/.local/bin": "home slash dot local slash bin", "settings.py, README.md": "settings dot pie, README dot M D",
    "Meta+Alt+X or Ctrl+C": "Meta Alt X or Control C", "Done ✅ 🎉 👍🏽": "Done", "1. Open it": "1, Open it",
    "e.g. this": "for example, this", "run_by_project": "run by project", "13/13 pass": "13 out of 13 pass", "a [b] {c} | d ^ ⌘": "a b c d",
}


def pretend_installed(*voices):
    for e in app.ENGINES:
        app.shutil.rmtree(app.ENGINE_DIR / e, ignore_errors=True)
    for v in voices:
        home = app.ENGINE_DIR / app.VOICES[v]["engine"]
        app.write_file(home / "ready.json", b'{"packages": "x", "size": 1600000000}')
        if app.voice_file(v):
            app.write_file(home / "model" / app.voice_file(v), b"x")


class Base(unittest.TestCase):
    def setUp(self):
        app.CONF.unlink(missing_ok=True)
        pretend_installed()


class Text(Base):
    def test_markdown_is_made_speakable(self):
        said = app.clean("# Title\n- **Bold** and `code`\n```\nx = 1\n```\n[here](https://example.com/a) 🎉")
        self.assertEqual(said, "Title.\nBold and code.\nCode block skipped.\nhere.")

    def test_symbols_are_said_like_a_person_would(self):
        for written, said in SAID.items():
            with self.subTest(written):
                self.assertEqual(app.spoken_form(written), said)

    def test_ordinary_words_are_left_alone(self):
        for text in ("Don’t worry, it’s “fine” and I'll wait.", "A well-known, up-to-date co-op.", "Is it done? Yes! It is; really.",
                     "The café on Rue Ünal (the small one) opens at noon...", "日本語のテキスト。", "The 90s and 1980s, 85,991 people."):
            self.assertEqual(app.spoken_form(text), text)

    def test_nothing_is_glued_or_spelled_out(self):
        for text in SAID:
            said = app.spoken_form(text)
            self.assertNotRegex(said, r"[×÷±≈≤≥→←•—–%&@#+=~°$€£<>|{}\[\]\\^_*`]|  ")

    def test_split_keeps_every_word(self):
        text = "Short. A first real sentence that is long enough to matter. Another.\nA list item.\n" + "word " * 200
        pieces = app.split_text(text)
        self.assertEqual("".join("".join(pieces).split()), "".join(text.split()))
        self.assertLessEqual(max(map(len, pieces)), 400)
        self.assertEqual(pieces[:3], ["Short.", "A first real sentence that is long enough to matter. Another.", "A list item."])
        self.assertLessEqual(len(app.split_text("word " * 200)[0]), 140)
        self.assertEqual(app.split_text("...\n!"), [])

    def test_sentences_end_where_they_should(self):
        self.assertEqual(app.split_text(app.clean("1. Open it.\n2. Close it, e.g. now.")),
                         ["1, Open it.", "2, Close it, for example, now."])


class Settings(Base):
    def test_saving_keeps_other_keys(self):
        app.write_file(app.CONF, b'{"mine": 7, "speed": 1.2}')
        app.save_config(voice="heart")
        self.assertEqual(json.loads(app.CONF.read_text()), {"mine": 7, "speed": 1.2, "voice": "heart"})

    def test_old_voice_names_become_emma(self):
        app.save_config(voice="en_US-ryan-high")
        self.assertEqual(app.chosen_voice(), "emma")

    def test_hooks_are_added_once_and_removed_cleanly(self):
        mine = {"x": 1, "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "other"}]}]}}
        app.write_file(app.SETTINGS, json.dumps(mine).encode())
        with mock.patch("builtins.print"):
            app.edit_hooks(True)
            app.edit_hooks(True)
            self.assertEqual(app.SETTINGS.read_text().count("claude-aloud"), 2)
            app.edit_hooks(False)
        self.assertEqual(json.loads(app.SETTINGS.read_text()), mine)

    def test_switches(self):
        pretend_installed("emma")
        with mock.patch.object(app.subprocess, "Popen") as popen:
            for source, key in app.SWITCHES.items():
                app.save_config(**{key: False})
                popen.reset_mock()
                app.say("one " + source, source)
                popen.assert_not_called()
                app.save_config(**{key: True})
                app.say("two " + source, source)
                popen.assert_called()
            app.save_config(enabled=False)
            popen.reset_mock()
            app.say("three", "hook")
            popen.assert_not_called()

    def test_project_sessions_stay_silent(self):
        log = Path(HOME.name, "t.jsonl")
        log.write_text('{"type": "user", "projectsSession": true}\n')
        self.assertTrue(app.run_by_project({"transcript_path": str(log)}))
        log.write_text('{"type": "user"}\n')
        self.assertFalse(app.run_by_project({"transcript_path": str(log)}))


class Pronunciations(Base):
    def test_whole_words_in_any_case(self):
        e = [{"written": "GIF", "said": "jiff"}, {"written": "Wi-Fi", "said": "why fye"}, {"written": "Nguyen", "said": "win"}]
        self.assertEqual(app.respell("A gif, not gifts. Wi-Fi's on. NGUYEN!", e), "A jiff, not gifts. why fye's on. win!")

    def test_capitals_when_asked(self):
        e = [{"written": "IT", "said": "eye tee", "capitals": True}]
        self.assertEqual(app.respell("IT said it works.", e), "eye tee said it works.")

    def test_after_symbols_and_never_twice(self):
        e = [{"written": "settings.py", "said": "the settings file"}, {"written": "C++", "said": "see plus"},
             {"written": "a", "said": "b"}, {"written": "b", "said": "a"}, {"written": "New York", "said": "the city"},
             {"written": "York", "said": "yawk"}]
        self.assertEqual(app.respell(app.clean("Open settings.py in C++."), e), "Open the settings file in see plus.")
        self.assertEqual(app.respell("a b New York York", e), "b a the city yawk")

    def test_odd_entries_do_no_harm(self):
        for e in ([], [{}], [{"written": "", "said": "x"}], [{"written": "x", "said": ""}], [{"written": "(.*", "said": "\\1"}]):
            self.assertEqual(app.respell("Nothing changes here.", e), "Nothing changes here.")

    def test_used_when_speaking_and_kept(self):
        pretend_installed("emma")
        app.save_config(say_as=[{"written": "Kokoro", "said": "koh koh roh"}])
        app.save_config(speed=1.2)
        self.assertEqual(len(app.config()["say_as"]), 1)
        with mock.patch.object(app.subprocess, "Popen"), mock.patch.object(app, "connect") as connect:
            app.say("Kokoro is ready.", "hook")
        self.assertIn(b"koh koh roh is ready.", connect.return_value.sendall.call_args[0][0])


class Look(Base):
    def test_words_are_readable_in_both(self):
        def light(color):
            parts = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
            return 0.2126 * r + 0.7152 * g + 0.0722 * b

        def contrast(a, b):
            a, b = sorted((light(a), light(b)))
            return (b + 0.05) / (a + 0.05)
        for mode, (page, box, raised, _, *words) in app.COLORS.items():
            for back in (page, box, raised):
                for color in words:
                    with self.subTest(mode=mode, back=back, color=color):
                        self.assertGreater(contrast(color, back), 4.5)

    def test_every_engine_has_a_tag(self):
        for v in app.VOICES.values():
            engine = app.ENGINES[v["engine"]]
            self.assertTrue(engine["name"])
            self.assertIn(f"label.tag.{v['engine']} {{ background: alpha({engine['tag']}", app.window_css(True))

    def test_bare_keys(self):
        for combo, want in ((ord("X"), True), (app.SHIFT | ord("X"), True), (0x01000000 | app.SPECIAL_KEYS["F8"], True),
                            (app.META | ord("X"), False), (app.CTRL | ord("X"), False), (app.META | app.ALT | ord("X"), False), (0, False)):
            self.assertEqual(app.bare(combo), want)

    def test_bare_key_is_free_unless_a_voice_reads(self):
        with mock.patch.object(app, "kde_shortcuts") as kde, mock.patch.object(app, "current_shortcut", return_value=ord("X")):
            app.claim_key(True)
            self.assertEqual(kde.call_args[0][0], "setShortcutKeys")
            self.assertTrue((app.RUN / "key").exists())
            app.claim_key(False)
            self.assertEqual(kde.call_args[0][0], "setInactive")
            self.assertFalse((app.RUN / "key").exists())

    def test_style_sheet_is_filled_in(self):
        for dark in (False, True):
            css = app.window_css(dark)
            self.assertNotRegex(css, r"\b[A-Z]{3,}\b")
            self.assertIn(app.COLORS["dark" if dark else "light"][0], css)


class Speed(Base):
    def test_default_is_normal_and_limits_hold(self):
        self.assertEqual(app.config()["speed"], 1.0)
        app.save_config(speed=4.0)
        self.assertEqual(app.config()["speed"], 2.0)

    def test_normal_speed_changes_nothing(self):
        """At 1x the sound goes straight from the voice to the player."""
        pretend_installed("emma")
        out = Path(HOME.name, "played")
        with mock.patch.object(app, "request", lambda v, p, r: iter([b"ab" * 50, None])), \
                mock.patch.object(app, "player", lambda rate=0: ["sh", "-c", f"cat > {out}"]), \
                mock.patch.object(app, "changer", side_effect=AssertionError):
            app.RUN.mkdir(parents=True, exist_ok=True)
            self.assertTrue(app.speak_now("Hello.", {**app.DEFAULTS})[0])
        self.assertEqual(out.read_bytes(), b"ab" * 50)


    def test_stand_in_keeps_the_players_rate(self):
        """Rupert stops after his first piece. Emma goes on, at the rate the player was started with."""
        pretend_installed("emma", "rupert")
        rates, asked = [], []

        def request(voice, pieces, rate):
            asked.append((voice, len(pieces), rate))
            yield b"ab" * 50
            yield None
            if voice == "rupert":
                raise app.VoiceProblem("no room")
            for _ in pieces[1:]:
                yield b"ab" * 50
                yield None
        with mock.patch.object(app, "request", request), \
                mock.patch.object(app, "player", lambda rate=0: rates.append(rate) or ["sh", "-c", "cat > /dev/null"]):
            app.RUN.mkdir(parents=True, exist_ok=True)
            ok, detail = app.speak_now("\n".join(w * 60 + "." for w in ("One ", "Two ", "Six ")), {**app.DEFAULTS, "voice": "rupert"})
        self.assertTrue(ok, detail)
        self.assertEqual(asked, [("rupert", 3, None), ("emma", 2, 44100)])
        self.assertEqual(rates[-1], 44100)

    def test_changing_the_rate_keeps_the_tone(self):
        import math
        import struct
        wave = [int(9000 * math.sin(2 * math.pi * 300 * n / 24000)) for n in range(2400)]
        try:
            out = app.at_rate(struct.pack("<2400h", *wave), 24000, 44100)
        except ImportError:
            self.skipTest("numpy isn't here")
        out = struct.unpack(f"<{len(out) // 2}h", out)
        self.assertEqual(len(out), 4410)
        self.assertLess(max(abs(v - 9000 * math.sin(2 * math.pi * 300 * n / 44100)) for n, v in enumerate(out)), 20)


class Together(unittest.TestCase):
    def test_nothing_is_lost_and_nothing_gets_too_long(self):
        text = "\n".join(f"Line {chr(97 + n % 26)} says something short." for n in range(60))
        pieces = app.split_text(text)
        joined = app.together(pieces)
        self.assertLess(len(joined), len(pieces) / 5)
        self.assertEqual("\n".join(joined).split("\n"), pieces)
        self.assertLessEqual(max(map(len, joined)), 400)
        self.assertEqual(app.together(["Done."]), ["Done."])


class PartOfAFile(unittest.TestCase):
    def test_only_the_wanted_tensors_arrive(self):
        """Also when the connection breaks off in the middle."""
        import hashlib
        import io
        table = json.dumps({"__metadata__": {}, "big.x": {"dtype": "U8", "shape": [6], "data_offsets": [0, 6]},
                            "small.b": {"dtype": "U8", "shape": [2], "data_offsets": [6, 8]},
                            "small.a": {"dtype": "U8", "shape": [3], "data_offsets": [9, 12]},
                            "other": {"dtype": "U8", "shape": [1], "data_offsets": [8, 9]}}).encode()
        whole = len(table).to_bytes(8, "little") + table + b"xxxxxxBBoAAA"
        asked, broken = [], []

        class Answer(io.BytesIO):
            status = 206

        def urlopen(question, timeout):
            start, end = question.get_header("Range")[6:].split("-")
            asked.append(int(end) + 1 - int(start))
            if len(asked) == 3 and not broken:
                broken.append(1)
                raise ConnectionResetError("gone")
            return Answer(whole[int(start):int(end) + 1])
        to = Path(HOME.name, "part")
        with mock.patch("urllib.request.urlopen", urlopen), mock.patch.object(app.time, "sleep"):
            with self.assertRaisesRegex(app.VoiceProblem, "damaged"):
                app.download_part("https://x.test/f", ("small.",), to, "0")
            self.assertFalse(to.exists())
            asked.clear()
            real = hashlib.sha256
            seen = []
            with mock.patch.object(app.hashlib, "sha256", lambda: seen.append(real()) or seen[-1]):
                try:
                    app.download_part("https://x.test/f", ("small.",), to, "0")
                except app.VoiceProblem:
                    pass
            app.download_part("https://x.test/f", ("small.",), to, seen[0].hexdigest())
        got = to.read_bytes()
        size = int.from_bytes(got[:8], "little")
        head = json.loads(got[8:8 + size])
        self.assertEqual((sorted(head), got[8 + size:]), (["small.a", "small.b"], b"BBAAA"))
        self.assertEqual(head["small.a"]["data_offsets"], [2, 5])
        self.assertNotIn(6, asked)          # the big one was never asked for


class Queue(Base):
    """The real speaker process, with a pretend voice and player."""
    def setUp(self):
        super().setUp()
        pretend_installed("emma")
        self.log = Path(HOME.name, "order")
        self.log.unlink(missing_ok=True)
        fake = Path(HOME.name, "fake.py")
        fake.write_text(f"""import importlib.machinery, importlib.util, sys, time
sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("a", {SCRIPT!r})
app = importlib.util.module_from_spec(importlib.util.spec_from_loader("a", loader))
loader.exec_module(app)
def speak(text, cfg, voice=None, more=None):
    open({str(self.log)!r}, "a").write("<" + text)
    time.sleep(0.4)
    while more and (part := more()) is not None:
        open({str(self.log)!r}, "a").write("|" + part)
    open({str(self.log)!r}, "a").write(">")
    return True, "x"
app.speak_now = speak
app.speaker()
""")
        real = app.subprocess.Popen
        self.enterContext(mock.patch.object(app.subprocess, "Popen", lambda cmd, **k: real([sys.executable, str(fake), "_speak"], **k)))

    def wait(self):
        end = time.time() + 10
        while app.speaking() and time.time() < end:
            time.sleep(0.02)
        return self.log.read_text()

    def test_messages_wait_their_turn(self):
        for text, side in (("a1", "chat"), ("b1", "thread"), ("a2", "chat"), ("b2", "thread")):
            app.say(text, "project page", side=side)
        self.assertEqual(self.wait(), "<a1.><a2.><b1.><b2.>")      # one side first, nothing cut off
        app.say("later", "hook")
        self.assertTrue(self.wait().endswith("<later.>"))

    def part(self, text, last=False, reply="r"):
        with app.Lock():
            app.hand_over({"text": text, "source": "chat page", "voice": None, "side": None, "reply": reply, "last": last})

    def test_a_growing_reply_stays_together(self):
        self.part("One.")
        app.say("other", "hook")
        time.sleep(0.6)
        self.part(" Two.")
        time.sleep(0.2)
        self.part(" Three.")
        self.part("", True)
        self.assertEqual(self.wait(), "<One.| Two.| Three.><other.>")
        self.part("All at once.", True)
        self.assertTrue(self.wait().endswith("<All at once.>"))

    def test_stop_silences_the_rest_of_a_growing_reply(self):
        reader = app.EarlyReader("chat page", "r")
        reader.update("One is here. Two is", 0)
        reader.update("One is here. Two is", 0)
        time.sleep(0.2)
        app.stop()
        reader.update("One is here. Two is here. Three", 1)
        reader.update("One is here. Two is here. Three.", 2, finished=True)
        time.sleep(0.5)
        self.assertNotIn("Two", self.log.read_text())

    def test_stop_clears_everything(self):
        app.say("one", "hook")
        app.say("two", "chat page")
        time.sleep(0.2)
        app.stop()
        time.sleep(0.6)
        self.assertNotIn("two", self.log.read_text())
        app.say("three", "hook")
        self.assertTrue(self.wait().endswith("<three.>"))

    def test_same_reply_seen_twice_is_said_once(self):
        app.say("same", "hook")
        app.say("same", "code page")
        self.assertEqual(self.wait(), "<same.>")


class Voices(Base):
    def test_removing(self):
        pretend_installed("emma", "heart", "aiden")
        app.save_config(voice="heart")
        self.assertEqual(app.remove_voice("emma"), "heart")
        self.assertEqual(app.installed_voices(), ["heart", "aiden"])
        self.assertEqual(app.remove_voice("heart"), "aiden")
        self.assertFalse((app.ENGINE_DIR / "kokoro").exists())
        self.assertEqual(app.remove_voice("aiden"), "")
        with self.assertRaises(app.VoiceProblem):
            app.remove_voice("aiden")

    def test_removing_one_of_two_big_voices_keeps_the_engine(self):
        pretend_installed("emma", "rupert", "savannah")
        app.save_config(voice="savannah")
        self.assertEqual(app.remove_voice("rupert"), "savannah")
        self.assertTrue((app.ENGINE_DIR / "zonos/ready.json").exists())
        self.assertEqual(app.remove_voice("savannah"), "emma")
        self.assertFalse((app.ENGINE_DIR / "zonos").exists())

    def test_never_two_engines_on_the_graphics_card(self):
        app.RUN.mkdir(parents=True, exist_ok=True)
        stopped = []
        with open(app.RUN / "qwen.lock", "w") as held, \
                mock.patch.object(app, "graphics_card", lambda: (12000, 10000)), \
                mock.patch.object(app, "stop_engine", stopped.append), mock.patch.object(app.subprocess, "Popen"):
            app.fcntl.flock(held, app.fcntl.LOCK_EX)
            self.assertTrue(app.running("qwen"))
            app.start_engine("kokoro")
            self.assertEqual(stopped, [])
            app.start_engine("zonos")
            self.assertEqual(stopped, ["qwen"])
        self.assertFalse(app.running("qwen"))

    def test_no_voice_is_silent(self):
        with mock.patch.object(app.subprocess, "Popen") as popen:
            app.say("hello", "hook")
            popen.assert_not_called()

    def test_big_voice_needs_a_big_card(self):
        for card, able in ((None, False), ((4096, 4000), False), ((12227, 100), True)):
            with mock.patch.object(app, "graphics_card", lambda card=card: card):
                self.assertEqual(app.unsupported("aiden") is None, able)
                self.assertEqual(app.unsupported("rupert") is None, able)
                self.assertIsNone(app.unsupported("emma"))

    def test_failed_install_leaves_nothing(self):
        with mock.patch.object(app.subprocess, "run", return_value=mock.Mock(returncode=1, stdout="no route to host\n")):
            with self.assertRaisesRegex(app.VoiceProblem, "no route to host"):
                app.install_voice("emma")
        self.assertEqual([p.name for p in app.ENGINE_DIR.iterdir()], [".lock"])


class Lists(Base):
    PRICES = ("I found three small desks.\n- $129: Oakline WorkDesk 400 G2 Mini. It has 47 reviews (3.6 of 5).\n"
              "- $162.35: [Fernway K210s](https://example.com/k210s) with an M.3 shelf\n- A plain chair\n- A plain lamp\n\n"
              "I'd go for the $129 Oakline if the legs are included. Otherwise, get the other one")

    def test_everything_after_a_list_is_there(self):
        pieces = app.split_text(app.clean(self.PRICES))
        for some in (pieces, app.together(pieces)):
            said = "\n".join(some)
            for words in ("three small desks", "47 reviews", "M dot 3 shelf", "A plain chair", "A plain lamp",
                          "legs are included", "get the other one."):
                self.assertIn(words, said)
        self.assertTrue(pieces[-1].endswith("get the other one."))

    def test_lines_with_numbers_are_made_one_by_one(self):
        pieces = app.together(["A plain chair.", "A plain lamp.", "129 dollars: Oakline.", "171 dollars: Fernway.", "The end."])
        self.assertEqual(pieces, ["A plain chair.\nA plain lamp.", "129 dollars: Oakline.", "171 dollars: Fernway.", "The end."])

    def test_length_of_numbers(self):
        for text, letters in (("184", 21), ("2,027", 22), ("0", 4), ("1000000", 11), ("USB", 9), ("I am", 3), ("a 20% cut", 15)):
            self.assertAlmostEqual(app.spoken_size(text), letters, delta=2, msg=text)

    def test_how_long_a_text_takes(self):
        # Measured with Rupert
        for text, seconds in (("171 dollars and 80 cents: Fernway K210s with an M dot 3 shelf.", 8.6),
                              ("The map loads twice as fast.", 2.5), ("Pick the folder called Photos.", 2.6)):
            self.assertAlmostEqual(app.usual_seconds(text) / seconds, 1, delta=0.25, msg=text)


class ShortTakes(Base):
    def test_a_take_that_is_far_too_long(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("needs numpy")
        speech = lambda seconds: (np.sin(np.arange(int(24000 * seconds)) / 20) * 9000).astype("<i2").tobytes()
        quiet = bytes(24000)
        self.assertLess(app.too_long(quiet + speech(0.7) + quiet, "Done.", 24000), 1.5)
        self.assertGreater(app.too_long(quiet + speech(2.5) + quiet, "Done.", 24000), 1.5)
        self.assertEqual(app.too_long(quiet, "Done.", 24000), 0)
        self.assertLess(app.too_long(speech(2.6), "It is 42%, via USB.", 24000), 1.5)


class SteadyVoice(Base):
    def setUp(self):
        super().setUp()
        try:
            import numpy as np
        except ImportError:
            self.skipTest("needs numpy")
        self.tone = lambda high, seconds=1.0: sum(np.sin(np.arange(int(24000 * seconds)) / 24000 * 2 * np.pi * high * n) / n
                                                  for n in range(1, 6)).astype("f4") * 0.2

    def test_pitch(self):
        for high in (100, 145, 220, 300):
            self.assertAlmostEqual(app.pitch(self.tone(high), 24000) / high, 1, delta=0.06)
        self.assertEqual(app.pitch(self.tone(145) * 0, 24000), 0)
        self.assertEqual(app.pitch(self.tone(145)[:100], 24000), 0)

    def test_the_calm_take_is_the_least_odd(self):
        calm, excited = self.tone(140), self.tone(260)
        self.assertLess(app.oddness(calm, "Good catch.", 24000, True), 0.22)
        self.assertGreater(app.oddness(excited, "Good catch.", 24000, True), 0.22)
        self.assertGreater(app.oddness(self.tone(140, 4), "Done.", 24000, True), 0.22)      # a long hum
        self.assertLess(app.oddness(self.tone(140, 4), "Done.", 24000, False), 0.22)        # not over yet: no judging its length


class Sharing(Base):
    """Engines with the same PyTorch keep one copy of the files both have."""
    def engine(self, name, files):
        for path, text in files.items():
            f = app.ENGINE_DIR / name / "venv/lib/python3.12/site-packages" / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text)
        app.site_packages(name)
        return app.site_packages(name)

    def test_shared_files_survive_removing_either(self):
        first = self.engine("qwen", {"torch/big.so": "x" * 9000, "torch/include/a.h": "x", "torch/bin/test_a": "x",
                                     "torch/bin/torch_shm_manager": "x", "nvidia/nccl/lib/a.bc": "x", "nvidia/nccl/lib/a.so": "x"})
        app.trim("qwen")
        self.assertEqual(sorted(p.name for p in first.rglob("*") if p.is_file()), ["a.so", "big.so", "torch_shm_manager"])
        self.assertAlmostEqual(app.still_needed("zonos", "download"), 5.2)
        (app.ENGINE_DIR / "qwen/ready.json").write_text(json.dumps({"packages": "x"}))
        self.assertLess(app.still_needed("zonos", "download"), 2.5)
        self.assertEqual(app.still_needed("kokoro", "download"), 0.7)
        second = self.engine("zonos", {"own.py": "y" * 9000})
        whole = app.disk_use(app.ENGINE_DIR)
        app.share_packages("zonos")
        self.assertLess(app.disk_use(app.ENGINE_DIR) - whole, 9000)
        self.assertLess(app.disk_use(app.ENGINE_DIR / "zonos", alone=True), app.disk_use(app.ENGINE_DIR / "zonos"))
        app.shutil.rmtree(app.ENGINE_DIR / "qwen")
        self.assertEqual((second / "torch/big.so").read_text(), "x" * 9000)

    def test_stand_ins_leave_nothing_behind(self):
        with app.stand_ins("not_there", "not_there.deep"):
            import not_there.deep
            from not_there import anything
            self.assertIsNone(anything)
        self.assertNotIn("not_there", app.sys.modules)


class Node:
    def __init__(self, role, cls="", *kids, tag="", text=""):
        self.role, self.cls, self.kids, self.tag, self.text, self.up = role, cls, kids, tag, text, None

    clear_cache_single = lambda self: None
    get_parent = lambda self: self.up
    get_child_count = lambda self: len(self.kids)
    get_child_at_index = lambda self, i: self.kids[i]


class FakeTree(app.Tree):
    """The page reader, on a page laid out like the app's."""
    def __init__(self):
        super().__init__(None)
        self.looks = 0

    def role(self, n):
        self.looks += 1
        return n.role

    def name(self, n):
        return n.text

    def attrs(self, n):
        return {"class": n.cls, "tag": n.tag}

    def kids(self, n):
        for k in n.kids:
            k.up = n
            yield k


def words(text):
    return Node("paragraph", "", Node("static", text=text), tag="p")


def article(kind, *lines):
    hidden = Node("heading", "sr-only select-none", Node("static", text="who wrote it"), tag="h3")
    body = [words(t) for t in lines]
    if kind == "user":
        inner = [hidden, Node("section", "cds-message-bubble group/bubble", *body)]
    elif kind == "claude":
        inner = [Node("section", "group/message-row relative", hidden, *body)]
    else:           # a forwarded copy
        inner = [Node("section", "group/message-row relative", Node("section", "relative flex rounded-card", *body),
                      Node("button", text="From the chat"))]
    return Node("article", "relative", Node("section", "group/msg group/message-row", *inner))


def project_page(chat=None, thread=None):
    parts = []
    if chat:
        parts.append(Node("section", "tiles-shell", Node("section", "relative [&_[data-overview-feed]]:x", Node("panel", "", *chat))))
    if thread:
        parts.append(Node("section", "", Node("landmark", "relative isolate", Node("scroll pane", "", Node("panel", "", *thread)))))
    return Node("document web", "", Node("landmark", "dframe-content", Node("landmark", "dframe-pane", Node("section", "relative", *parts))))


class Panes(Base):
    def run_pages(self, read, *pages):
        w, out, now = app.FeedWatcher(0.4), [], 0.0
        for page in pages:
            for _ in range(4):
                new, sent = w.update(FakeTree().feeds(page), now, read)
                out += [text.strip() for _, text in new] + (["STOP"] if sent else [])
                now += 0.2
        return out

    def setUp(self):
        super().setUp()
        self.c = [article("user", "my question"), article("claude", "chat old")]
        self.t = [article("user", "thread start"), article("claude", "thread old")]

    def test_sides_are_told_apart(self):
        self.assertEqual([side for side, _ in FakeTree().feeds(project_page(self.c, self.t))], ["thread", "chat"])
        self.assertEqual([side for side, _ in FakeTree().feeds(project_page(self.c))], ["chat"])
        self.assertEqual([side for side, _ in FakeTree().feeds(project_page(None, self.t))], ["thread"])

    def test_a_long_chat_is_not_read_in_full_every_time(self):
        tree, chat = FakeTree(), [article("claude", f"message {i}") for i in range(40)]
        page = project_page(chat, self.t)
        with mock.patch.object(app.time, "monotonic", lambda: self.now):
            self.now = 100
            first, looks = tree.feeds(page), tree.looks
            tree.looks = 0
            self.now = 100.3
            self.assertEqual(tree.feeds(page), first)
            self.assertLess(tree.looks, looks / 3)
            lists = page.kids[0].kids[0].kids[0].kids
            lists[0].kids[0].kids[0].kids += (article("claude", "a new one"),)
            self.now = 100.6
            self.assertEqual(dict(tree.feeds(page))["chat"][-1][1].strip(), "a new one")
            chat[3].kids[0].kids[0].kids += (words("edited"),)
            self.now = 140
            self.assertIn("edited", dict(tree.feeds(page))["chat"][3][1])
            lists[1].kids[0].kids[0].kids[0].kids = ()        # the thread closes
            self.now = 140.2
            self.assertEqual([side for side, _ in tree.feeds(page)], ["chat"])

    def test_only_the_chosen_side_is_read(self):
        both = project_page(self.c + [article("claude", "chat new")], self.t + [article("claude", "thread new")])
        start = project_page(self.c, self.t)
        self.assertEqual(self.run_pages("chat", start, both), ["chat new"])
        self.assertEqual(self.run_pages("thread", start, both), ["thread new"])
        self.assertEqual(sorted(self.run_pages("both", start, both)), ["chat new", "thread new"])

    def test_a_message_on_both_sides_is_read_once(self):
        n = [article("claude", "the same words")]
        self.assertEqual(self.run_pages("both", project_page(self.c, self.t), project_page(self.c + n, self.t + n)), ["the same words"])

    def test_opening_closing_and_switching_threads(self):
        other = [article("user", "another"), article("claude", "other old"), article("claude", "other old two")]
        for read in ("chat", "thread", "both"):
            self.assertEqual(self.run_pages(read, project_page(self.c), project_page(self.c, self.t), project_page(self.c, other),
                                            project_page(self.c), project_page(None, self.t), project_page(self.c, self.t),
                                            project_page(self.c), Node("document web"), project_page(self.c, self.t)), [])

    def test_thread_opened_by_itself_is_read(self):
        self.assertEqual(self.run_pages("chat", project_page(None, self.t), project_page(None, self.t + [article("claude", "alone")])),
                         ["alone"])

    def test_forwarded_copies_are_never_read(self):
        """What the user writes in the chat shows up in the thread. It isn't read, and it doesn't stop the speech."""
        mine = "please make the button bigger and blue"
        for copy in (article("forwarded", mine), article("forwarded", mine, "A note from one session to another.", "More of it."),
                     article("claude", mine)):          # even if a copy looks like Claude's own message
            for read in ("chat", "thread", "both"):
                sent = self.c + [article("user", mine)]
                self.assertEqual(self.run_pages(read, project_page(self.c, self.t), project_page(sent, self.t),
                                                project_page(sent, self.t + [copy])), ["STOP"])
        answer = self.t + [article("forwarded", mine), article("claude", "Done, the button is bigger.")]
        self.assertEqual(self.run_pages("thread", project_page(self.c, self.t), project_page(self.c, answer)), ["Done, the button is bigger."])
        self.assertEqual(self.run_pages("thread", project_page(self.c, self.t), project_page(self.c, answer[:-1])), [])


class QuietPages(Base):
    """While nothing happens the page is hardly read, and what does happen is noticed at once."""
    def watch(self, path, page, happens, until):
        """Run the reader on a page with a pretend clock. happens: {second: what to do then}."""
        clock, did, looks, happens = [0.0], [], [0], sorted(happens.items())

        class Tree(FakeTree):
            def __init__(self, _):
                super().__init__()
            documents = lambda self, name: [page]
            path = lambda self, doc: path

            def role(self, n):
                looks[0] += 1
                return n.role

        class End(BaseException):
            pass

        def sleep(seconds):
            clock[0] += seconds
            while happens and clock[0] >= happens[0][0]:
                happens.pop(0)[1]()
            if clock[0] > until:
                raise End
        pretend_installed("emma")
        pretend = mock.Mock(sleep=sleep, monotonic=lambda: clock[0], time=lambda: clock[0])
        with mock.patch.multiple(app, Tree=Tree, load_atspi=mock.DEFAULT, enable_accessibility=mock.DEFAULT, claim_key=mock.DEFAULT,
                                 warm_up=mock.DEFAULT, time=pretend,
                                 say=lambda text, *a, **k: did.append((round(clock[0], 1), text.strip())),
                                 hand_over=lambda item: did.append((round(clock[0], 1), item["text"].strip())),
                                 stop=lambda: did.append((round(clock[0], 1), "STOP"))), self.assertRaises(End):
            app.watch()
        return did, looks[0]

    def add(self, box, *what):
        def do():
            box.kids += what
        return do

    def test_project_page(self):
        def page():
            p = project_page([article("user", "q"), article("claude", "a " * 50)], [article("claude", "t")])
            return p, p.kids[0].kids[0].kids[0].kids[0].kids[0].kids[0]
        p, _ = page()
        did, looks = self.watch("epitaxy/project/x", p, {}, 120)
        self.assertEqual(did, [])
        p, _ = page()
        tree = FakeTree()
        tree.feeds(p)
        self.assertLess(looks, tree.looks * 45)         # rather than 400 times
        p, chat = page()
        did, _ = self.watch("epitaxy/project/x", p, {60: self.add(chat, article("claude", "news")), 90: self.add(chat, article("user", "hi"))}, 100)
        self.assertEqual([text for _, text in did], ["news", "STOP"])
        self.assertLess(did[0][0], 61)
        self.assertLess(did[1][0], 90.7)

    def test_chat_page(self):
        body = Node("section", "", article("user", "q"), article("claude", "a"))
        page = Node("document web", "", Node("section", "", body), Node("section", "composer"))
        composer, reply = page.kids[1], article("claude", "One is done. ")

        def finish():
            composer.kids = ()
        did, _ = self.watch("chat/1", page, {60: self.add(body, article("user", "again")), 60.5: self.add(composer, Node("button", text="Stop response")),
                                             62: self.add(body, reply), 65: finish}, 80)
        self.assertEqual([text for _, text in did][:2], ["STOP", "One is done."])
        self.assertLess(did[0][0], 60.7)
        self.assertLess(did[1][0], 65)

    def test_a_change_without_a_new_message(self):
        """An answer made again takes the place of the old one, or only the Stop button tells."""
        body = Node("section", "", article("user", "q"), article("claude", "a"))
        page = Node("document web", "", Node("section", "", body), Node("section", "composer"))
        composer = page.kids[1]

        def again():
            composer.kids = (Node("button", text="Stop response"),)

        def write():
            body.kids = body.kids[:1] + (article("claude", "Better now."),)

        def finish():
            composer.kids = ()
        did, _ = self.watch("chat/1", page, {60: again, 64: write, 67: finish}, 80)
        self.assertEqual([text for _, text in did if text], ["Better now."])


class Early(Base):
    REPLY = ("## Quick Answer\n\nYes, it works. Version 2.5 is in settings.py, e.g. on Dr. Smith's PC. **Done!**\n\n"
             "1. Open the [settings page](https://example.com/a.b) first.\n2. Pick a voice\n\n"
             "```bash\nrm -r old. New. Files.\n\necho hi\n```\n\n| Name | Size |\n|---|---|\n| Emma | 1.5 GB |\n\n"
             "Is that all? It is. Yes. Tell me how it goes...")

    def page(self, text):
        """Roughly what the page shows of a reply so far: Markdown already turned into something else."""
        text = re.sub(r"(?ms)^```.*?(?:^```$|\Z)", "\nCode block skipped.\n", text)
        text = re.sub(r"(?m)^\|[-|]+\|?$|^#+ ", "", text)
        text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text).replace("**", "")
        return app.tidy(re.sub(r"(?m)^\| ?(.*?) ?\|?$", lambda m: m[1].replace(" |", ","), text))

    def run_steps(self, steps, finished):
        pretend_installed("emma")
        parts = []
        with mock.patch.object(app, "hand_over", lambda item: parts.append(item)):
            reader = app.EarlyReader("chat page", "r")
            for now, text in steps:
                reader.update(text, now)
                reader.update(text, now + 0.01)
            reader.update(finished, steps[-1][0] + 2, finished=True)
        return parts

    def test_everything_once_at_any_pace(self):
        want = app.letters_of(app.clean(self.page(self.REPLY)))
        for size in (1, 3, 7, 40, 200, 5000):
            for pause in (0.05, 0.7):
                steps = [(i * pause, self.page(self.REPLY[:i])) for i in range(0, len(self.REPLY) + size, size)]
                parts = self.run_steps(steps, self.page(self.REPLY))
                with self.subTest(size=size, pause=pause):
                    self.assertEqual(app.letters_of("".join(p["text"] for p in parts)), want)
                    self.assertEqual([p["last"] for p in parts], [False] * (len(parts) - 1) + [True])

    def test_starts_with_the_first_whole_sentence(self):
        said = lambda text: [p["text"] for p in self.run_steps([(0, text)], text)][:-1]
        self.assertEqual(said("Yes, it wor"), [])
        self.assertEqual(said("Yes, it works."), [])
        self.assertEqual(said("Yes, it works. Ver"), ["Yes, it works."])
        self.assertEqual(said("Ask Dr. Smith about 2.5 or e.g. Emma"), [])
        self.assertEqual(said("1. Open it"), [])
        self.assertEqual(said("A Heading\nTex"), ["A Heading."])

    def test_pages_that_rewrite_themselves(self):
        steps = [(0, "Here is **bold"), (1, "Here is bold text. And [a li"), (2, "Here is bold text. And a link. Then"),
                 (3, "text. And a link. Then more words come here. Last"), (4, "And a link. Then more words come here. Last one. Bye")]
        out = "".join(p["text"] for p in self.run_steps(steps, "And a link. Then more words come here. Last one. Bye now."))
        self.assertEqual(out, "Here is bold text. And a link. Then more words come here. Last one. Bye now.")

    def test_a_flash_of_something_else_is_not_read(self):
        pretend_installed("emma")
        parts = []
        with mock.patch.object(app, "hand_over", lambda item: parts.append(item["text"])):
            reader = app.EarlyReader("chat page", "r")
            for i, text in enumerate(("One here. Two", "One here. Two", "One here. Two here. Odd. X", "One here. Two here.")):
                reader.update(text, i / 10)
            reader.update("One here. Two here.", 2, finished=True)
        self.assertEqual("".join(parts), "One here. Two here.")

    def test_a_long_pause_after_a_sentence(self):
        parts = self.run_steps([(0, "I'll look that up."), (1, "I'll look that up."), (2, "I'll look that up.")], "I'll look that up. Found it.")
        self.assertEqual([p["text"] for p in parts], ["I'll look that up.", " Found it."])

    def test_the_hook_leaves_what_the_page_reads(self):
        app.save_config(progress=True)
        app.RUN.mkdir(parents=True, exist_ok=True)
        (app.RUN / "page").write_text(" ".join(app.word_marks("I changed the settings file and every test passes")))
        self.assertTrue(app.on_page("I changed the **settings** file and every `test` passes."))
        self.assertFalse(app.on_page("Something completely different happened elsewhere today."))
        app.save_config(progress=False)
        self.assertFalse(app.on_page("I changed the settings file and every test passes."))


class OldSettings(Base):
    def test_the_early_switch_is_gone(self):
        app.write_file(app.CONF, b'{"early": false, "speed": 1.2}')
        app.save_config(voice="heart")
        self.assertEqual(json.loads(app.CONF.read_text()), {"speed": 1.2, "voice": "heart"})


class ReadFromHere(Base):
    def test_starts_with_the_sentence(self):
        text = "One is here. Two, with e.g. Dr. Smith, is here! Three?\n1. Open it. Then wait.\n2. Close it."
        for word, want in (("One", "One is"), ("is", "One is"), ("Two", "Two, with"), ("Smith", "Two, with"), ("Three", "Three?"),
                           ("Open", "1. Open"), ("Then", "Then wait"), ("Close", "2. Close")):
            at = text.index(word)
            for place in {at, at + len(word) - 1, max(at - 1, 0) if text[at - 1:at] == " " and word != "Open" and word != "Close" else at}:
                with self.subTest(word=word, place=place):
                    self.assertTrue(app.from_sentence(text[:place] + app.MARK + text[place:]).startswith(want))
        self.assertTrue(app.from_sentence(text + app.MARK).endswith("Close it."))

    def test_with_nothing_highlighted_the_last_message_is_read_again(self):
        class Page:
            def __init__(self, _): pass
            in_front = lambda self, name: (True, None)
            documents = lambda self, name: ["page"]
            highlight = lambda self, doc: None
            path = lambda self, doc: "epitaxy/project/x"
            feeds = lambda self, doc: [("thread", [(False, "in the thread")]),
                                       ("chat", [(False, "old"), (False, "newest"), (True, "mine"), (False, "Work\n✓ a\n○ b")])]
        with mock.patch.object(app, "Tree", Page), mock.patch.object(app, "load_atspi"):
            self.assertEqual(app.chosen_text(), ("newest", "the last message"))

    def test_works_with_reading_turned_off(self):
        pretend_installed("emma")
        app.save_config(enabled=False)
        with mock.patch.object(app, "chosen_text", return_value=("Read this.", "x")), \
                mock.patch.object(app, "hand_over") as hand:
            app.RUN.mkdir(parents=True, exist_ok=True)
            app.read_from_here()
        self.assertEqual(hand.call_args[0][0]["text"], "Read this.")

    def test_typing_keys_get_a_warning(self):
        special = lambda name: 0x01000000 | app.SPECIAL_KEYS[name]
        for combo in (ord("R"), 0x20, app.SHIFT | ord("R"), special("Enter"), special("Left"), special("Tab")):
            self.assertTrue(app.typed_key(combo), app.key_name(combo))
        for combo in (special("F8"), special("Pause"), app.META | ord("R"), app.CTRL | ord("R")):
            self.assertFalse(app.typed_key(combo), app.key_name(combo))


class Watching(Base):
    def feed(self, steps):
        w, out = app.FeedWatcher(1.5), []
        for t, feeds in enumerate(steps):
            new, asked = w.update([("chat" if i == 0 else "thread", f) for i, f in enumerate(feeds)], float(t))
            out += [text for _, text in new] + (["STOP"] if asked else [])
        return out

    def test_project_page(self):
        old = [(True, "q"), (False, "a")]
        new = old + [(False, "n")]
        self.assertEqual(self.feed([[old]] * 4), [])
        self.assertEqual(self.feed([[old]] + [[new]] * 4), ["n"])
        self.assertEqual(self.feed([[old]] + [[[(False, "older")] + old]] * 4), [])
        self.assertEqual(self.feed([[old]] + [[old, [(True, "t"), (False, "u")]]] * 4), [])
        self.assertEqual(self.feed([[old]] + [[old + [(False, "Work\n✓ one\n○ two")]]] * 4), [])
        self.assertEqual(self.feed([[old], [old + [(True, "again")]]]), ["STOP"])

    def test_a_message_skipped_while_reading(self):
        """The page can change while it is read, so one look may lack a message. What is new is still new."""
        x, y = (True, "q"), (False, "second")
        for new, want in (((True, "again"), ["STOP"]), ((False, "news"), ["news"])):
            self.assertEqual(self.feed([[[x, y]], [[x, new]], [[x, y, new]], [[x, y, new]], [[x, y, new]], [[x, y, new]]]), want)
        self.assertEqual(self.feed([[[x, y]]] + [[[x, (False, "second, edited")]]] * 6), [])
        self.assertEqual(self.feed([[[x, y]]] + [[[x, (False, "second, edited")]]] * 6 + [[[x, (False, "second, edited"), (False, "n")]]] * 4), ["n"])

    def test_chat_page(self):
        def run(steps):
            w = app.ReplyWatcher(1.5)
            return [x for text, busy, t in steps if (x := w.update(text, busy, t))]
        self.assertEqual(run([("old", False, 0), ("old", False, 5)]), [])
        self.assertEqual(run([("old", False, 0), (None, True, 1), ("ne", True, 2), ("new", False, 3), ("new", False, 5),
                              ("new", False, 9)]), ["new"])
        self.assertEqual(run([("old", True, 0), ("old", False, 1), ("old", False, 5)]), [])


if __name__ == "__main__":
    unittest.main()
