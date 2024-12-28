import unittest

from pong_terminal.screen import Canvas, Palette, Picture, clean, nearest_256, shorten
from pong_terminal.terminal import Decoder, Key, Mouse, ReportsReleases


class DecoderTests(unittest.TestCase):
    def read(self, *parts):
        decoder = Decoder()
        return [event for part in parts for event in decoder.feed(part)]

    def test_plain_keys(self):
        self.assertEqual(
            self.read("wS \r\t\x7f"),
            [Key(name) for name in ("w", "s", "space", "enter", "tab", "backspace")],
        )

    def test_arrows_in_both_modes(self):
        self.assertEqual(self.read("\x1b[A\x1bOB"), [Key("up"), Key("down")])

    def test_releases_and_repeats(self):
        self.assertEqual(
            self.read("\x1b[1;1:1A\x1b[1;1:2A\x1b[1;1:3A\x1b[119;1:3u"),
            [
                Key("up"),
                Key("up", is_repeat=True),
                Key("up", is_release=True),
                Key("w", is_release=True),
            ],
        )

    def test_control_c_quits_in_both_protocols(self):
        self.assertEqual(self.read("\x03\x1b[99;5u"), [Key("quit"), Key("quit")])

    def test_other_control_keys_do_nothing(self):
        self.assertEqual(self.read("\x1b[119;5u\x01"), [])

    def test_the_terminal_says_that_it_reports_releases(self):
        self.assertEqual(self.read("\x1b[?11u"), [ReportsReleases()])
        self.assertEqual(self.read("\x1b[?0u"), [])

    def test_mouse(self):
        self.assertEqual(
            self.read("\x1b[<35;10;5M\x1b[<0;10;5M\x1b[<0;10;5m\x1b[<64;1;1M"),
            [Mouse(9, 4), Mouse(9, 4, is_click=True), Mouse(9, 4)],
        )

    def test_a_code_can_arrive_in_pieces(self):
        self.assertEqual(self.read("\x1b", "[", "1;1", ":3A"), [Key("up", is_release=True)])

    def test_escape_is_a_key_when_nothing_follows(self):
        decoder = Decoder()
        self.assertEqual(decoder.feed("\x1b"), [])
        self.assertEqual(decoder.flush(), [Key("escape")])
        self.assertEqual(decoder.flush(), [])
        self.assertEqual(decoder.feed("\x1bw"), [Key("escape"), Key("w")])


class ScreenTests(unittest.TestCase):
    def shown(self, canvas):
        return ["".join(cell[0] for cell in row) for row in canvas.rows]

    def test_text_outside_is_cut_off(self):
        canvas = Canvas(5, 1)
        canvas.text(-1, 0, "abc")
        canvas.text(3, 0, "xyz")
        canvas.text(0, 7, "far")
        self.assertEqual(self.shown(canvas), ["bc xy"])

    def test_wide_characters_take_two_places(self):
        canvas = Canvas(6, 1)
        self.assertEqual(canvas.text(0, 0, "日本"), 4)
        canvas.text(4, 0, "ab")
        self.assertEqual(self.shown(canvas), ["日本ab"])
        self.assertEqual(shorten("日本語", 5), "日本…")

    def test_names_cannot_control_the_terminal(self):
        self.assertEqual(clean("a\x1b[2Jb\x07\n\u202ec é"), "a[2Jbc é")

    def test_two_pixels_share_a_character(self):
        picture = Picture(2, 2)
        picture.fill(0, 0, 1, 1, "#ffffff")
        picture.fill(1, 0, 1, 5, "#ff0000")
        canvas = Canvas(2, 1)
        canvas.picture(0, 0, picture)
        self.assertEqual(self.shown(canvas), ["▀█"])

    def test_colors(self):
        self.assertEqual(nearest_256("#ff0000"), 196)
        self.assertEqual(nearest_256("#808080"), 244)
        self.assertEqual(Palette(1 << 24).style("#010203", None, True), "\x1b[0;1;38;2;1;2;3m")
        self.assertEqual(Palette(0).style("#010203", "#000000", False), "\x1b[0m")
