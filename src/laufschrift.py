# laufschrift.py
# Laesst einen Text von rechts nach links ueber die Matrix laufen, ohne die
# Hauptschleife anzuhalten: step() schiebt hoechstens einen Pixel weiter.
#
# Der framebuf-Font kennt nur ASCII. Umlaute, Eszett, Grad- und Eurozeichen
# sind deshalb hier ergaenzt, typografische Zeichen werden ersetzt. Alles
# Uebrige (z. B. Emojis) erscheint als "?".
# Stand: 25.12.2026

import time

# Kleinbuchstaben: Grundbuchstabe plus zwei Punkte in der obersten Zeile
_DOTS = {"ä": "a", "ö": "o", "ü": "u"}

# Eigene Zeichen, 8 Zeilen von oben nach unten (links = hoechstes Bit)
_GLYPHS = {
    "Ä": (0x66, 0x00, 0x3C, 0x66, 0x7E, 0x66, 0x66, 0x00),
    "Ö": (0x66, 0x00, 0x3C, 0x66, 0x66, 0x66, 0x3C, 0x00),
    "Ü": (0x66, 0x00, 0x66, 0x66, 0x66, 0x66, 0x3C, 0x00),
    "ß": (0x38, 0x6C, 0x6C, 0x78, 0x6C, 0x66, 0x7C, 0x60),
    "°": (0x38, 0x6C, 0x38, 0x00, 0x00, 0x00, 0x00, 0x00),
    "€": (0x1E, 0x30, 0x7C, 0x30, 0x7C, 0x30, 0x1E, 0x00),
}

_REPLACE = (("„", '"'), ("“", '"'), ("”", '"'), ("‚", "'"), ("‘", "'"), ("’", "'"),
            ("–", "-"), ("—", "-"), ("…", "..."), ("\u00a0", " "), ("\u202f", " "),
            ("\r", " "), ("\n", " "), ("\t", " "))


def clean(text):
    """Text auf darstellbare Zeichen bringen."""
    for a, b in _REPLACE:
        text = text.replace(a, b)
    return "".join(c if 32 <= ord(c) < 127 or c in _DOTS or c in _GLYPHS else "?"
                   for c in text)


def _char(fb, c, x):
    glyph = _GLYPHS.get(c)
    if glyph is not None:
        for y, row in enumerate(glyph):
            for i in range(8):
                if row & (0x80 >> i):
                    fb.pixel(x + i, y, 1)
        return
    base = _DOTS.get(c)
    fb.text(base or c, x, 0, 1)
    if base:
        fb.hline(x + 1, 0, 2, 1)
        fb.hline(x + 5, 0, 2, 1)


class Laufschrift:
    def __init__(self, d, step_ms):
        self._d = d
        self._step_ms = step_ms
        self._text = ""
        self._x = 0
        self._left = 0          # noch ausstehende Durchlaeufe
        self._t = 0

    @property
    def active(self):
        return self._left > 0

    def start(self, text, repeat=1):
        self._text = clean(text)
        self._left = repeat
        self._x = self._d.width             # Start rechts ausserhalb
        self._t = time.ticks_add(time.ticks_ms(), -self._step_ms)

    def step(self):
        """Jede Schleifenrunde aufrufen, solange active True ist."""
        now = time.ticks_ms()
        if time.ticks_diff(now, self._t) < self._step_ms:
            return
        self._t = now
        d = self._d
        d.fill(0)
        # Nur die gerade sichtbaren Zeichen zeichnen (hoechstens fuenf)
        first = max(0, -self._x // 8)
        for i in range(first, min(len(self._text), first + 5)):
            _char(d, self._text[i], self._x + 8 * i)
        d.show()
        self._x -= 1
        if self._x < -8 * len(self._text):  # links ganz hinausgelaufen
            self._left -= 1
            self._x = d.width

# EOF 25.12.2026
