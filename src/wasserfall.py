# wasserfall.py
# Modus "Wasserfall": fallende Leuchtspuren wie der Code-Regen im Film "Matrix".
# In jeder Spalte faellt unabhaengig ein Tropfen, mit eigener Laenge, eigenem
# Tempo und eigener Pause bis zum naechsten. Die LEDs kennen nur an und aus;
# der Schweif duennt deshalb am Ende aus, statt dunkler zu werden, und
# einzelne Punkte darin flackern.
#
# Jede Minute gerinnt der Regen zur Uhrzeit. Sie bleibt kurz stehen und
# zerfliesst dann langsam nach unten. Alle RAIN_FUGIT_MIN Minuten und kurz nach
# dem Einschalten des Modus folgen ebenso die Worte TEMPUS und FUGIT.
#
# step() haelt die Hauptschleife nicht an. Intern ist jede Spalte ein Byte
# (Bit 0 = oberste Zeile), das spart Rechenzeit.
# Stand: 31.12.2026

import framebuf
import random
import time

import config
import uhr

# Buchstaben, 7 Zeilen, (Breite, Zeilen); "TEMPUS" passt damit genau auf 31 Pixel
_LETTERS = {
    "T": (5, (31, 4, 4, 4, 4, 4, 4)),
    "E": (4, (15, 8, 8, 14, 8, 8, 15)),
    "M": (5, (17, 27, 21, 21, 17, 17, 17)),
    "P": (4, (14, 9, 9, 14, 8, 8, 8)),
    "U": (4, (9, 9, 9, 9, 9, 9, 6)),
    "S": (4, (7, 8, 8, 6, 1, 1, 14)),
    "F": (4, (15, 8, 8, 14, 8, 8, 8)),
    "G": (4, (6, 9, 8, 11, 9, 9, 6)),
    "I": (3, (7, 2, 2, 2, 2, 2, 7)),
}
_RAIN, _FORM, _HOLD, _MELT = range(4)
_WORD_MS = 1800          # so lange stehen TEMPUS und FUGIT
_START_MS = 3000         # so lange regnet es nach dem Einschalten bis zur Uhrzeit
_SLOW = 50               # groesser = zerfliesst langsamer
_PAUSE_MS = 2000         # laenger nicht gezeichnet = Modus neu eingeschaltet


def _put(cols, rows, width, x):
    """Zeilenmuster in die Spaltenbytes eintragen."""
    for i in range(width):
        b = 0
        for r, bits in enumerate(rows):
            if bits & (1 << (width - 1 - i)):
                b |= 1 << r
        cols[x + i] |= b


class Wasserfall:
    def __init__(self, d):
        self._d = d
        self._w = d.width
        self._buf = bytearray(self._w)      # sichtbares Bild
        self._img = bytearray(self._w)      # Uhrzeit bzw. Wort
        self._fb = framebuf.FrameBuffer(self._buf, self._w, 8, framebuf.MONO_VLSB)
        self._delay = bytearray(self._w)    # Verzoegerung je Spalte
        self._drops = [[0, 0, 1, 1] for _ in range(self._w)]
        for drop in self._drops:
            self._new(drop)
        self._n = 0
        self._t = time.ticks_add(time.ticks_ms(), -_PAUSE_MS - 1)
        self._restart(self._t)

    def _restart(self, now):
        self._phase = _RAIN
        self._queue = []
        self._minute = None                 # None = gerade eingeschaltet
        self._t_phase = now

    # --- Regen --------------------------------------------------------------

    def _new(self, drop):
        """Tropfen = [Kopfzeile, Laenge, Schritte je Pixel, Zaehler]. Eine
        negative Kopfzeile ist die Pause: Er faellt noch oberhalb der Matrix."""
        drop[0] = -random.randrange(1, config.RAIN_PAUSE + 1)
        drop[1] = random.randrange(4, 8)
        drop[2] = drop[3] = random.randrange(1, 4)

    def _rain(self, drop):
        """Tropfen weiterbewegen und als Spaltenbyte liefern."""
        drop[3] -= 1
        if drop[3] == 0:
            drop[3] = drop[2]
            drop[0] += 1
            if drop[0] - drop[1] >= 8:              # unten ganz hinaus
                self._new(drop)
        head, length = drop[0], drop[1]
        b = 0
        for i in range(length):
            y = head - i
            if y < 0:
                break
            if y > 7 or i == length - 2:            # Luecke vor dem letzten Punkt
                continue
            if i > 1 and random.getrandbits(4) == 0:    # Flackern
                continue
            b |= 1 << y
        return b

    # --- Uhrzeit und Worte ----------------------------------------------------

    def _image(self, word):
        """word = (Stunde, Minute) oder Text."""
        img = self._img
        for i in range(self._w):
            img[i] = 0
        if isinstance(word, tuple):
            h, m = word
            for n, x in zip((h // 10, h % 10, m // 10, m % 10), uhr._BIG_X):
                _put(img, uhr._BIG[n], 5, x)
            img[15] = img[16] = 0b0110110
            return
        x = (self._w + 1 - sum(_LETTERS[c][0] + 1 for c in word)) // 2
        for c in word:
            width, rows = _LETTERS[c]
            _put(img, rows, width, x)
            x += width + 1

    def _next(self, now):
        """Naechstes Bild aus der Warteschlange gerinnen lassen oder weiterregnen."""
        self._t_phase = now
        if not self._queue:
            self._phase = _RAIN
            return
        word = self._queue.pop(0)
        self._hold = config.RAIN_TIME_MS if isinstance(word, tuple) else _WORD_MS
        self._image(word)
        for i in range(self._w):
            self._delay[i] = random.randrange(0, 10)
        self._phase = _FORM
        self._n = 0

    def _start_melt(self):
        """Nachbarspalten laufen fast gleichzeitig los: So haengen Zapfen herab,
        statt dass das Bild in einzelne Spalten zerfaellt."""
        v = random.randrange(4, 20)
        for i in range(self._w):
            v = max(0, min(24, v + random.randrange(-4, 5)))
            self._delay[i] = v
        self._phase = _MELT
        self._n = 0

    def _melted(self, b, age):
        """Spalte b nach age Schritten: nach unten gezogen und verschoben."""
        shift = age * age // _SLOW             # Achtel Pixel, wird immer schneller
        out = 0
        for y in range(8):
            src = 8 * y - shift
            if src >= 0:
                src = src * 2 // (16 + age)     # Dehnung
                if b & (1 << src):
                    out |= 1 << y
        return out

    def step(self, lt):
        """Jede Schleifenrunde aufrufen, solange der Modus gilt. lt = Ortszeit."""
        now = time.ticks_ms()
        idle = time.ticks_diff(now, self._t)
        if 0 <= idle < config.RAIN_MS:
            return
        if not 0 <= idle <= _PAUSE_MS:
            self._restart(now)
        self._t = now

        age = time.ticks_diff(now, self._t_phase)
        if self._phase == _RAIN:
            first = self._minute is None
            if (first and age >= _START_MS) or not first and self._minute != lt[4]:
                self._minute = lt[4]
                self._queue = [(lt[3], lt[4])]
                if config.RAIN_FUGIT_MIN and (first or lt[4] % config.RAIN_FUGIT_MIN == 0):
                    self._queue += ["TEMPUS", "FUGIT"]
                self._next(now)
        elif self._phase == _HOLD and age >= self._hold:
            self._start_melt()

        busy = False                        # noch Spalten in Bewegung?
        for x, drop in enumerate(self._drops):
            b = self._rain(drop)
            if self._phase == _FORM:        # von oben her erstarrt der Regen
                k = self._n - self._delay[x]
                if k < 8:
                    busy = True
                if k >= 0:
                    mask = (2 << k) - 1 if k < 8 else 255
                    b = (self._img[x] & mask) | (b & ~mask & 255)
            elif self._phase == _HOLD:
                b = self._img[x]
            elif self._phase == _MELT:
                k = self._n - self._delay[x]
                if k * k // _SLOW < 64:        # danach ist die Spalte leergelaufen
                    busy = True
                    b = self._melted(self._img[x], k) if k > 0 else self._img[x]
            self._buf[x] = b
        self._d.blit(self._fb, 0, 0)
        self._d.show()
        self._n = self._n + 1 if self._phase in (_FORM, _MELT) else 0
        if not busy:
            if self._phase == _FORM:
                self._phase = _HOLD
                self._t_phase = now
            elif self._phase == _MELT:
                self._next(now)

# EOF 31.12.2026
