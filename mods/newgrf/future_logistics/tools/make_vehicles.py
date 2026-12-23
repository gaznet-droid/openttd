#!/usr/bin/env python3
# GPL-2.0-only. Makes the drone and hyperloop sprites. Needs Pillow and numpy.
#
#   python3 tools/make_vehicles.py
#
# Each sheet is a row of eight equal cells, one per direction (N, NE, E, SE, S, SW, W, NW), so the offsets
# in future_logistics.nml are the same for every sprite. Sheets are made at three zoom levels.
# Drone: the handoff art scaled down. A quadcopter looks nearly the same from every side, so one view serves
# all directions. Hyperloop: a small 3D model of each vehicle, drawn in the game's own projection.
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent.parent
GFX = HERE / "gfx"
ZOOMS = (1, 2, 4)
# Movement per step in world units; 16 units are a tile. A diagonal step moves along both axes.
DIRECTIONS = [(-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1)]
CELL_W, CELL_H = 44, 36  # Hyperloop cell at normal zoom.
ANCHOR = (22, 24)  # Where the vehicle's position is in the cell.
DRONE_W, DRONE_H = 30, 20
SAMPLES = 4  # Supersampling.
WHITE, BLUE, DARK, GLASS = (232, 236, 242), (20, 96, 235), (48, 52, 62), (38, 66, 104)


def drone(zoom):
    art = Image.open(HERE / "art/originals/cargo_drone.webp").convert("RGBA")
    art = art.crop(art.getchannel("A").point(lambda a: 255 if a > 128 else 0).getbbox())
    # Resize with premultiplied alpha, so transparent pixels do not darken the edges.
    size = (DRONE_W * zoom, DRONE_H * zoom)
    cell = art.convert("RGBa").resize(size, Image.LANCZOS).convert("RGBA")
    cell.putalpha(cell.getchannel("A").point(lambda a: 0 if a < 70 else min(255, int(a * 1.3))))
    sheet = Image.new("RGBA", (size[0] * 8, size[1]))
    for i in range(8):
        sheet.paste(cell, (i * size[0], 0))
    return sheet


def colours(kind, u, angle):
    """Colour of each surface point: u runs from the tail (-1) to the nose (1), angle around the body from the top."""
    side = np.abs(angle)
    rgb = np.empty(u.shape + (3,))
    rgb[:] = WHITE
    rgb[side > 2.0] = DARK
    rgb[(side > 1.62) & (side <= 2.0)] = BLUE
    window = (side > 0.95) & (side < 1.4)
    if kind == "pod":
        rgb[u < -0.55] = DARK
        rgb[(u > 0.42) & (u < 0.8) & (side < 1.25)] = GLASS
        rgb[(u > -0.55) & (u < -0.4)] = BLUE
    elif kind == "passenger":
        rgb[window & (np.abs(u) < 0.8) & (np.mod((u + 1) * 5, 1) > 0.25)] = GLASS
    else:
        rgb[(np.abs(u) < 0.3) & (side < 1.62)] = BLUE
        rgb[(np.abs(np.abs(u) - 0.62) < 0.03) & (side < 1.62)] = DARK
    return rgb


def capsule(kind, direction, zoom):
    scale = zoom * SAMPLES
    height, width = CELL_H * scale, CELL_W * scale
    u, a = np.meshgrid(np.linspace(-1, 1, 160 * zoom), np.linspace(-np.pi, np.pi, 160 * zoom, endpoint=False))
    # Radius along the body: the pod has a long pointed nose, capsules are rounded at both ends.
    if kind == "pod":
        radius = np.where(u > 0, np.sqrt(np.clip(1 - np.abs(u) ** 2.2, 0, 1)), np.clip(1 - np.abs(u) ** 8, 0, 1) ** 0.5)
    else:
        radius = np.clip(1 - np.abs(u) ** 7, 0, 1) ** 0.5
    half_width, half_height, half_length = 2.3, 2.9, 3.75
    dx, dy = DIRECTIONS[direction]
    norm = np.hypot(dx, dy)
    side_x, side_y = -dy / norm, dx / norm
    across = np.sin(a) * radius * half_width
    x = u * half_length * dx + across * side_x
    y = u * half_length * dy + across * side_y
    z = half_height + 0.6 + np.cos(a) * radius * half_height
    sx = np.round((ANCHOR[0] + (y - x) * 2) * scale).astype(int)
    sy = np.round((ANCHOR[1] + (x + y) - z) * scale).astype(int)
    # Shading: light from the left and above, plus a highlight along the top.
    nx, ny, nz = np.sin(a) * side_x, np.sin(a) * side_y, np.cos(a)
    light = np.clip(0.62 + 0.34 * nz + 0.24 * (nx - ny), 0.3, 1.12)
    rgb = np.clip(colours(kind, u, a) * light[..., None], 0, 255)
    order = np.argsort((x + y + z).ravel(), kind="stable")  # Nearer points are drawn last.
    canvas = np.zeros((height, width, 4), np.uint8)
    pixels = np.dstack([rgb, np.full(u.shape, 255.0)]).astype(np.uint8).reshape(-1, 4)[order]
    sx, sy = sx.ravel()[order], sy.ravel()[order]
    for ox in (0, 1):
        for oy in (0, 1):
            canvas[np.clip(sy + oy, 0, height - 1), np.clip(sx + ox, 0, width - 1)] = pixels
    cell = Image.fromarray(canvas).convert("RGBa").resize((CELL_W * zoom, CELL_H * zoom), Image.BOX).convert("RGBA")
    cell.putalpha(cell.getchannel("A").point(lambda v: 0 if v < 90 else 255))
    return cell


def main():
    GFX.mkdir(exist_ok=True)
    for zoom in ZOOMS:
        drone(zoom).save(GFX / f"drone_{zoom}x.png")
        for kind in ("pod", "passenger", "mail"):
            sheet = Image.new("RGBA", (CELL_W * zoom * 8, CELL_H * zoom))
            for direction in range(8):
                sheet.paste(capsule(kind, direction, zoom), (direction * CELL_W * zoom, 0))
            sheet.save(GFX / f"hyperloop_{kind}_{zoom}x.png")


main()
