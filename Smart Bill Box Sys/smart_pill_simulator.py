"""smart_pill_simulator.py - UI for Smart Pill Box"""
from __future__ import annotations
from datetime import datetime
import customtkinter as ctk
import pill_logic as logic

# --- Main Window ---
app = ctk.CTk()
app.geometry("1200x800")
app.title("Smart Pill Box")
ctk.set_appearance_mode("system")
ctk.set_default_color_theme("dark-blue")

card_widgets = {}

# --- Colors ---
COLORS = {
    "accent": ("#3B8ED0", "#3B8ED0"),
    "card_bg": ("#FFFFFF", "#2B2B2B"),
    "success": ("#2CC985", "#2CC985"),
    "danger": ("#E04F5F", "#E04F5F"),
    "text": ("#333333", "#E0E0E0"),
}

# --- Settings Popup ---
def open_settings_popup_window(app, colors, email_config, log_activity):
    window = ctk.CTkToplevel(app)
    window.geometry("500x420")
    window.title("Email Settings")
    window.attributes("-topmost", True)

    ctk.CTkLabel(window, text="📧 Email Settings", font=("Roboto", 24, "bold")).pack(pady=20)
    frame = ctk.CTkFrame(window, fg_color=colors["card_bg"])
    frame.pack(fill="x", padx=20, pady=10)

    ctk.CTkLabel(frame, text="Gmail SMTP", font=("Roboto", 16, "bold"), text_color=colors["accent"]).pack(pady=12)
    
    entries = {}
    for key, ph in [("sender", "Sender Email"), ("password", "App Password"), ("receiver", "Receiver Email")]:
        e = ctk.CTkEntry(frame, placeholder_text=ph, height=40, show="*" if key == "password" else "")
        e.pack(fill="x", padx=20, pady=5)
        e.insert(0, email_config.get(key, ""))
        entries[key] = e

    def save():
        for k, e in entries.items(): email_config[k] = e.get()
        log_activity("Email settings saved")
        window.destroy()

    ctk.CTkButton(window, text="Save", font=("Roboto", 16, "bold"), height=50, fg_color=colors["success"], command=save).pack(fill="x", padx=20, pady=20)

# --- Card UI ---
def create_med_card_ui(parent, colors, slot_id, row, col, on_save, on_take, card_widgets):
    card = ctk.CTkFrame(parent, fg_color=colors["card_bg"], corner_radius=15)
    card.grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
    
    ctk.CTkLabel(card, text=f"Slot {slot_id}", font=("Roboto", 14, "bold"), text_color=colors["text"]).pack(pady=(10, 5))
    name_entry = ctk.CTkEntry(card, placeholder_text="Medicine Name", height=35, font=("Arial", 14))
    name_entry.pack(fill="x", padx=15, pady=5)

    row_inputs = ctk.CTkFrame(card, fg_color="transparent")
    row_inputs.pack(fill="x", padx=15, pady=5)
    
    time_entry = ctk.CTkEntry(row_inputs, placeholder_text="08:00", width=80, height=35, font=("Arial", 14))
    time_entry.pack(side="left", padx=(0, 5), expand=True, fill="x")
    
    qty_entry = ctk.CTkEntry(row_inputs, placeholder_text="Qty", width=60, height=35, font=("Arial", 14))
    qty_entry.pack(side="left", padx=(5, 0))

    progress = ctk.CTkProgressBar(card, height=8, progress_color=colors["success"])
    progress.pack(fill="x", padx=15, pady=(10, 5))
    progress.set(0)
    card_widgets[slot_id] = {"progress": progress}

    btn_row = ctk.CTkFrame(card, fg_color="transparent")
    btn_row.pack(fill="x", padx=15, pady=15)
    
    ctk.CTkButton(btn_row, text="Save", height=35, fg_color=colors["accent"], width=80, 
                  command=lambda: on_save(slot_id, time_entry, qty_entry, name_entry)).pack(side="left", expand=True, fill="x", padx=(0, 5))
    ctk.CTkButton(btn_row, text="Take", height=35, fg_color=colors["success"], width=80, 
                  command=lambda: on_take(slot_id)).pack(side="left", expand=True, fill="x", padx=(5, 0))

# --- Layout ---
app.grid_columnconfigure(1, weight=1)
app.grid_rowconfigure(0, weight=1)

sidebar = ctk.CTkFrame(app, width=250, corner_radius=0)
sidebar.grid(row=0, column=0, sticky="nsew")
sidebar.grid_rowconfigure(10, weight=1)

ctk.CTkLabel(sidebar, text="💊 Smart Pill", font=("Roboto", 24, "bold")).pack(pady=(40, 10))
ctk.CTkLabel(sidebar, text="Control Center", font=("Roboto", 14), text_color="gray").pack(pady=(0, 40))

def create_sidebar_btn(text, cmd, color=COLORS["accent"]):
    fg = color if isinstance(color, (str, tuple)) else COLORS["accent"]
    ctk.CTkButton(sidebar, text=text, command=cmd, height=50, corner_radius=10, fg_color=fg, 
                  text_color="#FFFFFF", font=("Roboto", 14, "bold"), anchor="w").pack(fill="x", padx=20, pady=5)

main_area = ctk.CTkFrame(app, fg_color="transparent")
main_area.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)

# --- Header ---
header = ctk.CTkFrame(main_area, fg_color="transparent")
header.pack(fill="x", pady=(10, 20))
ctk.CTkLabel(header, text="Medication Schedule", font=("Roboto", 28, "bold")).pack(side="left")

clock_frame = ctk.CTkFrame(header, fg_color=COLORS["card_bg"], border_width=2, border_color=COLORS["accent"], corner_radius=15)
clock_frame.pack(side="right")
lbl_clock = ctk.CTkLabel(clock_frame, text="--:--:--", font=("Consolas", 22, "bold"), text_color=COLORS["accent"])
lbl_clock.pack(padx=20, pady=5)

cards_frame = ctk.CTkFrame(main_area, fg_color="transparent")
cards_frame.pack(fill="x", pady=10)
cards_frame.grid_columnconfigure((0, 1), weight=1)

ctk.CTkLabel(main_area, text="System Activity Log", font=("Roboto", 18, "bold")).pack(anchor="w", pady=(20, 10))
log_textbox = ctk.CTkTextbox(main_area, font=("Consolas", 12), fg_color="#1A1A1A", text_color="#00FF00")
log_textbox.pack(fill="both", expand=True)
log_textbox.configure(state="disabled")

# --- Logic Wrappers ---
def _log(msg): logic.log_activity(msg, log_textbox)

def _update_progress_ui(slot_id):
    ratio = logic.get_progress_ratio(f"slot_{slot_id}")
    bar = card_widgets[slot_id]["progress"]
    bar.set(ratio)
    bar.configure(progress_color=COLORS["danger"] if ratio < 0.25 else COLORS["success"])

def on_take(slot_id=None):
    app.bell()
    if slot_id:
        if logic.take_from_slot_id(slot_id, log_textbox)[0]: _update_progress_ui(slot_id)
    else:
        for key in logic.take_physical_button(datetime.now(), log_textbox):
            _update_progress_ui(int(key.split("_")[1]))

def on_save(slot_id, t_ent, p_ent, n_ent):
    if logic.add_schedule_slot(slot_id, t_ent.get(), p_ent.get(), n_ent.get(), log_textbox):
        _update_progress_ui(slot_id)

def simulate_missed():
    app.bell()
    if logic.simulate_one_missed_dose(log_textbox=log_textbox):
        _log("✅ Simulation finished.")
    else:
        _log("ℹ️ Nothing simulated.")

def show_analytics():
    stats = logic.get_basic_analytics()
    win = ctk.CTkToplevel(app)
    win.geometry("560x420")
    win.title("Analytics")
    win.attributes("-topmost", True)
    
    ctk.CTkLabel(win, text="📊 Analytics", font=("Roboto", 26, "bold")).pack(pady=(18, 6))
    
    adh = float(stats.get("adherence_percent", 0.0))
    bar_box = ctk.CTkFrame(win, fg_color=COLORS["card_bg"], corner_radius=16)
    bar_box.pack(fill="x", padx=18, pady=10)
    
    row = ctk.CTkFrame(bar_box, fg_color="transparent")
    row.pack(fill="x", padx=14, pady=10)
    ctk.CTkLabel(row, text="Adherence", font=("Roboto", 14, "bold"), text_color="gray").pack(side="left")
    ctk.CTkLabel(row, text=f"{adh}%", font=("Roboto", 18, "bold"), text_color=COLORS["accent"]).pack(side="right")
    
    prog = ctk.CTkProgressBar(bar_box, height=12, progress_color=COLORS["accent"])
    prog.pack(fill="x", padx=14, pady=(0, 14))
    prog.set(max(0.0, min(1.0, adh / 100.0)))

    cards = ctk.CTkFrame(win, fg_color="transparent")
    cards.pack(fill="both", expand=True, padx=18)
    cards.grid_columnconfigure((0, 1), weight=1)
    
    def stat(t, v, c, r, cl):
        b = ctk.CTkFrame(cards, corner_radius=14, fg_color=COLORS["card_bg"])
        b.grid(row=r, column=cl, padx=8, pady=8, sticky="nsew")
        ctk.CTkLabel(b, text=t, font=("Roboto", 13, "bold"), text_color="gray").pack(anchor="w", padx=14, pady=12)
        ctk.CTkLabel(b, text=v, font=("Roboto", 28, "bold"), text_color=c).pack(anchor="w", padx=14)

    stat("✅ Taken", str(stats["taken"]), COLORS["success"][0], 0, 0)
    stat("⚠️ Missed", str(stats["missed"]), COLORS["danger"][0], 0, 1)
    stat("📦 Total", str(stats["total"]), COLORS["accent"][0], 1, 0)
    ctk.CTkButton(win, text="Close", command=win.destroy).pack(pady=16, padx=18, fill="x")

def toggle_theme():
    m = "Light" if ctk.get_appearance_mode() == "Dark" else "Dark"
    ctk.set_appearance_mode(m)
    _log(f"🎨 Theme: {m}")

def on_alarm():
    app.bell()
    _log("🚨 ALARM ACTIVE: Buzzer Pattern Start")
    logic.trigger_buzzer_pattern(lambda m: _log(m))

def update_clock():
    now = datetime.now()
    lbl_clock.configure(text=now.strftime("%H:%M:%S"))
    logic.process_time_tick(now, log_textbox=log_textbox, grace_minutes=5)
    if now.second == 0:
        if any(logic.is_time_due_for_slot(k, now.strftime("%H:%M")) for k in logic.current_schedule):
            on_alarm()
    app.after(1000, update_clock)

# --- Initialization ---
for i, (r, c) in enumerate([(0,0), (0,1), (1,0), (1,1)], 1):
    create_med_card_ui(cards_frame, COLORS, i, r, c, on_save, on_take, card_widgets)

# --- Sidebar Buttons ---
create_sidebar_btn("⚙️  Settings", lambda: open_settings_popup_window(app, COLORS, logic.email_config, _log))
create_sidebar_btn("📊  Analytics", show_analytics)
create_sidebar_btn("🌗  Toggle Theme", toggle_theme)
create_sidebar_btn("🔌  Connect Device", lambda: logic.connect_esp(_log))
create_sidebar_btn("📤  Sync Data", lambda: logic.export_data("med_data.json", log_textbox))
create_sidebar_btn("🚨  Test Buzzer ON", lambda: logic.send_esp_command("ON", _log))
create_sidebar_btn("🔇  Buzzer OFF", lambda: logic.send_esp_command("OFF", _log), COLORS["danger"])
create_sidebar_btn("✅  Take Dose", on_take, COLORS["success"])
create_sidebar_btn("⚠️  Simulate Missed", simulate_missed)

update_clock()
_log("System Ready.")
app.mainloop()
