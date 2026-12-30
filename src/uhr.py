# uhr.py
# Uhr-Darstellungen fuer die 32x8-Matrix. Auswahl per MQTT/HA ("Uhr-Stil"):
#   Klassisch     HH:MM, Ziffern 5x7, Doppelpunkt blinkt
#   Rollend       wie Klassisch, neue Ziffern rollen wie beim Kilometerzaehler
#   Sekunden      HH:MM:SS in 3x5-Ziffern, unten ein Sekundenbalken
#   Binär         sechs BCD-Spalten (Stunde, Minute, Sekunde), Wertigkeit von
#                 oben nach unten 8-4-2-1; breit = 1, einzelner Punkt = 0
#   Pong          zwei Schlaeger spielen, der Spielstand ist die Uhrzeit. Fuer
#                 jede neue Minute laesst ein Spieler den Ball durch - die
#                 Anzeige hinkt daher bis zu etwa 7 s hinterher
#   Pico-Info     Uhrzeit, Laufzeit (UP), Chiptemperatur (CPU), freier RAM und
#                 freier Flash (FL) rollen nacheinander durch
#   Überraschung  jede Stunde ein anderer Stil
# Dazu show_dot() fuer den Modus "Punkt".
# Stand: 25.12.2026

import random
import time

import pico_info

STYLES = ("Klassisch", "Rollend", "Sekunden", "Binär", "Pong", "Pico-Info",
          "Überraschung")

# Grosse Ziffern: 7 Zeilen, 5 Bit je Zeile (links = hoechstes Bit)
_BIG = (
    (0b01110, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b01110),  # 0
    (0b00100, 0b01100, 0b00100, 0b00100, 0b00100, 0b00100, 0b01110),  # 1
    (0b01110, 0b10001, 0b00001, 0b00010, 0b00100, 0b01000, 0b11111),  # 2
    (0b01110, 0b10001, 0b00001, 0b00110, 0b00001, 0b10001, 0b01110),  # 3
    (0b00010, 0b00110, 0b01010, 0b10010, 0b11111, 0b00010, 0b00010),  # 4
    (0b11111, 0b10000, 0b11110, 0b00001, 0b00001, 0b10001, 0b01110),  # 5
    (0b01110, 0b10000, 0b10000, 0b11110, 0b10001, 0b10001, 0b01110),  # 6
    (0b11111, 0b00001, 0b00010, 0b00100, 0b01000, 0b01000, 0b01000),  # 7
    (0b01110, 0b10001, 0b10001, 0b01110, 0b10001, 0b10001, 0b01110),  # 8
    (0b01110, 0b10001, 0b10001, 0b01111, 0b00001, 0b00001, 0b01110),  # 9
)
# Kleine Ziffern: 5 Zeilen, 3 Bit je Zeile
_SMALL = (
    (7, 5, 5, 5, 7), (2, 6, 2, 2, 7), (7, 1, 7, 4, 7), (7, 1, 7, 1, 7),
    (5, 5, 7, 1, 1), (7, 4, 7, 1, 7), (7, 4, 7, 5, 7), (7, 1, 1, 1, 1),
    (7, 5, 7, 5, 7), (7, 5, 7, 1, 7),
)
# Buchstaben und Zeichen im selben 3x5-Raster fuer "Pico-Info"
_LETTERS = {
    "U": (5, 5, 5, 5, 7), "P": (7, 5, 7, 4, 4), "C": (7, 4, 4, 4, 7),
    "R": (6, 5, 6, 5, 5), "A": (2, 5, 7, 5, 5), "M": (5, 7, 7, 5, 5),
    "F": (7, 4, 6, 4, 4), "L": (4, 4, 4, 4, 7), "d": (1, 1, 7, 5, 7),
    "h": (4, 4, 7, 5, 5), "m": (0, 0, 7, 7, 5), "k": (4, 5, 6, 5, 5),
    "°": (7, 5, 7, 0, 0), "-": (0, 0, 7, 0, 0),
}
_BIG_X = (2, 8, 19, 25)          # linke Spalte der vier grossen Ziffern
_SEC_X = (2, 6, 12, 16, 22, 26)  # sechs kleine Ziffern (HH:MM:SS)
_BIN_X = (1, 5, 12, 16, 23, 27)  # sechs BCD-Spalten
_PONG_X = (7, 11, 18, 22)        # Spielstand

_ROLL_MS = 50                    # ms je Pixel beim Rollen
_INFO_MS = (8000, 3000, 3000, 3000, 3000)  # Uhrzeit, UP, CPU, RAM, FL
_PONG_MS = 70                    # ms je Ballschritt


def _glyph(fb, rows, width, x, y):
    for r, bits in enumerate(rows):
        for i in range(width):
            if bits & (1 << (width - 1 - i)):
                fb.pixel(x + i, y + r, 1)


def _digits(*values):
    out = []
    for v in values:
        out.append(v // 10)
        out.append(v % 10)
    return tuple(out)


def show_dot(d, n):
    """Modus "Punkt": ein Pixel, Schritt n zeilenweise von links oben nach
    rechts unten (256 Schritte), danach von vorn."""
    n %= d.width * 8
    d.fill(0)
    d.pixel(n % d.width, n // d.width, 1)
    d.show()


class Uhr:
    def __init__(self, d):
        self._d = d
        self.style = STYLES[0]
        self._draw = {"Klassisch": self._klassisch, "Rollend": self._rollend,
                      "Sekunden": self._sekunden, "Binär": self._binaer,
                      "Pong": self._pong, "Pico-Info": self._info}
        self.reset()

    def reset(self):
        """Naechster tick() zeichnet in jedem Fall neu (nach Text, Stilwechsel)."""
        self._key = None
        self._old = None         # Rollend: bisherige Ziffern
        self._page = None        # Pico-Info: aktuelle Seite
        self._score = None       # Pong: angezeigter Spielstand
        self._cur = None         # gerade gezeichneter Stil

    def tick(self, lt, ms):
        """Jede Schleifenrunde aufrufen. lt = Ortszeit-Tupel,
        ms = Millisekunden seit dem Sekundenwechsel."""
        style = self.style
        if style == "Überraschung":
            style = STYLES[(lt[7] * 24 + lt[3]) % (len(STYLES) - 1)]
        if style != self._cur:
            self.reset()
            self._cur = style
        self._draw[style](lt, ms)

    def _changed(self, key):
        if key == self._key:
            return False
        self._key = key
        self._d.fill(0)
        return True

    def _colon(self):
        self._d.fill_rect(15, 1, 2, 2, 1)
        self._d.fill_rect(15, 4, 2, 2, 1)

    # --- Stile ------------------------------------------------------------

    def _klassisch(self, lt, ms):
        if self._changed((lt[3], lt[4], ms < 500)):
            for n, x in zip(_digits(lt[3], lt[4]), _BIG_X):
                _glyph(self._d, _BIG[n], 5, x, 0)
            if ms < 500:
                self._colon()
            self._d.show()

    def _rollend(self, lt, ms):
        new = _digits(lt[3], lt[4])
        if self._old is None:
            self._old = new
        k = 0                            # so viele Pixel ist schon gerollt
        if new != self._old:
            if self._key is None or len(self._key) == 3:
                self._t_roll = time.ticks_ms()
            k = time.ticks_diff(time.ticks_ms(), self._t_roll) // _ROLL_MS
            if k >= 8:
                self._old = new
                k = 0
        # Laenge 4 = es rollt gerade (siehe oben), Laenge 3 = Ruhe
        key = (new, ms < 500, k) if new == self._old else (new, ms < 500, k, True)
        if self._changed(key):
            for old, n, x in zip(self._old, new, _BIG_X):
                if old == n:
                    _glyph(self._d, _BIG[n], 5, x, 0)
                else:
                    _glyph(self._d, _BIG[old], 5, x, -k)
                    _glyph(self._d, _BIG[n], 5, x, 8 - k)
            if ms < 500:
                self._colon()
            self._d.show()

    def _sekunden(self, lt, ms):
        if self._changed(lt[3:6]):
            d = self._d
            for n, x in zip(_digits(lt[3], lt[4], lt[5]), _SEC_X):
                _glyph(d, _SMALL[n], 3, x, 1)
            for x in (10, 20):
                d.pixel(x, 2, 1)
                d.pixel(x, 4, 1)
            d.hline(0, 7, 1 + lt[5] * 31 // 59, 1)
            d.show()

    def _binaer(self, lt, ms):
        if self._changed(lt[3:6]):
            d = self._d
            for n, x in zip(_digits(lt[3], lt[4], lt[5]), _BIN_X):
                for row in range(4):
                    if n & (8 >> row):
                        d.hline(x, 2 * row, 3, 1)
                    else:
                        d.pixel(x + 1, 2 * row, 1)
            d.show()

    # --- Pico-Info ----------------------------------------------------------

    def _info_text(self, page):
        """Hoechstens 8 Zeichen, mehr passt nicht auf 32 Pixel."""
        if page == 1:
            m = pico_info.uptime_s() // 60
            if m < 1440:
                return "UP %dh%02dm" % (m // 60, m % 60) if m >= 60 else "UP %dm" % m
            if m < 144000:                       # unter 100 Tagen mit Stunden
                return "UP %dd%dh" % (m // 1440, m // 60 % 24)
            return "UP %dd" % (m // 1440)
        if page == 2:
            return "CPU %d°C" % int(pico_info.temp_c() + 0.5)
        if page == 3:
            return "RAM %dk" % (pico_info.ram_free() // 1024)
        return "FL %dk" % (pico_info.flash_free() // 1024)

    def _info_page(self, text, lt, colon, y):
        """Eine Seite zeichnen, y = Versatz beim Rollen. text None = Uhrzeit."""
        d = self._d
        if text is None:
            for n, x in zip(_digits(lt[3], lt[4]), _BIG_X):
                _glyph(d, _BIG[n], 5, x, y)
            if colon:
                d.fill_rect(15, y + 1, 2, 2, 1)
                d.fill_rect(15, y + 4, 2, 2, 1)
            return
        x = (33 - 4 * len(text)) // 2
        for c in text:
            if c != " ":
                _glyph(d, _SMALL[int(c)] if c.isdigit() else _LETTERS[c], 3, x, y + 1)
            x += 4

    def _info(self, lt, ms):
        now = time.ticks_ms()
        if self._page is None:                   # Start: ohne Rollen
            self._page = 0
            self._text = self._prev = None
            self._t_page = time.ticks_add(now, -8 * _ROLL_MS)
        elif time.ticks_diff(now, self._t_page) >= _INFO_MS[self._page]:
            self._page = (self._page + 1) % len(_INFO_MS)
            self._prev = self._text
            self._text = self._info_text(self._page) if self._page else None
            self._t_page = time.ticks_ms()
            now = self._t_page
        k = min(8, time.ticks_diff(now, self._t_page) // _ROLL_MS)
        colon = ms < 500
        if self._changed((self._page, k, lt[3], lt[4], colon)):
            if k < 8:
                self._info_page(self._prev, lt, colon, -k)
            self._info_page(self._text, lt, colon, 8 - k)
            self._d.show()

    # --- Pong ---------------------------------------------------------------

    def _serve(self, vx):
        self._bx, self._by = 16 if vx > 0 else 15, random.randrange(1, 7)
        self._vx = vx
        self._aim()

    def _aim(self):
        """Neue Flugrichtung: Landepunkt vorausberechnen und dem Schlaeger auf
        der Zielseite sagen, wohin er laufen soll (oder eben nicht)."""
        self._vy = random.choice((-1, 0, 1))
        x, y, vy = self._bx, self._by, self._vy
        while 1 < x < 30 or x == self._bx:
            x, y, vy = self._advance(x, y, vy)
        left = self._vx < 0
        # Stunde weiter: rechts verliert, links bekommt den Punkt. Nur Minute:
        # links verliert.
        self._miss = (self._want != self._score
                      and left == (self._want[0] == self._score[0]))
        if self._miss:
            target = 0 if y > 3 else 5
        else:
            target = max(0, min(5, y - 1))
        self._target[0 if left else 1] = target

    def _advance(self, x, y, vy):
        x += self._vx
        if x % 2 == 0:                   # nur jeden zweiten Schritt auf/ab
            if not 0 <= y + vy <= 7:
                vy = -vy
            y += vy
        return x, y, vy

    def _pong(self, lt, ms):
        self._want = lt[3:5]
        now = time.ticks_ms()
        if self._score is None:
            self._score = self._want
            self._pad = [2, 2]
            self._target = [2, 2]
            self._wait = 0
            self._t_pong = now
            self._serve(random.choice((-1, 1)))
        elif time.ticks_diff(now, self._t_pong) < _PONG_MS:
            return
        else:
            self._t_pong = now
            for i in (0, 1):             # Schlaeger laufen 1 Pixel je Schritt
                if self._pad[i] != self._target[i]:
                    self._pad[i] += 1 if self._target[i] > self._pad[i] else -1
            if self._wait:               # kurze Pause nach einem Punkt
                self._wait -= 1
                if self._wait == 0:
                    self._serve(-self._vx)
            else:
                self._bx, self._by, self._vy = self._advance(self._bx, self._by, self._vy)
                if self._bx in (1, 30) and not self._miss:
                    self._vx = -self._vx
                    self._aim()
                elif not 0 <= self._bx <= 31:
                    self._score = self._want
                    self._miss = False
                    self._wait = 8
        d = self._d
        d.fill(0)
        for n, x in zip(_digits(*self._score), _PONG_X):
            _glyph(d, _SMALL[n], 3, x, 1)
        for y in (0, 2, 4, 6):           # Netz
            d.pixel(15 + (y // 2) % 2, y, 1)
        d.vline(0, self._pad[0], 3, 1)
        d.vline(31, self._pad[1], 3, 1)
        if not self._wait:               # Ball invertiert, damit er sichtbar bleibt
            d.pixel(self._bx, self._by, 0 if d.pixel(self._bx, self._by) else 1)
        d.show()

# EOF 25.12.2026
