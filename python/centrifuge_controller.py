import serial
import serial.tools.list_ports
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from matplotlib.widgets import Slider, Button
import threading
import time

UART_PORT = 'COM6'  # Change to your port
UART_BAUD = 9600

# Initialize Serial Connection
try:
    ser = serial.Serial(UART_PORT, UART_BAUD, timeout=0.01)
    print(f"Connected to {UART_PORT} at {UART_BAUD} baud.")
except Exception as e:
    print(f"Error opening serial port: {e}")
    ser = None

INIT_TARGET_RPM = 3000.0
INIT_KP = 0.025
INIT_INERTIA = 0.95
INIT_DRAG = 0.05
INIT_NOISE_AMP = 150.0
INIT_ADJUSTMENT = 2.0

# Shared state variables (updated by UART thread, read by Matplotlib)
latest_rpm = 0.0
latest_pwm = 0.0
latest_target = INIT_TARGET_RPM
global_time_step = 0
data_lock = threading.Lock()

time_data = []
rpm_data = []
pwm_data = []
target_data = []

def uart_polling_thread():
    global latest_rpm, latest_pwm, latest_target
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
                        # Expected format from device, e.g., "RPM:3000,PWM:128,TARGET:3000"
                        if line.startswith("RPM:"):
                            parts = line.split(',')
                            vals = {}
                            for p in parts:
                                if ':' in p:
                                    k, v = p.split(':', 1)
                                    vals[k.strip()] = float(v.strip())
                            with data_lock:
                                latest_rpm = vals.get("RPM", latest_rpm)
                                latest_pwm = vals.get("PWM", latest_pwm)
                                latest_target = vals.get("TARGET", latest_target)
            except Exception as e:
                print(f"UART read error: {e}")
        time.sleep(0.005)

# Start UART background reader thread
thread = threading.Thread(target=uart_polling_thread, daemon=True)
thread.start()

def send_uart_command(cmd_str):
    if ser and ser.is_open:
        try:
            ser.write((cmd_str + '\n').encode('utf-8'))
        except Exception as e:
            print(f"UART write error: {e}")

fig = plt.figure(figsize=(12, 7.5))
gs = fig.add_gridspec(2, 2, width_ratios=[3, 1], height_ratios=[1, 1])
plt.subplots_adjust(bottom=0.28, right=0.95, wspace=0.25, hspace=0.2)
fig.suptitle('Centrifuge Closed-Loop PWM Stabilization (UART Live)', fontsize=14, fontweight='bold')

ax1 = fig.add_subplot(gs[0, 0])
ax2 = fig.add_subplot(gs[1, 0], sharex=ax1)

ax3 = fig.add_subplot(gs[:, 1])
ax3.axis('off')
status_bg = ax3.patch
status_bg.set_facecolor('#f7f9fa')
text_title = ax3.text(0.05, 0.92, "SYSTEM MONITOR", fontsize=12, fontweight='bold', color='#2c3e50')
text_target = ax3.text(0.05, 0.78, "", fontsize=11, color='firebrick', fontweight='semibold')
text_actual = ax3.text(0.05, 0.64, "", fontsize=11, color='royalblue', fontweight='semibold')
text_pwm = ax3.text(0.05, 0.50, "", fontsize=11, color='forestgreen', fontweight='semibold')
text_kp_val = ax3.text(0.05, 0.36, "", fontsize=11, color='#8e44ad', fontweight='semibold')
text_cap = ax3.text(0.05, 0.20, "", fontsize=11, color='#7f8c8d')

ax_reset = plt.axes([0.78, 0.05, 0.15, 0.05])
btn_reset = Button(ax_reset, 'Reset Simulator', color='#e74c3c', hovercolor='#c0392b')
btn_reset.label.set_color('white')
btn_reset.label.set_weight('bold')

line_rpm, = ax1.plot([], [], label='Actual RPM', color='royalblue', lw=2)
line_target, = ax1.plot([], [], label='Target RPM', color='firebrick', linestyle='--', lw=1.5)
ax1.set_ylabel('Speed (RPM)')
ax1.set_ylim(0, INIT_TARGET_RPM * 1.5)
ax1.grid(True, alpha=0.3)
ax1.legend(loc='upper left')

line_pwm, = ax2.plot([], [], label='PWM Output (0-255)', color='forestgreen', lw=2)
ax2.set_ylabel('PWM Duty Cycle')
ax2.set_xlabel('Time Steps')
ax2.set_ylim(-10, 270)
ax2.grid(True, alpha=0.3)
ax2.legend(loc='upper left')

ax_target = plt.axes([0.12, 0.18, 0.58, 0.025])
ax_kp = plt.axes([0.12, 0.13, 0.58, 0.025])
ax_inertia = plt.axes([0.12, 0.08, 0.58, 0.025])
ax_noise = plt.axes([0.12, 0.03, 0.58, 0.025])
ax_adjustment = plt.axes([0.12, 0.00, 0.58, 0.025])

slider_target = Slider(ax_target, 'Target RPM', 500.0, 5000.0, valinit=INIT_TARGET_RPM, valfmt='%0.0f')
slider_kp = Slider(ax_kp, 'Base Gain (Kp)', 0.005, 0.2, valinit=INIT_KP, valfmt='%0.3f')
slider_inertia = Slider(ax_inertia, 'Inertia', 0.50, 0.99, valinit=INIT_INERTIA, valfmt='%0.2f')
slider_noise = Slider(ax_noise, 'Noise Amp', 0.0, 400.0, valinit=INIT_NOISE_AMP, valfmt='%0.0f')
slider_adjustment = Slider(ax_adjustment, 'Base Adjust Max', 0.0, 10.0, valinit=INIT_ADJUSTMENT, valfmt='%0.1f')

def on_target_slider_changed(val):
    send_uart_command(f"TARGET:{slider_target.val:.0f}")

slider_target.on_changed(on_target_slider_changed)

def init():
    line_rpm.set_data([], [])
    line_target.set_data([], [])
    line_pwm.set_data([], [])
    return line_rpm, line_target, line_pwm

def reset_simulation(event):
    global time_data, rpm_data, pwm_data, target_data, global_time_step
    global_time_step = 0
    time_data.clear()
    rpm_data.clear()
    pwm_data.clear()
    target_data.clear()
    send_uart_command("RESET")

btn_reset.on_clicked(reset_simulation)

def update(frame):
    global global_time_step

    with data_lock:
        curr_rpm = latest_rpm
        curr_pwm = latest_pwm
        curr_target = latest_target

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

    if curr_target * 1.3 > ax1.get_ylim()[1]:
        ax1.set_ylim(0, curr_target * 1.5)

    if len(time_data) > 0:
        line_rpm.set_data(time_data, rpm_data)
        line_target.set_data(time_data, target_data)
        line_pwm.set_data(time_data, pwm_data)
        ax1.set_xlim(min(time_data), max(100, max(time_data)))

    # Calculate dynamic feedback display values
    error = curr_target - curr_rpm
    base_kp = slider_kp.val
    base_cap = slider_adjustment.val
    proximity_factor = np.clip(abs(error) / 300.0, 0.20, 1.0)
    dynamic_kp = base_kp * proximity_factor
    error_scaling_factor = 1.0 + (abs(error) / 500.0)
    dynamic_cap = base_cap * error_scaling_factor

    text_target.set_text(f"Target Speed:\n {curr_target:.0f} RPM")
    text_actual.set_text(f"Current Speed:\n {curr_rpm:.1f} RPM")
    text_pwm.set_text(f"PWM Duty Cycle:\n {curr_pwm:.1f} / 255")
    text_kp_val.set_text(f"Active Gain (Kp):\n {dynamic_kp:.4f}\n(Base: {base_kp:.3f})")
    text_cap.set_text(f"Dynamic Cap:\n ±{dynamic_cap:.2f} units\n(Base: {base_cap:.1f})")

    return line_rpm, line_target, line_pwm, text_target, text_actual, text_pwm, text_kp_val, text_cap

ani = animation.FuncAnimation(
    fig, update, init_func=init, blit=False, interval=20, cache_frame_data=False
)
plt.show()

if ser and ser.is_open:
    ser.close()
