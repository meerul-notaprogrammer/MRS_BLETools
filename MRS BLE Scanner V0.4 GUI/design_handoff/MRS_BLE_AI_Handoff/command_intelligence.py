import re
from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class DeviceInfo:
    name: str
    address: str
    rssi: int
    sensor_key: str
    sensor_label: str


def detect_sensor_type(name: Optional[str]) -> tuple[str, str]:
    if not name:
        return "unknown", "Unknown"

    upper = name.upper()
    if "NHR_WATER" in upper or "WATER" in upper:
        return "manhole", "Manhole"
    if "N_01D4" in upper:
        return "tree_tilt", "Tree Tilt"
    if "N_01E1" in upper:
        return "wastebin", "Wastebin"
    return "unknown", "Unknown"


def parse_help_line(line: str) -> Optional[tuple[int, str]]:
    m = re.match(r"^\s*(\d{1,3})\.\s+(.+?)\s*$", line)
    if not m:
        return None
    return int(m.group(1)), m.group(2).strip()


def default_quick_commands(sensor_key: str) -> List[str]:
    quick = [
        "1) EasyTest (NB_SHOW + TEST_PACKET)",
        "2) REPORT=6,1",
        "3) TEST_PACKET",
        "4) NB_SHOW",
    ]
    if sensor_key == "wastebin":
        return quick + ["DISTANCE", "S1_DEPTH=<cm>", "S2_DEPTH=<cm>", "COVER_CHK"]
    if sensor_key == "tree_tilt":
        return quick + ["IMU", "ANGLE", "PD_6AXIS", "6AXIS_RESET"]
    if sensor_key == "manhole":
        return quick + ["SENSOR_SHOW", "SET_SENSOR", "SET_ALIVE", "REPORT"]
    return quick + ["SENSOR_SHOW", "VOLTAGE", "SET_IP=<ip>", "SET_PORT=<port>"]


def default_bundle_command(bundle_name: str) -> Optional[str]:
    b = bundle_name.strip().lower()
    if b in {"1", "easytest"}:
        return "NB_SHOW+TEST_PACKET"
    if b == "2":
        return "REPORT=6,1"
    if b == "3":
        return "TEST_PACKET"
    if b == "4":
        return "NB_SHOW"
    return None


def split_bundle(command: str) -> List[str]:
    if "+" not in command:
        return [command]
    parts = [p.strip() for p in command.split("+") if p.strip()]
    return parts if parts else [command]
