//  Save multiple presets such as:
//  `Preset 1: 3000 RPM, 60 seconds`
//  `Preset 2: 1500 RPM, 5 minutes`
//  Add acceleration and deceleration ramps.
//  Support phases such as ramp-up, hold, ramp-down, and completion.

#ifndef PRESET_H
#define PRESET_H

//  Preset structure
struct Preset {
    unsigned int target_rpm; // Target RPM for the preset
    unsigned long duration_s; // Duration in seconds, will scale to milliseconds in the code
    unsigned long ramp_up_time_ms; // Ramp-up time in milliseconds
    unsigned long ramp_down_time_ms; // Ramp-down time in milliseconds
};

// Preset list
struct Preset presets[5]; // Array to hold 5 presets

void save_preset(int preset_number, unsigned int target_rpm, unsigned long duration_s, unsigned long ramp_up_time_ms, unsigned long ramp_down_time_ms) {
    if (preset_number < 1 || preset_number > 5) {
        // Invalid preset number, handle error
        return;
    }
    
    presets[preset_number - 1].target_rpm = target_rpm;
    presets[preset_number - 1].duration_s = duration_s;
    presets[preset_number - 1].ramp_up_time_ms = ramp_up_time_ms;
    presets[preset_number - 1].ramp_down_time_ms = ramp_down_time_ms;
}
struct Preset load_preset(int preset_number) {
    struct Preset default_preset = {0, 0, 0, 0}; // Default preset in case of invalid number
    if (preset_number < 1 || preset_number > 5) {
        // Invalid preset number, return default
        return default_preset;
    }
    
    return presets[preset_number - 1];
}


#endif // PRESET_H
