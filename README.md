# Overhead

A split-flap style flight board for a Raspberry Pi Zero 2 W and a 14″ 1920 × 1200 screen.
It shows the plane overhead, where it's going, the weather at the airport and the other planes in range,
in landscape, and switches to Clock mode when the sky is empty and to Night mode overnight.

## Try it on a Mac

```bash
cd overhead
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
./fonts/get-fonts.sh
python -m overhead --preview --demo     # made-up planes
python -m overhead --preview            # live planes
```

In the preview window: **c** = regular screen / Clock mode, **q** = quit.
`python -m overhead --screenshots screenshots` saves a picture of every screen.

## Install on the Pi

```bash
git clone https://github.com/YOUR-NAME/overhead.git
cd overhead
./scripts/install.sh
sudo reboot
```

## Remote (a phone camera clicker such as "AB Shutter3", or an 8BitDo Micro in keyboard mode)

- **Press** any button: switch between the regular screen and Clock mode (returns to automatic after an hour)
- Pair it once on the Pi: `bluetoothctl`, then `scan on`, wait for its name, `pair XX:XX…`, `trust XX:XX…`, `connect XX:XX…`, `exit`

## Helpful commands (on the Pi)

| What | Command |
|---|---|
| Save another Wi-Fi network | `./scripts/add-wifi.sh "Name" "password"` |
| Update to the latest version | `./scripts/update.sh` |
| Screen resolution | `./scripts/set-resolution.sh 1200` (or `1080`, `auto`) |
| Remote access (Tailscale) | `./scripts/install-tailscale.sh` |
| See what the board is doing | `journalctl -u overhead -f` |
| Restart the board | `sudo systemctl restart overhead` |
| Aircraft types with no 10-tile name yet | `python3 -m overhead.unknown` |
| (Types the feed leaves out are looked up once on adsbdb and remembered in ~/.overhead/types.json) | |

## Settings

`settings.toml` (created on install from `settings.example.toml`): location, radius, weather station,
night hours, clock timing, emergency squawks and medevac callsigns.

## How it behaves

- Closest plane within 15 nm is "Now overhead"; it stays at least 20 s unless another is clearly closer.
  Emergencies (squawk 7700/7600) take over immediately.
- The table refreshes once a minute; altitude is rounded to 100 ft.
- Destinations: filed route → FlightAware (optional, capped) → local airport for small planes → Ottawa/Gatineau for airliners descending to land → direction (Eastbound…).
- No planes: Clear skies with today's highlights; after 15 minutes, Clock mode (date, time, planes so far, top destination, top aircraft).
- 23:00–06:00: Night mode (dimmed clock, date and temperature), but military or emergency traffic wakes the board.
- If the feed is late the "Updated" time turns yellow; after 10 minutes it says "Feed offline" in red.
- If no saved Wi-Fi is found for 2 minutes, a hotspot **Overhead-Setup** (password `overhead`) starts;
  join it and open http://10.42.0.1 to enter the Wi-Fi details. The Night mode screen shows these instructions.

## Data

Aircraft: [adsb.lol](https://adsb.lol) (backup: [adsb.fi](https://adsb.fi)) · Routes: [adsbdb](https://www.adsbdb.com) ·
Weather: [aviationweather.gov](https://aviationweather.gov) METAR. All free, no keys.
