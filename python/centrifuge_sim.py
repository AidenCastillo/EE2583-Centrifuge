import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from matplotlib.widgets import Slider

INIT_TARGET_RPM = 3000.0
INIT_KP = 0.025
INIT_INERTIA = 0.95
INIT_DRAG = 0.05
INIT_NOISE_AMP = 150.0
INIT_ADJUSTMENT = 2.0

# Controls how smoothly the PWM reacts to errors
# Higher values make the system react more aggressively to errors, but can lead to instability.
KP = 0.025


current_rpm = 0.0
pwm_output = 0.0

time_data = []
rpm_data = []
pwm_data = []
target_data = []

# Animation setup
fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(10, 7.5))
plt.subplots_adjust(bottom=0.28)  # Push plots up to fit sliders underneath
fig.suptitle('Centrifuge Closed-Loop PWM Stabilization Simulator', fontsize=14, fontweight='bold')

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

ax_target = plt.axes([0.15, 0.18, 0.70, 0.025])
ax_kp     = plt.axes([0.15, 0.13, 0.70, 0.025])
ax_inertia= plt.axes([0.15, 0.08, 0.70, 0.025])
ax_noise  = plt.axes([0.15, 0.03, 0.70, 0.025])
ax_adjustment = plt.axes([0.15, 0.00, 0.70, 0.025])

slider_target = Slider(ax_target, 'Target RPM', 500.0, 5000.0, valinit=INIT_TARGET_RPM, valfmt='%0.0f')
slider_kp     = Slider(ax_kp, 'Gain (Kp)', 0.005, 0.2, valinit=INIT_KP, valfmt='%0.3f')
slider_inertia= Slider(ax_inertia, 'Inertia', 0.50, 0.99, valinit=INIT_INERTIA, valfmt='%0.2f')
slider_noise  = Slider(ax_noise, 'Noise Amp', 0.0, 400.0, valinit=INIT_NOISE_AMP, valfmt='%0.0f')
slider_adjustment = Slider(ax_adjustment, 'Adjustment', 0.0, 10.0, valinit=INIT_ADJUSTMENT, valfmt='%0.1f')

def init():
    line_rpm.set_data([], [])
    line_target.set_data([], [])
    line_pwm.set_data([], [])
    return line_rpm, line_target, line_pwm

def update(frame):
    global current_rpm, pwm_output

    target_rpm = slider_target.val
    kp = slider_kp.val
    inertia = slider_inertia.val
    noise_amp = slider_noise.val

    # auto scale RPM plot
    if target_rpm * 1.3 > ax1.get_ylim()[1]:
        ax1.set_ylim(0, target_rpm * 1.5)
    
    # Irregular fan patterns
    periodic_disturbance = noise_amp * np.sin(frame * 0.15)
    random_turbulence = np.random.normal(0, noise_amp * 0.25)
    total_irregularity = periodic_disturbance + random_turbulence
    
    # Closed loop algorithm
    error = target_rpm - current_rpm
    adjustment = error * kp
    
    # Cap adjustment for smooth movement
    adjustment = np.clip(adjustment, -slider_adjustment.val, slider_adjustment.val)
    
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
    time_data.append(frame)
    rpm_data.append(current_rpm)
    target_data.append(target_rpm)
    pwm_data.append(pwm_output)
    
    if len(time_data) > 400:
        time_data.pop(0)
        rpm_data.pop(0)
        target_data.pop(0)
        pwm_data.pop(0)
    
    line_rpm.set_data(time_data, rpm_data)
    line_target.set_data(time_data, target_data)
    line_pwm.set_data(time_data, pwm_data)
    
    # Dynamic window sliding
    ax1.set_xlim(min(time_data), max(100, max(time_data)))
    
    return line_rpm, line_target, line_pwm

ani = animation.FuncAnimation(
    fig, update, init_func=init, blit=False, interval=30, cache_frame_data=False
)

plt.show()
