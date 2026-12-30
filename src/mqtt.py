# mqtt.py
# MQTT-Empfang fuer die Matrix (umqtt.simple). Gleiche Grundidee wie beim
# Enviro+ und BME690, aber andere Richtung: Jene senden Messwerte, die Matrix
# abonniert ein Topic und nimmt Texte entgegen.
#
# Ablauf:
#   kein Client -> connect(), Discovery, "online", subscribe
#                  (bei Fehlschlag Wartezeit 15 s, verdoppelt bis 5 min)
#   Betrieb     -> eingegangene Texte in die Warteschlange, alle MQTT_PING_MS
#                  ein Lebenszeichen; bleibt die Antwort aus: neu verbinden
# Per Discovery erscheint in HA ein Geraet mit
#   - einer notify-Entitaet, die auf MQTT_TEXT_TOPIC schreibt,
#   - zwei Auswahllisten (select): "Modus" und "Uhr-Stil".
# Die Auswahl liegt retained auf dem Broker: Sie uebersteht Neustarts von Pico
# und HA, und beide Seiten lesen dieselbe Nachricht. Deshalb ist das
# Kommando-Topic zugleich das Zustands-Topic.
#
# Stolperstein in umqtt.simple: wait_msg() ruft setblocking(True) auf und
# loescht damit den Timeout. Ein haengender Broker wuerde die Uhr dann
# einfrieren. Die Huelle _Sock ignoriert diesen Aufruf; ob Daten da sind,
# fragt poll() vorher per select ab.
# Stand: 25.12.2026

import json
import select
import time

import config
import secrets
from uhr import STYLES

try:
    from umqtt.simple import MQTTClient
except ImportError:
    MQTTClient = None

_USER = getattr(secrets, "MQTT_USER", None)
_PASS = getattr(secrets, "MQTT_PASSWORD", None)
_T_STATUS = "pico/" + config.MQTT_NODE_ID + "/status"

# Topic -> (Name in HA, Kennung, Auswahl, Voreinstellung, Icon)
_SELECTS = {
    config.MQTT_MODE_TOPIC: ("Modus", "mode", config.MODES, config.MODE_DEFAULT,
                             "mdi:playlist-play"),
    config.MQTT_CLOCK_TOPIC: ("Uhr-Stil", "clock", STYLES, config.CLOCK_DEFAULT,
                              "mdi:clock-digital"),
}
_DEFAULT_MS = 3000   # kam bis dahin keine Auswahl vom Broker: Voreinstellung senden

_client = None
_poller = None
_queue = []
_selected = {}       # Topic -> gewaehlte Option
_t_default = None    # Beginn der Wartezeit auf die Auswahl, None = erledigt
_t_retry = None      # Ende der Wartezeit, None = keine
_t_ping = 0
_t_rx = 0            # zuletzt etwas vom Broker gehoert
_backoff = config.MQTT_RETRY_MS
_n_err = 0           # Fehler fuers Stundenlog


class _Sock:
    """Huelle um den Socket: Der einmal gesetzte Timeout bleibt bestehen."""
    def __init__(self, sock):
        self.raw = sock
        self.read = sock.read
        self.write = sock.write
        self.close = sock.close

    def setblocking(self, flag):
        pass


def _enabled():
    return (config.MQTT_ENABLED and MQTTClient is not None
            and _USER is not None and _PASS is not None)


if config.MQTT_ENABLED and not _enabled():
    print("MQTT: aus - umqtt.simple fehlt oder MQTT_USER/MQTT_PASSWORD fehlen in secrets.py")


def _on_message(topic, msg):
    # Fehler hier abfangen: Ein kaputter Text darf die Verbindung nicht kosten
    try:
        text = msg.decode("utf-8").strip()
    except Exception:
        print("MQTT: Text ist kein gueltiges UTF-8, verworfen")
        return
    if not text:
        return
    topic = topic.decode()
    if topic in _SELECTS:
        if text in _SELECTS[topic][2]:
            _selected[topic] = text
            print("MQTT:", _SELECTS[topic][0], "=", text)
        else:
            print("MQTT: unbekannte Auswahl", text, "auf", topic)
        return
    if len(_queue) >= config.QUEUE_MAX:
        print("MQTT: Warteschlange voll, Text verworfen")
        return
    _queue.append(text[:config.TEXT_MAX])
    print("MQTT: Text empfangen:", _queue[-1])


def mode():
    """Gewaehlter Modus (config.MODES)."""
    return _selected.get(config.MQTT_MODE_TOPIC, config.MODE_DEFAULT)


def mode_known():
    """True, sobald der Broker einen Modus geliefert hat."""
    return config.MQTT_MODE_TOPIC in _selected


def clock_style():
    """Gewaehlter Uhr-Stil (uhr.STYLES)."""
    return _selected.get(config.MQTT_CLOCK_TOPIC, config.CLOCK_DEFAULT)


def next_text():
    """Naechster wartender Text oder None."""
    return _queue.pop(0) if _queue else None


def _drop():
    """Verbindung ohne DISCONNECT verwerfen (Last Will bleibt gueltig)."""
    global _client, _poller
    c = _client
    _client = _poller = None
    if c is not None:
        try:
            c.sock.close()
        except Exception:
            pass


def pop_errors():
    """Anzahl der Fehler seit dem letzten Aufruf (fuer hourlog.py)."""
    global _n_err
    n = _n_err
    _n_err = 0
    return n


def _fail():
    global _t_retry, _backoff, _n_err
    _n_err += 1
    _drop()
    _t_retry = time.ticks_add(time.ticks_ms(), _backoff)
    _backoff = min(_backoff * 2, config.MQTT_RETRY_MAX_MS)


def _discover(c, component, key, name, topic, icon, extra=None):
    """Eine Entitaet bei HA anmelden (retained)."""
    p = {
        "name": name,
        "unique_id": config.MQTT_NODE_ID + "_" + key,
        "command_topic": topic,
        "availability_topic": _T_STATUS,
        "icon": icon,
        "device": {
            "identifiers": [config.MQTT_NODE_ID],
            "name": config.MQTT_DEVICE_NAME,
            "manufacturer": "Raspberry Pi",
            "model": config.MQTT_DEVICE_MODEL,
        },
    }
    if extra:
        p.update(extra)
    c.publish("%s/%s/%s/%s/config" % (config.MQTT_DISCOVERY_PREFIX, component,
                                      config.MQTT_NODE_ID, key),
              json.dumps(p).encode("utf-8"), retain=True)


def _connect():
    global _client, _poller, _backoff, _t_ping, _t_rx, _t_default
    c = MQTTClient(config.MQTT_NODE_ID, config.MQTT_HOST,
                   port=config.MQTT_PORT, user=_USER, password=_PASS,
                   keepalive=config.MQTT_KEEPALIVE_S)
    c.set_callback(_on_message)
    c.set_last_will(_T_STATUS, b"offline", retain=True)
    _client = c              # damit _drop() den Socket auch bei Fehlern schliesst
    c.connect(timeout=config.MQTT_TIMEOUT_S)
    c.sock = _Sock(c.sock)
    _discover(c, "notify", "text", "Laufschrift", config.MQTT_TEXT_TOPIC,
              "mdi:message-text")
    for topic, (name, key, options, _, icon) in _SELECTS.items():
        _discover(c, "select", key, name, topic, icon,
                  {"state_topic": topic, "options": options, "retain": True})
    c.publish(_T_STATUS, b"online", retain=True)
    c.subscribe(config.MQTT_TEXT_TOPIC)
    for topic in _SELECTS:
        c.subscribe(topic)
    _poller = select.poll()
    _poller.register(c.sock.raw, select.POLLIN)
    _t_ping = _t_rx = _t_default = time.ticks_ms()
    _backoff = config.MQTT_RETRY_MS
    print("MQTT: verbunden mit", config.MQTT_HOST, "- Topic", config.MQTT_TEXT_TOPIC)


def poll(linked):
    """Jede Schleifenrunde aufrufen. linked = net.connected."""
    global _t_retry, _t_ping, _t_rx, _t_default
    if not _enabled():
        return
    if not linked:
        if _client is not None:
            _drop()          # Socket ist mit dem WLAN-Link ohnehin tot
        _t_retry = None      # nach der WLAN-Rueckkehr sofort verbinden, ausserdem
        return               # gilt ein alter ticks-Zeitstempel nur ~6 Tage

    if _client is None:
        if _t_retry is not None:
            if time.ticks_diff(time.ticks_ms(), _t_retry) < 0:
                return
            _t_retry = None
        try:
            _connect()
        except Exception as error:
            print("MQTT: Verbindung fehlgeschlagen:", repr(error))
            _fail()
        return

    try:
        now = time.ticks_ms()
        if _poller.poll(0):          # Daten da? Dann genau eine Nachricht lesen
            _client.wait_msg()
            _t_rx = now
        elif time.ticks_diff(now, _t_rx) > config.MQTT_DEAD_MS:
            raise OSError("Broker antwortet nicht")
        if time.ticks_diff(now, _t_ping) >= config.MQTT_PING_MS:
            _t_ping = now
            _client.ping()
        if (_t_default is not None
                and time.ticks_diff(now, _t_default) >= _DEFAULT_MS):
            _t_default = None
            for topic, sel in _SELECTS.items():
                if topic not in _selected:
                    _client.publish(topic, sel[3].encode("utf-8"), retain=True)
    except Exception as error:
        print("MQTT: Verbindung verloren:", repr(error))
        _fail()


def goodbye():
    """Vor dem Abschalten des WLANs: 'offline' melden und sauber trennen."""
    global _client, _poller
    c = _client
    if c is None:
        return
    try:
        c.publish(_T_STATUS, b"offline", retain=True)
        c.disconnect()
        _client = _poller = None
    except Exception:
        _drop()

# EOF 25.12.2026
