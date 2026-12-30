# hourlog.py
# Stuendliches Betriebslog als CSV im Flash (config.LOG_FILE). Gleiche Idee
# und gleiches Dateiformat wie beim Enviro+ und BME690, aber eigene Spalten.
# Genau eine Zeile pro Stunde: Das schont den Flash.
#
# Nach jedem Start folgt eine Zeile "# Start;<Reset-Grund>;<Ortszeit>;nach N s",
# sobald die Uhrzeit da ist, ohne Uhrzeit nach 60 s mit "-".
# Ab LOG_MAX_BYTES wird log.csv zu log.csv.old (eine aeltere .old faellt weg).
#
# Spalten (Trennzeichen ;):
#   ab         Beginn des Zeitraums (Ortszeit)
#   temp       mittlere Chiptemperatur (Grad C)
#   ram_min    kleinster freier RAM nach dem Aufraeumen (kB, minuetlich)
#   block      groesster freier RAM-Block am Stundenende (kB)
#   loop_max   laengster Schleifendurchlauf (ms)
#   ruckler    Durchlaeufe ueber 250 ms (NTP, Verbindungsaufbau zum Broker ...)
#   texte      gezeigte Laufschrift-Texte
#   mqtt_err   MQTT-Fehler (Verbinden, Verbindungsverlust)
#   wlan_weg   WLAN-Abbrueche (die geplante Nachtabschaltung zaehlt nicht)
#   wlan       WLAN am Stundenende verbunden (1/0)
#   modus, stil  am Stundenende gewaehlt
# Stand: 25.12.2026

import os
import sys
import time

import pico_info

_HEADER = ("ab;temp;ram_min;block;loop_max;ruckler;texte;mqtt_err;wlan_weg;"
           "wlan;modus;stil\n")
_SLOW_MS = 250
_START_WAIT_MS = 60000


class HourLog:
    def __init__(self, path, max_bytes):
        self.path = path
        self.max_bytes = max_bytes
        self.texts = 0
        self.wifi_lost = 0
        self._label = "-"
        self._hour = None
        self._minute = None
        self._t_boot = time.ticks_ms()
        self._t_lap = None
        self._start = pico_info.reset_cause()
        self._clear()
        try:                     # Spalten geaendert: alte Datei nach .old
            with open(path) as f:
                first = f.readline()
            if first != _HEADER:
                self._rotate()
        except OSError:
            pass

    def _clear(self):
        self.texts = 0
        self.wifi_lost = 0
        self._sum = 0.0
        self._n = 0
        self._ram = None
        self._loop_max = 0
        self._slow = 0

    def lap(self):
        """Einmal pro Schleifenrunde: misst die Dauer seit dem letzten Aufruf."""
        now = time.ticks_ms()
        if self._t_lap is not None:
            ms = time.ticks_diff(now, self._t_lap)
            if ms > self._loop_max:
                self._loop_max = ms
            if ms > _SLOW_MS:
                self._slow += 1
        self._t_lap = now

    def tick(self, lt, connected, mode, style, pop_errors):
        """Etwa einmal pro Sekunde aufrufen. lt = Ortszeit-Tupel oder None."""
        if self._start is not None:
            waited = time.ticks_diff(time.ticks_ms(), self._t_boot)
            if lt is not None or waited >= _START_WAIT_MS:
                stamp = "%04d-%02d-%02d %02d:%02d:%02d" % lt[:6] if lt else "-"
                self._line("# Start;%s;%s;nach %d s\n"
                           % (self._start, stamp, waited // 1000))
                self._start = None
        if lt is None:
            return
        if self._hour is None:
            self._begin(lt)
        elif lt[3] != self._hour and lt[5] >= 10:
            # Erst 10 s nach der vollen Stunde: Die Blocksuche dauert etwas und
            # soll das Rollen der Ziffern beim Stundenwechsel nicht stoeren.
            self._write(connected, mode, style, pop_errors())
            self._begin(lt)
            self._t_lap = None           # eigene Messung nicht mitzaehlen
        if lt[4] != self._minute and lt[5] >= 10:
            self._minute = lt[4]
            self._sum += pico_info.temp_c()
            self._n += 1
            free = pico_info.ram_free()
            if self._ram is None or free < self._ram:
                self._ram = free

    def _begin(self, lt):
        self._hour = lt[3]
        self._label = "%04d-%02d-%02d %02d:%02d" % lt[:5]

    def _write(self, connected, mode, style, errors):
        row = ";".join((
            self._label,
            "%.1f" % (self._sum / self._n) if self._n else "",
            "" if self._ram is None else "%.1f" % (self._ram / 1024),
            "%.1f" % (pico_info.ram_block() / 1024),
            str(self._loop_max), str(self._slow), str(self.texts), str(errors),
            str(self.wifi_lost), "1" if connected else "0", mode, style)) + "\n"
        self._clear()
        self._line(row)

    def _rotate(self):
        try:
            os.remove(self.path + ".old")
        except OSError:
            pass
        os.rename(self.path, self.path + ".old")

    def _line(self, text):
        """Eine Zeile anhaengen. Fehler (Flash voll o. ae.) duerfen die Uhr nie
        stoeren."""
        try:
            try:
                size = os.stat(self.path)[6]
            except OSError:
                size = -1
            if size > self.max_bytes:
                self._rotate()
                size = -1
            with open(self.path, "a") as f:
                if size < 0:
                    f.write(_HEADER)
                f.write(text)
        except Exception as error:
            print("Log:", error)


def crash(path, error):
    """Unerwarteten Programmfehler mit Fundstelle festhalten (ueberschreibt)."""
    try:
        with open(path, "w") as f:
            f.write("%04d-%02d-%02d %02d:%02d:%02d UTC\n" % time.localtime()[:6])
            sys.print_exception(error, f)
    except Exception:
        pass

# EOF 25.12.2026
