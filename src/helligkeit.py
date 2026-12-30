# helligkeit.py
# Helligkeitsstufe der Matrix nach Uhrzeit und Sonnenstand:
#   nachts (NIGHT_FROM..NIGHT_UNTIL)               BRIGHT_NIGHT
#   heller Tag (mit SUN_MARGIN_MIN Abstand zu
#   Sonnenauf- und -untergang)                     BRIGHT_SUN
#   sonst (Morgen, Abend, Daemmerung)              BRIGHT_LOW
# Die Sonnenzeiten rechnet sun.py (unveraendert vom Enviro+) einmal pro Tag
# aus Datum und Standort - ohne Internet.
# Stand: 25.12.2026

import config
import sun

_day = None
_rise = _set = None      # Minuten nach Mitternacht, Ortszeit


def in_window(minute, start, end):
    """True, wenn minute (nach Mitternacht) zwischen start und end liegt,
    jeweils (Stunde, Minute)."""
    a = start[0] * 60 + start[1]
    b = end[0] * 60 + end[1]
    if a <= b:
        return a <= minute < b
    return minute >= a or minute < b      # Fenster ueber Mitternacht


def level(lt, offset_min):
    """Stufe fuer das Ortszeit-Tupel lt; offset_min = Versatz zu UTC."""
    global _day, _rise, _set
    minute = lt[3] * 60 + lt[4]
    if in_window(minute, config.NIGHT_FROM, config.NIGHT_UNTIL):
        return config.BRIGHT_NIGHT
    if _day != lt[:3]:
        _day = lt[:3]
        _rise, _set = sun.sun_times(lt[0], lt[1], lt[2], config.LATITUDE,
                                    config.LONGITUDE, offset_min)
        if _rise is not None:
            print("Sonne: %02d:%02d bis %02d:%02d" % (_rise // 60, _rise % 60,
                                                    _set // 60, _set % 60))
    if _rise is not None and (_rise + config.SUN_MARGIN_MIN <= minute
                              < _set - config.SUN_MARGIN_MIN):
        return config.BRIGHT_SUN
    return config.BRIGHT_LOW

# EOF 25.12.2026
