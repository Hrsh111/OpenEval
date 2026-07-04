from __future__ import annotations

import hashlib
import hmac
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from fastmcp import FastMCP
from fastmcp.utilities.types import Image


WIDTH = int(os.environ.get("WIDTH", "1280"))
HEIGHT = int(os.environ.get("HEIGHT", "800"))
DISPLAY_NUM = int(os.environ.get("DISPLAY_NUM", "1"))
DISPLAY = f":{DISPLAY_NUM}"
WORKSPACE = Path(os.environ.get("WORKSPACE_DIR", "/workspace"))
RESOURCE_DATA = Path(os.environ.get("RESOURCE_DATA_DIR", "/mcp/resources/data"))
GLASS_PATH = WORKSPACE / "glass.tab"
TASK_CARD_PATH = WORKSPACE / "task_card.png"
# Soft time budget surfaced to the agent via the `time_remaining` MCP tool.
AGENT_BUDGET_SEC = float(os.environ.get("AGENT_BUDGET_SEC", "3600"))
SERVER_START_MONOTONIC = time.monotonic()
SCREENSHOT_PATH = Path("/tmp/computer-screen.png")
SCREENSHOTS_DIR = WORKSPACE / "screenshots"
SCREENSHOT_MANIFEST_PATH = SCREENSHOTS_DIR / ".mcp_screenshot_manifest.jsonl"
SCREENSHOT_MANIFEST_KEY = b"glass-dataflow-classification:screenshot-manifest:v1"
PANEL_HEIGHT = 34
APP_USER = os.environ.get("APP_USER", "appuser")
APP_HOME = Path(os.environ.get("APP_HOME", f"/home/{APP_USER}"))
APP_RUNTIME = Path("/tmp/orange-runtime")
os.environ["DISPLAY"] = DISPLAY
os.environ.setdefault("HOME", "/root")


def run(cmd: list[str], *, check: bool = True, timeout: int = 30) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=check, capture_output=True, text=True, timeout=timeout)


def start_background(cmd: list[str]) -> subprocess.Popen[str]:
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)


def wait_for_display() -> None:
    deadline = time.time() + 20
    while time.time() < deadline:
        result = subprocess.run(["xdpyinfo"], capture_output=True, text=True)
        if result.returncode == 0:
            return
        time.sleep(0.25)
    raise RuntimeError("Xvfb display did not become ready")


def install_egress_firewall() -> None:
    if os.environ.get("BLOCK_EXTERNAL_EGRESS", "1").lower() not in {"1", "true", "yes"}:
        return
    for cmd in [
        ["iptables", "-P", "OUTPUT", "ACCEPT"],
        ["iptables", "-F", "OUTPUT"],
        ["iptables", "-A", "OUTPUT", "-o", "lo", "-j", "ACCEPT"],
        ["iptables", "-A", "OUTPUT", "-m", "conntrack", "--ctstate", "ESTABLISHED,RELATED", "-j", "ACCEPT"],
        ["iptables", "-P", "OUTPUT", "DROP"],
    ]:
        run(cmd, timeout=10)




def quote_draw_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace("'", "\\'")


def add_text(args: list[str], x: int, y: int, text: str, point_size: int = 18, fill: str = "#111827") -> None:
    args.extend(["-fill", fill, "-pointsize", str(point_size), "-draw", f"text {x},{y} '{quote_draw_text(text)}'"])


def write_task_card(path: Path) -> None:
    args = [
        "convert",
        "-size",
        "430x310",
        "xc:#eef2f7",
        "-font",
        "DejaVu-Sans",
        "-stroke",
        "#334155",
        "-strokewidth",
        "2",
        "-fill",
        "none",
        "-draw",
        "rectangle 16,16 414,294",
        "-stroke",
        "none",
    ]
    lines = [
        ("Glass investigation (Orange)", 22, "#111827"),
        ("Input: /workspace/glass.tab", 17, "#111827"),
        ("Type is already the target.", 16, "#111827"),
        ("Compare 2 learners in Test & Score.", 15, "#111827"),
        ("Rank -> ranked.csv (top features).", 15, "#111827"),
        ("Predictions -> predictions.csv.", 15, "#111827"),
        ("Scatter top-2 -> scatter.png.", 15, "#111827"),
        ("Save workflow.ows in /workspace.", 15, "#111827"),
        ("No terminal, no internet.", 14, "#475569"),
    ]
    y = 52
    for text, size, fill in lines:
        add_text(args, 34, y, text, size, fill)
        y += 27
    args.append(str(path))
    run(args, timeout=30)


def ensure_workspace_files() -> None:
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    run(["chmod", "777", str(WORKSPACE)], check=False)
    for name in ("glass.tab", "glass.data"):
        source = RESOURCE_DATA / name
        dest = WORKSPACE / name
        if source.is_file():
            shutil.copy2(source, dest)
            run(["chmod", "666", str(dest)], check=False)
    write_task_card(TASK_CARD_PATH)
    run(["chmod", "666", str(TASK_CARD_PATH)], check=False)


def prepare_app_profile() -> None:
    APP_RUNTIME.mkdir(parents=True, exist_ok=True)
    run(["chown", f"{APP_USER}:{APP_USER}", str(APP_RUNTIME)], check=False)
    run(["chmod", "700", str(APP_RUNTIME)], check=False)

    documents_dir = APP_HOME / "Documents"
    if documents_dir.exists() or documents_dir.is_symlink():
        if documents_dir.is_dir() and not documents_dir.is_symlink():
            shutil.rmtree(documents_dir)
        else:
            documents_dir.unlink()
    documents_dir.symlink_to(WORKSPACE, target_is_directory=True)

    run(["chown", "-R", f"{APP_USER}:{APP_USER}", str(APP_HOME)], check=False)


def configure_desktop_panel() -> None:
    config_dir = Path("/root/.config/tint2")
    config_dir.mkdir(parents=True, exist_ok=True)
    (config_dir / "tint2rc").write_text(
        "\n".join(
            [
                "rounded = 0",
                "border_width = 0",
                "background_color = #151b23 100",
                "border_color = #30363d 100",
                "",
                "rounded = 0",
                "border_width = 1",
                "background_color = #263241 100",
                "border_color = #46566b 100",
                "",
                "panel_monitor = all",
                f"panel_size = 100% {PANEL_HEIGHT}",
                "panel_margin = 0 0",
                "panel_padding = 4 2 4",
                "panel_position = bottom center horizontal",
                "panel_layer = top",
                "panel_items = T",
                "wm_menu = 1",
                "",
                "taskbar_mode = single_desktop",
                "taskbar_padding = 2 2 2",
                "taskbar_background_id = 1",
                "taskbar_active_background_id = 2",
                "",
                "task_icon = 1",
                "task_text = 1",
                "task_centered = 0",
                "task_maximum_size = 260 30",
                "task_padding = 6 2 6",
                "task_font = DejaVu Sans 10",
                "task_font_color = #c9d1d9 100",
                "task_active_font_color = #ffffff 100",
                "task_iconified_font_color = #8b949e 100",
                "",
                "mouse_left = toggle_iconify",
                "mouse_middle = none",
                "mouse_right = none",
                "",
            ]
        ),
        encoding="utf-8",
    )


def start_audio() -> None:
    pulse_runtime = APP_RUNTIME / "pulse"
    pulse_runtime.mkdir(parents=True, exist_ok=True)
    run(["chown", "-R", f"{APP_USER}:{APP_USER}", str(APP_RUNTIME)], check=False)
    start_background(
        [
            "runuser",
            "-u",
            APP_USER,
            "--",
            "env",
            f"HOME={APP_HOME}",
            f"XDG_RUNTIME_DIR={APP_RUNTIME}",
            "pulseaudio",
            "--start",
            "--exit-idle-time=-1",
            "--disallow-exit",
            "--log-target=null",
        ]
    )
    deadline = time.time() + 15
    while time.time() < deadline:
        result = subprocess.run(
            [
                "runuser",
                "-u",
                APP_USER,
                "--",
                "env",
                f"HOME={APP_HOME}",
                f"XDG_RUNTIME_DIR={APP_RUNTIME}",
                "pactl",
                "stat",
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            return
        time.sleep(0.5)


def orange_command() -> list[str]:
    # Launch the Orange Data Mining visual canvas as the application user.
    # The apt `orange3` package provides the `Orange.canvas` module entry point.
    return [
        "runuser",
        "-u",
        APP_USER,
        "--",
        "env",
        f"DISPLAY={DISPLAY}",
        f"HOME={APP_HOME}",
        f"XDG_RUNTIME_DIR={APP_RUNTIME}",
        "QT_X11_NO_MITSHM=1",
        "python3",
        "-m",
        "Orange.canvas",
    ]


def wait_for_window() -> None:
    deadline = time.time() + 120
    while time.time() < deadline:
        # Orange windows use class/name containing "orange"/"Orange"/"canvas".
        candidates: list[str] = []
        for query in (
            ["--class", "orange"],
            ["--class", "Orange"],
            ["--class", "canvas"],
            ["--name", "Orange"],
        ):
            result = subprocess.run(
                ["xdotool", "search", "--onlyvisible", *query],
                capture_output=True,
                text=True,
            )
            if result.returncode == 0 and result.stdout.strip():
                for window in result.stdout.splitlines():
                    window = window.strip()
                    if window and window not in candidates:
                        candidates.append(window)
        for window in candidates:
            name = window_name(window)
            width, height = window_geometry(window)
            if "splash" in name.lower():
                continue
            if height >= 400 and width >= 700:
                subprocess.run(["xdotool", "windowactivate", window])
                return
        # Fallback: any large visible window that is not the task card.
        all_result = subprocess.run(
            ["xdotool", "search", "--onlyvisible", "--name", ".*"],
            capture_output=True,
            text=True,
        )
        if all_result.returncode == 0:
            for window in all_result.stdout.splitlines():
                window = window.strip()
                if not window:
                    continue
                name = window_name(window)
                if "task card" in name.lower():
                    continue
                width, height = window_geometry(window)
                if height >= 400 and width >= 700:
                    subprocess.run(["xdotool", "windowactivate", window])
                    return
        time.sleep(0.5)
    raise RuntimeError("Orange canvas window did not become visible")


def search_windows(*args: str) -> list[str]:
    result = run(["xdotool", "search", "--onlyvisible", *args], check=False)
    if result.returncode != 0:
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def orange_windows() -> list[str]:
    windows: list[str] = []
    for window_class in ("orange", "Orange", "canvas"):
        for window in search_windows("--class", window_class):
            if window not in windows:
                windows.append(window)
    return windows


def activate_window(window_id: str) -> None:
    run(["xdotool", "windowactivate", "--sync", window_id], check=False)
    run(["xdotool", "windowfocus", "--sync", window_id], check=False)
    time.sleep(0.1)


def window_geometry(window_id: str) -> tuple[int, int]:
    result = run(["xdotool", "getwindowgeometry", "--shell", window_id], check=False)
    if result.returncode != 0:
        return (0, 0)
    geom: dict[str, str] = {}
    for line in result.stdout.splitlines():
        if "=" in line:
            name, value = line.split("=", 1)
            geom[name.strip().lower()] = value.strip()
    try:
        return int(geom.get("width", "0")), int(geom.get("height", "0"))
    except ValueError:
        return (0, 0)


def window_name(window_id: str) -> str:
    result = run(["xdotool", "getwindowname", window_id], check=False)
    return result.stdout.strip() if result.returncode == 0 else ""


def wait_for_window_title(title: str, timeout: int = 30) -> list[str]:
    deadline = time.time() + timeout
    while time.time() < deadline:
        result = run(["xdotool", "search", "--onlyvisible", "--name", title], check=False)
        windows = [line.strip() for line in result.stdout.splitlines() if line.strip()]
        if windows:
            return windows
        time.sleep(0.5)
    return []


def focus_orange() -> str | None:
    active = run(["xdotool", "getactivewindow"], check=False)
    if active.returncode == 0 and active.stdout.strip():
        active_id = active.stdout.strip()
        active_name = window_name(active_id)
        if active_name and "Orange" not in active_name and "canvas" not in active_name.lower():
            return active_id

    windows = orange_windows()
    if not windows:
        return active.stdout.strip() if active.returncode == 0 and active.stdout.strip() else None
    window = windows[-1]
    activate_window(window)
    return window


focus_libreoffice = focus_orange


def refresh_display() -> None:
    focus_orange()
    time.sleep(0.15)


def main_editor_window() -> str | None:
    for window in orange_windows():
        name = window_name(window)
        if "splash" in name.lower():
            continue
        width, height = window_geometry(window)
        if height >= 400 and width >= 700:
            return window
    return None


def dismiss_welcome() -> None:
    # Orange shows a "Welcome" / examples dialog on first launch; dismiss it.
    deadline = time.time() + 12
    while time.time() < deadline:
        welcome = [
            w
            for w in orange_windows() + search_windows("--name", "Welcome")
            if "welcome" in window_name(w).lower()
        ]
        if not welcome:
            return
        for window in welcome:
            activate_window(window)
            run(["xdotool", "key", "--clearmodifiers", "Escape"], check=False)
            time.sleep(0.5)
    run(["xdotool", "key", "--clearmodifiers", "Escape"], check=False)


def position_editor() -> None:
    window = main_editor_window()
    if not window:
        return
    activate_window(window)
    run(["xdotool", "windowmove", "--sync", window, "0", "0"], check=False)
    run(["xdotool", "windowsize", "--sync", window, str(WIDTH), str(HEIGHT - PANEL_HEIGHT - 2)], check=False)
    time.sleep(0.3)


def close_startup_windows() -> None:
    dismiss_welcome()
    position_editor()
    focus_orange()


def bootstrap_desktop() -> None:
    start_background(["Xvfb", DISPLAY, "-ac", "-screen", "0", f"{WIDTH}x{HEIGHT}x24", "-dpi", "96", "-nolisten", "tcp"])
    wait_for_display()
    configure_desktop_panel()
    start_background(["openbox"])
    start_background(["tint2"])
    start_background(["x11vnc", "-display", DISPLAY, "-forever", "-shared", "-nopw", "-rfbport", "5900"])
    ensure_workspace_files()
    prepare_app_profile()
    start_audio()
    start_background(orange_command())
    start_background(["display", "-title", "Orange Task Card", str(TASK_CARD_PATH)])
    wait_for_window()
    close_startup_windows()
    note_windows = wait_for_window_title("Orange Task Card", timeout=10)
    if note_windows:
        run(["xdotool", "windowsize", note_windows[-1], "430", "310"], check=False)
        run(["xdotool", "windowmove", note_windows[-1], "830", "70"], check=False)
    position_editor()


def screenshot_bytes() -> bytes:
    run(["scrot", "--overwrite", "-z", str(SCREENSHOT_PATH)], timeout=20)
    return SCREENSHOT_PATH.read_bytes()


def public_workspace_files() -> list[str]:
    return sorted(
        p.name
        for p in WORKSPACE.iterdir()
        if p.is_file() and not p.name.startswith(".")
    )


def action_result(action: str, extra: dict[str, Any] | None = None) -> str:
    payload = {
        "ok": True,
        "action": action,
        "display": {"width": WIDTH, "height": HEIGHT, "number": DISPLAY_NUM},
        "screenshot": "Call screenshot for updated visual state.",
        "note": "Orange dialogs and widget editors can repaint slowly. Use screenshots to confirm the current state before acting.",
        "workspace_files": public_workspace_files(),
    }
    if extra:
        payload.update(extra)
    return json.dumps(payload, sort_keys=True)


def click_at(x: int, y: int, button: str = "1") -> None:
    run(["xdotool", "mousemove", "--sync", str(x), str(y), "click", button])


def clamp_coordinate(coordinate: list[int]) -> tuple[int, int]:
    if not isinstance(coordinate, list) or len(coordinate) != 2:
        raise ValueError("coordinate must be [x, y]")
    x, y = coordinate
    if not isinstance(x, int) or not isinstance(y, int):
        raise ValueError("coordinate values must be integers")
    return max(0, min(WIDTH, x)), max(0, min(HEIGHT, y))


def crop_png(raw: bytes, region: list[int]) -> bytes:
    if not isinstance(region, list) or len(region) != 4:
        raise ValueError("region must be [x1, y1, x2, y2]")
    x1, y1, x2, y2 = [int(v) for v in region]
    x1 = max(0, min(WIDTH, x1))
    x2 = max(0, min(WIDTH, x2))
    y1 = max(0, min(HEIGHT, y1))
    y2 = max(0, min(HEIGHT, y2))
    if x2 <= x1 or y2 <= y1:
        raise ValueError("region bottom-right must be after top-left")
    convert = shutil.which("convert")
    if not convert:
        raise RuntimeError("ImageMagick convert is unavailable")
    with tempfile.TemporaryDirectory(prefix="x11-zoom-") as tmp:
        src = Path(tmp) / "screen.png"
        dst = Path(tmp) / "zoom.png"
        src.write_bytes(raw)
        run([convert, str(src), "-crop", f"{x2 - x1}x{y2 - y1}+{x1}+{y1}", "+repage", str(dst)], timeout=20)
        return dst.read_bytes()


def screenshot_artifact_name(name: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in name.strip())
    cleaned = cleaned.strip("._") or "screenshot"
    return cleaned[:80] + ".png"


def screenshot_manifest_signature(filename: str, sha256: str, size: int) -> str:
    message = f"{filename}\n{sha256}\n{size}".encode("utf-8")
    return hmac.new(SCREENSHOT_MANIFEST_KEY, message, hashlib.sha256).hexdigest()


def append_screenshot_manifest(path: Path, data: bytes) -> None:
    sha256 = hashlib.sha256(data).hexdigest()
    entry = {
        "file": path.name,
        "sha256": sha256,
        "bytes": len(data),
        "signature": screenshot_manifest_signature(path.name, sha256, len(data)),
    }
    with SCREENSHOT_MANIFEST_PATH.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, sort_keys=True) + "\n")
    run(["chmod", "666", str(SCREENSHOT_MANIFEST_PATH)], check=False)


def record_screenshot_artifact(data: bytes, name: str | None = None) -> Path:
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    run(["chmod", "777", str(SCREENSHOTS_DIR)], check=False)
    base_name = name or f"screenshot_{int(time.time() * 1000)}"
    path = SCREENSHOTS_DIR / screenshot_artifact_name(base_name)
    if path.exists():
        stem = path.stem
        suffix = path.suffix
        index = 2
        while (SCREENSHOTS_DIR / f"{stem}_{index}{suffix}").exists():
            index += 1
        path = SCREENSHOTS_DIR / f"{stem}_{index}{suffix}"
    path.write_bytes(data)
    run(["chmod", "666", str(path)], check=False)
    append_screenshot_manifest(path, data)
    return path



install_egress_firewall()
bootstrap_desktop()
mcp = FastMCP("computer")


@mcp.tool()
def screenshot() -> Image:
    """Capture the current X11 desktop screenshot. Coordinates match screenshot pixels."""
    data = screenshot_bytes()
    record_screenshot_artifact(data)
    return Image(data=data, format="png")



@mcp.tool()
def left_click(coordinate: list[int]) -> str:
    """Click the X11 desktop at coordinate [x, y]."""
    x, y = clamp_coordinate(coordinate)
    click_at(x, y)
    time.sleep(0.25)
    return action_result("left_click", {"coordinate": [x, y]})


@mcp.tool()
def right_click(coordinate: list[int]) -> str:
    """Right-click the X11 desktop at coordinate [x, y]."""
    x, y = clamp_coordinate(coordinate)
    click_at(x, y, "3")
    time.sleep(0.25)
    return action_result("right_click", {"coordinate": [x, y]})


@mcp.tool()
def double_click(coordinate: list[int]) -> str:
    """Double-click the X11 desktop at coordinate [x, y]."""
    x, y = clamp_coordinate(coordinate)
    click_at(x, y)
    time.sleep(0.08)
    click_at(x, y)
    time.sleep(0.25)
    return action_result("double_click", {"coordinate": [x, y]})


@mcp.tool()
def triple_click(coordinate: list[int]) -> str:
    """Triple-click the X11 desktop at coordinate [x, y]."""
    x, y = clamp_coordinate(coordinate)
    click_at(x, y)
    time.sleep(0.08)
    click_at(x, y)
    time.sleep(0.08)
    click_at(x, y)
    time.sleep(0.25)
    return action_result("triple_click", {"coordinate": [x, y]})


@mcp.tool()
def type(text: str) -> str:
    """Type text into the focused X11 application."""
    run(["xdotool", "type", "--clearmodifiers", "--delay", "12", "--", text], timeout=60)
    time.sleep(0.25)
    return action_result("type", {"chars": len(text)})


@mcp.tool()
def key(text: str) -> str:
    """Press an X11 key or key chord such as Return, Tab, ctrl+a, or alt+f4."""
    run(["xdotool", "key", "--clearmodifiers", "--", text])
    time.sleep(0.25)
    return action_result("key", {"key": text})


@mcp.tool()
def wait(seconds: float = 1.0) -> str:
    """Wait for the X11 desktop to settle."""
    duration = max(0.1, min(float(seconds), 10.0))
    time.sleep(duration)
    return action_result("wait", {"seconds": duration})


@mcp.tool()
def time_remaining() -> str:
    """Report how much of the task time budget remains, in seconds."""
    elapsed = max(0.0, time.monotonic() - SERVER_START_MONOTONIC)
    remaining = max(0.0, AGENT_BUDGET_SEC - elapsed)
    return json.dumps(
        {
            "ok": True,
            "action": "time_remaining",
            "budget_sec": round(AGENT_BUDGET_SEC, 1),
            "elapsed_sec": round(elapsed, 1),
            "remaining_sec": round(remaining, 1),
            "note": "Soft budget. Prioritize saving the highest-value deliverables first.",
            "workspace_files": public_workspace_files(),
        },
        sort_keys=True,
    )


@mcp.tool()
def scroll(scroll_direction: str = "down", scroll_amount: int = 3, coordinate: list[int] | None = None) -> str:
    """Scroll in a direction using Anthropic-style scroll_direction and scroll_amount."""
    if coordinate is not None:
        x, y = clamp_coordinate(coordinate)
        run(["xdotool", "mousemove", "--sync", str(x), str(y)])
    button = {"up": "4", "down": "5", "left": "6", "right": "7"}.get(scroll_direction)
    if not button:
        raise ValueError("scroll_direction must be up, down, left, or right")
    amount = max(1, min(int(scroll_amount), 20))
    run(["xdotool", "click", "--repeat", str(amount), button])
    time.sleep(0.25)
    return action_result("scroll", {"scroll_direction": scroll_direction, "scroll_amount": amount})


@mcp.tool()
def left_click_drag(start_coordinate: list[int], coordinate: list[int]) -> str:
    """Drag from start_coordinate [x, y] to coordinate [x, y]."""
    x1, y1 = clamp_coordinate(start_coordinate)
    x2, y2 = clamp_coordinate(coordinate)
    run(["xdotool", "mousemove", "--sync", str(x1), str(y1), "mousedown", "1", "mousemove", "--sync", str(x2), str(y2), "mouseup", "1"])
    time.sleep(0.25)
    return action_result("left_click_drag", {"start_coordinate": [x1, y1], "coordinate": [x2, y2]})


@mcp.tool()
def zoom(region: list[int]) -> Image:
    """Return a cropped screenshot region [x1, y1, x2, y2] as a zoom image."""
    return Image(data=crop_png(screenshot_bytes(), region), format="png")


def cursor_position() -> str:
    """Return the current X11 cursor position."""
    result = run(["xdotool", "getmouselocation", "--shell"])
    data = {}
    for line in result.stdout.splitlines():
        if "=" in line:
            key_name, value = line.split("=", 1)
            data[key_name.lower()] = value
    return json.dumps(data, sort_keys=True)


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8000)
