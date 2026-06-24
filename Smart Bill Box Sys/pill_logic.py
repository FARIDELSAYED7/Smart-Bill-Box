"""pill_logic.py - Logic for Smart Pill Box"""
import json
import smtplib
import serial
import time
import threading
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# --- State ---
current_schedule = {}
email_config = {"sender": "", "password": "", "receiver": ""}
log_history = []
dose_history = []
alarm_fired = {}
missed_notified = set()
refill_notified = set()

# --- ESP32 ---
ESP_PORT = '/dev/tty.usbserial-0001'
BAUD_RATE = 115200
esp_serial = None

def connect_esp(log_callback=None):
    global esp_serial
    try:
        if esp_serial and esp_serial.is_open:
            if log_callback: log_callback("ESP32 already connected.")
            return True
        esp_serial = serial.Serial(ESP_PORT, BAUD_RATE, timeout=1)
        time.sleep(2)
        if log_callback: log_callback("✅ ESP32 connected successfully!")
        return True
    except Exception as e:
        if log_callback: log_callback(f"❌ Connection Failed: {e}")
        return False

def send_esp_command(cmd: str, log_callback=None):
    global esp_serial
    if esp_serial and esp_serial.is_open:
        try:
            esp_serial.write((cmd + "\n").encode())
            if log_callback: log_callback(f"📡 Sent to ESP: {cmd}")
        except Exception as e:
            if log_callback: log_callback(f"⚠️ Error sending command: {e}")
    else:
        if log_callback: log_callback("🔌 ESP32 is not connected!")

def trigger_buzzer_pattern(log_callback=None):
    def run():
        if log_callback: log_callback("🚨 Starting Buzzer Pattern")
        send_esp_command("ON", log_callback)
        time.sleep(10)
        send_esp_command("OFF", log_callback)
        time.sleep(1)
        send_esp_command("ON", log_callback)
        time.sleep(10)
        send_esp_command("OFF", log_callback)
        if log_callback: log_callback("🔇 Buzzer Pattern Finished")
    threading.Thread(target=run, daemon=True).start()

# --- Helpers ---
def email_is_configured() -> bool:
    return bool(email_config.get("sender") and email_config.get("password") and email_config.get("receiver"))

def _now_ts(now: datetime | None = None) -> str:
    return (now or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")

def _parse_times(times_str: str) -> list[str]:
    return [p.strip() for p in str(times_str or "").split(",") if p.strip()]

def _record_event(event_type: str, slot_key: str, scheduled_time: str = "", now: datetime | None = None):
    med = current_schedule.get(slot_key, {})
    dose_history.append({
        "ts": _now_ts(now),
        "type": event_type,
        "slot": slot_key,
        "name": med.get("name", "Medicine"),
        "time": scheduled_time or med.get("time", "--:--"),
    })

def get_basic_analytics() -> dict:
    taken = sum(1 for e in dose_history if e.get("type") == "taken")
    missed = sum(1 for e in dose_history if e.get("type") == "missed")
    total = taken + missed
    return {"taken": taken, "missed": missed, "total": total, "adherence_percent": round((taken / total) * 100, 1) if total else 0.0}

def get_progress_ratio(slot_key: str) -> float:
    med = current_schedule.get(slot_key, {})
    try:
        count = int(med.get("pills_count", "0"))
        max_pills = int(med.get("max_pills", "0"))
        return (count / max_pills) if max_pills > 0 else 0.0
    except: return 0.0

def is_time_due_for_slot(slot_key: str, current_time_hhmm: str) -> bool:
    med = current_schedule.get(slot_key, {})
    return current_time_hhmm in (med.get("times") or [med.get("time")])

def process_time_tick(now: datetime, log_textbox=None, grace_minutes: int = 5) -> None:
    current_time = now.strftime("%H:%M")
    if now.second == 0:
        for slot_key, med in current_schedule.items():
            if is_time_due_for_slot(slot_key, current_time):
                mark_alarm_fired(slot_key, scheduled_time=current_time, now=now)
                log_activity(f"⏰ ALARM: Time for {med.get('name', 'Medicine')}! ({current_time})", log_textbox)
    if now.second == 5:
        check_missed_doses(now=now, log_textbox=log_textbox, grace_minutes=grace_minutes)

def take_from_slot_id(slot_id: int, log_textbox=None) -> tuple[bool, str]:
    slot_key = f"slot_{slot_id}"
    return take_dose(slot_key, log_textbox), slot_key

def take_physical_button(now: datetime, log_textbox=None) -> list[str]:
    now_str = now.strftime("%H:%M")
    due_keys = [k for k, m in current_schedule.items() if now_str in (m.get("times") or [m.get("time")])]
    if take_due_doses_for_current_minute(now, log_textbox) == 0:
        log_activity("ℹ️ No active alarm. Use 'Take' on a slot to force.", log_textbox)
        return []
    return due_keys

def simulate_one_missed_dose(now: datetime | None = None, log_textbox=None) -> int:
    if not email_is_configured():
        log_activity("⚠️ Simulate Missed is disabled until Email Settings are saved.", log_textbox)
        return 0
    if not current_schedule:
        log_activity("⚠️ Save any slot first, then try Simulate Missed.", log_textbox)
        return 0
    now = (now or datetime.now()).replace(microsecond=0)
    slot_key = next(iter(current_schedule))
    med = current_schedule[slot_key]
    scheduled = (med.get("times") or [med.get("time", "--:--")])[0]
    log_activity(f"⚠️ Simulating missed dose for {med.get('name','Medicine')} ({scheduled})", log_textbox)
    mark_alarm_fired(slot_key, scheduled_time=scheduled, now=now - timedelta(minutes=6))
    return check_missed_doses(now=now, log_textbox=log_textbox, grace_minutes=5)

def log_activity(message: str, log_textbox=None):
    timestamp = datetime.now().strftime("[%H:%M:%S]")
    log_history.insert(0, f"{timestamp} {message}\n")
    if log_textbox:
        log_textbox.configure(state="normal")
        log_textbox.delete("1.0", "end")
        log_textbox.insert("end", "".join(log_history))
        log_textbox.configure(state="disabled")

def send_email_notification(subject: str, body: str, log_textbox=None):
    if not email_is_configured():
        log_activity("📧 Email not configured. (This is OK)", log_textbox)
        return False
    msg = MIMEMultipart()
    msg["From"] = email_config["sender"]
    msg["To"] = email_config["receiver"]
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))
    try:
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(email_config["sender"], email_config["password"])
        server.send_message(msg)
        server.quit()
        log_activity(f"Email sent: {subject}", log_textbox)
        return True
    except Exception as e:
        log_activity(f"Email failed: {e}", log_textbox)
        return False

def add_schedule_slot(slot_id: int, time_str: str, pills_str: str, med_name: str, log_textbox=None):
    times = _parse_times(time_str or "--:--") or [time_str]
    try: pills_int = max(0, int(pills_str))
    except: pills_int = 0
    slot_key = f"slot_{slot_id}"
    current_schedule[slot_key] = {
        "time": times[0], "times": times, "name": med_name or "Medicine",
        "pills_count": str(pills_int), "max_pills": str(pills_int), "refill_threshold": "3"
    }
    _record_event("save", slot_key, scheduled_time=times[0])
    log_activity(f"Saved: {med_name} at {', '.join(times)}", log_textbox)
    return True

def export_data(filepath: str = "med_data.json", log_textbox=None):
    data = {"schedule": current_schedule, "history": dose_history, "analytics": get_basic_analytics(), "updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    with open(filepath, "w", encoding="utf-8") as f: json.dump(data, f, indent=4)
    log_activity("Data saved to JSON", log_textbox)
    return True

def _get_med_details(slot_key: str, scheduled_time: str | None = None) -> str:
    med = current_schedule.get(slot_key, {})
    return f"Medicine: {med.get('name', 'Medicine')}\nTime: {scheduled_time or med.get('time', '--:--')}\nPills left: {med.get('pills_count', '0')}\nSlot: {slot_key}"

def mark_alarm_fired(slot_key: str, scheduled_time: str, now: datetime | None = None):
    now = now or datetime.now()
    alarm_fired[slot_key] = {"scheduled": scheduled_time, "fired_at": now}
    _record_event("alarm", slot_key, scheduled_time=scheduled_time, now=now)

def check_missed_doses(now: datetime | None = None, log_textbox=None, grace_minutes: int = 5) -> int:
    now = now or datetime.now()
    missed = 0
    for slot_key, info in list(alarm_fired.items()):
        scheduled = info.get("scheduled", "")
        fired_at = info.get("fired_at", now)
        dose_id = f"{slot_key}|{scheduled}|{fired_at.strftime('%Y-%m-%d %H:%M')}"
        if dose_id in missed_notified: continue
        if now - fired_at >= timedelta(minutes=grace_minutes):
            missed_notified.add(dose_id)
            missed += 1
            _record_event("missed", slot_key, scheduled_time=scheduled, now=now)
            details = _get_med_details(slot_key, scheduled_time=scheduled)
            log_activity(f"⚠️ MISSED DOSE: {details.replace(chr(10), ' | ')}", log_textbox)
            send_email_notification(f"Missed Dose: {current_schedule.get(slot_key, {}).get('name', 'Medicine')}", f"Missed dose detected.\n\n{details}", log_textbox)
    return missed

def take_dose(slot_key: str, log_textbox=None, scheduled_time: str | None = None):
    med = current_schedule.get(slot_key)
    if not med: return False
    try: count = int(med.get("pills_count", "0"))
    except: count = 0
    if count <= 0:
        log_activity(f"No pills left for {med.get('name', 'Medicine')}", log_textbox)
        return False
    count -= 1
    med["pills_count"] = str(count)
    used_time = scheduled_time or med.get("time", "--:--")
    _record_event("taken", slot_key, scheduled_time=used_time)
    log_activity(f"Taken: {med.get('name', 'Medicine')} at {used_time} ({count} left)", log_textbox)
    if slot_key in alarm_fired: alarm_fired.pop(slot_key, None)
    
    try: threshold = int(med.get("refill_threshold", "3"))
    except: threshold = 3
    if 0 < count <= threshold and slot_key not in refill_notified:
        refill_notified.add(slot_key)
        send_email_notification(f"Refill Soon: {med.get('name', 'Medicine')}", f"Low pills reminder.\n\n{_get_med_details(slot_key, used_time)}", log_textbox)
    if count == 0:
        send_email_notification(f"Medicine Finished: {med.get('name', 'Medicine')}", f"The medicine ran out.\n\n{_get_med_details(slot_key, used_time)}", log_textbox)
    return True

def take_due_doses_for_current_minute(now: datetime, log_textbox=None):
    now_str = now.strftime("%H:%M")
    taken = 0
    for slot_key, item in current_schedule.items():
        if now_str in (item.get("times") or [item.get("time")]) and take_dose(slot_key, log_textbox, scheduled_time=now_str):
            taken += 1
    return taken
