import json
import os
import threading
import time

import paho.mqtt.client as mqtt

from app.config import broker, port, BTERASZ, BASZTAL, client_id

# ===============================================================
# CONFIGURATION
# ===============================================================
BROKER = broker
PORT = port
CLIENT_ID = client_id

# Device IDs (same as in the frontend rooms.js).
DEVICES = [BTERASZ, BASZTAL]

# These Shellys are in SWITCH mode (two separate relays, no "cover" component),
# so Cover.* RPCs do not work on them: we move them using timers.
# The rest of the devices are in COVER mode.
SWITCH_MODE = {BASZTAL}

# Topic for RPC responses: <src>/rpc, where src = CLIENT_ID (see send_rpc)
RESPONSE_TOPIC = CLIENT_ID + "/rpc"

# Last known state per device. Written by on_message (MQTT thread),
# read by FastAPI threads, so all access happens under _lock.
states = {d: {"position": None, "state": None, "online": None} for d in DEVICES}
_power = {d: {0: 0.0, 1: 0.0} for d in SWITCH_MODE}
_lock = threading.Lock()
_power_lock = threading.Lock()
_connected = threading.Event()

_id_lock = threading.Lock()
_request_id = 0


def get_next_id():
    """Every RPC gets a unique id so the response can be matched."""
    global _request_id
    with _id_lock:
        _request_id += 1
        return _request_id


# ===============================================================
# STATE UPDATES
# ===============================================================
def _update_power(device_id, channel, watts):
   """Updates the state of switches in switch mode after the latest query
   """
   with _power_lock:
       _power[device_id][channel] = watts

def _update(device, pos=None, state=None, online=None):
    """Only overwrites fields that were actually present in the message.

    IMPORTANT: _lock is NOT reentrant. If this function is called from a place
    where _lock is already held (with _lock: _update(...)), the MQTT thread
    will deadlock forever, and blind commands won't be sent either. Therefore,
    never wrap _update in "with _lock" on the caller side.
    """
    if device not in states:
        return
    with _lock:
        if pos is not None:
            states[device]["position"] = pos
        if state is not None:
            states[device]["state"] = state
        if online is not None:
            states[device]["online"] = online


# Which relay controls which direction in switch mode. According to your wiring, relay 1 moves UP,
# and relay 0 moves DOWN. If any blind moves in reverse, swap these two numbers here.
CH_UP = 1
CH_DOWN = 0

# Last known output values of the two relays; used to determine which way the blind is moving.
_outputs = {d: {CH_UP: False, CH_DOWN: False} for d in SWITCH_MODE}

# If apower is BELOW this threshold while relay is ON
# the motor is considered stalled (not actually running)
MOTOR_RUNNING_THRESHOLD = 5.0      # Watts - adjust based on your motor
POLL_INTERVAL           = 1.0      # seconds between power polls during movement
STALL_CONFIRM_COUNT     = 15       # how many consecutive low-power readings
                                   # before declaring a stall (avoids false alarms)
HIGH_POWER_THRESHOLD    = 100      # Watts - the threshold of power that the program considers high to the shutters go continously
HIGH_POWER_COUNT        = 16       # how many high power GET do we need to rule out the stalling,
                                   # as empirically if the shutters are going for atleast 5 seconds with high power it wont stall
                                   # and this way we dont have to continue the stalling loop

# The program will try this many time until to restart the process after stalling
MAX_STALL_RESTARTS = 4





def _apply_component(device, key, val):
    """Processes the state of a Shelly component ("cover:0", "switch:0", "switch:1").
    Used identically for /status/ topics, /events/rpc notifications, and RPC responses."""
    if not isinstance(val, dict):
        return
    if key.startswith("cover:"):
        _update(device, val.get("current_pos"), val.get("state"))
    elif key.startswith("switch:") and device in SWITCH_MODE and "output" in val:
        ch = int(key.split(":")[1])
        if "apower" in val:
            _update_power(device, ch, val["apower"])
        with _lock:
            _outputs[device][ch] = bool(val["output"])
            up, down = _outputs[device][CH_UP], _outputs[device][CH_DOWN]
            pos = states[device]["position"]
        if up and not down:
            st = "opening"
        elif down and not up:
            st = "closing"
        elif pos is not None and pos >= 100:
            st = "open"
        elif pos is not None and pos <= 0:
            st = "closed"
        else:
            st = "stopped"
        _update(device, state=st)


def _handle_response(payload):
    """RPC response. The device name is in the response's "src" field (the topic is our CLIENT_ID)."""
    try:
        data = json.loads(payload)
    except ValueError:
        return
    device = data.get("src")
    if "error" in data:
        print("[RPC ERROR]", device, data["error"])
        return
    result = data.get("result")
    if device in states and isinstance(result, dict):
        if "current_pos" in result or "state" in result:                    # Cover.GetStatus
            _apply_component(device, "cover:0", result)
        elif "output" in result and "id" in result:                         # Switch.GetStatus
            _apply_component(device, "switch:" + str(result["id"]), result)


# ===============================================================
# MQTT CALLBACKS (called by paho from a separate thread)
# ===============================================================
def on_connect(client, userdata, flags, rc):
    print(f"[MQTT] CONNECT pid={os.getpid()} rc={rc}")
    if rc != 0:
        print("[MQTT] Connection failed, code:", rc)
        _connected.clear()
        return
    # Subscriptions are placed here so they are restored after reconnecting.
    for d in DEVICES:
        client.subscribe(d + "/online")        # "true" / "false"
        client.subscribe(d + "/status/#")      # cover:0, switch:0, switch:1 (Generic status update over MQTT)
        client.subscribe(d + "/events/rpc")    # NotifyStatus notifications
    client.subscribe(RESPONSE_TOPIC)           # responses to our RPCs
    print("[MQTT] Subscribed")
    _connected.set()
    blind_get_all_status()


def on_disconnect(client, userdata, rc):
    _connected.clear()
    print("[MQTT] Disconnected rc=", rc)


def on_message(client, userdata, msg):
    # Any exception here would kill paho's network thread, so it's wrapped in a safety net.
    try:
        topic = msg.topic
        payload = msg.payload.decode("utf-8", errors="replace")

        if topic == RESPONSE_TOPIC:
            _handle_response(payload)
            return

        device = topic.split("/")[0]
        if device not in states:
            return

        if topic.endswith("/online"):
            _update(device, online=payload.strip().lower())
            return

        try:
            data = json.loads(payload)
        except ValueError:
            return

        if "/status/" in topic:
            _apply_component(device, topic.split("/status/", 1)[1], data)
        elif topic.endswith("/events/rpc"):
            for key, val in (data.get("params") or {}).items():
                _apply_component(device, key, val)
    except Exception as e:
        print("[on_message ERROR]", repr(e), "topic=", msg.topic)


client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id=CLIENT_ID)
client.on_connect = on_connect
client.on_disconnect = on_disconnect
client.on_message = on_message


def get_latest_state(device_id):
    with _lock:
        return dict(states[device_id])


def get_all_states():
    """Returned by GET /api/blinds/status: { device_id: {position, state, online} }"""
    with _lock:
        return {d: dict(s) for d, s in states.items()}

def get_power(device_id, channel):
    with _power_lock:
        return _power[device_id][channel]

# ===============================================================
# RPC SENDER FUNCTION - all commands go through here
# ===============================================================
def send_rpc(device_id, method, params=None):
    """Shelly Gen2 RPC command over MQTT. Topic: <device_id>/rpc, response arrives on RESPONSE_TOPIC."""
    payload = {
        "id": get_next_id(),
        "src": CLIENT_ID,
        "method": method,
        "params": params or {},
    }
    info = client.publish(device_id + "/rpc", json.dumps(payload))
    time.sleep(0.3)
    print("[SEND]", device_id, method, params, "| rc =", info.rc, "| connected =", client.is_connected())


# ===============================================================
# SWITCH MODE: timed movement (separate state per device)
# ===============================================================
# Times measured with a stopwatch: how long the motor needs to run for a full travel.
FULL_OPEN_TIME = 50.0     # sec, fully closed -> fully open
FULL_CLOSE_TIME = 135.0   # sec, fully open -> fully closed

_mover_lock = threading.Lock()
_movers = {d: {"stop": threading.Event(), "thread": None} for d in SWITCH_MODE}

_stall_count = {d: 0 for d in SWITCH_MODE}

def power_monitor(device_id, channel, stop_event, on_stall, can_stop):
    low = 0
    high = 0
    while True:
        send_rpc(device_id, "Switch.GetStatus", {"id": channel})
        if stop_event.wait(POLL_INTERVAL):      # interruptible sleep: wakes up immediately at the end of movement
            break
        watts = get_power(device_id, channel)
        print(f"[POWER] {device_id} ch{channel}: {watts:.1f}W")
        if watts < MOTOR_RUNNING_THRESHOLD:
            low += 1
            if low >= STALL_CONFIRM_COUNT:
                on_stall(stop_event)
                break
        elif watts >= HIGH_POWER_THRESHOLD:
            high += 1
            if high >= HIGH_POWER_COUNT:
                can_stop.set()
                break
        else:
            high = 0
            low = 0
def null_stall_count(device_id):
	_stall_count[device_id] = 0

def on_stall( stop_event):
   stop_event.set()

# This function starts the reverse dierction for 2 seconds at stall as this helps more empirically than putting it in merely neutral
def at_stall_reverse(device_id, direction):
   stop_blind(device_id)
   time.sleep(1)
   send_rpc(device_id, "Switch.Set", {"id": direction, "on": True})
   time.sleep(2)

def close_blind_motors_off(device_id):
    """Safety: turn both relays off before turning either one on."""
    send_rpc(device_id, "Switch.Set", {"id": 0, "on": False})
    send_rpc(device_id, "Switch.Set", {"id": 1, "on": False})


def stop_blind(device_id):
    """Immediately turn both relays off."""
    close_blind_motors_off(device_id)


def _run_move(device_id, target, stop, old_thread):
    # The previous movement thread must finish first (turning off relays),
    # otherwise its stop would run AFTER our start.
    if old_thread is not None:
        old_thread.join(timeout=3)
    if stop.is_set():                            # already canceled by the time our turn came
        return

    with _lock:
        start_pos = states[device_id]["position"]
    if start_pos is None:
        # Unknown starting position: for full open/close movement the end-stop is guaranteed anyway.
        if target == 100:
            start_pos = 0
        elif target == 0:
            start_pos = 100
        else:
            print("[WARN] Ismeretlen pozíció, előbb húzd fel vagy le teljesen:", device_id)
            return

    diff = target - start_pos
    if diff == 0:
        _update(device_id, target, "open" if target >= 100 else "closed" if target <= 0 else "stopped")
        return

    up = diff > 0
    duration = abs(diff) / 100.0 * (FULL_OPEN_TIME if up else FULL_CLOSE_TIME)

    close_blind_motors_off(device_id)
    if stop.wait(0.3):                           # dead time before direction change; if a stop was requested meanwhile, don't start anything
        return
    # toggle_after: safety net. If the Pi stops or freezes mid-movement, the Shelly itself
    # turns off the relay (after expected travel time + 5 sec), so the motor can't stay stuck on.
    send_rpc(device_id, "Switch.Set", {"id": CH_UP if up else CH_DOWN, "on": True})
    print(f"[ACTION] {device_id}: {start_pos}% -> {target}% ({duration:.1f} mp)")

    # Start power monitor in parallel
    can_stop = threading.Event()
    monitor_stop = threading.Event()
    monitor_thread = threading.Thread(
        target = power_monitor,
        args=(device_id, CH_UP if up else CH_DOWN, monitor_stop, on_stall, can_stop),
        daemon=True
    )
    monitor_thread.start()

    t0 = time.time()
    while True:
        frac = min(1.0, (time.time() - t0) / duration)
        _update(device_id, int(round(start_pos + diff * frac)))
        if monitor_stop.is_set():
          stop_blind(device_id)
          moved = max(0.0, time.time() - t0 - STALL_CONFIRM_COUNT * POLL_INTERVAL)
          final = int(round(start_pos + diff * min(1.0, moved / duration)))
          if stop.is_set():                           # the user stopped the process, so we dont restart it
             _update(device_id, final, "stopped")
             return
          _update(device_id, final, "stalled")
          if _stall_count[device_id] >= MAX_STALL_RESTARTS:
             _stall_count[device_id] = 0
             print(f"[STALLED] {device_id}: forfeit, {final}%")
             return
          _stall_count[device_id] += 1
          print(f"[STALLED] {device_id}: restart ({_stall_count[device_id]}/{MAX_STALL_RESTARTS}) -> goal {target}%")
          at_stall_reverse(device_id,CH_DOWN if up else CH_UP)
          _move_timed(device_id, target)              # the partly goal stays
          return
        if can_stop.is_set():
            break
        if frac >= 1.0:
            break
        if stop.wait(0.5):                      # True if a stop was requested in the meantime
            frac = min(1.0, (time.time() - t0) / duration)
            break
    monitor_stop.set()
    monitor_thread.join(timeout=3)

    stop_blind(device_id)
    final = int(round(start_pos + diff * frac))
    _update(device_id, final, "open" if final >= 100 else "closed" if final <= 0 else "stopped")
    print(f"[ACTION] {device_id}: kész, {final}%")


def _move_timed(device_id, target):
    with _mover_lock:
        m = _movers[device_id]
        m["stop"].set()                          # interrupt the currently running movement
        stop = threading.Event()
        m["stop"] = stop
        old = m["thread"]
        t = threading.Thread(target=_run_move, args=(device_id, target, stop, old), daemon=True)
        m["thread"] = t
        t.start()                                # inside the lock: the next call can only see an already started thread


def open_blind_timed(device_id):
    _move_timed(device_id, 100)


def close_blind_timed(device_id):
    _move_timed(device_id, 0)


def go_to_position(device_id, target_pos):
    _move_timed(device_id, target_pos)


def stop_with_cancel(device_id):
    """Stops the running timed movement and turns off the relays."""
    with _mover_lock:
        _movers[device_id]["stop"].set()
    stop_blind(device_id)


# ===============================================================
# CALLED BY routes/blinds.py AND scheduler.py
# Same names regardless of device type; type-based routing is handled here.
# ===============================================================
def blind_open(device_id):
    if device_id in SWITCH_MODE:
        null_stall_count(device_id)
        open_blind_timed(device_id)
    else:
        send_rpc(device_id, "Cover.Open", {"id": 0})


def blind_close(device_id):
    if device_id in SWITCH_MODE:
        null_stall_count(device_id)
        close_blind_timed(device_id)
    else:
        send_rpc(device_id, "Cover.Close", {"id": 0})


def blind_stop(device_id):
    if device_id in SWITCH_MODE:
        null_stall_count(device_id)
        stop_with_cancel(device_id)
    else:
        send_rpc(device_id, "Cover.Stop", {"id": 0})


def blind_set_position(device_id, position):
    """position: 0 (fully closed) .. 100 (fully open)"""
    if not isinstance(position, int) or not (0 <= position <= 100):
        print("[ERROR] Position must be an integer between 0 and 100")
        return
    if device_id in SWITCH_MODE:
        null_stall_count(device_id)
        go_to_position(device_id, position)
    else:
        send_rpc(device_id, "Cover.GoToPosition", {"id": 0, "pos": position})


def blind_get_status(device_id):
    """Requests fresh status from the device (the response is handled by on_message)."""
    if device_id in SWITCH_MODE:
        send_rpc(device_id, "Switch.GetStatus", {"id": 0})
        send_rpc(device_id, "Switch.GetStatus", {"id": 1})
    else:
        send_rpc(device_id, "Cover.GetStatus", {"id": 0})


def blind_get_all_status():
    for d in DEVICES:
        blind_get_status(d)


# ===============================================================
# SHELLY'S BUILT-IN SCHEDULER (usable in COVER mode only)
# ===============================================================
# Frontend schedules are run by the Pi's scheduler.py from SQLite, so these aren't needed,
# but if ever required, they run on the device's own clock and survive Pi power-offs.
def schedule_create(device_id, cron_expression, method, params, enabled=True):
    """cron: 6 fields (sec min hour day month day_of_week), e.g. "0 30 7 * * 1-5"."""
    send_rpc(device_id, "Schedule.Create", {
        "enable": enabled,
        "timespec": cron_expression,
        "calls": [{"method": method, "params": params}],
    })


def schedule_list(device_id):
    send_rpc(device_id, "Schedule.List", {})


def schedule_delete(device_id, schedule_id):
    send_rpc(device_id, "Schedule.Delete", {"id": schedule_id})


def schedule_delete_all(device_id):
    send_rpc(device_id, "Schedule.DeleteAll", {})


def schedule_enable(device_id, schedule_id, enabled=True):
    send_rpc(device_id, "Schedule.Update", {"id": schedule_id, "enable": enabled})


def schedule_open_at(device_id, hour, minute, days="*"):
    schedule_create(device_id, f"0 {minute} {hour} * * {days}", "Cover.Open", {"id": 0})


def schedule_close_at(device_id, hour, minute, days="*"):
    schedule_create(device_id, f"0 {minute} {hour} * * {days}", "Cover.Close", {"id": 0})


def schedule_position_at(device_id, hour, minute, position, days="*"):
    schedule_create(device_id, f"0 {minute} {hour} * * {days}", "Cover.GoToPosition", {"id": 0, "pos": position})


# ===============================================================
# STARTUP / SHUTDOWN (called by main.py's startup/shutdown events)
# ===============================================================
def start():
    # connect_async: if the broker is currently unavailable, it won't raise an exception at startup,
    # and the loop_start thread will reconnect automatically.
    client.connect_async(BROKER, PORT, keepalive=60)
    client.loop_start()
    _connected.wait(timeout=5)


def stop():
    client.loop_stop()
    client.disconnect()


if __name__ == "__main__":
    start()
    blind_get_all_status()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        stop()
