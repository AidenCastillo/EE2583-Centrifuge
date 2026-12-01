# Copyright (c) 2026 Aiden Castillo, Quinton Casburn, Fielding Zogg, Ab Agboola. All Rights Reserved.
# Created for EE 2583 - Paul Morton - University of Texas at San Antonio.
# Unauthorized copying or submission of this file, via any medium, is strictly prohibited.

#python -m pip install "kivy[base]"
#mkdir -p ~/centrifuge_build
# cp /mnt/d/source/EE2583-Centrifuge/python/android.py ~/centrifuge_build/main.py
# cp /mnt/d/source/EE2583-Centrifuge/python/buildozer.spec ~/centrifuge_build/
# cp -r /mnt/d/source/EE2583-Centrifuge/python/java_src ~/centrifuge_build/java_src
# cd ~/centrifuge_build
#buildozer -v android debug
#cp bin/*.apk /mnt/d/source/EE2583-Centrifuge/

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.graphics import Color, Rectangle, Line, RoundedRectangle
from kivy.uix.widget import Widget
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.popup import Popup
from kivy.uix.spinner import Spinner, SpinnerOption
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.textinput import TextInput

import os
import json
import csv
import asyncio
import threading
from datetime import datetime
import time


from kivy.utils import platform  # Kivy utility to detect the operating system

# Platform-specific communication imports
if platform == "android":
    from jnius import autoclass, PythonJavaClass, java_method
    from android import mActivity
    Build = autoclass('android.os.Build$VERSION')
    Manifest = autoclass('android.Manifest$permission')
    PackageManager = autoclass('android.content.pm.PackageManager')
    serial = None
    list_ports = None
    BleakScanner = None
    BleakClient = None
else:
    autoclass = None
    try:
        import serial
        from serial.tools import list_ports
    except ImportError:
        serial = None
        list_ports = None

    try:
        from bleak import BleakScanner, BleakClient
    except ImportError:
        BleakScanner = None
        BleakClient = None


# Nordic UART Service (NUS) UUIDs for BLE devices (e.g., ESP32 / nRF52)
TARGET_BT_NAME = "CC41-A"
TARGET_BT_ADDRESS = "001583008A7F"

# CC41-A / HM-10 BLE UART Service & Characteristic UUIDs
CC41_SERVICE_UUID = "0000ffe0-0000-1000-8000-00805f9b34fb"
CC41_CHAR_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"


def _create_android_ble_listener(controller):
    class AndroidBleListener(PythonJavaClass):
        __javainterfaces__ = ['org/ee2583/centrifuge/BluetoothController$Listener']
        __javacontext__ = 'app'

        def __init__(self):
            super().__init__()

        @java_method('(Ljava/lang/String;Ljava/lang/String;)V')
        def onDeviceFound(self, name, address):
            Clock.schedule_once(
                lambda dt: controller._on_android_ble_device_found(name, address), 0
            )

        @java_method('()V')
        def onConnected(self):
            Clock.schedule_once(lambda dt: controller._on_android_ble_connected(), 0)

        @java_method('([B)V')
        def onData(self, data):
            controller._on_android_ble_data(bytes(data))

        @java_method('(Ljava/lang/String;)V')
        def onError(self, message):
            controller._on_android_ble_error(str(message))

    return AndroidBleListener()


# Color Palette
CREAM = (0.969, 0.937, 0.890, 1)
LIGHT_TAN = (0.918, 0.851, 0.776, 1)
TAN = (0.729, 0.522, 0.380, 1)
BROWN = (0.322, 0.192, 0.149, 1)
WHITE = (1, 1, 1, 1)
GREEN = (0.20, 0.48, 0.32, 1)
RED = (0.68, 0.22, 0.20, 1)
SURFACE = (1.0, 0.981, 0.956, 1)
SOFT_CREAM = (0.986, 0.963, 0.930, 1)
MUTED_BROWN = (0.47, 0.35, 0.29, 1)
GAUGE_TRACK = (0.90, 0.81, 0.73, 1)
DISABLED_BG = (0.84, 0.81, 0.78, 1)

# Phone-sized preview on Windows/Desktop
if platform != "android":
    Window.size = (420, 780)

Window.clearcolor = CREAM


def make_label(text, size=17, height=42):
    return Label(
        text=str(text),
        color=BROWN,
        font_size=dp(size),
        size_hint_y=None,
        height=dp(height),
        halign="center",
        valign="middle",
        text_size=(None, None)
    )


def make_wrapped_label(text, size=17, bold=False, color=BROWN):
    label = Label(
        text=str(text),
        color=color,
        font_size=dp(size),
        size_hint=(1, None),
        halign="left",
        valign="top",
    )

    def update_text_size(widget, width):
        widget.text_size = (max(dp(1), width - dp(8)), None)

    def update_height(widget, texture_size):
        widget.height = texture_size[1] + dp(8)

    label.bold = bold
    label.bind(width=update_text_size, texture_size=update_height)
    return label


def make_button(text, callback=None, color=TAN):
    button = Button(
        text=text,
        background_normal="",
        background_color=color,
        color=BROWN if color in (LIGHT_TAN, SOFT_CREAM) else WHITE,
        font_size=dp(15),
        size_hint_y=None,
        height=dp(48),
        background_down="",
        bold=True
    )

    if callback:
        button.bind(on_press=callback)

    button.background_color = (0, 0, 0, 0)
    with button.canvas.before:
        button._fill_color = Color(*color)
        button._fill_shape = RoundedRectangle(radius=[dp(12)] * 4)

    def update_fill(widget, *_):
        button._fill_shape.pos = widget.pos
        button._fill_shape.size = widget.size
        button._fill_color.rgba = (DISABLED_BG if widget.disabled else getattr(widget, "theme_fill", color))

    button.bind(pos=update_fill, size=update_fill, disabled=update_fill)
    button.theme_fill = color
    update_fill(button)
    return button


def make_legend_item(title, color):
    """Compact graph key with a genuine colored swatch."""
    item = BoxLayout(orientation="horizontal", spacing=dp(5))
    swatch = Widget(size_hint=(None, None), size=(dp(11), dp(11)))
    with swatch.canvas:
        Color(*color)
        swatch._dot = RoundedRectangle(radius=[dp(5)] * 4)

    def place_dot(widget, *_):
        swatch._dot.pos = (widget.x, widget.center_y - dp(5.5))
        swatch._dot.size = (dp(11), dp(11))

    swatch.bind(pos=place_dot, size=place_dot)
    item.add_widget(swatch)
    item.add_widget(Label(text=title, color=BROWN, font_size=dp(11),
                          halign="left", valign="middle"))
    return item


def make_input(hint, value=""):
    return TextInput(
        text=str(value),
        hint_text=hint,
        multiline=False,
        font_size=dp(16),
        size_hint_y=None,
        height=dp(48),
        background_color=WHITE,
        foreground_color=BROWN
    )


class Card(BoxLayout):
    """Responsive cream card with rounded Kivy canvas background."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.padding = dp(14)
        self.spacing = dp(7)
        with self.canvas.before:
            self._card_color = Color(*SURFACE)
            self._background = RoundedRectangle(radius=[dp(18)] * 4)
        self.bind(pos=self._update_background, size=self._update_background)

    def _update_background(self, *_):
        self._background.pos = self.pos
        self._background.size = self.size

    def set_fill(self, rgba):
        self._card_color.rgba = rgba


class PresetSpinnerOption(SpinnerOption):
    """Readable options in the saved-preset dropdown."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = LIGHT_TAN
        self.color = BROWN
        self.font_size = dp(16)


class RPMGauge(Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.rpm = 0
        self.target = 1000
        self.mode_caption = "SIMULATED SPEED"
        self.bind(pos=self.redraw, size=self.redraw)

    def update(self, rpm, target, caption=None):
        self.rpm, self.target = rpm, target
        if caption:
            self.mode_caption = caption
        self.redraw()

    def redraw(self, *_):
        self.canvas.clear()
        if self.width < 10 or self.height < 10:
            return
        from math import sin, cos, radians
        cx, cy = self.center_x, self.y + self.height * .28
        radius = min(self.width * .37, self.height * .61)
        maximum = max(1, self.target)
        fraction = min(1, max(0, self.rpm / maximum))
        with self.canvas:
            Color(*GAUGE_TRACK)

            def arc_points(start_angle, end_angle, steps=64):
                return [coordinate for i in range(steps + 1)
                        for coordinate in (
                            cx + radius * cos(radians(start_angle + (end_angle - start_angle) * i / steps)),
                            cy + radius * sin(radians(start_angle + (end_angle - start_angle) * i / steps)))]

            Line(points=arc_points(180, 0), width=dp(11), cap='round')
            if fraction > 0:
                Color(*TAN)
                Line(points=arc_points(180, 180 - 180 * fraction), width=dp(11), cap='round')

            def text_at(message, font, y, color=BROWN):
                label = CoreLabel(text=message, font_size=dp(font), color=color, bold=True)
                label.refresh()
                Rectangle(texture=label.texture, size=label.texture.size,
                          pos=(cx - label.texture.width / 2, y))

            text_at(f'{self.rpm:,.0f} RPM', 36, cy + dp(8))
            text_at(f'Target: {self.target:,.0f} RPM', 15, cy - dp(26))
            text_at(self.mode_caption, 11, cy + dp(53), MUTED_BROWN)


class LiveGraph(Widget):
    """Scrollable, zoomable full-run graph with readable axis values."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.samples = []
        self.window_seconds = 30.0
        self.view_end = 30.0
        self.follow_live = True
        self.selected = None
        self.on_selection = None
        self.bind(pos=self.redraw, size=self.redraw)

    def set_samples(self, samples):
        self.samples = samples
        if self.follow_live:
            self.view_end = max(self.window_seconds, samples[-1][0]) if samples else self.window_seconds
        self.redraw()

    def show_live(self):
        self.follow_live = True
        self.view_end = max(self.window_seconds, self.samples[-1][0]) if self.samples else self.window_seconds
        self.redraw()

    def pan(self, seconds):
        if not self.samples:
            return
        self.follow_live = False
        last = self.samples[-1][0]
        self.view_end = max(self.window_seconds, min(max(last, self.window_seconds), self.view_end + seconds))
        self.redraw()

    def zoom(self, factor):
        self.window_seconds = max(5.0, min(600.0, self.window_seconds * factor))
        if self.follow_live:
            self.show_live()
        else:
            self.pan(0)
        self.redraw()

    def label_at(self, text, px, py, size=11, color=BROWN):
        label = CoreLabel(text=str(text), font_size=dp(size), color=color)
        label.refresh()
        texture = label.texture
        Rectangle(texture=texture, pos=(px, py), size=texture.size)

    def redraw(self, *args):
        self.canvas.clear()
        x, y = self.pos
        w, h = self.size
        if w < 100 or h < 100:
            return
        left, right, bottom, top = dp(62), dp(46), dp(40), dp(24)
        gx, gy = x + left, y + bottom
        gw, gh = max(1, w - left - right), max(1, h - bottom - top)
        start = max(0.0, self.view_end - self.window_seconds)
        end = start + self.window_seconds
        visible = [p for p in self.samples if start <= p[0] <= end]
        max_rpm = max(1000.0, *(max(p[1], p[2]) for p in self.samples)) if self.samples else 1000.0
        max_rpm = max(100.0, ((max_rpm * 1.1 + 99) // 100) * 100)
        with self.canvas:
            Color(*WHITE)
            Rectangle(pos=self.pos, size=self.size)
            for i in range(5):
                f = i / 4
                yy = gy + gh * f
                Color(.86, .83, .78, 1)
                Line(points=[gx, yy, gx + gw, yy], width=1)
                Color(*BROWN)
                self.label_at(f'{max_rpm * f:.0f}', x + dp(4), yy - dp(7))
                self.label_at(f'{100 * f:.0f}%', gx + gw + dp(4), yy - dp(7), size=10)
                xx = gx + gw * f
                self.label_at(f'{start + self.window_seconds * f:.0f}', xx - dp(9), gy - dp(23))
            Color(*BROWN)
            Line(points=[gx, gy + gh, gx, gy, gx + gw, gy], width=1.3)
            self.label_at('RPM', x + dp(8), gy + gh + dp(4))
            self.label_at('PWM', gx + gw + dp(4), gy + gh + dp(4))
            self.label_at('Time (s)', gx + gw / 2 - dp(23), y + dp(2))

            def series(index, scale, color):
                pts = []
                for p in visible:
                    px = gx + (p[0] - start) / self.window_seconds * gw
                    py = gy + max(0.0, min(1.0, p[index] / scale)) * gh
                    pts.extend((px, py))
                if len(pts) >= 4:
                    Color(*color)
                    Line(points=pts, width=dp(1.8))

            series(1, max_rpm, GREEN)
            series(2, max_rpm, TAN)
            series(3, 100.0, RED)
            if self.selected is not None and self.samples:
                p = self.samples[self.selected]
                if start <= p[0] <= end:
                    px = gx + (p[0] - start) / self.window_seconds * gw
                    Color(.35, .30, .28, .7)
                    Line(points=[px, gy, px, gy + gh], width=1)

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)
        self._touch_start = touch.x
        self._touch_last = touch.x
        self._dragged = False
        return True

    def on_touch_move(self, touch):
        if not hasattr(self, '_touch_last'):
            return super().on_touch_move(touch)
        dx = touch.x - self._touch_last
        self._touch_last = touch.x
        if abs(touch.x - self._touch_start) > dp(8):
            self._dragged = True
        if self._dragged:
            plot_width = max(1, self.width - dp(108))
            self.pan(-dx / plot_width * self.window_seconds)
        return True

    def on_touch_up(self, touch):
        if not hasattr(self, '_touch_last'):
            return super().on_touch_up(touch)
        del self._touch_last
        if not self._dragged and self.samples:
            gx = self.x + dp(62)
            gw = max(1, self.width - dp(108))
            start = max(0.0, self.view_end - self.window_seconds)
            target_t = start + max(0, min(1, (touch.x - gx) / gw)) * self.window_seconds
            self.selected = min(range(len(self.samples)), key=lambda i: abs(self.samples[i][0] - target_t))
            if self.on_selection:
                self.on_selection(self.samples[self.selected])
            self.redraw()
        return True


class CentrifugeController(App):
    UART_BAUD = 9600
    MAX_SAFE_RPM = 4500

    def build(self):
        self.title = "Centrifuge Control"

        # State
        self.connected = False
        self.uart_serial = None
        self.uart_port_name = None
        self.simulation_mode = True
        self.connected = False
        self.uart_serial = None
        self.uart_port_name = None
        self.transport_type = "SIM"  # "SIM", "UART", "BT_SERIAL", "BLE"
        self.simulation_mode = True
        self.port_map = {}

        # BLE state (for PC BLE devices)
        self.ble_client = None
        self.ble_loop = None
        self.ble_rx_buffer = ""
        self._android_ble_controller = None
        self._android_ble_listener = None
        self._android_ble_scan_started = False
        self._android_ble_target_found = False
        self.android_ble_devices = {}

        self.running = False
        self.device_stage = 0
        self.current_rpm = 0.0
        self.target_rpm = 1000
        self.encoder_target_rpm = 1000
        self.pwm = 0.0
        self.elapsed_time = 0.0
        self.time_remaining = 60.0
        self.max_rpm = 0.0
        self.fault = None
        self.send_stream = None
        self.graph_samples = []
        self.graph_time = 0.0
        self.coasting = False
        self.pending_run = None
        self.run_started_at = None
        self.viewing_saved_run = False

        # Current centrifuge program
        self.current_program = {
            "name": "Default",
            "rpm": 1000,
            "duration": 60
        }

        self.programs = {}
        self.logs = []

        # Relative storage directory on PC, private app storage on Android
        if platform == "android":
            self.storage_dir = self.user_data_dir
        else:
            base_dir = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
            self.storage_dir = os.path.join(base_dir, "centrifuge_data")

        os.makedirs(self.storage_dir, exist_ok=True)

        self.program_file = os.path.join(self.storage_dir, "programs.json")
        self.log_file = os.path.join(self.storage_dir, "runs.json")
        self.profile_file = os.path.join(self.storage_dir, "profile.json")

        self.load_data()

        # Create navigation manager
        self.manager = ScreenManager()
        self.page_scrollviews = {}
        self.navigation_history = []
        self.editing_profile_name = None

        # Create all screens
        self.build_control()
        self.build_profile()
        self.build_load()
        self.build_create()
        self.build_save()
        self.build_graph()
        self.build_logs()
        self.build_info()
        self.build_about()

        if platform != "android":
            self.refresh_uart_ports()

        self.refresh_profiles()
        self.refresh_readings()

        # Open Control first
        self.manager.current = "control"
        self.update_navigation()

        # Update simulation / poll UART every 0.1 seconds
        Clock.schedule_interval(self.update_simulation, 0.1)

        return self.manager

    def on_stop(self):
        self.close_transport()

    def close_transport(self):
        if self.uart_serial is not None:
            try:
                if self.uart_serial.is_open:
                    self.uart_serial.close()
            except Exception as error:
                print("Error closing Serial/BT:", error)
            self.uart_serial = None

        if self.ble_client is not None and self.ble_loop is not None:
            try:
                asyncio.run_coroutine_threadsafe(self.ble_client.disconnect(), self.ble_loop)
            except Exception as error:
                print("Error closing BLE:", error)
            self.ble_client = None

        if platform == "android":
            try:
                if self._android_ble_controller is not None:
                    self._android_ble_controller.close()
            except Exception as error:
                print("Error closing Bluetooth:", error)
            self._android_ble_scan_started = False
            self._android_ble_controller = None
            self._android_ble_listener = None

        self.uart_port_name = None

    def get_available_ports(self):
        self.port_map = {}
        display_names = []

        if list_ports is not None:
            for port in list_ports.comports():
                desc = (port.description or "").lower()
                hwid = (port.hwid or "").lower()
                is_bt = (
                    "bluetooth" in desc
                    or "bthenum" in hwid
                    or "rfcomm" in desc
                    or TARGET_BT_NAME.lower() in desc
                )
                if is_bt:
                    label = f"{port.device} ({TARGET_BT_NAME})"
                    ptype = "BT_SERIAL"
                else:
                    label = f"{port.device} (USB UART)"
                    ptype = "UART"
                self.port_map[label] = {"type": ptype, "target": port.device}
                display_names.append(label)

        return display_names

    def refresh_uart_ports(self, *_):
        if not hasattr(self, "port_spinner"):
            return

        ports = self.get_available_ports()
        self.port_map["Simulation Mode"] = {"type": "SIM", "target": None}
        all_options = ports + ["Simulation Mode"]

        self.port_spinner.values = all_options
        if ports:
            if self.port_spinner.text not in all_options:
                self.port_spinner.text = ports[0]
        else:
            self.port_spinner.text = "Simulation Mode"

        if BleakScanner is not None:
            threading.Thread(target=self._scan_ble_background, daemon=True).start()

    def _scan_ble_background(self):
        async def do_scan():
            return await BleakScanner.discover(timeout=4.0, return_adv=True)

        try:
            discovered = asyncio.run(do_scan())
            ble_entries = {}
            for dev, adv in discovered.values():
                name = dev.name or adv.local_name or ""
                uuids = [u.lower() for u in (adv.service_uuids or [])]
                is_target = (
                    TARGET_BT_NAME.lower() in name.lower()
                    or CC41_SERVICE_UUID in uuids
                    or dev.address.upper().startswith("00:15:83")
                )
                if is_target:
                    display_name = name if name else TARGET_BT_NAME
                    label = f"[BLE] {display_name} ({dev.address})"
                    ble_entries[label] = {"type": "BLE", "target": dev.address, "name": display_name}

            if ble_entries:
                Clock.schedule_once(lambda dt: self._append_ble_ports(ble_entries), 0)
        except Exception as err:
            print("BLE scan error:", err)


    def _append_ble_ports(self, ble_entries):
        if not hasattr(self, "port_spinner"):
            return
        self.port_map.update(ble_entries)
        current_vals = [v for v in self.port_spinner.values if v != "Simulation Mode"]
        for label in ble_entries:
            if label not in current_vals:
                current_vals.insert(0, label)
        current_vals.append("Simulation Mode")
        self.port_spinner.values = current_vals
        if self.port_spinner.text in ("Simulation Mode", "Select COM Port"):
            self.port_spinner.text = next(iter(ble_entries))


    def go_to(self, screen_name):
        previous = self.manager.current
        if previous != screen_name:
            self.navigation_history.append(previous)
        self.manager.current = screen_name
        self.update_navigation()
        if screen_name in self.page_scrollviews:
            Clock.schedule_once(lambda dt: setattr(self.page_scrollviews[screen_name], "scroll_y", 1), 0)

    def go_back(self, instance=None):
        while self.navigation_history:
            previous = self.navigation_history.pop()
            if previous in self.manager.screen_names and previous != self.manager.current:
                self.manager.current = previous
                self.update_navigation()
                return
        self.manager.current = "control"
        self.update_navigation()

    def make_navigation(self):
        nav = BoxLayout(size_hint_y=None, height=dp(70), spacing=dp(5), padding=[dp(7), dp(7)])
        with nav.canvas.before:
            Color(*SOFT_CREAM)
            nav._background = Rectangle()
        nav.bind(pos=lambda w, _: setattr(w._background, 'pos', w.pos),
                 size=lambda w, _: setattr(w._background, 'size', w.size))
        for title, name in (("Control", "control"), ("Graphs", "graph"),
                            ("Presets", "profile"), ("Logs", "logs"), ("About", "about")):
            button = make_button(title, lambda _, n=name: self.go_to(n), LIGHT_TAN)
            button.color = BROWN
            button.font_size = dp(12)
            button.height = dp(50)
            nav.add_widget(button)
        self._nav_bars = getattr(self, "_nav_bars", [])
        self._nav_bars.append(nav)
        return nav

    def update_navigation(self):
        names = ("control", "graph", "profile", "logs", "about")
        for nav in getattr(self, "_nav_bars", []):
            for name, button in zip(names, reversed(nav.children)):
                active = self.manager.current == name
                button.theme_fill = BROWN if active else LIGHT_TAN
                button._fill_color.rgba = button.theme_fill
                button.color = WHITE if active else BROWN

    def make_page(self, title, scroll=True):
        screen = Screen(name=title[1])
        root = BoxLayout(orientation="vertical")
        header = BoxLayout(size_hint_y=None, height=dp(66), padding=[dp(18), 0])
        with header.canvas.before:
            Color(*BROWN)
            header._bg = Rectangle()
        header.bind(pos=lambda w, _: setattr(w._bg, 'pos', w.pos),
                    size=lambda w, _: setattr(w._bg, 'size', w.size))
        if title[1] != "control":
            back = make_button("< Back", self.go_back, LIGHT_TAN)
            back.size_hint_x = None
            back.width = dp(92)
            back.font_size = dp(13)
            header.add_widget(back)
        header.add_widget(Label(text="CENTRIFUGE  /  CONTROL", color=WHITE,
                                font_size=dp(18), bold=True))
        root.add_widget(header)
        if scroll:
            viewport = ScrollView(do_scroll_x=False, bar_width=dp(3), scroll_type=["content", "bars"])
            self.page_scrollviews[title[1]] = viewport
            body = BoxLayout(orientation="vertical", padding=[dp(15), dp(14)], spacing=dp(12),
                             size_hint_y=None)
            body.bind(minimum_height=body.setter("height"))
            viewport.add_widget(body)
            root.add_widget(viewport)
        else:
            body = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
            root.add_widget(body)
        if title[1] != "control":
            page_heading = make_label(title[0].upper(), size=19, height=38)
            page_heading.bold = True
            body.add_widget(page_heading)
        root.add_widget(self.make_navigation())
        screen.add_widget(root)
        self.manager.add_widget(screen)
        return body

    def build_control(self):
        layout = self.make_page(("Dashboard", "control"))
        heading = make_label("MOTOR DASHBOARD", size=14, height=31)
        heading.bold = True
        layout.add_widget(heading)

        card_height = dp(170) if platform != "android" else dp(185)
        connection_card = Card(orientation="vertical", size_hint_y=None, height=card_height)
        self.status_label = make_label("DISCONNECTED  |  UART / Simulation", size=14, height=32)
        self.status_label.bold = True
        self.status_label.color = RED
        connection_card.add_widget(self.status_label)

        if platform != "android":
            port_row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
            self.port_spinner = Spinner(
                text="Select COM Port",
                values=[],
                size_hint_x=0.72,
                font_size=dp(14)
            )
            btn_scan = make_button("Scan", self.refresh_uart_ports, LIGHT_TAN)
            btn_scan.size_hint_x = 0.28
            btn_scan.height = dp(44)
            port_row.add_widget(self.port_spinner)
            port_row.add_widget(btn_scan)
            connection_card.add_widget(port_row)
        else:
            ble_row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
            self.android_ble_spinner = Spinner(
                text="Tap Scan to find BLE devices",
                values=[],
                size_hint_x=0.72,
                font_size=dp(12)
            )
            self.btn_ble_scan = make_button(
                "Scan", self._start_android_bluetooth, LIGHT_TAN
            )
            self.btn_ble_scan.size_hint_x = 0.28
            self.btn_ble_scan.height = dp(44)
            ble_row.add_widget(self.android_ble_spinner)
            ble_row.add_widget(self.btn_ble_scan)
            connection_card.add_widget(ble_row)

        btn_text = "Connect UART" if platform != "android" else "Connect Selected"
        self.btn_connect = make_button(btn_text, self.connect_transport, BROWN)
        connection_card.add_widget(self.btn_connect)
        layout.add_widget(connection_card)

        gauge_card = Card(orientation="vertical", size_hint_y=None, height=dp(215))
        self.gauge = RPMGauge(size_hint_y=None, height=dp(186))
        gauge_card.add_widget(self.gauge)
        layout.add_widget(gauge_card)

        status_grid = GridLayout(cols=2, spacing=dp(9), size_hint_y=None, height=dp(138))
        self.rpm_label = make_label("Current RPM: 0", size=15)
        self.target_label = make_label("Target RPM: 1000", size=15)
        self.pwm_label = make_label("PWM: 0%", size=15)
        self.timer_label = make_label("Elapsed: 0 s", size=15)
        self.fault_label = make_label("Fault: None", size=15)
        self.motor_label = make_label("Motor: Idle", size=15)
        for widget in (self.pwm_label, self.timer_label, self.motor_label, self.fault_label):
            card = Card(orientation="vertical")
            card.set_fill(SOFT_CREAM)
            widget.font_size = dp(14)
            card.add_widget(widget)
            status_grid.add_widget(card)
        layout.add_widget(status_grid)

        preset_card = Card(orientation="vertical", size_hint_y=None, height=dp(84))
        preset_heading = make_label("ACTIVE PRESET", size=13, height=26)
        preset_heading.bold = True
        preset_card.add_widget(preset_heading)
        self.preset_control_label = make_label("Default | 1,000 RPM | 60 seconds", size=15, height=34)
        preset_card.add_widget(self.preset_control_label)
        layout.add_widget(preset_card)

        preset_row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(7))
        for label, rpm in (("1,000", 1000), ("2,000", 2000), ("3,000", 3000)):
            preset_row.add_widget(make_button(label, lambda _, value=rpm: self.set_quick_rpm(value), LIGHT_TAN))
        preset_row.add_widget(make_button("Custom", lambda *_: self.go_to("load"), BROWN))
        layout.add_widget(preset_row)

        actions = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(8))
        self.btn_start = make_button("START", self.confirm_start, GREEN)
        self.btn_stop = make_button("STOP", self.stop_run, RED)
        self.btn_reset = make_button("RESET", self.reset_device, BROWN)
        actions.add_widget(self.btn_start)
        actions.add_widget(self.btn_stop)
        actions.add_widget(self.btn_reset)
        layout.add_widget(actions)

        preview_heading = make_label("LIVE PERFORMANCE PREVIEW", size=15, height=32)
        preview_heading.bold = True
        layout.add_widget(preview_heading)
        graph_card = Card(orientation="vertical", size_hint_y=None, height=dp(190))
        self.mini_graph = LiveGraph(size_hint_y=None, height=dp(159))
        graph_card.add_widget(self.mini_graph)
        layout.add_widget(graph_card)
        layout.add_widget(make_button("Open Full Graph", lambda *_: self.go_to("graph"), BROWN))
        self.update_controls()
        Clock.schedule_once(lambda dt: setattr(self.page_scrollviews["control"], "scroll_y", 1), 0)

    def set_quick_rpm(self, rpm):
        if self.running or self.coasting:
            self.show_message("Run active", "Stop and wait for the motor to settle before changing RPM.")
            return
        if rpm > self.MAX_SAFE_RPM:
            self.show_message("Speed Out of Range", f"Maximum allowed speed is {self.MAX_SAFE_RPM} RPM.")
            return
        self.target_rpm = rpm
        self.current_program = {"name": f"Quick {rpm:,}", "rpm": rpm,
                                "duration": self.current_program["duration"]}
        if self.connected and not self.simulation_mode:
            self.send_command(f"SET SPEED {int(self.target_rpm)}")
        self.refresh_readings()

    def build_profile(self):
        layout = self.make_page(("Saved Presets", "profile"))
        self.profile_summary = make_label("Active profile: Default", height=80)
        layout.add_widget(self.profile_summary)
        layout.add_widget(make_button("Load Saved Preset", lambda *_: self.go_to("load"), BROWN))
        layout.add_widget(make_button("Create New Preset", lambda *_: self.go_to("create"), TAN))
        layout.add_widget(make_button("Save Current Settings", lambda *_: self.go_to("save"), BROWN))

    def build_load(self):
        layout = self.make_page(("Load Preset", "load"))
        self.load_spinner = Spinner(
            text="Select a saved profile", values=[],
            size_hint_y=None, height=dp(48),
            option_cls=PresetSpinnerOption,
            background_normal="", background_down="",
            background_color=LIGHT_TAN, color=BROWN,
            font_size=dp(16)
        )
        layout.add_widget(self.load_spinner)
        layout.add_widget(make_button("Load Selected Profile", self.load_profile))
        layout.add_widget(make_button("Edit Selected Preset", self.edit_selected_profile, LIGHT_TAN))
        layout.add_widget(make_button("Delete Selected Preset", self.confirm_delete_profile, RED))

    def build_create(self):
        layout = self.make_page(("Create Preset", "create"))
        self.profile_name_input = make_input("Profile name")
        self.profile_rpm_input = make_input(f"Target RPM (max {self.MAX_SAFE_RPM})", "1000")
        self.profile_duration_input = make_input("Duration in seconds", "60")
        for field in (self.profile_name_input, self.profile_rpm_input,
                      self.profile_duration_input):
            layout.add_widget(field)
        self.profile_save_button = make_button("Create / Save Profile", self.save_profile)
        layout.add_widget(self.profile_save_button)
        layout.add_widget(make_button("Cancel Editing / New Preset", self.reset_profile_editor, LIGHT_TAN))

    def selected_profile(self):
        selected = self.load_spinner.text
        return next((profile for profile in self.profiles
                     if profile.get("name") == selected), None)

    def edit_selected_profile(self, instance=None):
        if self.running or self.coasting:
            self.show_message("Busy", "Wait for the current run to finish.")
            return
        profile = self.selected_profile()
        if profile is None:
            self.show_message("Select Preset", "Choose a saved preset first.")
            return
        self.editing_profile_name = profile["name"]
        self.profile_name_input.text = profile["name"]
        self.profile_rpm_input.text = str(profile["rpm"])
        self.profile_duration_input.text = str(profile["duration"])
        self.profile_save_button.text = "Save Changes"
        self.go_to("create")

    def reset_profile_editor(self, instance=None):
        self.editing_profile_name = None
        self.profile_name_input.text = ""
        self.profile_rpm_input.text = "1000"
        self.profile_duration_input.text = "60"
        self.profile_save_button.text = "Create / Save Profile"

    def confirm_delete_profile(self, instance=None):
        if self.running or self.coasting:
            self.show_message("Busy", "Wait for the current run to finish.")
            return
        profile = self.selected_profile()
        if profile is None:
            self.show_message("Select Preset", "Choose a saved preset first.")
            return

        content = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        content.add_widget(make_label(f"Delete preset: {profile['name']}?", height=55))
        popup = Popup(title="Confirm Deletion", content=content,
                      size_hint=(0.9, None), height=dp(230),
                      background="", background_color=SOFT_CREAM,
                      title_color=BROWN, separator_color=TAN)

        def delete(_):
            updated = [saved for saved in self.profiles
                       if saved.get("name") != profile["name"]]
            try:
                self.write_json(self.profile_file, updated)
            except OSError as error:
                popup.dismiss()
                self.show_message("Delete Error", str(error))
                return

            popup.dismiss()
            self.profiles = updated
            self.load_spinner.text = "Select a saved profile"
            if self.current_program.get("name") == profile["name"]:
                self.current_program = {"name": "Default", "rpm": 1000, "duration": 60}
                self.target_rpm = 1000
                if self.connected and not self.simulation_mode:
                    self.send_command("SET SPEED 1000")
                    self.send_command("SET TIME 60")
            self.refresh_profiles()
            self.refresh_readings()
            self.show_message("Preset Deleted", "The preset has been removed.")

        content.add_widget(make_button("Delete", delete, RED))
        content.add_widget(make_button("Cancel", lambda *_: popup.dismiss(), LIGHT_TAN))
        popup.open()

    def build_save(self):
        layout = self.make_page(("Save Preset", "save"))
        layout.add_widget(make_label("Save the current settings as a profile."))
        self.save_name_input = make_input("Name for current settings", "My Preset")
        layout.add_widget(self.save_name_input)
        layout.add_widget(make_button("Save Current Settings", self.save_current_profile, GREEN))
        layout.add_widget(make_button("Open Profile Editor", lambda *_: self.go_to("create")))

    def build_graph(self):
        layout = self.make_page(("Live Performance Graph", "graph"), scroll=False)
        self.graph_summary = make_label("LIVE  ·  Preset: Default | Target: 1000 RPM", size=13, height=38)
        layout.add_widget(self.graph_summary)
        self.graph_values = make_label("Actual: 0 RPM | PWM: 0% | Time: 0 s", size=13, height=35)
        layout.add_widget(self.graph_values)
        legend = BoxLayout(size_hint_y=None, height=dp(26), spacing=dp(4),
                           padding=[dp(7), 0])
        for title, shade in (("Actual RPM", GREEN), ("Target RPM", TAN), ("PWM %", RED)):
            legend.add_widget(make_legend_item(title, shade))
        layout.add_widget(legend)
        self.live_graph = LiveGraph(size_hint_y=1)
        self.live_graph.on_selection = self.inspect_graph_point
        layout.add_widget(self.live_graph)
        controls = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(5))
        for label, action in (("Earlier", lambda *_: self.live_graph.pan(-self.live_graph.window_seconds / 2)),
                              ("Later", lambda *_: self.live_graph.pan(self.live_graph.window_seconds / 2)),
                              ("Zoom +", lambda *_: self.live_graph.zoom(.5)),
                              ("Zoom -", lambda *_: self.live_graph.zoom(2)),
                              ("Live", lambda *_: self.restore_graph_follow())):
            button = make_button(label, action, BROWN)
            button.font_size = dp(11)
            controls.add_widget(button)
            if label == "Live":
                self.graph_live_button = button
        layout.add_widget(controls)
        layout.add_widget(make_label("Drag to review  |  Tap to inspect a point", size=12, height=24))

    def restore_graph_follow(self):
        self.live_graph.show_live()
        self.update_graph_follow_button()

    def update_graph_follow_button(self):
        if not hasattr(self, "graph_live_button"):
            return
        following = self.live_graph.follow_live
        self.graph_live_button.theme_fill = GREEN if following and not self.viewing_saved_run else (TAN if following else BROWN)
        self.graph_live_button._fill_color.rgba = self.graph_live_button.theme_fill
        self.graph_live_button.color = WHITE
        self.graph_live_button.text = "Latest" if self.viewing_saved_run else "Live"

    def inspect_graph_point(self, point):
        t, rpm, target, pwm = point
        self.graph_values.text = (f"At {t:.1f}s: Actual {rpm:.0f} RPM | "
                                  f"Target {target:.0f} RPM | PWM {pwm:.1f}%")

    def build_logs(self):
        layout = self.make_page(("Run History", "logs"))
        self.logs_summary = make_label("No completed runs yet", height=65)
        layout.add_widget(self.logs_summary)
        self.log_spinner = Spinner(text="Select a saved run", values=[], size_hint_y=None, height=dp(48))
        layout.add_widget(self.log_spinner)
        layout.add_widget(make_button("View Run Graph", self.view_saved_run))
        layout.add_widget(make_button("Export Run Summary to CSV", self.export_logs))
        layout.add_widget(make_button("Export Selected Run Readings to CSV", self.export_run_samples))
        self.log_detail = make_label("Run details will appear here", size=13, height=120)
        layout.add_widget(self.log_detail)

    def build_info(self):
        layout = self.make_page(("Information", "info"))
        layout.spacing = dp(10)

        def paragraph(text, size=15, bold=False):
            return make_wrapped_label(text, size=size, bold=bold)

        intro = Card(orientation="vertical", size_hint_y=None)
        intro.bind(minimum_height=intro.setter("height"))
        intro.add_widget(paragraph("How the System Works", 19, True))
        intro.add_widget(paragraph("Group 10 | EE-2583-0A1", 15, True))
        intro.add_widget(paragraph("Class: EE-2583 | Section: 0A1", 14))
        intro.add_widget(paragraph("Team Members", 15, True))
        intro.add_widget(paragraph(
            "Abisola Agboola\nQuinton Casburn\nAiden Castillo\nFielding Zogg",
            14,
        ))
        intro.add_widget(paragraph(
            "Firmware reference: master, Nov 18, 2026 (83c8970). "
            "App reference: combined Android version. Tap a topic to expand.",
            12,
        ))
        layout.add_widget(intro)

        topics = [
            (
                "System Architecture",
                "The PIC16F1829 microcontroller runs at 4 MHz. It handles UART commands, "
                "tachometer interrupts, motor PWM, timing, rotary controls and the I2C OLED "
                "display. The Kivy app provides remote controls and displays received telemetry.",
                "Firmware/.vscode/Firmware.mplab.json; main.c; config.h",
            ),
            (
                "Communication Protocol",
                "UART operates at 9600 baud. The app includes UART and Bluetooth connection "
                "paths, including CC41-A BLE support. Firmware commands: SET SPEED, SET TIME, "
                "START, STOP, RESET and STATUS. Commands are terminated by a newline or "
                "carriage return. Telemetry includes RPM, PWM (0-255 scaled value), TRGT "
                "(editable speed), ENC (active speed), STAGE (running flag) and TIME (seconds "
                "remaining). Bluetooth hardware operation is not verified here.",
                "Firmware/include/uart.c; Firmware/main.c; python/android.py",
            ),
            (
                "Motor Control Algorithm",
                "The smart_fan_control() routine calculates error = active target RPM - measured "
                "RPM. It adjusts PWM using proportional and derivative terms; integral gain is "
                "zero in this revision. Targets at or below 600 RPM use reduced gains and a "
                "+/-50 RPM deadband. Adjustments and PWM output are bounded. CCP2 and Timer2 "
                "generate the motor PWM signal.",
                "Firmware/include/pwm.h",
            ),
            (
                "Tachometer & Rotary Encoders",
                "RA5 rising-edge interrupts count tachometer pulses. Timer1 provides a nominal "
                "100 ms sampling interval. Instantaneous RPM = pulse count x 300. After the "
                "first nonzero reading, the firmware filters speed using 85% previous RPM and "
                "15% new RPM. Two separate rotary encoders adjust speed in 100 RPM steps and "
                "duration in 10-second steps; the physical duration setting is capped at "
                "3600 seconds.",
                "Firmware/main.c; Firmware/include/encoder.c and encoder.h",
            ),
            (
                "Operating States",
                "The firmware defines IDLE, RUNNING, COMPLETE and FAULT. START copies editable "
                "speed and duration into the active configuration. Timer1 decrements remaining "
                "time once per second while running. When time reaches zero, the state becomes "
                "COMPLETE. STOP returns to IDLE; RESET also clears the active configuration. "
                "Non-running states command zero PWM. FAULT is defined, but automatic fault "
                "detection is not demonstrated in this snapshot.",
                "Firmware/include/state.c and state.h; Firmware/main.c",
            ),
            (
                "Safety & Limits",
                "UART rejects requested speeds above 4500 RPM; the physical speed knob has the "
                "same configured limit. RB7 low invokes centrifuge_stop() in the main loop. "
                "Instantaneous RPM readings above 9000 are excluded from the running feedback "
                "update; this is not an automatic overspeed shutdown. The code does not "
                "establish a certified safe mechanical speed, lid interlock or imbalance "
                "detection.",
                "Firmware/main.c; Firmware/include/uart.c and encoder.h",
            ),
            (
                "Simulation Mode",
                "The app starts simulated runs at zero RPM and moves the displayed speed toward "
                "the target each update. Simulated PWM is based on the ratio of current to "
                "target RPM. After stopping, simulated RPM decreases at 500 RPM per second. "
                "This is a software approximation, not the firmware feedback algorithm or "
                "measured motor behavior.",
                "android_combined.py: start_run(), update_simulation()",
            ),
            (
                "Data Management",
                "The app stores presets and run history in local JSON files. Run records include "
                "timestamp, profile, target and peak RPM, duration, fault and stop reason. Graph "
                "samples record time, RPM, target RPM and PWM. Saved runs can be reviewed and "
                "exported to CSV.",
                "android_combined.py: load_data(), finish_run(), graph and export methods",
            ),
        ]

        for heading, description, source in topics:
            section = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
            section.bind(minimum_height=section.setter("height"))
            detail = Card(orientation="vertical", size_hint_y=None, height=0)
            detail.bind(minimum_height=detail.setter("height"))

            def toggle(
                button,
                panel=detail,
                group=section,
                body=description,
                ref=source,
                title=heading,
            ):
                if panel.parent is group:
                    group.remove_widget(panel)
                    panel.clear_widgets()
                    panel.height = 0
                    button.text = "+ " + title
                else:
                    panel.add_widget(paragraph(body))
                    panel.add_widget(paragraph("Source: " + ref, 12))
                    group.add_widget(panel)
                    button.text = "- " + title

            button = make_button("+ " + heading, toggle, BROWN)
            button.bind(
                width=lambda w, v: setattr(
                    w, "text_size", (max(dp(1), v - dp(16)), None)
                )
            )
            button.halign = "center"
            button.valign = "middle"
            button.bind(
                texture_size=lambda w, v: setattr(
                    w, "height", max(dp(48), v[1] + dp(16))
                )
            )
            section.add_widget(button)
            layout.add_widget(section)

    def build_about(self):
        layout = self.make_page(("About Centrifuge Controller", "about"))
        intro = Card(orientation="vertical", size_hint_y=None)
        intro.bind(minimum_height=intro.setter("height"))
        intro.add_widget(make_wrapped_label(
            "Centrifuge Controller | UART, Bluetooth & Simulation",
            size=18,
            bold=True,
        ))
        intro.add_widget(make_wrapped_label("Group 10 | EE-2583-0A1", size=15, bold=True))
        intro.add_widget(make_wrapped_label("Class: EE-2583 | Section: 0A1", size=14))
        intro.add_widget(make_wrapped_label("Team Members", size=15, bold=True))
        intro.add_widget(make_wrapped_label(
            "Abisola Agboola\nQuinton Casburn\nAiden Castillo\nFielding Zogg",
            size=14,
        ))
        layout.add_widget(intro)
        layout.add_widget(make_button("System Information", lambda *_: self.go_to("info"), BROWN))

        storage = Card(orientation="vertical", size_hint_y=None)
        storage.bind(minimum_height=storage.setter("height"))
        storage.add_widget(make_wrapped_label("Version 0.5 - Firmware UART Protocol", size=14))
        storage.add_widget(make_wrapped_label(
            "Profiles and run logs are saved locally on this device.",
            size=13,
        ))
        storage.add_widget(make_wrapped_label(
            "Data folder: " + self.storage_dir,
            size=12,
            color=MUTED_BROWN,
        ))
        layout.add_widget(storage)

    def load_data(self):
        self.profiles = []
        self.run_history = []
        for filename, attribute in ((self.profile_file, "profiles"), (self.log_file, "run_history")):
            if os.path.exists(filename):
                try:
                    with open(filename, "r", encoding="utf-8") as file:
                        data = json.load(file)
                    if isinstance(data, list):
                        setattr(self, attribute, [item for item in data if isinstance(item, dict)])
                except (OSError, ValueError, TypeError) as error:
                    print("Could not load", filename, error)

    def write_json(self, path, data):
        temp_path = path + ".tmp"
        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)
        os.replace(temp_path, path)

    def run_label(self, index, run):
        return f"{index + 1}: {run.get('timestamp', 'Unknown')} | {run.get('profile', 'Default')}"

    def refresh_logs(self):
        self.logs_summary.text = f"Saved runs: {len(self.run_history)}"
        self.log_spinner.values = [self.run_label(i, r) for i, r in enumerate(self.run_history)]
        if self.run_history:
            latest = self.run_history[-1]
            self.log_detail.text = (f"Latest: {latest.get('profile', 'Default')} | "
                                    f"Target {latest.get('target_rpm', 0)} RPM | "
                                    f"Peak {latest.get('max_rpm', 0)} RPM | "
                                    f"Duration {latest.get('duration_seconds', 0)} s | "
                                    f"Reason: {latest.get('stop_reason', 'Stopped')}")

    def selected_run(self):
        choices = list(self.log_spinner.values)
        if self.log_spinner.text not in choices:
            self.show_message("Choose a Run", "Select a saved run from the menu first.")
            return None
        return self.run_history[choices.index(self.log_spinner.text)]

    def view_saved_run(self, instance):
        run = self.selected_run()
        if run is None:
            return
        samples = run.get("samples", [])
        if not samples:
            self.show_message("No Graph Data", "This older run has no recorded graph samples.")
            return
        self.viewing_saved_run = True
        self.live_graph.selected = None
        self.mini_graph.set_samples([])
        self.live_graph.set_samples(samples)
        self.live_graph.show_live()
        self.graph_summary.text = (f"SAVED  ·  {run.get('profile', 'Default')} | "
                                   f"Target: {run.get('target_rpm', 0)} RPM | "
                                   f"Duration: {run.get('duration_seconds', 0)} s")
        self.graph_values.text = "Saved run - drag to scroll, tap to inspect values"
        self.go_to("graph")
        self.update_graph_follow_button()

    def export_run_samples(self, instance):
        run = self.selected_run()
        if run is None:
            return
        samples = run.get("samples", [])
        if not samples:
            self.show_message("No Samples", "This run has no saved graph readings.")
            return
        path = os.path.join(self.storage_dir, "run_readings_export.csv")
        try:
            with open(path, "w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["elapsed_seconds", "actual_rpm", "target_rpm", "pwm_percent", "preset"])
                for t, rpm, target, pwm in samples:
                    writer.writerow([t, rpm, target, pwm, run.get("profile", "Default")])
        except OSError as error:
            self.show_message("Export Error", str(error))
            return
        self.show_message("CSV Saved", "Saved to: " + path)

    def save_current_profile(self, instance):
        if self.running or self.coasting:
            self.show_message("Busy", "Wait for the current run to finish.")
            return
        name = self.save_name_input.text.strip()
        if not name:
            self.show_message("Name Required", "Enter a name for your preset.")
            return
        profile = {"name": name, "rpm": int(self.target_rpm),
                   "duration": int(self.current_program["duration"])}
        self.persist_profile(profile)

    def persist_profile(self, profile, replace_name=None):
        updated = [
            saved for saved in self.profiles
            if saved.get("name") != profile["name"]
            and (replace_name is None or saved.get("name") != replace_name)
        ]
        updated.append(profile)
        try:
            self.write_json(self.profile_file, updated)
        except OSError as error:
            self.show_message("Save Error", str(error))
            return False
        self.profiles = updated
        self.current_program = profile.copy()
        self.target_rpm = profile["rpm"]
        self.refresh_profiles()
        self.refresh_readings()
        self.show_message("Preset Saved", f"Saved to: {self.profile_file}")
        return True

    def handle_uart_line(self, raw_line):
        """Parse telemetry and command acknowledgments matching device C firmware."""
        print(f"[UART RX] <- {raw_line}")

        # 1. Telemetry frame:
        # RPM:%u,PWM:%u,TRGT:%u,ENC:%u,STAGE:%d,TIME:%lu
        if raw_line.startswith("RPM:") and "," in raw_line:
            fields = {}
            for item in raw_line.split(","):
                if ":" in item:
                    k, v = item.split(":", 1)
                    fields[k.strip().upper()] = v.strip()

            try:
                if "RPM" in fields:
                    self.current_rpm = float(fields["RPM"])
                if "PWM" in fields:
                    # 0-255 range for PWM value
                    self.pwm = float(fields["PWM"])
                if "TRGT" in fields:
                    trgt_val = int(float(fields["TRGT"]))
                    if trgt_val > 0:
                        self.target_rpm = trgt_val
                if "ENC" in fields:
                    self.encoder_target_rpm = int(float(fields["ENC"]))
                if "TIME" in fields:
                    rem = float(fields["TIME"])
                    self.time_remaining = rem
                    if self.running:
                        dur = float(self.current_program["duration"])
                        self.elapsed_time = max(0.0, dur - rem)
                if "STAGE" in fields:
                    stage = int(fields["STAGE"])
                    prev_stage = self.device_stage
                    self.device_stage = stage
                    # Device reports STAGE:1 when running, STAGE:0 when stopped/idle
                    if stage == 1 and not self.running:
                        self.running = True
                        self.coasting = False
                        if self.run_started_at is None:
                            self.run_started_at = datetime.now().isoformat(timespec="seconds")
                        self.update_controls()
                    elif stage == 0 and self.running:
                        # Firmware transitioned from running to stopped (timer completed or stopped on hardware)
                        reason = "Timer completed" if self.time_remaining <= 0 else "Device stopped"
                        self.finish_run(reason, send_stop_cmd=False)
            except ValueError as err:
                print("Telemetry parse warning:", err, raw_line)
            return

        # 2. Firmware error responses (e.g., ERR SPEED_RANGE)
        if raw_line.startswith("ERR "):
            err_msg = raw_line[4:].strip()
            self.fault = err_msg
            self.show_message("Device Error", f"Controller reported: {err_msg}")
            self.update_controls()
            return

        # 3. Firmware OK responses
        if raw_line.startswith("OK "):
            ack = raw_line[3:].strip()
            if ack == "RESET":
                self.fault = None
                self.running = False
                self.coasting = False
                self.current_rpm = 0.0
                self.pwm = 0.0
                self.elapsed_time = 0.0
                self.update_controls()
            elif ack == "STOP":
                if self.running:
                    self.finish_run("Manual STOP", send_stop_cmd=False)
            return

        # 4. STATUS response: STATE <name> SPEED <u16> TIME <lu> RPM <u16>
        if raw_line.startswith("STATE "):
            tokens = raw_line.split()
            try:
                if "SPEED" in tokens:
                    self.target_rpm = int(tokens[tokens.index("SPEED") + 1])
                if "TIME" in tokens:
                    self.time_remaining = float(tokens[tokens.index("TIME") + 1])
                if "RPM" in tokens:
                    self.current_rpm = float(tokens[tokens.index("RPM") + 1])
            except (ValueError, IndexError):
                pass

    def read_uart_telemetry(self):
        """Poll serial buffer and process complete CRLF/LF lines."""
        if self.uart_serial is None or not self.uart_serial.is_open:
            return
        try:
            while self.uart_serial.in_waiting > 0:
                raw_line = self.uart_serial.readline().decode("utf-8", errors="ignore").strip()
                if raw_line:
                    self.handle_uart_line(raw_line)
        except Exception as error:
            print("Serial/BT read error:", error)
            self.close_transport()
            self.connected = False
            self.running = False
            self.coasting = False
            self.update_controls()
            self.show_message("Connection Lost", str(error))

    def update_simulation(self, dt):
        dt = min(max(dt, 0), 0.5)

        if not self.simulation_mode and self.transport_type in ("UART", "BT_SERIAL"):
            self.read_uart_telemetry()

        if self.running and self.connected and not self.fault:
            if self.simulation_mode:
                difference = self.target_rpm - self.current_rpm
                self.current_rpm += difference * min(dt * 2, 1)
                self.pwm = min(100.0, (self.current_rpm / self.target_rpm) * 100) if self.target_rpm else 0.0
                self.elapsed_time += dt
                self.time_remaining = max(0.0, self.current_program["duration"] - self.elapsed_time)
                if self.elapsed_time >= self.current_program["duration"]:
                    self.finish_run("Timer completed")
            else:
                # In UART mode, track elapsed time locally if TIME field wasn't updated, and record peak RPM
                self.max_rpm = max(self.max_rpm, self.current_rpm)
            if self.simulation_mode:
                self.max_rpm = max(self.max_rpm, self.current_rpm)

        elif self.coasting:
            if self.simulation_mode:
                self.current_rpm = max(0.0, self.current_rpm - 500 * dt)
                self.pwm = 0.0

        else:
            if self.simulation_mode:
                self.pwm = 0.0

        if self.running or self.coasting:
            self.graph_time += dt
            self.graph_samples.append((round(self.graph_time, 2), round(self.current_rpm, 2),
                                       float(self.target_rpm), round(self.pwm, 2)))
            if not self.viewing_saved_run:
                self.live_graph.set_samples(self.graph_samples)
            self.mini_graph.set_samples(self.graph_samples)
            if self.coasting and self.current_rpm <= 5.0:
                self.current_rpm = 0.0
                self.coasting = False
                self.save_completed_run()
                self.update_controls()

        self.refresh_readings()

    def refresh_readings(self):
        self.update_graph_follow_button()
        if self.simulation_mode:
            mode_tag = "Simulation"
            gauge_caption = "SIMULATED SPEED"
        elif self.transport_type == "BT_SERIAL":
            mode_tag = f"{TARGET_BT_NAME} ({self.uart_port_name})"
            gauge_caption = f"{TARGET_BT_NAME} SPEED ({self.uart_port_name})"
        elif self.transport_type == "BLE":
            mode_tag = f"BLE {self.uart_port_name}"
            gauge_caption = f"BLE {self.uart_port_name}"
        else:
            mode_tag = f"UART ({self.uart_port_name})"
            gauge_caption = f"UART SPEED ({self.uart_port_name})"

        self.rpm_label.text = f"Current RPM: {self.current_rpm:.0f}"
        self.gauge.update(self.current_rpm, self.target_rpm, gauge_caption)
        self.motor_label.text = "Motor: Running" if self.running else ("Motor: Slowing" if self.coasting else "Motor: Idle")

        if self.running:
            self.status_label.text = f"RUNNING  |  {mode_tag}"
            self.status_label.color = GREEN
        elif self.coasting:
            self.status_label.text = f"SLOWING DOWN  |  {mode_tag}"
            self.status_label.color = TAN
        elif self.connected:
            self.status_label.text = f"CONNECTED  |  {mode_tag}"
            self.status_label.color = GREEN
        else:
            self.status_label.text = "DISCONNECTED  |  Select port & connect"
            self.status_label.color = RED

        self.preset_control_label.text = f"{self.current_program['name']} | {self.target_rpm:,} RPM | {self.current_program['duration']} s"
        self.target_label.text = f"Target RPM: {self.target_rpm:.0f}"
        self.pwm_label.text = f"PWM: {self.pwm:.0f}%" if not self.simulation_mode else f"PWM: {self.pwm:.1f}%"

        if self.simulation_mode:
            self.timer_label.text = f"Elapsed: {self.elapsed_time:.1f} s"
        else:
            self.timer_label.text = f"Rem: {self.time_remaining:.0f} s"

        self.fault_label.text = f"Fault: {self.fault or 'None'}"
        if self.viewing_saved_run:
            return
        self.graph_summary.text = (f"LIVE  ·  Preset: {self.current_program['name']} | "
                                   f"Target: {self.target_rpm:.0f} RPM | "
                                   f"Duration: {self.current_program['duration']} s")
        if self.live_graph.selected is None or self.live_graph.follow_live:
            self.graph_values.text = (f"Actual: {self.current_rpm:.0f} RPM | "
                                      f"PWM: {self.pwm:.1f}% | Time: {self.graph_time:.1f} s")

    def update_controls(self):
        self.btn_start.disabled = not self.connected or self.running or self.coasting or bool(self.fault)
        self.btn_stop.disabled = not self.running
        if hasattr(self, "btn_reset"):
            self.btn_reset.disabled = not self.connected or self.running
            self.btn_reset.disabled_color = BROWN
            self.btn_reset.background_disabled_normal = ""
        self.btn_start.disabled_color = BROWN
        self.btn_stop.disabled_color = BROWN
        self.btn_start.background_disabled_normal = ""
        self.btn_stop.background_disabled_normal = ""

    def show_message(self, title, message):
        Popup(title=title, content=make_label(message, height=130),
              size_hint=(0.9, None), height=dp(230)).open()

    def confirm_start(self, instance):
        if not self.connected or self.running or self.coasting or self.fault:
            return
        mode_desc = "simulated centrifuge" if self.simulation_mode else f"centrifuge on {self.uart_port_name}"
        content = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        content.add_widget(make_label(f"Start the {mode_desc}?", height=70))
        popup = Popup(title="Confirm Start", content=content,
                      size_hint=(0.9, None), height=dp(230))

        def proceed(_):
            popup.dismiss()
            self.start_run()

        content.add_widget(make_button("Confirm START", proceed, GREEN))
        content.add_widget(make_button("Cancel", lambda *_: popup.dismiss()))
        popup.open()

    def start_run(self):
        self.viewing_saved_run = False
        self.running = True
        self.coasting = False
        self.run_started_at = datetime.now().isoformat(timespec="seconds")
        self.elapsed_time = 0.0
        self.time_remaining = float(self.current_program["duration"])
        self.max_rpm = 0.0
        self.current_rpm = 0.0
        self.graph_samples = []
        self.graph_time = 0.0
        self.live_graph.selected = None
        self.mini_graph.set_samples([])
        self.live_graph.set_samples([])
        self.live_graph.show_live()
        self.update_graph_follow_button()
        self.refresh_readings()
        self.update_controls()

        # Match firmware uart_command_handler() commands exactly
        self.send_command(f"SET SPEED {int(self.target_rpm)}")
        time.sleep(1)
        self.send_command(f"SET TIME {int(self.current_program['duration'])}")
        time.sleep(1)
        self.send_command("START")

    def stop_run(self, instance):
        if self.running:
            self.finish_run("Manual STOP", send_stop_cmd=True)

    def reset_device(self, instance):
        if self.running:
            self.show_message("Busy", "Stop the centrifuge before sending RESET.")
            return
        self.fault = None
        self.coasting = False
        self.current_rpm = 0.0
        self.pwm = 0.0
        self.elapsed_time = 0.0
        self.time_remaining = float(self.current_program["duration"])
        self.send_command("RESET")
        self.update_controls()
        self.refresh_readings()

    def finish_run(self, reason="Stopped", send_stop_cmd=True):
        if not self.running:
            return
        self.running = False
        self.coasting = True
        self.pending_run = {
            "timestamp": self.run_started_at or datetime.now().isoformat(timespec="seconds"),
            "profile": self.current_program["name"],
            "target_rpm": self.target_rpm,
            "max_rpm": round(self.max_rpm, 1),
            "duration_seconds": round(self.elapsed_time, 1),
            "fault": self.fault or "None",
            "stop_reason": reason,
        }
        if send_stop_cmd:
            self.send_command("STOP")
        self.update_controls()

    def save_completed_run(self):
        if self.pending_run is None:
            return
        record = self.pending_run
        record["samples"] = [list(p) for p in self.graph_samples]
        record["coast_down_seconds"] = round(max(0, self.graph_time - self.elapsed_time), 1)
        self.run_history.append(record)
        self.pending_run = None
        try:
            self.write_json(self.log_file, self.run_history)
        except OSError as error:
            self.show_message("Log Save Error", str(error))
        self.refresh_logs()

    def refresh_profiles(self):
        names = [p.get("name", "Unnamed") for p in self.profiles if isinstance(p, dict)]
        self.load_spinner.values = names
        self.profile_summary.text = (f"Active profile: {self.current_program['name']}\n"
                                     f"Saved profiles: {len(names)}")
        self.refresh_logs()

    def save_profile(self, instance):
        try:
            name = self.profile_name_input.text.strip()
            rpm = int(self.profile_rpm_input.text)
            duration = int(self.profile_duration_input.text)
            if not name or rpm <= 0 or duration <= 0:
                raise ValueError
            if rpm > self.MAX_SAFE_RPM:
                self.show_message("Speed Out of Range", f"Firmware max speed is {self.MAX_SAFE_RPM} RPM.")
                return
        except ValueError:
            self.show_message("Invalid Profile", f"Enter a name, RPM (1-{self.MAX_SAFE_RPM}), and positive duration.")
            return
        if self.running or self.coasting:
            self.show_message("Busy", "Wait for the current run to finish.")
            return
        profile = {"name": name, "rpm": rpm, "duration": duration}
        old_name = self.editing_profile_name
        if old_name and old_name != name:
            if any(saved.get("name") == name for saved in self.profiles):
                self.show_message("Duplicate Name", "A preset with that name already exists.")
                return
        if not self.persist_profile(profile, replace_name=old_name):
            return
        self.reset_profile_editor()
        self.go_to("profile")

    def load_profile(self, instance):
        selected = self.load_spinner.text
        for profile in self.profiles:
            if profile.get("name") == selected:
                if self.running or self.coasting:
                    self.show_message("Busy", "Stop the current run before loading a profile.")
                    return
                self.current_program = profile.copy()
                self.target_rpm = min(self.MAX_SAFE_RPM, int(profile["rpm"]))
                if self.connected and not self.simulation_mode:
                    self.send_command(f"SET SPEED {int(self.target_rpm)}")
                    self.send_command(f"SET TIME {int(self.current_program['duration'])}")
                self.refresh_profiles()
                self.refresh_readings()
                self.go_to("control")
                return
        self.show_message("No Selection", "Choose a saved profile first.")

    def export_logs(self, instance):
        if not self.run_history:
            self.show_message("No Runs", "There are no completed runs to export.")
            return
        path = os.path.join(self.storage_dir, "runs_export.csv")
        columns = ["timestamp", "profile", "target_rpm", "max_rpm", "duration_seconds", "fault"]
        try:
            with open(path, "w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=columns + ["stop_reason", "coast_down_seconds"], extrasaction="ignore")
                writer.writeheader()
                writer.writerows(self.run_history)
        except OSError as error:
            self.show_message("Export Error", str(error))
            return
        self.show_message("CSV Exported", f"Saved to: {path}")

    def connect_transport(self, instance):
        if platform == "android":
            self._connect_selected_android_device()
            return

        self.close_transport()
        selected_label = self.port_spinner.text if hasattr(self, "port_spinner") else ""
        port_info = self.port_map.get(selected_label, {"type": "SIM", "target": None})

        # 1. Simulation Mode
        if port_info["type"] == "SIM":
            self.simulation_mode = True
            self.transport_type = "SIM"
            self.connected = True
            self.btn_connect.text = "Reconnect Simulation"
            self.update_controls()
            self.refresh_readings()
            return

        # 2. BLE Device (CC41-A via bleak)
        if port_info["type"] == "BLE":
            if BleakClient is None:
                self.show_message("bleak Not Found", "Install bleak (`pip install bleak`) to use BLE.")
                return
            self.btn_connect.text = f"Connecting {TARGET_BT_NAME}..."
            threading.Thread(target=self._connect_ble_thread, args=(port_info,), daemon=True).start()
            return

        # 3. USB UART or Bluetooth COM Port
        if serial is None:
            self.simulation_mode = True
            self.transport_type = "SIM"
            self.connected = True
            self.btn_connect.text = "Reconnect Simulation"
            self.show_message("pyserial Not Found", "Install pyserial (`pip install pyserial`) to use UART/Bluetooth.")
            self.update_controls()
            self.refresh_readings()
            return

        com_port = port_info["target"]
        try:
            self.uart_serial = serial.Serial(com_port, baudrate=self.UART_BAUD, timeout=0.05)
            self.uart_port_name = com_port
            self.transport_type = port_info["type"]
            self.simulation_mode = False
            self.connected = True
            self.fault = None
            self.btn_connect.text = f"Reconnect ({com_port})"
            self.send_command(f"SET SPEED {int(self.target_rpm)}")
            self.send_command(f"SET TIME {int(self.current_program['duration'])}")
            self.send_command("STATUS")
        except Exception as error:
            self.uart_serial = None
            self.uart_port_name = None
            self.simulation_mode = True
            self.connected = False
            self.show_message("Connection Error", f"Could not open {com_port}: {error}")

        self.update_controls()
        self.refresh_readings()

    def _android_bluetooth_permissions(self):
        if Build.SDK_INT >= 31:
            return [
                Manifest.BLUETOOTH_SCAN,
                Manifest.BLUETOOTH_CONNECT,
                Manifest.ACCESS_FINE_LOCATION
            ]
        return [Manifest.ACCESS_FINE_LOCATION]

    def _start_android_bluetooth(self, *_):
        if platform != "android":
            return
        try:
            self.android_ble_devices = {}
            self._android_ble_target_found = False
            self.android_ble_spinner.values = []
            self.android_ble_spinner.text = "Scanning for BLE devices..."
            self.connected = False
            self.simulation_mode = True
            self.transport_type = "SIM"
            self.update_controls()
            self.refresh_readings()
            if self._android_ble_controller is not None:
                self._android_ble_controller.close()
                self._android_ble_controller = None
                self._android_ble_listener = None
            permissions = self._android_bluetooth_permissions()
            missing = [
                permission for permission in permissions
                if mActivity.checkSelfPermission(permission) != PackageManager.PERMISSION_GRANTED
            ]
            if missing:
                mActivity.requestPermissions(missing, 4101)
                self.btn_ble_scan.text = "Allow access"
                return

            AndroidBluetoothController = autoclass(
                'org.ee2583.centrifuge.BluetoothController'
            )
            self._android_ble_listener = _create_android_ble_listener(self)
            self._android_ble_controller = AndroidBluetoothController(
                mActivity, self._android_ble_listener
            )
            self._android_ble_controller.startScan()
            self._android_ble_scan_started = True
            self.btn_ble_scan.text = "Scanning..."
            Clock.schedule_once(self._android_ble_scan_timeout, 15)
        except Exception as error:
            self._on_android_ble_error(str(error))

    def _android_ble_scan_timeout(self, _dt):
        if not self._android_ble_scan_started:
            return
        try:
            self._android_ble_controller.stopScan()
        except Exception as error:
            print("Error stopping Bluetooth scan:", error)
        self._android_ble_scan_started = False
        self.btn_ble_scan.text = "Scan Again"
        if self.android_ble_devices:
            self.android_ble_spinner.text = next(iter(self.android_ble_devices))
        else:
            self.android_ble_spinner.text = "No BLE devices found"
            self.show_message(
                "No BLE Devices Found",
                "No Bluetooth LE advertisements were detected. Keep the device powered on and scan again."
            )

    def _on_android_ble_device_found(self, name, address):
        if self._android_ble_target_found:
            return
        display_name = str(name or "").strip() or "Unnamed BLE device"
        is_target_name = TARGET_BT_NAME.casefold() in display_name.casefold()
        normalized_address = str(address or "").replace(":", "").replace("-", "").upper()
        is_target = is_target_name or normalized_address == TARGET_BT_ADDRESS
        if is_target:
            self._android_ble_target_found = True
            if not is_target_name:
                display_name = TARGET_BT_NAME
            self.android_ble_devices.clear()
            self._android_ble_scan_started = False
            self.btn_ble_scan.text = "Scan Again"
        label = f"{display_name} [{address}]"
        selected = self.android_ble_spinner.text
        for existing_label, existing_address in list(self.android_ble_devices.items()):
            if existing_address == address and existing_label != label:
                del self.android_ble_devices[existing_label]
        self.android_ble_devices[label] = address
        labels = sorted(self.android_ble_devices)
        self.android_ble_spinner.values = labels
        if selected not in labels:
            self.android_ble_spinner.text = label

    def _connect_selected_android_device(self):
        selected = self.android_ble_spinner.text
        address = self.android_ble_devices.get(selected)
        if address is None:
            self.show_message("Select a Device", "Scan for BLE devices, then select one to connect.")
            return
        if self._android_ble_controller is None:
            self.show_message("Scan Required", "Scan for devices before connecting.")
            return
        self._android_ble_scan_started = False
        self.uart_port_name = selected.split(" [", 1)[0]
        self.btn_connect.text = f"Connecting {self.uart_port_name}..."
        try:
            self._android_ble_controller.connect(address)
        except Exception as error:
            self._on_android_ble_error(str(error))

    def _on_android_ble_connected(self):
        self._android_ble_scan_started = False
        self.uart_port_name = self.uart_port_name or TARGET_BT_NAME
        self.transport_type = "BLE"
        self.simulation_mode = False
        self.connected = True
        self.fault = None
        self.btn_connect.text = f"Reconnect ({self.uart_port_name})"
        self.update_controls()
        self.refresh_readings()
        self.send_command(f"SET SPEED {int(self.target_rpm)}")
        self.send_command(f"SET TIME {int(self.current_program['duration'])}")
        self.send_command("STATUS")

    def _on_android_ble_data(self, data):
        self.ble_rx_buffer += data.decode("utf-8", errors="ignore")
        while "\n" in self.ble_rx_buffer:
            line, self.ble_rx_buffer = self.ble_rx_buffer.split("\n", 1)
            clean = line.strip()
            if clean:
                Clock.schedule_once(lambda dt, l=clean: self.handle_uart_line(l), 0)

    def _on_android_ble_error(self, message):
        Clock.schedule_once(lambda dt: self._on_ble_disconnected(message), 0)

    def _connect_ble_thread(self, port_info):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self.ble_loop = loop
        try:
            loop.run_until_complete(self._ble_session(port_info))
        except Exception as err:
            Clock.schedule_once(lambda dt: self._on_ble_disconnected(str(err)), 0)
        finally:
            loop.close()

    async def _ble_session(self, port_info):
        def on_rx(sender, data):
            self.ble_rx_buffer += data.decode("utf-8", errors="ignore")
            while "\n" in self.ble_rx_buffer:
                line, self.ble_rx_buffer = self.ble_rx_buffer.split("\n", 1)
                clean = line.strip()
                if clean:
                    Clock.schedule_once(lambda dt, l=clean: self.handle_uart_line(l), 0)

        async with BleakClient(port_info["target"]) as client:
            self.ble_client = client
            await client.start_notify(CC41_CHAR_UUID, on_rx)
            Clock.schedule_once(lambda dt: self._on_ble_connected(port_info["name"]), 0)
            while client.is_connected:
                await asyncio.sleep(0.2)

    def _on_ble_connected(self, device_name):
        self.uart_port_name = device_name
        self.transport_type = "BLE"
        self.simulation_mode = False
        self.connected = True
        self.fault = None
        self.btn_connect.text = f"Reconnect ({device_name})"
        self.update_controls()
        self.refresh_readings()
        self.send_command(f"SET SPEED {int(self.target_rpm)}")
        self.send_command(f"SET TIME {int(self.current_program['duration'])}")
        self.send_command("STATUS")

    def _on_ble_disconnected(self, err_msg):
        if platform == "android":
            if self._android_ble_controller is not None:
                try:
                    self._android_ble_controller.close()
                except Exception as error:
                    print("Error closing Bluetooth:", error)
            self._android_ble_controller = None
            self._android_ble_listener = None
        self.ble_client = None
        self.connected = False
        self.running = False
        self.coasting = False
        self.simulation_mode = True
        self.transport_type = "SIM"
        if platform == "android":
            self.btn_connect.text = "Connect Selected"
            self.btn_ble_scan.text = "Scan"
        else:
            self.btn_connect.text = "Connect UART"
        self.update_controls()
        self.refresh_readings()
        if err_msg:
            self.show_message("BLE Disconnected", err_msg)

    def send_command(self, command):
        clean_cmd = command.strip()
        payload = (clean_cmd + "\n").encode("utf-8")

        if not self.simulation_mode:
            if self.transport_type in ("UART", "BT_SERIAL") and self.uart_serial and self.uart_serial.is_open:
                try:
                    self.uart_serial.write(payload)
                    print(f"[{self.transport_type} TX -> {self.uart_port_name}] {clean_cmd}")
                except Exception as error:
                    print("Serial/BT write error:", error)
                    self.show_message("Write Error", str(error))
            elif self.transport_type == "BLE" and self.ble_client and self.ble_loop:
                try:
                    asyncio.run_coroutine_threadsafe(
                        self.ble_client.write_gatt_char(CC41_CHAR_UUID, payload, response=False),
                        self.ble_loop
                    )
                    print(f"[BLE TX -> {self.uart_port_name}] {clean_cmd}")
                except Exception as error:
                    print("BLE write error:", error)
                    self.show_message("BLE Write Error", str(error))
            elif self.transport_type == "BLE" and platform == "android":
                try:
                    self._android_ble_controller.write(payload)
                    print(f"[BLE TX -> {self.uart_port_name}] {clean_cmd}")
                except Exception as error:
                    print("BLE write error:", error)
                    self.show_message("BLE Write Error", str(error))
        else:
            print(f"[SIMULATOR SENT TO UART] -> {clean_cmd}")


if __name__ == '__main__':
    CentrifugeController().run()
