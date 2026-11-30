# Shelly blinder automation program with extra personal features

This web application is made up of multiple parts. First, it's a personal manager with a weather forecast for your location, a calendar and an alarm function. Second, it's a clever home dashboard where you can easily control the blinds in your house.

It runs on a Raspberry Pi 4 and you use it from any browser on your network. I use an old iPad on the wall as the always-on display.

* **Main menu:** shows the time at your location on an interactive background that follows the time of day. Next to it you get the current temperature with the hourly and daily forecasts, and a short clothing tip.
* **Calendar:** three day cards (today and the next two days) with the weather and your entries. An entry can have a start and end time, a place and a note.
* **Alarms:** set a time, days and a message. The Pi checks them every minute.
* **Blinds:** pick a room, click the window on the photo and a panel opens for that blind. You can raise, lower or stop it, send it to an exact position or give it a schedule. There are also "all up / all down" buttons for the room.
* **Schedules** are stored on the Pi (SQLite), not on the Shelly, so it works the same for every blind.
* **Admin login:** viewing and controlling the blinds is open, but editing alarms and the calendar needs the admin password.

## How it works

```
iPad / browser  <-->  FastAPI backend on the Pi  <-->  mosquitto (MQTT)  <-->  Shelly Plus 2PM
                         |
                         +-- SQLite (alarms, calendar, blind schedules)
                         +-- Open-Meteo (weather, no API key needed)
```

The backend talks to each Shelly with RPC commands over MQTT (`<device id>/rpc`) and listens to the status messages that come back, so the page always shows the real state.

A Shelly can be in one of two modes:

* **Cover mode**: the Shelly knows the blind, we just send `Cover.Open`, `Cover.Close`, `Cover.GoToPosition`. Use this if your blinder works properly.
* **Switch mode**: two separate relays (one up, one down). The program moves the blind by timing the motor and estimates the position from that. A power monitor watches the motor, and if the motor stalls it switches everything off and tries again a few times before giving up. Use this if your blinder stops sometimes the middle of rolling it down or up and it not continously running.

## Project structure

```
.
├── requirements.txt
├── backend/
│   ├── data/clever.db              # created automatically on first start
│   └── app/
│       ├── main.py                 # starts everything
│       ├── config.py               # reads the .env file
│       ├── auth.py                 # admin login
│       ├── routes/                 # the API endpoints
│       │   ├── blinds.py
│       │   └─ events.py
|       |   
│       └── services/               # the actual logic
│           ├── blinder.py          # MQTT + blind control (cover and switch mode)
│           ├── blind_schedule.py   # blind schedules in SQLite
│           ├── scheduler.py        # runs alarms and blind schedules
│           ├── events.py           # calendar
│           ├── cache.py            # small cache so the weather isn't fetched all the time
│           └── db.py               # SQLite
└── frontend/
    ├── index.html
    ├── img/rooms/                  # your room photos go here
    └── shared/
        ├── rooms.js                # rooms, blinds and clickable areas
        ├── blinds.js               # the blinds page
        ├── app.js                  # dashboard, calendar, alarms, login
        └── style.css
```

## How to use it
```bash
# copy the repository into your local machine
git clone https://github.com/BenG11-cybersec/SHELLY-BLINDER-AUTOMATION-AND-PERSONAL-MANAGEMENT-DASHBOARD.git
cd SHELLY-BLINDER-AUTOMATION-AND-PERSONAL-MANAGEMENT-DASHBOARD

# after that you need to set up the venv enviroment
python3 -m venv venv
# on linx/macos
source venv/bin/activate
# on windows
.\venv\Scripts\Activate.ps1

# you will also need to download all the dependencies
pip install -r requirements.txt
```

You need Python 3.10 or newer. The rest of the setup is below, in this order.

### 1. MQTT broker

The Pi needs a broker that the Shellys can reach. I use mosquitto.

```bash
sudo apt install mosquitto mosquitto-clients
```

Create `/etc/mosquitto/conf.d/local.conf`:

```
listener 1883
allow_anonymous true
```

```bash
sudo systemctl restart mosquitto
sudo systemctl status mosquitto     # should say "active (running)"
```

`allow_anonymous true` is fine for a home network, but don't expose this port to the internet.

### 2. Shelly setup

In the Shelly web page (`http://<shelly-ip>`):

1. Go to **Settings > Network > MQTT** and turn it on.
2. Server: `<pi-ip>:1883`.
3. Turn on **RPC over MQTT** (the "MQTT control" option) and **Generic status update over MQTT**.
4. Note the device id, it looks like `shellyplus2pm-1c6920481544`. This is also the MQTT topic prefix, and you will need it in the next steps.

For **switch mode** set the Shelly profile to switch (two separate relays). For **cover mode** use the cover profile.

To check that messages arrive: `mosquitto_sub -t '#' -v` on the Pi should print Shelly messages.

### 3. Configuration

Create a `.env` file in the project root. Use the names that `backend/app/config.py` reads, for me it looks like this:

```
BROKER=localhost
# or BROKER = "<pi-ip>"
PORT="1883"
CLIENT_ID="clever-display"
# the ids of your Shellys
SHELLY1="shellyplus2pm-xxxxxxxxxxxx"
SHELLY2="shellyplus2pm-yyyyyyyyyyyy"
# admin password hash, see below
ADMIN_PASSWORD_HASH=...
```

`BROKER=localhost` works when mosquitto runs on the same Pi. `CLIENT_ID` has to be unique, don't use the same one in two programs.

To make the admin password hash (it asks for the password, nothing is stored in plain text):

```bash
python3 -c "import hashlib, secrets, getpass; s=secrets.token_hex(16); p=getpass.getpass('Password: '); print(s + ':' + hashlib.pbkdf2_hmac('sha256', p.encode(), bytes.fromhex(s), 200_000).hex())"
```

Paste the output after `ADMIN_PASSWORD_HASH=`.

Don't commit the `.env` file.

### 4. Your rooms and blinds

Open `frontend/shared/prooms.js`. Every room has a name, a photo and a list of blinds, and every blind uses the **Shelly device id**, that's how the backend knows which device to talk to.

```js
{ id: 'livingroom', name: 'Living room', image: 'img/rooms/livingroom.png', enabled: true, blinds: [
  { id: 'shellyplus2pm-xxxxxxxxxxxx', name: 'Left window', box: { x: 12, y: 16, w: 26, h: 48 } }
] }
```

Then open `backend/app/services/blinder.py` and make sure the same ids are in `DEVICES`. Devices that are in switch mode also go into `SWITCH_MODE`.

**Room photos:** put them in `frontend/img/rooms/`, best is 16:9 (for example 1600x900) as a normal PNG or JPG. IPhone photos are often HEIC, which browsers can't show even if you rename the file, so convert them first. If a photo is missing, a placeholder drawing is shown so the page still works.

**Clickable areas:** the `box` is the window's place on the photo in percent. You don't have to guess it. Open the page with `?edit` at the end (`http://<pi-ip>:8000/?edit#blinds`), open the room, drag a rectangle over each window and copy the line that appears at the bottom of the photo into `rooms.js`.

**Switch mode calibration** (top of the switch mode part in `blinder.py`):

* `CH_UP` / `CH_DOWN`: which relay moves the blind up or down. If it moves the wrong way, swap them.
* `FULL_OPEN_TIME` / `FULL_CLOSE_TIME`: how many seconds the motor needs for the full way. Measure it with a stopwatch, the positions in percent are calculated from this.
* `MOTOR_RUNNING_THRESHOLD`, `STALL_CONFIRM_COUNT`, `MAX_STALL_RESTARTS`: the stall detection. Watch the `[POWER]` lines in the terminal during a normal move to see how many watts your motor draws.

### 5. Weather location

The weather comes from Open-Meteo, which needs no account. Set your latitude and longitude in the weather part of the backend. It is cached for a few minutes, so it doesn't call the API on every page load.

### 6. Run it

```bash
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Then open `http://<pi-ip>:8000` on your iPad, phone or computer. On the iPad you can use "Add to Home Screen" to get a full screen app.

While developing you can add `--reload --reload-dir app`, but don't use it for the always-on setup, it uses CPU. And don't use `--workers`, the scheduler and the MQTT client must only run once.

**Try it without any hardware:** open `http://<pi-ip>:8000/?demo#blinds`. The buttons then move simulated blinds.

### 7. Start on boot (optional)

Create `/etc/systemd/system/clever-display.service`:

```
[Unit]
Description=Clever Display
After=network-online.target mosquitto.service

[Service]
User=<your user>
WorkingDirectory=/path/to/repo/backend
ExecStart=/path/to/repo/venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-access-log
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable --now clever-display
journalctl -u clever-display -f       # live log
```

### 8. Remote access (optional)

I use [Tailscale](https://tailscale.com) so I can reach it from outside without opening any port on the router. Run uvicorn with `--host 127.0.0.1` and then:

```bash
sudo tailscale serve --bg 8000
```

Never use Tailscale Funnel for this, that would make it public. Blind control doesn't need a login, so keep it inside your own network or tailnet.

## API

| Endpoint | What it does |
|---|---|
| `GET /api/dashboard` | weather and the data for the main page |
| `GET /api/events` | calendar entries (adding and deleting needs admin) |
| `GET /api/alarms` | alarms (adding and deleting needs admin) |
| `POST /api/auth/login`, `/logout`, `GET /api/auth/me` | admin login |
| `GET /api/blinds/status` | state of every blind: position, state, online |
| `POST /api/blinds/<id>/cover` | `{"action": "open" \| "close" \| "stop"}` or `{"position": 0-100}` |
| `GET/POST /api/blinds/<id>/schedule` | list or add a schedule (`time`, `action`, `days`, optional `position`) |
| `PATCH/DELETE /api/blinds/<id>/schedule/<sid>` | enable/disable or delete a schedule |

`days` is a list like `1,2,3,4,5` where 1 is Monday and 7 is Sunday. Schedule times use the Pi's local time, so check the timezone with `timedatectl`. If the Pi was off for a few minutes at the scheduled time, it still runs it once it is back (up to 5 minutes late).

Open `http://<pi-ip>:8000/docs` for the interactive API docs.

## Troubleshooting

* **The blind doesn't move:** watch the terminal, every command prints a `[SEND]` line with `connected = True`. If you see `[RPC ERROR]`, the device is probably in the other mode than you set. `mosquitto_sub -t '#' -v` shows what the Shelly actually receives.
* **Images don't show:** check the file name and that it is a real PNG/JPG (see HEIC above). The browser may also keep an old copy of the scripts, so do a hard refresh (`Ctrl+Shift+R`).
* **High CPU on the Pi:** run it without `--reload` and check that only one instance is running.
* **Blind position is a bit off in switch mode:** the position is an estimate from time. Moving the blind fully up or down once fixes it.

## Known limitations / ideas

* The alarm only logs for now, the speaking alarm (text to speech with the weather and your to-dos) is the next thing I want to build.
* In switch mode the position is an estimate, so it can drift a bit if you also use a wall switch.
* There is only one admin account.

---
Made by BenG
