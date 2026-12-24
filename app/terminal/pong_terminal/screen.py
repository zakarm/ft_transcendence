"""What gets drawn on: a grid of colored characters, and pictures of two pixels in each of them."""

from __future__ import annotations

import os
import unicodedata

RESET = "\x1b[0m"
CUBE = (0, 95, 135, 175, 215, 255)


def to_rgb(color):
    return tuple(int(color[start : start + 2], 16) for start in (1, 3, 5))


def mix(color, other, part):
    """This much of the way from one color to another."""
    pairs = zip(to_rgb(color), to_rgb(other))
    return "#" + "".join(f"{round(a + (b - a) * part):02x}" for a, b in pairs)


def nearest_256(color):
    """The closest color in the palette of older terminals."""

    def distance(rgb):
        return sum((a - b) ** 2 for a, b in zip(rgb, wanted))

    wanted = to_rgb(color)
    steps = [min(range(6), key=lambda step: abs(CUBE[step] - part)) for part in wanted]
    cube = tuple(CUBE[step] for step in steps)
    grey = max(0, min(23, round((sum(wanted) / 3 - 8) / 10)))
    if distance((8 + grey * 10,) * 3) < distance(cube):
        return 232 + grey
    return 16 + 36 * steps[0] + 6 * steps[1] + steps[2]


class Palette:
    """Turns "#ff4655" into the codes that this terminal understands."""

    def __init__(self, colors=None):
        self.colors = self._detect() if colors is None else colors
        self._codes = {}

    @staticmethod
    def _detect():
        if os.environ.get("NO_COLOR") or os.environ.get("TERM") in ("dumb", "vt100", "vt220"):
            return 0
        if os.environ.get("COLORTERM") in ("truecolor", "24bit") or "WT_SESSION" in os.environ:
            return 1 << 24
        return 256

    def code(self, color, is_background=False):
        key = (color, is_background)
        if key not in self._codes:
            layer = 48 if is_background else 38
            if self.colors > 256:
                self._codes[key] = f"{layer};2;{';'.join(map(str, to_rgb(color)))}"
            else:
                self._codes[key] = f"{layer};5;{nearest_256(color)}"
        return self._codes[key]

    def style(self, color, background, is_bold):
        codes = ["0"]
        if is_bold:
            codes.append("1")
        if self.colors:
            if color:
                codes.append(self.code(color))
            if background:
                codes.append(self.code(background, True))
        return f"\x1b[{';'.join(codes)}m"


def width_of(character):
    if unicodedata.combining(character):
        return 0
    return 2 if unicodedata.east_asian_width(character) in "WF" else 1


def clean(text):
    """Names come from other players. Without this, one could hold codes that control the terminal."""
    return "".join(
        character for character in str(text) if unicodedata.category(character)[0] not in "CMZ"
        or character == " "
    )


def shorten(text, width):
    """Cut a text that is too wide, and say so."""
    if sum(map(width_of, text)) <= width:
        return text
    kept, used = "", 0
    for character in text:
        used += width_of(character)
        if used >= width:
            break
        kept += character
    return kept + "…"


class Canvas:
    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.rows = [[(" ", None, None, False)] * width for _ in range(height)]

    def text(self, x, y, text, color=None, background=None, bold=False):
        """Write on one row. What doesn't fit is cut off. Returns where the text ends."""
        if not 0 <= y < self.height:
            return x
        row = self.rows[y]
        for character in text:
            width = width_of(character)
            if width and 0 <= x and x + width <= self.width:
                row[x] = (character, color, background, bold)
                if width == 2:
                    row[x + 1] = ("", color, background, bold)
            x += width
        return x

    def center(self, y, text, color=None, background=None, bold=False, middle=None):
        middle = self.width / 2 if middle is None else middle
        start = round(middle - sum(map(width_of, text)) / 2)
        return self.text(start, y, text, color, background, bold)

    def right(self, x, y, text, color=None, background=None, bold=False):
        """Write a text that ends before x."""
        return self.text(x - sum(map(width_of, text)), y, text, color, background, bold)

    def picture(self, x, y, picture):
        """Draw a picture, two of its rows in each row of text."""
        for row in range(0, picture.height, 2):
            for column in range(picture.width):
                top = picture.rows[row][column]
                bottom = picture.rows[row + 1][column] if row + 1 < picture.height else None
                cell = self._half_blocks(top, bottom, picture.background)
                if cell and 0 <= y + row // 2 < self.height and 0 <= x + column < self.width:
                    self.rows[y + row // 2][x + column] = cell

    @staticmethod
    def _half_blocks(top, bottom, background):
        if not top and not bottom:
            return (" ", None, background, False) if background else None
        if top == bottom:
            return ("█", top, background, False)
        if not bottom:
            return ("▀", top, background, False)
        if not top:
            return ("▄", bottom, background, False)
        return ("▀", top, bottom, False)

    def lines(self, palette):
        """Each row as text with color codes."""
        for row in self.rows:
            parts, before = [], None
            for character, *style in row:
                if style != before:
                    parts.append(palette.style(*style))
                    before = style
                parts.append(character)
            yield "".join(parts) + RESET


class Picture:
    """Square pixels. A pixel without a color shows the background."""

    def __init__(self, width, height, background=None):
        self.width = width
        self.height = height
        self.background = background
        self.rows = [[None] * width for _ in range(height)]

    def fill(self, left, top, width, height, color):
        for y in range(max(0, top), min(self.height, top + height)):
            for x in range(max(0, left), min(self.width, left + width)):
                self.rows[y][x] = color


# Five rows of three pixels for each digit.
DIGITS = {
    "0": "###" "# #" "# #" "# #" "###",
    "1": " # " "## " " # " " # " "###",
    "2": "###" "  #" "###" "#  " "###",
    "3": "###" "  #" " ##" "  #" "###",
    "4": "# #" "# #" "###" "  #" "  #",
    "5": "###" "#  " "###" "  #" "###",
    "6": "###" "#  " "###" "# #" "###",
    "7": "###" "  #" "  #" " # " " # ",
    "8": "###" "# #" "###" "# #" "###",
    "9": "###" "# #" "###" "  #" "###",
}


def big_number(number, color):
    """Three rows high, for the score."""
    digits = str(number)
    picture = Picture(4 * len(digits) - 1, 6)
    for index, digit in enumerate(digits):
        for place, pixel in enumerate(DIGITS[digit]):
            if pixel == "#":
                picture.fill(4 * index + place % 3, place // 3, 1, 1, color)
    return picture
