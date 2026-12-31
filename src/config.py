# config.py
# Einstellungen der MAX7219-Matrix-Uhr (Pico W, 4-in-1-Modul 32x8).
# Eigene, schlanke Fassung: NICHT gegen die config.py des Enviro+ tauschen.
# Stand: 31.12.2026

# -- Matrix (SPI0) -------------------------------------------
PIN_CLK = 2
PIN_DIN = 3
PIN_CS = 5
MATRIX_NUM = 4             # Anzahl 8x8-Module
SPI_BAUD = 1_000_000       # bewusst langsam: 3,3-V-Pegel am 5-V-MAX7219

# -- Helligkeit (0..15, hoeher = mehr Strom ueber USB!) ------
BRIGHT_NIGHT = 0           # nachts; 0 = dunkelste Stufe, nicht aus
BRIGHT_LOW = 1             # morgens, abends, Daemmerung
BRIGHT_SUN = 2             # heller Tag
NIGHT_FROM = (22, 0)       # Ortszeit
NIGHT_UNTIL = (7, 0)
SUN_MARGIN_MIN = 60        # heller Tag = so viele Minuten nach Sonnenaufgang
                           # bis so viele Minuten vor Sonnenuntergang
LATITUDE = 53.69           # Standort fuer die Sonnenzeiten (wie Enviro+)
LONGITUDE = 9.67

# -- Nachtmodus: nur der wandernde Punkt, egal welcher Modus gewaehlt ist --
DOT_NIGHT = True           # False = aus, die Uhr laeuft die ganze Nacht
DOT_FROM = (23, 0)         # Ortszeit
DOT_UNTIL = (7, 0)

# -- WLAN (wifi.py, Werte wie beim Enviro+) ------------------
WIFI_CHECK_MS = 1000       # Linkpruefung hoechstens so oft
WIFI_RETRY_MS = 15000      # ohne Verbindung: neuer Versuch nach dieser Zeit
WIFI_QUICK_MS = 3000       # "Netz nicht gefunden": schneller Neuversuch ...
WIFI_QUICK_RETRIES = 3     # ... hoechstens so oft
WIFI_RESET_AFTER = 3       # nach so vielen Fehlversuchen Schnittstelle neu starten
WIFI_DEAD_RESET_AFTER = 3  # Funkchip startet nicht: so viele Fehler, dann Hardware-Reset
WIFI_HARD_RESETS_MAX = 2   # hoechstens so viele Hardware-Resets in Folge
WIFI_COUNTRY_DEFAULT = "DE"  # falls secrets.WIFI_COUNTRY fehlt

# -- WLAN-Nachtabschaltung und Uhrzeit (wifi_schedule.py) ----
WIFI_OFF_FROM = (0, 0)     # passend zur FRITZ!Box (00:10 bis 05:55 aus)
WIFI_OFF_UNTIL = (6, 0)
NTP_HOSTS = ("pool.ntp.org",)
NTP_RESYNC_MS = 6 * 3600 * 1000   # Zeitabgleich alle 6 h
NTP_RETRY_MS = 60 * 1000          # nach Fehlschlag in 1 min erneut

# -- Betriebslog (hourlog.py) --------------------------------
LOG_ENABLED = True         # eine Zeile pro Stunde
LOG_FILE = "log.csv"
LOG_MAX_BYTES = 24000      # darueber: log.csv -> log.csv.old
CRASH_FILE = "crash.txt"   # letzter unerwarteter Programmfehler
CRASH_RESTART_S = 600      # Fehler nach dieser Laufzeit: Pico startet neu (sonst Stop)

# -- Laufschrift (laufschrift.py) ----------------------------
SCROLL_MS = 40             # ms pro Pixel, kleiner = schneller
SCROLL_REPEAT = 2          # so oft laeuft jeder Text durch
SCROLL_GAP = 1             # Pixel zwischen zwei Zeichen
SCROLL_SPACE = 4           # Pixel je Leerzeichen (im 8er-Raster waren es 8)
TEXT_MAX = 200             # laengere Texte werden abgeschnitten (Zeichen)
QUEUE_MAX = 5              # so viele Texte duerfen warten, weitere verfallen

# -- Modus "Wasserfall" (wasserfall.py) ----------------------
RAIN_MS = 60               # ms pro Schritt, kleiner = schneller
RAIN_PAUSE = 14            # laengste Pause je Spalte in Pixeln, kleiner = dichter
RAIN_TIME_MS = 5000        # so lange steht die Uhrzeit, danach zerfliesst sie
RAIN_FUGIT_MIN = 5         # TEMPUS FUGIT alle so viele Minuten (1 = jede, 0 = nie)

# -- MQTT / Home Assistant (mqtt.py) -------------------------
# Zugangsdaten (MQTT_USER, MQTT_PASSWORD) stehen in secrets.py.
MQTT_ENABLED = True
MQTT_HOST = "192.168.178.25"       # Home Assistant / Mosquitto
MQTT_PORT = 1883
MQTT_NODE_ID = "pico_matrix"       # je Geraet eindeutig (Client-ID, unique_id)
MQTT_DEVICE_NAME = "pico_matrix"   # Geraetename in HA
MQTT_DEVICE_MODEL = "Pico W + MAX7219 32x8"
MQTT_DISCOVERY_PREFIX = "homeassistant"
MQTT_TEXT_TOPIC = "display/text"   # hier ankommende Texte laufen durch
MQTT_MODE_TOPIC = "display/mode"   # Modus, von HA retained gesendet
MQTT_CLOCK_TOPIC = "display/clock" # Uhr-Stil, ebenso
MODES = ("Punkt", "Wasserfall", "Sterne", "Wellen", "Glühwürmchen",
         "Wetter", "Raumklima", "PV", "Unwetter")
MODE_DEFAULT = "Wetter"            # solange der Broker noch keinen Modus kennt
CLOCK_DEFAULT = "Klassisch"
MQTT_KEEPALIVE_S = 60              # Broker trennt nach 1,5 x = 90 s Stille
MQTT_PING_MS = 20_000              # Lebenszeichen an den Broker
MQTT_DEAD_MS = 70_000              # so lange keine Antwort: neu verbinden
MQTT_TIMEOUT_S = 2                 # Socket-Timeout (haelt die Uhr hoechstens so lange an)
MQTT_RETRY_MS = 15_000             # Wartezeit nach Fehlschlag, verdoppelt sich ...
MQTT_RETRY_MAX_MS = 300_000        # ... bis zu dieser Grenze

# EOF 31.12.2026
