import sys
import subprocess
import signal
import time
import select
import os
import pyudev
import json

# stdout is block-buffered when it is a pipe (e.g. systemd journal), which
# swallows all progress output until the buffer fills or the process exits.
sys.stdout.reconfigure(line_buffering=True)


class AutoOSK:
    DEFAULT_CONFIG = {
        "debounce_delay": 0.3,
        "ignored_keyboards": [
            "AT Translated Set 2 keyboard",
            "Asus Keyboard",
        ],
        "fcitx5_exec": "fcitx5",
        "wvkbd_exec": "wvkbd-deskintl",
        "wvkbd_args": [],
    }

    def __init__(self):
        self.wvkbd_proc = None
        self.fcitx_proc = None
        self.monitor = None
        self.context = None

        self.connected_keyboards = set()
        self.is_active = False
        self.input_method_active = False
        self.pending_action = None
        self.action_deadline = 0.0

        self.config = self.load_config()
        self.debounce_delay = self.config["debounce_delay"]
        self.ignored_keyboards = set(self.config["ignored_keyboards"])
        self.fcitx5_exec = self.config["fcitx5_exec"]
        self.wvkbd_exec = self.config["wvkbd_exec"]
        self.wvkbd_args = self.config["wvkbd_args"]

    def load_config(self):
        config = self.DEFAULT_CONFIG.copy()

        xdg_config = os.environ.get("XDG_CONFIG_HOME")
        if xdg_config:
            config_path = os.path.join(
                xdg_config, "touchscreen-workarounds", "auto_osk.json"
            )
        else:
            config_path = os.path.expanduser(
                "~/.config/touchscreen-workarounds/auto_osk.json"
            )

        if os.path.exists(config_path):
            try:
                with open(config_path, "r") as f:
                    user_config = json.load(f)
                    config.update(user_config)
                print(f"Loaded configuration from {config_path}")
            except Exception as e:
                print(f"Error loading config file: {e}, using defaults.")
        else:
            print("No configuration file found, using defaults.")

        return config

    def is_keyboard(self, device):
        """Check if the device is a keyboard based on its name."""
        name = device.properties.get("NAME", "").strip('"')

        # Check if the device name is in the ignore list (direct comparison)
        if name in self.ignored_keyboards:
            return False

        return "keyboard" in name.lower()

    def start(self):
        try:
            cmd = [self.wvkbd_exec, "--hidden"] + self.wvkbd_args
            self.wvkbd_proc = subprocess.Popen(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            print(f"wvkbd started (PID: {self.wvkbd_proc.pid}) with args: {cmd}")
        except FileNotFoundError:
            print("Error: wvkbd-deskintl not found. Please ensure it is installed.")
            return False

        self.fcitx_proc = subprocess.Popen(
            [self.fcitx5_exec, "--verbose", "default=5"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        print(f"fcitx5 listener started (PID: {self.fcitx_proc.pid})")

        try:
            self.context = pyudev.Context()
            self.monitor = pyudev.Monitor.from_netlink(self.context)
            self.monitor.filter_by(subsystem="input")
            self.monitor.start()
        except Exception as e:
            print(f"Error initializing udev monitor: {e}")
            return False

        self._scan_initial_keyboards()
        return True

    def _scan_initial_keyboards(self):
        print("Scanning for existing keyboards...")
        for device in self.context.list_devices(subsystem="input"):
            if self.is_keyboard(device):
                name = device.properties.get("NAME", "Unknown").strip('"')
                print(f"  Found keyboard: {name}")
                self.connected_keyboards.add(device.sys_path)

        count = len(self.connected_keyboards)
        print(
            f"Initial state: {count} keyboard(s) present."
            if count
            else "Initial state: No keyboards detected."
        )

    def stop(self):
        if self.fcitx_proc:
            self.fcitx_proc.terminate()
        if self.wvkbd_proc:
            self.wvkbd_proc.terminate()
        print("Processes terminated.")

    def show_osk(self):
        if self.connected_keyboards:
            print("Action cancelled: Physical keyboard appeared")
            return

        print("Input activation confirmed -> Showing keyboard")
        if self.wvkbd_proc:
            self.wvkbd_proc.send_signal(signal.SIGUSR2)
        self.is_active = True

    def hide_osk(self):
        print("Input deactivation confirmed -> Hiding keyboard")
        if self.wvkbd_proc:
            self.wvkbd_proc.send_signal(signal.SIGUSR1)
        self.is_active = False

    def handle_udev_events(self):
        # Process all available events in the queue
        device = self.monitor.poll(timeout=0)
        while device:
            if self.is_keyboard(device):
                name = device.properties.get("NAME", "Unknown").strip('"')
                if device.action == "add":
                    print(f"Keyboard connected: {name}")
                    self.connected_keyboards.add(device.sys_path)
                    # Force hide if active
                    if self.is_active:
                        print("Physical keyboard detected -> Hiding OSK")
                        self.hide_osk()
                    # Cancel pending show
                    if self.pending_action == "show":
                        print("Physical keyboard detected -> Cancelling show")
                        self.pending_action = None

                elif device.action == "remove":
                    print(f"Keyboard disconnected: {name}")
                    self.connected_keyboards.discard(device.sys_path)

                    if (
                        not self.connected_keyboards
                        and self.input_method_active
                    ):
                        print("Keyboard removed while input active -> Showing OSK")
                        self.show_osk()

            device = self.monitor.poll(timeout=0)

    def handle_fcitx_line(self, line):
        if "Instance::activateInputMethod" in line:
            self.input_method_active = True
            if self.connected_keyboards:
                print("Ignored activation: Physical keyboard present")
            elif self.pending_action != "show":
                if self.pending_action == "hide":
                    print(
                        "Jitter detected (deactivate -> activate), ensuring keyboard is shown"
                    )
                elif self.is_active:
                    print(
                        "Input activation while already active -> ensuring keyboard is shown"
                    )

                self.pending_action = "show"
                self.action_deadline = time.time() + self.debounce_delay

        elif "Instance::deactivateInputMethod" in line:
            self.input_method_active = False
            if self.pending_action == "show":
                print(
                    "Jitter detected (activate -> deactivate), keeping keyboard hidden"
                )
                self.pending_action = None
            elif self.is_active and self.pending_action != "hide":
                self.pending_action = "hide"
                self.action_deadline = time.time() + self.debounce_delay

    def process_pending_actions(self):
        if self.pending_action and time.time() >= self.action_deadline:
            if self.pending_action == "show":
                self.show_osk()
            elif self.pending_action == "hide":
                self.hide_osk()
            self.pending_action = None

    def run(self):
        if not self.start():
            self.stop()
            return

        print("Controller running. Press Ctrl+C to stop.")
        try:
            while True:
                current_time = time.time()
                timeout = None
                if self.pending_action:
                    timeout = max(0, self.action_deadline - current_time)

                rlist, _, _ = select.select(
                    [self.fcitx_proc.stdout, self.monitor], [], [], timeout
                )

                if self.monitor in rlist:
                    self.handle_udev_events()

                if self.fcitx_proc.stdout in rlist:
                    line = self.fcitx_proc.stdout.readline()
                    if not line:
                        break
                    self.handle_fcitx_line(line.strip())

                self.process_pending_actions()

        except KeyboardInterrupt:
            print("\nStopping script...")
        finally:
            self.stop()


if __name__ == "__main__":
    AutoOSK().run()
