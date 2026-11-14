#python -m pip install "kivy[base]"
#mkdir -p ~/centrifuge_build
# cp /mnt/d/source/EE2583-Centrifuge/python/android.py ~/centrifuge_build/main.py
# cp /mnt/d/source/EE2583-Centrifuge/python/buildozer.spec ~/centrifuge_build/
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
from kivy.uix.spinner import Spinner
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.uix.tabbedpanel import TabbedPanel, TabbedPanelItem
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

import os
import json
import csv
from datetime import datetime

from kivy.utils import platform  # Kivy utility to detect the operating system
# Only import Android-specific libraries if we are actually running on Android
if platform == "android":
    from jnius import autoclass
    BluetoothAdapter = autoclass('android.bluetooth.BluetoothAdapter')
    UUID = autoclass('java.util.UUID')
else:
    # On a laptop, we don't have these libraries
    autoclass = None 

#Color Palette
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

# Phone-sized preview on Windows
if platform != "android":
    Window.size = (420, 780)

Window.clearcolor = CREAM

#Label Component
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

#Button Component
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

    # Rounded fill keeps the original button callbacks intact.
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

#Text Input Component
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


class RPMGauge(Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.rpm = 0
        self.target = 1000
        self.bind(pos=self.redraw, size=self.redraw)

    def update(self, rpm, target):
        self.rpm, self.target = rpm, target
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
            # Explicit arc points avoid angle-direction differences in Kivy's circle API.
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
                          pos=(cx - label.texture.width/2, y))
            text_at(f'{self.rpm:,.0f} RPM', 36, cy + dp(8))
            text_at(f'Target: {self.target:,.0f} RPM', 15, cy - dp(26))
            text_at('SIMULATED SPEED', 11, cy + dp(53), MUTED_BROWN)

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
        self.samples = samples  # retain the complete run, not just 30 seconds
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
                self.label_at(f'{max_rpm*f:.0f}', x + dp(4), yy - dp(7))
                self.label_at(f'{100*f:.0f}%', gx + gw + dp(4), yy - dp(7), size=10)
                xx = gx + gw * f
                self.label_at(f'{start + self.window_seconds*f:.0f}', xx - dp(9), gy - dp(23))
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
    
    def build(self):
        self.title = "Centrifuge Control"

        # Simulation state
        self.connected = False
        self.running = False
        self.current_rpm = 0.0
        self.target_rpm = 1000
        self.pwm = 0.0
        self.elapsed_time = 0.0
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

        # Local application storage
        os.makedirs(self.user_data_dir, exist_ok=True)

        self.program_file = os.path.join(
            self.user_data_dir, "programs.json"
        )
        self.log_file = os.path.join(
            self.user_data_dir, "runs.json"
        )
        self.profile_file = os.path.join(
            self.user_data_dir, "profile.json"
        )

        self.load_data()

        # Create navigation manager
        self.manager = ScreenManager()
        self.page_scrollviews = {}

        # Create all eight screens
        self.build_control()
        self.build_profile()
        self.build_load()
        self.build_create()
        self.build_save()
        self.build_graph()
        self.build_logs()
        self.build_info()
        self.build_about()

        print("Registered screens:", self.manager.screen_names)
        self.refresh_profiles()
        self.refresh_readings()

        # Open Control first
        self.manager.current = "control"
        self.update_navigation()

        # Update simulation every 0.1 seconds
        Clock.schedule_interval(
            self.update_simulation, 0.1
        )

        return self.manager

# Navigate between app screens
    def go_to(self, screen_name):
        self.manager.current = screen_name
        self.update_navigation()
        if screen_name in self.page_scrollviews:
            Clock.schedule_once(lambda dt: setattr(self.page_scrollviews[screen_name], "scroll_y", 1), 0)


    # Consistent five-tab bottom navigation; secondary screens live under Presets.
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
        connection_card = Card(orientation="vertical", size_hint_y=None, height=dp(115))
        self.status_label = make_label("DISCONNECTED  |  Simulation mode", size=14, height=32)
        self.status_label.bold = True
        self.status_label.color = RED
        connection_card.add_widget(self.status_label)
        self.btn_connect = make_button("Connect Simulation", self.connect_bluetooth, BROWN)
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
        actions = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(10))
        self.btn_start = make_button("START", self.confirm_start, GREEN)
        self.btn_stop = make_button("STOP", self.stop_run, RED)
        actions.add_widget(self.btn_start)
        actions.add_widget(self.btn_stop)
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
        self.target_rpm = rpm
        self.current_program = {"name": f"Quick {rpm:,}", "rpm": rpm,
                                "duration": self.current_program["duration"]}
        self.refresh_readings()

    # Build the Profile screen
    def build_profile(self):
        layout = self.make_page(("Saved Presets", "profile"))


        self.profile_summary = make_label("Active profile: Default", height=80)
        layout.add_widget(self.profile_summary)
        layout.add_widget(make_button("Load Saved Preset", lambda *_: self.go_to("load"), BROWN))
        layout.add_widget(make_button("Create New Preset", lambda *_: self.go_to("create"), TAN))
        layout.add_widget(make_button("Save Current Settings", lambda *_: self.go_to("save"), BROWN))



    # Build the Load screen
    def build_load(self):
        layout = self.make_page(("Load Preset", "load"))


        self.load_spinner = Spinner(text="Select a saved profile", values=[],
                                    size_hint_y=None, height=dp(48))
        layout.add_widget(self.load_spinner)
        layout.add_widget(make_button("Load Selected Profile", self.load_profile))



    # Build the Create Profile screen
    def build_create(self):
        layout = self.make_page(("Create Preset", "create"))


        self.profile_name_input = make_input("Profile name")
        self.profile_rpm_input = make_input("Target RPM", "1000")
        self.profile_duration_input = make_input("Duration in seconds", "60")
        for field in (self.profile_name_input, self.profile_rpm_input,
                      self.profile_duration_input):
            layout.add_widget(field)
        layout.add_widget(make_button("Create / Save Profile", self.save_profile))



    # Build the Save Profile screen
    def build_save(self):
        layout = self.make_page(("Save Preset", "save"))


        layout.add_widget(make_label("Save the current settings as a profile."))
        self.save_name_input = make_input("Name for current settings", "My Preset")
        layout.add_widget(self.save_name_input)
        layout.add_widget(make_button("Save Current Settings", self.save_current_profile, GREEN))
        layout.add_widget(make_button("Open Profile Editor", lambda *_: self.go_to("create")))



    # Build the Graph screen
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
        """Return to the latest part of the currently displayed run."""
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

    # Build the Log screen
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



    # Build the Information screen
    def build_info(self):
        layout = self.make_page(("Information", "info"))


        layout.add_widget(make_label("Simulation mode: no physical motor connection", height=65))
        layout.add_widget(make_label("RPM approaches the target gradually; PWM is simulated.", height=80))
        layout.add_widget(make_label("Graph: Actual RPM, Target RPM and PWM (%) versus time.", height=75))
        layout.add_widget(make_label("Preset stores name, target RPM and duration.", height=65))
        layout.add_widget(make_label("This prototype does not control a real motor.", height=65))



    # About page, including version and storage location
    def build_about(self):
        layout = self.make_page(("About Centrifuge Controller", "about"))
        layout.add_widget(make_label("Centrifuge Controller | Simulation Prototype", height=70))
        layout.add_widget(make_button("How the Simulation Works", lambda *_: self.go_to("info"), BROWN))
        layout.add_widget(make_label("Version 0.3 - Kivy Android / desktop preview", height=55))
        layout.add_widget(make_label("Profiles and run logs are stored locally in the app's private data folder.", height=95))
        layout.add_widget(make_label("No physical PIC or Bluetooth connection is active in simulation mode.", height=95))
        layout.add_widget(make_label("App data folder:\n" + self.user_data_dir, size=12, height=100))

    # Load saved profiles and run history from app-private storage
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
        # Atomic replacement prevents partially written JSON on interruption.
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
                                    f"Peak {latest.get('max_rpm', 0)} RPM\n"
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
        path = os.path.join(self.user_data_dir, "run_readings_export.csv")
        try:
            with open(path, "w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["elapsed_seconds", "actual_rpm", "target_rpm", "pwm_percent", "preset"])
                for t, rpm, target, pwm in samples:
                    writer.writerow([t, rpm, target, pwm, run.get("profile", "Default")])
        except OSError as error:
            self.show_message("Export Error", str(error))
            return
        self.show_message("CSV Saved", "App-private file:\n" + path)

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

    def persist_profile(self, profile):
        self.profiles = [p for p in self.profiles if p.get("name") != profile["name"]]
        self.profiles.append(profile)
        try:
            self.write_json(self.profile_file, self.profiles)
        except OSError as error:
            self.show_message("Save Error", str(error))
            return
        self.current_program = profile.copy()
        self.target_rpm = profile["rpm"]
        self.refresh_profiles()
        self.refresh_readings()
        self.show_message("Preset Saved", "Saved to this device's app data folder.")

    # Simulate a run, including deceleration before saving the full trace
    def update_simulation(self, dt):
        dt = min(max(dt, 0), 0.5)
        if self.running and self.connected and not self.fault:
            difference = self.target_rpm - self.current_rpm
            self.current_rpm += difference * min(dt * 2, 1)
            self.pwm = min(100.0, (self.current_rpm / self.target_rpm) * 100) if self.target_rpm else 0.0
            self.elapsed_time += dt
            self.max_rpm = max(self.max_rpm, self.current_rpm)
            if self.elapsed_time >= self.current_program["duration"]:
                self.finish_run("Timer completed")
        elif self.coasting:
            self.current_rpm = max(0.0, self.current_rpm - 500 * dt)
            self.pwm = 0.0
        else:
            self.pwm = 0.0

        if self.running or self.coasting:
            self.graph_time += dt
            self.graph_samples.append((round(self.graph_time, 2), round(self.current_rpm, 2),
                                       float(self.target_rpm), round(self.pwm, 2)))
            if not self.viewing_saved_run:
                self.live_graph.set_samples(self.graph_samples)
            self.mini_graph.set_samples(self.graph_samples)
            if self.coasting and self.current_rpm <= 0:
                self.coasting = False
                self.save_completed_run()
                self.update_controls()
        self.refresh_readings()

    def refresh_readings(self):
        self.update_graph_follow_button()
        self.rpm_label.text = f"Current RPM: {self.current_rpm:.0f}"
        self.gauge.update(self.current_rpm, self.target_rpm)
        self.motor_label.text = "Motor: Running" if self.running else ("Motor: Slowing" if self.coasting else "Motor: Idle")
        if self.running:
            self.status_label.text = "RUNNING  |  Simulation mode"
            self.status_label.color = GREEN
        elif self.coasting:
            self.status_label.text = "SLOWING DOWN  |  Simulation mode"
            self.status_label.color = TAN
        elif self.connected:
            self.status_label.text = "CONNECTED  |  Simulation ready"
            self.status_label.color = GREEN
        else:
            self.status_label.text = "DISCONNECTED  |  Simulation mode"
            self.status_label.color = RED
        self.preset_control_label.text = f"{self.current_program['name']} | {self.target_rpm:,} RPM | {self.current_program['duration']} s"
        self.target_label.text = f"Target RPM: {self.target_rpm:.0f}"
        self.pwm_label.text = f"PWM: {self.pwm:.1f}%"
        self.timer_label.text = f"Elapsed: {self.elapsed_time:.1f} s"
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
        self.btn_start.disabled_color = BROWN
        self.btn_stop.disabled_color = BROWN
        self.btn_start.background_disabled_normal = ""
        self.btn_stop.background_disabled_normal = ""
        # Rounded button colors update automatically when disabled.

    def show_message(self, title, message):
        Popup(title=title, content=make_label(message, height=120),
              size_hint=(0.9, None), height=dp(220)).open()

    def confirm_start(self, instance):
        if not self.connected or self.running or self.coasting or self.fault:
            return
        content = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        content.add_widget(make_label("Start the simulated centrifuge?", height=70))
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
        self.send_command("START")

    def stop_run(self, instance):
        if self.running:
            self.finish_run("Manual STOP")

    def finish_run(self, reason="Stopped"):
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
        except ValueError:
            self.show_message("Invalid Profile", "Enter a name, positive RPM and duration.")
            return
        if self.running or self.coasting:
            self.show_message("Busy", "Wait for the current run to finish.")
            return
        profile = {"name": name, "rpm": rpm, "duration": duration}
        self.persist_profile(profile)
        self.go_to("profile")

    def load_profile(self, instance):
        selected = self.load_spinner.text
        for profile in self.profiles:
            if profile.get("name") == selected:
                if self.running or self.coasting:
                    self.show_message("Busy", "Stop the current run before loading a profile.")
                    return
                self.current_program = profile.copy()
                self.target_rpm = profile["rpm"]
                self.refresh_profiles()
                self.refresh_readings()
                self.go_to("control")
                return
        self.show_message("No Selection", "Choose a saved profile first.")

    def export_logs(self, instance):
        if not self.run_history:
            self.show_message("No Runs", "There are no completed runs to export.")
            return
        path = os.path.join(self.user_data_dir, "runs_export.csv")
        columns = ["timestamp", "profile", "target_rpm", "max_rpm", "duration_seconds", "fault"]
        try:
            with open(path, "w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=columns + ["stop_reason", "coast_down_seconds"], extrasaction="ignore")
                writer.writeheader()
                writer.writerows(self.run_history)
        except OSError as error:
            self.show_message("Export Error", str(error))
            return
        self.show_message("CSV Exported", f"Saved to app data:\n{path}")

    def connect_bluetooth(self, instance):
        # Simulation only; no physical connection
        self.connected = True

        self.status_label.text = "CONNECTED  |  Simulation ready"
        self.status_label.color = GREEN

        self.btn_connect.text = "Reconnect Simulation"

        self.update_controls()

    def send_command(self, command):
        # No physical Bluetooth transmission
        print(
            "[SIMULATOR SENT TO UART] -> "
            + command.strip()
        )

if __name__ == '__main__':
    CentrifugeController().run()
