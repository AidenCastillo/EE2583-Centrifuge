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
from kivy.utils import platform  # Kivy utility to detect the operating system
# Only import Android-specific libraries if we are actually running on Android
if platform == 'android':
    from jnius import autoclass
    BluetoothAdapter = autoclass('android.bluetooth.BluetoothAdapter')
    UUID = autoclass('java.util.UUID')
else:
    # On a laptop, we don't have these libraries
    autoclass = None 

class CentrifugeController(App):
    def build(self):
        self.layout = BoxLayout(orientation='vertical', padding=20, spacing=10)
        
        # Displaying the platform helps with debugging
        self.status_label = Label(text=f"Platform: {platform} | Status: Disconnected", font_size=18)
        self.layout.add_widget(self.status_label)
        
        self.btn_connect = Button(text="Connect to Centrifuge", on_press=self.connect_bluetooth)
        self.btn_start = Button(text="START SPIN (1000 RPM)", on_press=lambda x: self.send_command("START:1000\n"))
        self.btn_stop = Button(text="STOP", on_press=lambda x: self.send_command("STOP\n"))
        
        self.layout.add_widget(self.btn_connect)
        self.layout.add_widget(self.btn_start)
        self.layout.add_widget(self.btn_stop)
        
        self.send_stream = None
        return self.layout

    def connect_bluetooth(self, instance):
        if platform != 'android':
            # LAPTOP TESTING MODE
            self.status_label.text = "Status: Connected (PC SIMULATION MODE)"
            print("[SIMULATOR] Successfully initialized simulated Bluetooth connection.")
            return

        # ACTUAL ANDROID BLUETOOTH CODE
        try:
            adapter = BluetoothAdapter.getDefaultAdapter()
            paired_devices = adapter.getBondedDevices().toArray()
            
            target_device = None
            for device in paired_devices:
                if device.getName() == "Your_Bluetooth_Name":
                    target_device = device
                    break
            
            if target_device:
                spp_uuid = UUID.fromString("00001101-0000-1000-8000-00805F9B34FB")
                self.socket = target_device.createRfcommSocketToServiceRecord(spp_uuid)
                self.socket.connect()
                self.send_stream = self.socket.getOutputStream()
                self.status_label.text = "Status: Connected to Centrifuge!"
            else:
                self.status_label.text = "Status: Device Not Found. Pair it in Android Settings."
        except Exception as e:
            self.status_label.text = f"Error: {str(e)}"

    def send_command(self, command):
        if platform == 'android':
            if self.send_stream:
                self.send_stream.write(command.encode('utf-8'))
                self.send_stream.flush()
        else:
            # LAPTOP TESTING MODE: Just print what would be sent over Bluetooth
            print(f"[SIMULATOR SENT TO UART] -> {command.strip()}")

if __name__ == '__main__':
    CentrifugeController().run()
