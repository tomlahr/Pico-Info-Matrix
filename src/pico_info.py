# pico_info.py
# Werte vom Pico selbst: Laufzeit, Chiptemperatur, Speicher, Reset-Grund.
# Genutzt vom Uhr-Stil "Pico-Info" (uhr.py) und vom Stundenlog (hourlog.py).
# Stand: 25.12.2026

import gc
import os
import time

import machine

_t0 = time.ticks_ms()    # Zeitpunkt des Imports = praktisch der Programmstart
_boot = None             # dasselbe als Uhrzeit (UTC-Sekunden), ab dem NTP-Abgleich
_adc = machine.ADC(4)    # interner Temperatursensor des RP2040

_CAUSES = {}
for _name, _label in (("PWRON_RESET", "Power-On"), ("HARD_RESET", "Hard-Reset"),
                      ("WDT_RESET", "Watchdog"), ("SOFT_RESET", "Soft-Reset")):
    if hasattr(machine, _name):
        _CAUSES[getattr(machine, _name)] = _label


def uptime_s():
    """Laufzeit in Sekunden. Erst aufrufen, wenn die Uhr per NTP gestellt ist.
    Gerechnet wird mit der Uhrzeit, weil ticks_diff() nur rund 6 Tage weit
    zaehlt. Aus demselben Grund muss der erste Aufruf bald nach dem Start
    kommen - das erledigt main.py beim ersten Zeitabgleich."""
    global _boot
    if _boot is None:
        _boot = time.time() - time.ticks_diff(time.ticks_ms(), _t0) // 1000
    return time.time() - _boot


def running_s():
    """Laufzeit auch ohne gestellte Uhr (dann nur fuer die ersten Tage gueltig)."""
    if _boot is not None:
        return uptime_s()
    return time.ticks_diff(time.ticks_ms(), _t0) // 1000


def temp_c():
    """Chiptemperatur in Grad C (Formel aus dem RP2040-Datenblatt). Liegt
    ueber der Raumtemperatur und ist auf einige Grad ungenau."""
    total = 0
    for _ in range(8):
        total += _adc.read_u16()
    return 27 - (total / 8 * 3.3 / 65535 - 0.706) / 0.001721


def ram_free():
    """Freier RAM in Bytes nach dem Aufraeumen (dauert einige ms)."""
    gc.collect()
    return gc.mem_free()


def ram_block(step=256):
    """Groesster zusammenhaengender freier RAM-Block in Bytes, per
    Probe-Allokation gesucht. Kostet bis zu einige 100 ms - nur stuendlich."""
    gc.collect()
    lo, hi = 0, gc.mem_free()
    while hi - lo > step:
        mid = (lo + hi) // 2
        try:
            b = bytearray(mid)
            del b
            lo = mid
        except MemoryError:
            hi = mid
    return lo


def flash_free():
    """Freier Platz im Dateisystem in Bytes."""
    st = os.statvfs("/")
    return st[0] * st[3]


def reset_cause():
    return _CAUSES.get(machine.reset_cause(), "unbekannt")

# EOF 25.12.2026
