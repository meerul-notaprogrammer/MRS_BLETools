import asyncio
import threading
from datetime import datetime
from typing import Dict, List, Optional

from PySide6.QtCore import QObject, Signal, Slot
from bleak import BleakClient, BleakScanner

from command_intelligence import detect_sensor_type, parse_help_line


UART_RX_CHAR_UUID = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"


class BleBackend(QObject):
    devices_ready = Signal(list)
    connected = Signal(str, str, str)
    disconnected = Signal()
    rx_data = Signal(str)
    tx_data = Signal(str)
    status = Signal(str)
    help_command = Signal(int, str)

    def __init__(self):
        super().__init__()
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._client: Optional[BleakClient] = None
        self._scanner: Optional[BleakScanner] = None
        self._scan_task: Optional[asyncio.Task] = None
        self._is_scanning = False
        self._discovered_devices: Dict[str, dict] = {}
        self._notify_chars: List[str] = []
        self._write_chars: List[str] = []
        self._primary_write_char: Optional[str] = None
        self._start_loop_thread()

    def _start_loop_thread(self):
        self._loop = asyncio.new_event_loop()

        def _runner():
            asyncio.set_event_loop(self._loop)
            self._loop.run_forever()

        self._thread = threading.Thread(target=_runner, daemon=True)
        self._thread.start()

    def _submit(self, coro):
        if not self._loop:
            self.status.emit("Async loop unavailable")
            return
        fut = asyncio.run_coroutine_threadsafe(coro, self._loop)

        def _done(f):
            try:
                f.result()
            except Exception as e:
                self.status.emit(f"BLE error: {e}")

        fut.add_done_callback(_done)

    @Slot()
    def scan_devices(self):
        self._submit(self._scan_devices())

    async def _scan_devices(self):
        self.status.emit("Scanning BLE devices (single shot)...")
        devices = await BleakScanner.discover(timeout=6.0)
        result = []
        for d in devices:
            name = d.name or "(Unknown)"
            sensor_key, sensor_label = detect_sensor_type(name)
            if sensor_key == "unknown":
                continue
            rssi = getattr(d, "rssi", -100)
            result.append(
                {
                    "name": name,
                    "address": d.address,
                    "rssi": rssi,
                    "sensor_key": sensor_key,
                    "sensor_label": sensor_label,
                }
            )

        self.devices_ready.emit(result)
        self.status.emit(f"Scan complete: {len(result)} NHR device(s)")

    @Slot()
    def start_live_scan(self):
        self._submit(self._start_live_scan())

    async def _start_live_scan(self):
        if self._is_scanning:
            return

        self._discovered_devices = {}
        self._is_scanning = True

        def detection_callback(device, advertisement_data):
            name = device.name or "(Unknown)"
            sensor_key, sensor_label = detect_sensor_type(name)
            if sensor_key == "unknown":
                return

            rssi = getattr(advertisement_data, "rssi", -100)
            address = device.address
            existed = address in self._discovered_devices
            self._discovered_devices[address] = {
                "name": name,
                "address": address,
                "rssi": rssi,
                "sensor_key": sensor_key,
                "sensor_label": sensor_label,
            }

            # Preserve first-seen queue order (dict insertion order), update RSSI in place.
            self.devices_ready.emit(list(self._discovered_devices.values()))
            if not existed:
                self.status.emit(f"Detected {sensor_label}: {name}")

        self._scanner = BleakScanner(detection_callback=detection_callback)
        await self._scanner.start()
        self.status.emit("Live scanning started")

        async def scan_guard():
            try:
                while self._is_scanning:
                    await asyncio.sleep(0.25)
            finally:
                if self._scanner:
                    try:
                        await self._scanner.stop()
                    except Exception:
                        pass
                    self._scanner = None
                self._is_scanning = False
                self.status.emit("Live scanning stopped")

        self._scan_task = asyncio.create_task(scan_guard())

    @Slot()
    def stop_live_scan(self):
        self._submit(self._stop_live_scan())

    async def _stop_live_scan(self):
        if not self._is_scanning:
            return
        self._is_scanning = False
        if self._scan_task:
            await self._scan_task
        self._scan_task = None

    @Slot(result=bool)
    def is_live_scanning(self) -> bool:
        return self._is_scanning

    @Slot(str, str)
    def connect_device(self, address: str, name: str):
        self._submit(self._connect_device(address, name))

    async def _connect_device(self, address: str, name: str):
        if self._is_scanning:
            await self._stop_live_scan()

        if self._client and self._client.is_connected:
            await self._disconnect_device()

        self.status.emit(f"Connecting to {name} ({address})...")
        client = BleakClient(address, timeout=20.0)
        await client.connect()
        self._client = client

        self._notify_chars = []
        self._write_chars = []
        self._primary_write_char = None

        for service in client.services:
            for char in service.characteristics:
                props = set(char.properties)
                if "notify" in props or "indicate" in props:
                    self._notify_chars.append(char.uuid)
                if "write" in props or "write-without-response" in props:
                    self._write_chars.append(char.uuid)
                    if char.uuid.lower() == UART_RX_CHAR_UUID.lower():
                        self._primary_write_char = char.uuid

        if not self._primary_write_char and self._write_chars:
            blocked = ["00002a00", "00002a01", "00002a04", "00002aa6"]
            for char in self._write_chars:
                low = char.lower()
                if not any(b in low for b in blocked):
                    self._primary_write_char = char
                    break

        notify_started = 0
        for char_uuid in self._notify_chars:
            try:
                await client.start_notify(char_uuid, self._notification_handler)
                notify_started += 1
            except Exception:
                continue

        _, sensor_label = detect_sensor_type(name)
        self.connected.emit(name, address, sensor_label)
        self.status.emit(
            f"Connected. notify={notify_started}, write={len(self._write_chars)}, primary={self._primary_write_char}"
        )

    def _notification_handler(self, sender, data):
        text = data.decode("utf-8", errors="ignore").strip() if data else ""
        if not text:
            text = f"<binary {len(data)} bytes>"
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        line = f"[{ts}] {text}"
        self.rx_data.emit(line)

        parsed = parse_help_line(text)
        if parsed:
            self.help_command.emit(parsed[0], parsed[1])

    @Slot()
    def disconnect_device(self):
        self._submit(self._disconnect_device())

    async def _disconnect_device(self):
        if self._client and self._client.is_connected:
            await self._client.disconnect()
        self._client = None
        self._primary_write_char = None
        self._notify_chars = []
        self._write_chars = []
        self.disconnected.emit()
        self.status.emit("Disconnected")

    @Slot(str)
    def send_command(self, command: str):
        self._submit(self._send_command(command))

    async def _send_command(self, command: str):
        if not self._client or not self._client.is_connected:
            self.status.emit("Not connected")
            return
        if not self._primary_write_char:
            self.status.emit("No writable characteristic")
            return

        payload = (command + "\r\n").encode("utf-8")
        try:
            await self._client.write_gatt_char(self._primary_write_char, payload, response=False)
        except Exception:
            await self._client.write_gatt_char(self._primary_write_char, payload, response=True)

        ts = datetime.now().strftime("%H:%M:%S")
        self.tx_data.emit(f"[{ts}] {command}")

    def stop(self):
        try:
            if self._loop and self._loop.is_running():
                self._submit(self._disconnect_device())
                self._submit(self._stop_live_scan())
                # Give pending coroutines a brief chance to flush before stopping the loop.
                self._loop.call_later(0.15, self._loop.stop)
        except Exception:
            pass
