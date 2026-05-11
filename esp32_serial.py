"""
ESP32 serial communication for the bloom sculpture.
Non-blocking: never stalls the main loop waiting for reconnection.
"""
import glob
import time
import serial


def find_esp32_port():
    """Auto-detect ESP32 USB serial port."""
    ports = glob.glob("/dev/tty.usbserial-*")
    if ports:
        return ports[0]
    raise RuntimeError("No ESP32 found. Check USB connection.")


class ESP32:
    def __init__(self, port, baud=115200):
        self.port = port
        self.baud = baud
        self.connected = False
        self.reconnect_after = 0  # timestamp when we can try reconnecting
        self._last_write = 0
        self.ser = self._connect()

    def _connect(self):
        ser = serial.Serial()
        ser.port = self.port
        ser.baudrate = self.baud
        ser.timeout = 1
        ser.dtr = False
        ser.rts = False
        ser.open()
        time.sleep(0.5)
        try:
            ser.reset_input_buffer()
        except (OSError, Exception):
            pass
        self.connected = True
        return ser

    def drain(self):
        """Read and print any pending serial data. Non-blocking."""
        if not self.connected:
            return
        try:
            while self.ser.in_waiting:
                raw = self.ser.readline()
                try:
                    line = raw.decode("utf-8", errors="replace").strip()
                except Exception:
                    line = repr(raw)
                if line:
                    print(f"  [Serial RX] {line}")
            # Keepalive: send empty line to prevent macOS USB suspend
            now = time.time()
            if now - self._last_write > 2:
                self.ser.write(b"\n")
                self._last_write = now
        except (OSError, serial.SerialException):
            self._drain_errors = getattr(self, "_drain_errors", 0) + 1
            if self._drain_errors >= 5:
                self.connected = False
                self._drain_errors = 0
            return
        self._drain_errors = 0

    def _try_reconnect(self):
        """Single non-blocking reconnect attempt. Returns True on success."""
        now = time.time()
        if now < self.reconnect_after:
            return False

        try:
            self.port = find_esp32_port()
        except RuntimeError:
            self.reconnect_after = now + 2
            return False

        try:
            # Close old connection first to avoid DTR/RTS toggling
            try:
                self.ser.close()
            except Exception:
                pass
            self.ser = self._connect()
            # Quick drain for READY (non-blocking, just check what's there)
            deadline = time.time() + 1
            while time.time() < deadline:
                if self.ser.in_waiting:
                    raw = self.ser.readline()
                    line = raw.decode("utf-8", errors="replace").strip()
                    if line:
                        print(f"  [Serial RX] {line}")
                    if "READY" in line:
                        break
                else:
                    break
            print(f"  [Serial] Reconnected on {self.port}")
            return True
        except (OSError, serial.SerialException, KeyboardInterrupt):
            self.reconnect_after = now + 2
            return False

    def send(self, cmd):
        """Send a command. If disconnected, tries one quick reconnect — never blocks."""
        if not self.connected:
            if not self._try_reconnect():
                return

        try:
            self.drain()
            self.ser.write((cmd + "\n").encode())
            self._last_write = time.time()
            print(f"  [Serial TX] {cmd}")
            time.sleep(0.02)
            self.drain()
        except (OSError, serial.SerialException):
            # Try once more on the same connection before reconnecting
            try:
                self.ser.write((cmd + "\n").encode())
                print(f"  [Serial TX] {cmd} (retry)")
                return
            except (OSError, serial.SerialException):
                pass
            self.connected = False
            self.reconnect_after = time.time() + 1
            if self._try_reconnect():
                try:
                    self.ser.write((cmd + "\n").encode())
                    print(f"  [Serial TX] {cmd} (reconnected)")
                except (OSError, serial.SerialException):
                    self.connected = False

    def close(self):
        try:
            self.ser.close()
        except Exception:
            pass
        self.connected = False
