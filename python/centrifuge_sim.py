# Copyright (c) 2026 Aiden Castillo, Quinton Casburn, Fielding Zogg, Ab Agboola. All Rights Reserved.
# Created for EE 2583 - Paul Morton - University of Texas at San Antonio.
# Unauthorized copying or submission of this file, via any medium, is strictly prohibited.
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from matplotlib.widgets import Slider, Button

INIT_TARGET_RPM = 3000.0
INIT_KP = 0.025
INIT_INERTIA = 0.95
INIT_DRAG = 0.05
INIT_NOISE_AMP = 150.0
INIT_ADJUSTMENT = 2.0

current_rpm = 0.0
pwm_output = 0.0

time_data = []
rpm_data = []
pwm_data = []
target_data = []

# Sim speed settings
SIM_STEPS_PER_FRAME = 5  # Increases math speed (processes 5 time steps at once)
ANIMATION_INTERVAL = 10   # Increases render speed (10ms between frame updates)

# Animation setup
fig = plt.figure(figsize=(12, 7.5))
gs = fig.add_gridspec(2, 2, width_ratios=[3, 1], height_ratios=[1, 1])

plt.subplots_adjust(bottom=0.28, right=0.95, wspace=0.25, hspace=0.2)
fig.suptitle('Centrifuge Closed-Loop PWM Stabilization Simulator', fontsize=14, fontweight='bold')

# Left Side Plots
ax1 = fig.add_subplot(gs[0, 0])
ax2 = fig.add_subplot(gs[1, 0], sharex=ax1)

# Right Side Panel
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

# Top plot: RPM tracking
line_rpm, = ax1.plot([], [], label='Actual RPM', color='royalblue', lw=2)
line_target, = ax1.plot([], [], label='Target RPM', color='firebrick', linestyle='--', lw=1.5)
ax1.set_ylabel('Speed (RPM)')
ax1.set_ylim(0, INIT_TARGET_RPM * 1.5)
ax1.grid(True, alpha=0.3)
ax1.legend(loc='upper left')

# Bottom plot: PWM Adjustments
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

# Store a running continuous counter for mathematical noise equations
global_time_step = 0

def init():
    line_rpm.set_data([], [])
    line_target.set_data([], [])
    line_pwm.set_data([], [])
    return line_rpm, line_target, line_pwm

def reset_simulation(event):
    global current_rpm, pwm_output, time_data, rpm_data, pwm_data, target_data, global_time_step
    current_rpm = 0.0
    pwm_output = 0.0
    global_time_step = 0
    time_data.clear()
    rpm_data.clear()
    pwm_data.clear()
    target_data.clear()

btn_reset.on_clicked(reset_simulation)

def update(frame):
    global current_rpm, pwm_output, global_time_step
    
    target_rpm = slider_target.val
    base_kp = slider_kp.val
    inertia = slider_inertia.val
    noise_amp = slider_noise.val
    base_cap = slider_adjustment.val
    
    if target_rpm * 1.3 > ax1.get_ylim()[1]:
        ax1.set_ylim(0, target_rpm * 1.5)
        
    # Run the physics calculations multiple times per single animation frame render
    # Greatly increases speed of simulation and smoothness of the program.
    for _ in range(SIM_STEPS_PER_FRAME):
        global_time_step += 1

        # Irregular fan patterns
        periodic_disturbance = noise_amp * np.sin(global_time_step * 0.15)
        random_turbulence = np.random.normal(0, noise_amp * 0.25)
        total_irregularity = periodic_disturbance + random_turbulence
        
        # Closed loop algorithm
        error = target_rpm - current_rpm
        
        # Dynamic Gain Smoothing
        proximity_factor = np.clip(abs(error) / 300.0, 0.20, 1.0)
        dynamic_kp = base_kp * proximity_factor
        
        adjustment = error * dynamic_kp
        
        # Dynamic Ceiling Scaling
        error_scaling_factor = 1.0 + (abs(error) / 500.0) 
        dynamic_cap = base_cap * error_scaling_factor
        
        adjustment = np.clip(adjustment, -dynamic_cap, dynamic_cap)
        
        pwm_output += adjustment
        pwm_output = np.clip(pwm_output, 0, 255) # ceiling for PWM output

        # scale PWM output to motor torque
        ideal_motor_torque = pwm_output * 15.0
        # Actual motor torque is reduced by drag and irregularities
        actual_torque = ideal_motor_torque - (current_rpm * INIT_DRAG) - total_irregularity

        # Apply rotational inertia to find the new speed
        current_rpm = (current_rpm * inertia) + (actual_torque * (1.0 - inertia))
        if current_rpm < 0:
            current_rpm = 0.0

        # Save and update plot
        time_data.append(global_time_step)
        rpm_data.append(current_rpm)
        target_data.append(target_rpm)
        pwm_data.append(pwm_output)
        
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
    else:
        line_rpm.set_data([], [])
        line_target.set_data([], [])
        line_pwm.set_data([], [])
    
    # Update Dashboard monitor strings with live numbers
    text_target.set_text(f"Target Speed:\n {target_rpm:.0f} RPM")
    text_actual.set_text(f"Current Speed:\n {current_rpm:.1f} RPM")
    text_pwm.set_text(f"PWM Duty Cycle:\n {pwm_output:.1f} / 255")
    text_kp_val.set_text(f"Active Gain (Kp):\n {dynamic_kp:.4f}\n(Base: {base_kp:.3f})")
    text_cap.set_text(f"Dynamic Cap:\n ±{dynamic_cap:.2f} units\n(Base: {base_cap:.1f})")
    
    return line_rpm, line_target, line_pwm, text_target, text_actual, text_pwm, text_kp_val, text_cap

ani = animation.FuncAnimation(
    fig, update, init_func=init, blit=False, interval=ANIMATION_INTERVAL, cache_frame_data=False
)

plt.show()
