# ruhebilder.py
# Ruhige Bilder fuer die Modi ohne Laufschrift, als Alternative zum Punkt:
#   Sterne        ein paar Sterne funkeln, selten zieht eine Sternschnuppe
#   Wellen        eine duenne Wellenlinie hebt und senkt sich langsam
#   Glühwürmchen  vier Punkte schweben umher und verglimmen zwischendurch
# Es leuchten hoechstens rund 32 LEDs. step() haelt die Hauptschleife nicht an.
# Stand: 31.12.2026

import math
import random
import time


class _Bild:
    STEP_MS = 100

    def __init__(self, d):
        self._d = d
        self._t = time.ticks_ms()

    def step(self, lt):
        """Jede Schleifenrunde aufrufen, solange der Modus gilt."""
        now = time.ticks_ms()
        if 0 <= time.ticks_diff(now, self._t) < self.STEP_MS:
            return
        self._t = now
        self._d.fill(0)
        self._draw(self._d)
        self._d.show()


class Sterne(_Bild):
    STEP_MS = 80
    COUNT = 9

    def __init__(self, d):
        super().__init__(d)
        # Stern = [x, y, Schritte dunkel]; je Himmelsabschnitt einer, damit sie
        # sich nicht ballen
        self._stars = [[0, 0, 0] for _ in range(self.COUNT)]
        for i in range(self.COUNT):
            self._place(i)
        self._comet = None                  # [x, y, Richtung]
        self._wait = 100                    # Schritte bis zur Sternschnuppe

    def _place(self, i):
        w = self._d.width
        a, b = i * w // self.COUNT, (i + 1) * w // self.COUNT
        self._stars[i][0] = random.randrange(a, b)
        self._stars[i][1] = random.randrange(0, 8)

    def _draw(self, d):
        for i, s in enumerate(self._stars):
            if s[2]:
                s[2] -= 1
                if s[2] == 0 and random.getrandbits(2) == 0:
                    self._place(i)          # ab und zu geht er woanders auf
            else:
                d.pixel(s[0], s[1], 1)
                if random.getrandbits(6) == 0:
                    s[2] = random.randrange(2, 9)
        if self._comet is None:
            self._wait -= 1
            if self._wait <= 0:
                right = random.getrandbits(1)
                x = random.randrange(0, 12)
                self._comet = [x if right else d.width - 1 - x, 0, 1 if right else -1]
        else:
            x, y, vx = self._comet
            for i in range(5):              # Schweif, zwei Pixel je Zeile
                d.pixel(x - vx * i, y - (i + 1) // 2, 1)
            self._comet[0] += 2 * vx
            self._comet[1] += 1
            if y > 10:
                self._comet = None
                self._wait = random.randrange(250, 600)     # 20 bis 48 s


class Wellen(_Bild):
    STEP_MS = 110

    def __init__(self, d):
        super().__init__(d)
        self._p = 0.0

    def _draw(self, d):
        self._p += 0.12
        p = self._p
        if p > 6283.0:                      # kleine Zahlen halten den Sinus genau
            self._p = 0.0
        swell = 2.2 + 1.0 * math.sin(p * 0.13)      # ruhigere und hoehere See
        for x in range(d.width):
            y = swell * math.sin(x * 0.30 - p) + 0.9 * math.sin(x * 0.17 + p * 0.6)
            d.pixel(x, max(0, min(7, int(y + 4.0))), 1)


class Gluehwuermchen(_Bild):
    STEP_MS = 140

    def __init__(self, d):
        super().__init__(d)
        # Tier = [x, y, vx, vy, leuchtet, Schritte bis zum Wechsel]
        self._bugs = [[random.randrange(0, d.width), random.randrange(0, 8), 0, 0,
                       i % 2, random.randrange(5, 25)] for i in range(4)]

    def _draw(self, d):
        for b in self._bugs:
            b[5] -= 1
            if b[5] <= 0:
                b[4] = not b[4]
                b[5] = random.randrange(14, 34) if b[4] else random.randrange(6, 18)
            if random.getrandbits(3) == 0:              # neue Richtung
                b[2] = random.randrange(-1, 2)
                b[3] = random.randrange(-1, 2)
            if random.getrandbits(1):                   # gemaechlich weiter
                for i, limit in ((0, d.width - 1), (1, 7)):
                    n = b[i] + b[2 + i]
                    if 0 <= n <= limit:
                        b[i] = n
                    else:
                        b[2 + i] = -b[2 + i]
            if b[4]:
                d.pixel(b[0], b[1], 1)

# EOF 31.12.2026
