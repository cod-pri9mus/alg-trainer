"""Create the Square-1 desktop shortcut using Windows Script Host."""
import argparse
import os
import struct
import subprocess
from pathlib import Path

from storage import ROOT


def polygon_contains(vertices, x, y):
    signs = [(bx - ax) * (y - ay) - (by - ay) * (x - ax)
             for (ax, ay), (bx, by) in zip(vertices, vertices[1:] + vertices[:1])]
    return all(value >= 0 for value in signs) or all(value <= 0 for value in signs)


def write_icon(path):
    size = 64
    faces = [
        ([(11, 22), (32, 11), (53, 22), (32, 33)], (243, 208, 108)),
        ([(11, 25), (30, 35), (30, 52), (11, 42)], (168, 121, 40)),
        ([(34, 35), (53, 25), (53, 42), (34, 52)], (234, 184, 83)),
    ]
    pixels = bytearray()
    mask = bytearray()
    for y in reversed(range(size)):
        row = 0
        for x in range(size):
            radius = (x - max(15, min(48, x)))**2 + (y - max(15, min(48, y)))**2
            color = next((color for face, color in faces if polygon_contains(face, x, y)), (37, 41, 51))
            red, green, blue = color
            alpha = 255 if radius <= 14**2 else 0
            pixels.extend((blue, green, red, alpha))
            row = (row << 1) | int(not alpha)
        mask.extend(row.to_bytes(8, "big"))
    dib = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, len(pixels), 0, 0, 0, 0)
    payload = dib + pixels + mask
    header = struct.pack("<HHHBBBBHHII", 0, 1, 1, size, size, 0, 0, 1, 32, len(payload), 22)
    path.write_bytes(header + payload)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--desktop", type=Path, help="Другой каталог для размещения ярлыка")
    cli.add_argument("--app-window", action="store_true", help="Ярлык отдельного окна AlgTrain")
    args = cli.parse_args()
    target = (ROOT / "logs" / "desktop" / "AlgTrain.Window.exe" if args.app_window
              else ROOT / ".venv" / "Scripts" / "pythonw.exe")
    if args.app_window and not target.is_file():
        cli.error("Сначала соберите окно AlgTrain согласно README.md.")
    if not target.is_file():
        cli.error("Сначала выполните install.bat.")
    icon = ROOT / "static" / "icons" / "icon.ico"
    write_icon(icon)
    env = {
        **os.environ,
        "SQ1_SHORTCUT_DESKTOP": str(args.desktop.resolve()) if args.desktop else "",
        "SQ1_SHORTCUT_TARGET": str(target),
        "SQ1_SHORTCUT_ROOT": str(ROOT),
        "SQ1_SHORTCUT_ICON": str(icon),
        "SQ1_SHORTCUT_NAME": "AlgTrain" if args.app_window else "Square-1 Cubeshape Trainer",
        "SQ1_SHORTCUT_OPTIONS": "" if args.app_window else f'"{ROOT / "app.py"}"',
    }
    script = r"""
$ErrorActionPreference = 'Stop'
$desktop = $env:SQ1_SHORTCUT_DESKTOP
if (-not $desktop) { $desktop = [Environment]::GetFolderPath('DesktopDirectory') }
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut((Join-Path $desktop ($env:SQ1_SHORTCUT_NAME + '.lnk')))
$link.TargetPath = $env:SQ1_SHORTCUT_TARGET
$link.WorkingDirectory = $env:SQ1_SHORTCUT_ROOT
$link.Arguments = [string]$env:SQ1_SHORTCUT_OPTIONS
$link.IconLocation = $env:SQ1_SHORTCUT_ICON + ',0'
$link.Description = $env:SQ1_SHORTCUT_NAME
$link.Save()
"""
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                   env=env, check=True)
    print(f"Ярлык {env['SQ1_SHORTCUT_NAME']} создан.")


if __name__ == "__main__":
    main()
