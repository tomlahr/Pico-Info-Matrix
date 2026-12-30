# max7219.py - Minimaler Treiber fuer MAX7219 8x8-Matrix-Kaskaden (z. B. 4-in-1, 32x8)
# Basiert auf framebuf: Zeichnen wie gewohnt (text, pixel, fill), dann show().
# Stand: 25.12.2026
import framebuf

# MAX7219-Register
_NOOP = 0x00
_DIGIT0 = 0x01
_DECODEMODE = 0x09
_INTENSITY = 0x0A
_SCANLIMIT = 0x0B
_SHUTDOWN = 0x0C
_DISPLAYTEST = 0x0F


class Matrix8x8(framebuf.FrameBuffer):
    def __init__(self, spi, cs, num=4):
        # spi: machine.SPI, cs: machine.Pin (Ausgang), num: Anzahl 8x8-Module
        self._spi = spi
        self._cs = cs
        self._cs.init(cs.OUT, value=1)
        self.num = num
        self.width = 8 * num
        self.height = 8
        self._buf = bytearray(8 * num)
        super().__init__(self._buf, self.width, self.height, framebuf.MONO_HLSB)
        self._init()

    def _write(self, reg, data):
        # Gleiches Register an alle Module der Kette senden
        self._cs(0)
        for _ in range(self.num):
            self._spi.write(bytearray((reg, data)))
        self._cs(1)

    def _init(self):
        for reg, data in (
            (_SHUTDOWN, 0),      # aus
            (_DISPLAYTEST, 0),   # Testmodus aus
            (_SCANLIMIT, 7),     # alle 8 Zeilen
            (_DECODEMODE, 0),    # keine 7-Segment-Dekodierung
            (_SHUTDOWN, 1),      # ein
        ):
            self._write(reg, data)
        self.brightness(1)
        self.fill(0)
        self.show()

    def brightness(self, value):
        # Helligkeit 0..15 (hoeher = mehr Strom!)
        if not 0 <= value <= 15:
            raise ValueError("Helligkeit 0..15")
        self._write(_INTENSITY, value)

    def power(self, on):
        # Anzeige ein/aus (Inhalt bleibt erhalten)
        self._write(_SHUTDOWN, 1 if on else 0)

    def show(self):
        # Puffer zeilenweise ausgeben; erstes gesendetes Byte landet im letzten Modul
        for y in range(8):
            self._cs(0)
            for m in range(self.num):
                self._spi.write(bytearray((_DIGIT0 + y, self._buf[y * self.num + m])))
            self._cs(1)

# EOF 25.12.2026
