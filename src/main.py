# main.py
# NTP-Uhr auf der MAX7219-Matrix (Pico W): HH:MM mit blinkendem Doppelpunkt.
# Texte vom MQTT-Topic display/text laufen durch, danach kommt die Uhr zurueck.
#
# Ablauf:
#   1. "WLAN" auf der Matrix: Verbindung laeuft. Klappt es nicht, erscheint
#      der Kurztext aus wifi.py: NOAP (Netz nicht gefunden), AUTH (Passwort) ...
#   2. "NTP": verbunden, Uhrzeit wird geholt.
#   3. Uhr. Sie laeuft danach auch ohne WLAN weiter (interner Quarz).
#   4. Laufschrift: solange ein Text laeuft, hat er Vorrang vor allem anderen.
# Modus "Punkt": statt der Uhr wandert jede Sekunde ein Pixel weiter.
# Modus "Wasserfall": Code-Regen wie im Film "Matrix", jede Minute mit Uhrzeit.
# Modi "Sterne", "Wellen", "Glühwürmchen": ruhige Bilder (ruhebilder.py). In den
# uebrigen Modi steht die Uhr; die passenden Texte schickt Home Assistant.
# Nachtmodus: Von DOT_FROM bis DOT_UNTIL zeigt die Matrix in jedem Modus nur
# den Punkt. Der gewaehlte Modus bleibt gespeichert und gilt danach wieder.
# Wer nachts den Modus wechselt, beendet den Nachtmodus bis zum naechsten Abend.
# Nichts in der Schleife wartet lange. Ausnahmen: NTP-Abgleich und Verbindung
# zum Broker koennen die Anzeige kurz (bis ca. 2 s) anhalten.
# Stand: 31.12.2026

import time
from machine import Pin, SPI, reset

import config
import helligkeit
import hourlog
import mqtt
import pico_info
import ruhebilder
import uhr
import wifi
import wifi_schedule
from laufschrift import Laufschrift
from max7219 import Matrix8x8
from wasserfall import Wasserfall

LOOP_SLEEP_MS = 20
SCROLL_SLEEP_MS = 5      # kuerzer waehrend der Laufschrift, damit sie gleichmaessig laeuft


class DotNight:
    """Entscheidet, ob gerade der Nachtmodus gilt."""
    def __init__(self):
        self._mode = None       # Modus zu Beginn der Nacht
        self._ended = False     # nachts von Hand umgeschaltet

    def active(self, minute, mode, known):
        """known = Modus stammt vom Broker (nicht nur die Voreinstellung).
        Nach einem Neustart in der Nacht kommt er erst mit dem WLAN - das
        zaehlt nicht als Umschalten."""
        if not config.DOT_NIGHT or not helligkeit.in_window(
                minute, config.DOT_FROM, config.DOT_UNTIL):
            self._mode = None
            self._ended = False
            return False
        if known:
            if self._mode is None:
                self._mode = mode
            elif mode != self._mode:
                self._ended = True
        return not self._ended


def main():
    spi = SPI(0, baudrate=config.SPI_BAUD, polarity=0, phase=0,
              sck=Pin(config.PIN_CLK), mosi=Pin(config.PIN_DIN))
    d = Matrix8x8(spi, Pin(config.PIN_CS, Pin.OUT), num=config.MATRIX_NUM)
    bright = config.BRIGHT_LOW
    d.brightness(bright)

    net = wifi.WiFi()
    sched = wifi_schedule.WifiSchedule(config.WIFI_OFF_FROM, config.WIFI_OFF_UNTIL,
                                       config.NTP_HOSTS, config.NTP_RESYNC_MS,
                                       config.NTP_RETRY_MS)
    d.text("WLAN", 0, 0, 1)
    d.show()
    net.enable()

    shown = "WLAN"          # was gerade auf der Matrix steht
    last_s = None           # letzte volle Sekunde
    t_s = 0                 # ticks_ms beim Sekundenwechsel
    lauf = Laufschrift(d, config.SCROLL_MS)
    clock = uhr.Uhr(d)
    # Modi, die statt der Uhr ein eigenes Bild zeigen
    pictures = {"Wasserfall": Wasserfall(d), "Sterne": ruhebilder.Sterne(d),
                "Wellen": ruhebilder.Wellen(d),
                "Glühwürmchen": ruhebilder.Gluehwuermchen(d)}
    night = DotNight()
    log = hourlog.HourLog(config.LOG_FILE, config.LOG_MAX_BYTES) if config.LOG_ENABLED else None
    t_log = time.ticks_ms()
    dot_start = None        # Sekunde, in der der Punkt oben links loslief

    try:
        while True:
            event = net.poll()
            if log is not None:
                log.lap()
                if event == "down":
                    log.wifi_lost += 1
            want = sched.update(net.enabled, net.connected)
            if want == "off":
                mqtt.goodbye()      # erst beim Broker abmelden, dann Funk aus
                net.disable()
            elif want == "on":
                net.enable()
            mqtt.poll(net.connected)

            if not lauf.active:
                text = mqtt.next_text()
                if text is not None:
                    lauf.start(text, config.SCROLL_REPEAT)
                    if log is not None:
                        log.texts += 1
            if lauf.active:
                lauf.step()
                shown = None        # danach auf jeden Fall neu zeichnen
                clock.reset()
                time.sleep_ms(SCROLL_SLEEP_MS)
                continue

            # Log nur, wenn kein Text laeuft: So stockt die Laufschrift nicht
            if log is not None and time.ticks_diff(time.ticks_ms(), t_log) >= 1000:
                t_log = time.ticks_ms()
                log.tick(wifi_schedule.local_time() if sched.synced else None,
                         net.connected, mqtt.mode(), mqtt.clock_style(), mqtt.pop_errors)

            if sched.synced:
                s = time.time()
                if last_s is None:
                    pico_info.uptime_s()    # Startzeitpunkt jetzt festhalten, siehe dort
                if s != last_s:
                    last_s = s
                    t_s = time.ticks_ms()
                    lt = wifi_schedule.local_time()
                    b = helligkeit.level(lt, wifi_schedule.utc_offset_s() // 60)
                    if b != bright:
                        bright = b
                        d.brightness(b)
                if (night.active(lt[3] * 60 + lt[4], mqtt.mode(), mqtt.mode_known())
                        or mqtt.mode() == "Punkt"):
                    if dot_start is None:
                        dot_start = s
                    if shown != s:
                        uhr.show_dot(d, s - dot_start)
                        shown = s
                        clock.reset()       # Uhr spaeter frisch zeichnen
                elif mqtt.mode() in pictures:
                    dot_start = None
                    shown = None
                    clock.reset()
                    pictures[mqtt.mode()].step(lt)
                else:
                    dot_start = None
                    clock.style = mqtt.clock_style()
                    clock.tick(lt, time.ticks_diff(time.ticks_ms(), t_s))
            else:
                new = "NTP" if net.connected else (net.note or "WLAN")
                if new != shown:
                    d.fill(0)
                    d.text(new, (d.width - 8 * len(new)) // 2, 0, 1)
                    d.show()
                    shown = new

            time.sleep_ms(LOOP_SLEEP_MS)
    finally:
        # Bei Stop/Fehler dunkel: eine stehengebliebene Uhr waere irrefuehrend
        d.fill(0)
        d.show()


try:
    main()
except Exception as error:      # Stop in Thonny (KeyboardInterrupt) zaehlt nicht
    hourlog.crash(config.CRASH_FILE, error)
    # Lief das Programm schon eine Weile, neu starten statt dunkel zu bleiben.
    # Bei einem Fehler kurz nach dem Start nicht: sonst droht eine Endlosschleife
    # mit staendigen Schreibzugriffen auf den Flash.
    if pico_info.running_s() < config.CRASH_RESTART_S:
        raise
    reset()

# EOF 31.12.2026
