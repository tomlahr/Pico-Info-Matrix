# Pico-Info-Matrix – LED Matrix Clock and Ticker

A 32×8 LED matrix clock with scrolling messages, built on a **Raspberry Pi Pico W** and a **4-in-1 MAX7219** module, written in MicroPython.

It shows the time in several styles and scrolls texts that Home Assistant sends via MQTT: weather, room climate, severe weather warnings or anything else.

*AI-assisted hobby project.*

![Clock styles](docs/clock_styles.png)

## Contents

- [Features](#features)
- [Hardware](#hardware)
- [Wiring](#wiring)
- [Installation](#installation)
- [Display and status texts](#display-and-status-texts)
- [Clock styles](#clock-styles)
- [Home Assistant (MQTT)](#home-assistant-mqtt)
- [Night behaviour](#night-behaviour)
- [Log file](#log-file)
- [Files](#files)
- [Related projects](#related-projects)
- [License](#license)

## Features

- Clock synchronised via NTP, with German time zone rules (CET/CEST); keeps running without Wi-Fi
- Six clock styles plus "Überraschung" (surprise), which changes the style every hour
- Scrolling text from an MQTT topic, including German umlauts, `ß`, `°` and `€`
- Home Assistant integration via MQTT discovery: a notify entity and two select entities (mode and clock style)
- Brightness in three steps, following the time of day and the calculated sunrise and sunset
- Four animations as an alternative to the clock: digital rain with melting time, stars, waves, fireflies
- Night mode: only a single dot moves across the matrix, one pixel per second
- Wi-Fi with automatic reconnect; switches off at night to match the router's Wi-Fi schedule
- Hourly log file and a crash file for troubleshooting

## Hardware

| Part | Details |
|---|---|
| Raspberry Pi Pico W | RP2040 with Wi-Fi |
| MAX7219 4-in-1 dot matrix module | 32×8 LEDs, four cascaded 8×8 modules (e.g. HW-692) |

## Wiring

| Matrix (input side) | Pico W |
|---|---|
| VCC | VBUS, 5 V (pin 40) |
| GND | GND (pin 38) |
| DIN | GP3 (pin 5) |
| CS | GP5 (pin 7) |
| CLK | GP2 (pin 4) |

- Use the connector labelled **DIN**, not DOUT.
- The pin numbers count from the top side of the board. Seen from below, the pinout is mirrored.
- The MAX7219 runs on 5 V but gets 3.3 V signals. This is below the level its datasheet specifies. It works here without a level shifter, with short wires and SPI at 1 MHz. If the display flickers or shows garbage, add a level shifter such as the 74HCT125.
- Current rises with brightness and the number of lit LEDs. The default settings use only steps 0 to 2 of 15.

All pin assignments live in [`src/config.py`](src/config.py).

## Installation

1. Flash [Pimoroni MicroPython](https://github.com/pimoroni/pimoroni-pico) for the Pico W (tested with v1.29.0-2). The project uses no Pimoroni-specific modules.
2. Copy everything from the [`src`](src) folder to the root of the Pico (e.g. with Thonny), including the `lib` folder.
3. On the Pico, rename `secrets_example.py` to `secrets.py` and enter your Wi-Fi and MQTT credentials. **Never upload your real `secrets.py` to GitHub.**
4. Adjust `src/config.py`: `MQTT_HOST` (your broker), `LATITUDE` / `LONGITUDE` (for sunrise and sunset) and the Wi-Fi off times.
5. Disconnect and reconnect USB power.

Without MQTT credentials the matrix runs as a plain clock.

## Display and status texts

| Display | Meaning |
|---|---|
| `WLAN` | connecting to Wi-Fi |
| `NTP` | connected, fetching the time (retries every minute) |
| `NOAP` / `AUTH` / `FAIL` / `NOIP` | network not found / wrong password / rejected / no IP via DHCP |

## Clock styles

| Style | Description |
|---|---|
| Klassisch | HH:MM with a blinking colon |
| Rollend | like Klassisch, new digits roll in like an odometer |
| Sekunden | HH:MM:SS with a bar for the seconds |
| Binär | six BCD columns for hours, minutes and seconds; rows are 8, 4, 2, 1 from top to bottom; a wide dash is 1, a single dot is 0 |
| Pong | two paddles play, the score is the time. A player misses the ball for every new minute, so the display can lag by up to about 7 seconds |
| Pico-Info | time, uptime (`UP`), chip temperature (`CPU`), free RAM and free flash (`FL`) roll through one after another |
| Überraschung | a different style every hour |

The chip temperature is above room temperature and only accurate to a few degrees.

## Home Assistant (MQTT)

Requirements: an MQTT broker (e.g. the Mosquitto add-on) and the MQTT integration in Home Assistant (2024.5 or later for the notify entity). The device appears on its own as `pico_matrix`.

| Topic | Content | Retained |
|---|---|---|
| `display/text` | text to scroll, up to 200 characters; runs twice | no |
| `display/mode` | mode, see below | yes |
| `display/clock` | clock style, see above | yes |
| `pico/pico_matrix/status` | `online` / `offline` (last will) | yes |
| `homeassistant/<component>/pico_matrix/<key>/config` | discovery configuration | yes |

Do not send `display/text` as a retained message, or the text returns after every reconnect.

**Modes:** The first five modes show a picture instead of the clock, the others show the clock.

| Mode | Matrix shows |
|---|---|
| `Punkt` | only the moving dot |
| `Wasserfall` | "digital rain" like in the film The Matrix. Every minute the rain freezes into the time, which then melts away; every five minutes the words TEMPUS FUGIT follow. Settings: `RAIN_*` in `config.py` |
| `Sterne` | a few twinkling stars, now and then a shooting star |
| `Wellen` | a thin, slowly moving wave |
| `Glühwürmchen` | four fireflies |
| `Wetter`, `Raumklima`, `PV`, `Unwetter` | the clock, plus texts from Home Assistant (weather, room climate, solar power, severe weather) |

The Pico does not fetch any data itself: an automation in Home Assistant reads the selected mode and sends the matching texts. Example:

```yaml
alias: Matrix weather
triggers:
  - trigger: time_pattern
    minutes: "/5"
conditions:
  - condition: state
    entity_id: select.pico_matrix_modus
    state: Wetter
actions:
  - action: mqtt.publish
    data:
      topic: display/text
      payload: "{{ states('sensor.outdoor_temperature') }} °C"
```

Up to five texts are queued. Characters the font does not know, such as emojis, appear as `?`.

## Night behaviour

| Time | What happens | Settings in `config.py` |
|---|---|---|
| 22:00–07:00 | lowest brightness | `NIGHT_FROM`, `NIGHT_UNTIL`, `BRIGHT_*` |
| 23:00–07:00 | only the moving dot, regardless of the mode | `DOT_NIGHT`, `DOT_FROM`, `DOT_UNTIL` |
| 00:00–06:00 | Wi-Fi off, no messages | `WIFI_OFF_FROM`, `WIFI_OFF_UNTIL` |

During the day, the brightness is `BRIGHT_SUN` from 60 minutes after sunrise to 60 minutes before sunset, and `BRIGHT_LOW` otherwise. Changing the mode at night ends the night mode until the next evening. After a restart between 00:00 and 06:00, the clock has no time until Wi-Fi returns.

**Do not rely on this device for severe weather warnings.** It receives nothing while Wi-Fi is off.

## Log file

The Pico writes one line per hour to `log.csv` (separator `;`, UTF-8), plus a line `# Start;<reset cause>;<local time>;nach N s` after every boot. Above 24 kB the file is rotated to `log.csv.old`. Switch it off with `LOG_ENABLED = False`.

| Column | Meaning |
|---|---|
| `ab` | start of the period, local time |
| `temp` | average chip temperature (°C) |
| `ram_min` / `block` | lowest free RAM / largest free RAM block (kB) |
| `loop_max` / `ruckler` | longest main-loop pass (ms) / passes over 250 ms |
| `texte` | scrolled texts |
| `mqtt_err` / `wlan_weg` | MQTT errors / Wi-Fi connection losses |
| `wlan` | Wi-Fi connected at the end of the hour (1/0) |
| `modus`, `stil` | selected mode and clock style |

An unexpected program error is saved with its traceback in `crash.txt`. If the program had been running for more than 10 minutes, the Pico then restarts by itself (`CRASH_RESTART_S`); otherwise it stops with a dark display to avoid a restart loop. A software restart appears in the log as `Watchdog`, because the RP2040 performs it through the watchdog.

## Files

| File | Purpose |
|---|---|
| `main.py` | main loop: decides what the matrix shows |
| `config.py` | all settings |
| `max7219.py` | display driver, based on `framebuf` |
| `uhr.py` | clock styles and moving dot |
| `wasserfall.py` | digital rain with melting time (mode `Wasserfall`) |
| `ruhebilder.py` | stars, waves and fireflies |
| `laufschrift.py` | scrolling text, proportional, with additional characters |
| `helligkeit.py` | brightness by time and sun |
| `sun.py` | sunrise and sunset (NOAA approximation) |
| `mqtt.py` | MQTT reception and Home Assistant discovery |
| `wifi.py`, `wifi_schedule.py` | Wi-Fi state machine, night schedule, NTP and local time |
| `pico_info.py` | uptime, chip temperature, memory, reset cause |
| `hourlog.py` | hourly log and crash file |
| `secrets_example.py` | template for `secrets.py` |
| `lib/umqtt/simple.py` | MQTT client from [micropython-lib](https://github.com/micropython/micropython-lib) (MIT) |

Code comments are in German.

## Related projects

- [Pimoroni-EnviroPlus-Board](https://github.com/tomlahr/Pimoroni-EnviroPlus-Board) – `wifi.py`, `wifi_schedule.py` and `sun.py` come from there
- [BME690_Project](https://github.com/tomlahr/BME690_Project)

## License

MIT, see [LICENSE](LICENSE).
