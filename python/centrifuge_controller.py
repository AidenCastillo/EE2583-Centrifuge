# Copyright (c) 2026 Aiden Castillo, Quinton Casburn, Fielding Zogg, Ab Agboola. All Rights Reserved.
# Created for EE 2583 - Paul Morton - University of Texas at San Antonio.
# Unauthorized copying or submission of this file, via any medium, is strictly prohibited.
import serial
import serial.tools.list_ports
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from matplotlib.widgets import Slider, Button, TextBox
import threading
import time

UART_PORT = 'COM7'  # Update to your serial port connection parameter
UART_BAUD = 9600

try:
    ser = serial.Serial(UART_PORT, UART_BAUD, timeout=0.01)
    print(f"Connected to {UART_PORT} at {UART_BAUD} baud.")
except Exception as e:
    print(f"Error opening serial port: {e}")
    ser = None

INIT_TARGET_RPM = 1000.0
INIT_KP = 0.025

# Updated stage mapping for simple idle/running system
STAGE_MAP = {
    0: "IDLE / STANDBY", 
    1: "RUNNING / COUNTDOWN ACTIVE",
    2: "COMPLETE",
    3: "FAULT"
}


preset_configs = {
    1: {"rpm": 3000, "duration": 60},
    2: {"rpm": 1500, "duration": 300}
}

latest_rpm = 0.0
latest_pwm = 0.0
latest_target = INIT_TARGET_RPM
latest_encoder_target = INIT_TARGET_RPM
latest_stage = "IDLE / STANDBY"
latest_time = 0
global_time_step = 0
data_lock = threading.Lock()

time_data = []
rpm_data = []
pwm_data = []
target_data = []

def uart_polling_thread():
    global latest_rpm, latest_pwm, latest_target, latest_encoder_target, latest_stage, latest_time
    buffer = ""
    while True:
        if ser and ser.is_open:
            try:
                if ser.in_waiting > 0:
                    raw_data = ser.read(ser.in_waiting).decode('utf-8', errors='ignore')
                    buffer += raw_data
                    while '\n' in buffer:
                        line, buffer = buffer.split('\n', 1)
                        line = line.strip()
                        if line.startswith("RPM:"):
                            parts = line.split(',')
                            vals = {}
                            for p in parts:
                                if ':' in p:
                                    k, v = p.split(':', 1)
                                    vals[k.strip()] = v.strip()
                            with data_lock:
                                latest_rpm = float(vals.get("RPM", latest_rpm))
                                latest_pwm = float(vals.get("PWM", latest_pwm))
                                latest_target = float(vals.get("TRGT", latest_target))
                                latest_encoder_target = float(vals.get("ENC", latest_encoder_target))
                                
                                stage_idx = int(vals.get("STAGE", 0))
                                latest_stage = STAGE_MAP.get(stage_idx, f"UNKNOWN ({stage_idx})")
                                latest_time = int(vals.get("TIME", 0))
                        elif line.startswith("STATE "):
                            parts = line.split()
                            if len(parts) >= 8:
                                with data_lock:
                                    latest_stage = parts[1]
                                    latest_target = float(parts[3])
                                    latest_encoder_target = latest_target
                                    latest_time = int(parts[5])
                                    latest_rpm = float(parts[7])
                        elif line.startswith("OK ") or line.startswith("ERR "):
                            print(f"PIC: {line}")
            except Exception as e:
                print(f"UART read error: {e}")
        time.sleep(0.005)

thread = threading.Thread(target=uart_polling_thread, daemon=True)
thread.start()

def send_uart_command(cmd_str):
    if ser and ser.is_open:
        try:
            ser.write((cmd_str + '\n').encode('utf-8'))
            time.sleep(0.02)  # Give the PIC's interrupt buffer space to parse strings safely
        except Exception as e:
            print(f"UART write error: {e}")

# Matplotlib GUI Layout Frame
fig = plt.figure(figsize=(14, 8.5))
gs = fig.add_gridspec(2, 2, width_ratios=[2.8, 1.2], height_ratios=[1, 1])
plt.subplots_adjust(bottom=0.38, right=0.95, wspace=0.25, hspace=0.25)
fig.suptitle('Centrifuge Profile & Preset Management Dashboard', fontsize=14, fontweight='bold')

ax1 = fig.add_subplot(gs[0, 0])
ax2 = fig.add_subplot(gs[1, 0], sharex=ax1)

ax3 = fig.add_subplot(gs[:, 1])
ax3.axis('off')
status_bg = ax3.patch
status_bg.set_facecolor('#f7f9fa')
text_title = ax3.text(0.05, 0.94, "SYSTEM MONITOR", fontsize=12, fontweight='bold', color='#2c3e50')
text_target = ax3.text(0.05, 0.88, "", fontsize=11, color='firebrick', fontweight='semibold')
text_encoder_target = ax3.text(0.05, 0.80, "", fontsize=11, color='darkviolet', fontweight='semibold')
text_actual = ax3.text(0.05, 0.68, "", fontsize=11, color='royalblue', fontweight='semibold')
text_pwm = ax3.text(0.05, 0.56, "", fontsize=11, color='forestgreen', fontweight='semibold')
text_stage = ax3.text(0.05, 0.42, "", fontsize=11, color='#d35400', fontweight='bold')
text_timer = ax3.text(0.05, 0.30, "", fontsize=11, color='#2c3e50', fontweight='bold')
text_p1_state = ax3.text(0.05, 0.18, f"P1 State: {preset_configs[1]['rpm']} RPM | {preset_configs[1]['duration']}s", fontsize=10, color='#34495e')
text_p2_state = ax3.text(0.05, 0.10, f"P2 State: {preset_configs[2]['rpm']} RPM | {preset_configs[2]['duration']}s", fontsize=10, color='#34495e')

line_rpm, = ax1.plot([], [], label='Actual RPM', color='royalblue', lw=2)
line_target, = ax1.plot([], [], label='Active Milestone Target', color='firebrick', linestyle='--', lw=1.5)
ax1.set_ylabel('Speed (RPM)')
ax1.set_ylim(0, 4500)
ax1.grid(True, alpha=0.3)
ax1.legend(loc='upper left')

line_pwm, = ax2.plot([], [], label='PWM Duty (0-255)', color='forestgreen', lw=2)
ax2.set_ylabel('PWM State')
ax2.set_xlabel('Time Frames (Ticks)')
ax2.set_ylim(-10, 270)
ax2.grid(True, alpha=0.3)
ax2.legend(loc='upper left')

# Action Layout Toggles
ax_start = plt.axes([0.12, 0.28, 0.12, 0.04])
btn_start = Button(ax_start, 'START RUN', color='#2ecc71', hovercolor='#27ae60')
btn_start.label.set_color('white')
btn_start.label.set_weight('bold')

ax_stop = plt.axes([0.26, 0.28, 0.12, 0.04])
btn_stop = Button(ax_stop, 'STOP / RAMP DN', color='#e74c3c', hovercolor='#c0392b')
btn_stop.label.set_color('white')
btn_stop.label.set_weight('bold')

ax_p1 = plt.axes([0.40, 0.28, 0.12, 0.04])
btn_p1 = Button(ax_p1, 'RUN PRESET 1', color='#34495e', hovercolor='#2c3e50')
btn_p1.label.set_color('white')

ax_p2 = plt.axes([0.54, 0.28, 0.12, 0.04])
btn_p2 = Button(ax_p2, 'RUN PRESET 2', color='#34495e', hovercolor='#2c3e50')
btn_p2.label.set_color('white')

ax_target_slider = plt.axes([0.12, 0.22, 0.54, 0.025])
slider_target = Slider(ax_target_slider, 'Manual Trgt', 0.0, 4500.0, valinit=INIT_TARGET_RPM, valfmt='%0.0f RPM')

def on_target_slider_changed(val):
    send_uart_command(f"SET SPEED {slider_target.val:.0f}")
slider_target.on_changed(on_target_slider_changed)

# --- Configuration Forms Block ---
ax_txt_p1_rpm = plt.axes([0.16, 0.12, 0.10, 0.035])
txt_p1_rpm = TextBox(ax_txt_p1_rpm, 'P1 RPM ', initial=str(preset_configs[1]['rpm']))

ax_txt_p1_dur = plt.axes([0.36, 0.12, 0.07, 0.035])
txt_p1_dur = TextBox(ax_txt_p1_dur, 'Dur (s) ', initial=str(preset_configs[1]['duration']))

ax_btn_save_p1 = plt.axes([0.45, 0.12, 0.08, 0.035])
btn_save_p1 = Button(ax_btn_save_p1, 'Save P1', color='#9b59b6', hovercolor='#8e44ad')
btn_save_p1.label.set_color('white')

ax_txt_p2_rpm = plt.axes([0.16, 0.06, 0.10, 0.035])
txt_p2_rpm = TextBox(ax_txt_p2_rpm, 'P2 RPM ', initial=str(preset_configs[2]['rpm']))

ax_txt_p2_dur = plt.axes([0.36, 0.06, 0.07, 0.035])
txt_p2_dur = TextBox(ax_txt_p2_dur, 'Dur (s) ', initial=str(preset_configs[2]['duration']))

ax_btn_save_p2 = plt.axes([0.45, 0.06, 0.08, 0.035])
btn_save_p2 = Button(ax_btn_save_p2, 'Save P2', color='#9b59b6', hovercolor='#8e44ad')
btn_save_p2.label.set_color('white')

# --- Event Execution Handlers ---
def handle_start(event):
    # send_uart_command(f"SET SPEED {slider_target.val:.0f}")
    print("Sending execution trigger command token...")
    send_uart_command("START")

def handle_stop(event):
    print("Sending emergency profile abort token...")
    send_uart_command("STOP")

def handle_save_p1(event):
    try:
        rpm_val = int(txt_p1_rpm.text)
        dur_val = int(txt_p1_dur.text)
        preset_configs[1] = {"rpm": rpm_val, "duration": dur_val}
        text_p1_state.set_text(f"P1 State: {rpm_val} RPM | {dur_val}s")
        print(f"Saved locally -> Preset 1: {rpm_val} RPM for {dur_val}s")
    except ValueError:
        print("Invalid entry formatting encountered in P1 configuration inputs.")

def handle_save_p2(event):
    try:
        rpm_val = int(txt_p2_rpm.text)
        dur_val = int(txt_p2_dur.text)
        preset_configs[2] = {"rpm": rpm_val, "duration": dur_val}
        text_p2_state.set_text(f"P2 State: {rpm_val} RPM | {dur_val}s")
        print(f"Saved locally -> Preset 2: {rpm_val} RPM for {dur_val}s")
    except ValueError:
        print("Invalid entry formatting encountered in P2 configuration inputs.")


def handle_load_p1(event):
    config = preset_configs[1]
    print("Loading Preset 1...")
    string = f"SET SPEED {config['rpm']}"
    print(f"Sending command: {string}")
    send_uart_command(string)
    string = f"SET TIME {config['duration']}"
    print(f"Sending command: {string}")
    send_uart_command(string)
    # send_uart_command("START")

def handle_load_p2(event):
    config = preset_configs[2]
    print("Loading Preset 2...")
    send_uart_command(f"SET SPEED {config['rpm']}")
    send_uart_command(f"SET TIME {config['duration']}")
    # send_uart_command("START")

btn_start.on_clicked(handle_start)
btn_stop.on_clicked(handle_stop)
btn_save_p1.on_clicked(handle_save_p1)
btn_save_p2.on_clicked(handle_save_p2)
btn_p1.on_clicked(handle_load_p1)
btn_p2.on_clicked(handle_load_p2)

def init():
    line_rpm.set_data([], [])
    line_target.set_data([], [])
    line_pwm.set_data([], [])
    return line_rpm, line_target, line_pwm

def update(frame):
    global global_time_step
    with data_lock:
        curr_rpm = latest_rpm
        curr_pwm = latest_pwm
        curr_target = latest_target
        curr_encoder_target = latest_encoder_target
        curr_stage = latest_stage
        curr_time_rem = latest_time

    global_time_step += 1
    time_data.append(global_time_step)
    rpm_data.append(curr_rpm)
    target_data.append(curr_target)
    pwm_data.append(curr_pwm)

    if len(time_data) > 400:
        time_data.pop(0)
        rpm_data.pop(0)
        target_data.pop(0)
        pwm_data.pop(0)

    if len(time_data) > 0:
        line_rpm.set_data(time_data, rpm_data)
        line_target.set_data(time_data, target_data)
        line_pwm.set_data(time_data, pwm_data)
        ax1.set_xlim(min(time_data), max(100, max(time_data)))

        text_target.set_text(f"Current Target:\n {curr_target:.0f} RPM")
        text_encoder_target.set_text(f"Encoder Setting:\n {curr_encoder_target:.0f} RPM")
        text_actual.set_text(f"Current Speed:\n {curr_rpm:.1f} RPM")
        text_pwm.set_text(f"PWM Duty Cycle:\n {curr_pwm:.0f} / 255")
        text_stage.set_text(f"STAGE STATUS:\n {curr_stage}")
    text_timer.set_text(f"COUNTDOWN TIMER:\n {curr_time_rem} Seconds")
    return (line_rpm, line_target, line_pwm, text_target, text_encoder_target,
            text_actual, text_pwm, text_stage, text_timer, text_p1_state, text_p2_state)
ani = animation.FuncAnimation(
    fig, update, init_func=init, blit=False, interval=50, cache_frame_data=False
)
plt.show()
if ser and ser.is_open:
    ser.close()
