# wasserfall.py
# Modus "Wasserfall": fallende Leuchtspuren wie der Code-Regen im Film "Matrix".
# In jeder Spalte faellt unabhaengig ein Tropfen, mit eigener Laenge, eigenem
# Tempo und eigener Pause bis zum naechsten. Die LEDs kennen nur an und aus;
# der Schweif duennt deshalb am Ende aus, statt dunkler zu werden, und
# einzelne Punkte darin flackern.
# step() haelt die Hauptschleife nicht an. Nach einer Laufschrift faellt der
# Regen dort weiter, wo er unterbrochen wurde.
# Stand: 30.12.2026

import random
import time


class Wasserfall:
    def __init__(self, d, step_ms, pause):
        self._d = d
        self._step_ms = step_ms
        self._pause = pause                 # laengste Pause in Pixeln
        self._t = time.ticks_ms()
        self._drops = [[0, 0, 1, 1] for _ in range(d.width)]
        for drop in self._drops:
            self._new(drop)

    def _new(self, drop):
        """Tropfen = [Kopfzeile, Laenge, Schritte je Pixel, Zaehler]. Eine
        negative Kopfzeile ist die Pause: Er faellt noch oberhalb der Matrix."""
        drop[0] = -random.randrange(1, self._pause + 1)
        drop[1] = random.randrange(4, 8)
        drop[2] = drop[3] = random.randrange(1, 4)

    def step(self):
        """Jede Schleifenrunde aufrufen, solange der Modus gilt."""
        now = time.ticks_ms()
        if time.ticks_diff(now, self._t) < self._step_ms:
            return
        self._t = now
        d = self._d
        d.fill(0)
        for x, drop in enumerate(self._drops):
            drop[3] -= 1
            if drop[3] == 0:
                drop[3] = drop[2]
                drop[0] += 1
                if drop[0] - drop[1] >= d.height:       # unten ganz hinaus
                    self._new(drop)
            head, length = drop[0], drop[1]
            for i in range(length):
                y = head - i
                if y < 0:
                    break
                if y >= d.height or i == length - 2:    # Luecke vor dem letzten Punkt
                    continue
                if i > 1 and random.getrandbits(4) == 0:    # Flackern
                    continue
                d.pixel(x, y, 1)
        d.show()

# EOF 30.12.2026
