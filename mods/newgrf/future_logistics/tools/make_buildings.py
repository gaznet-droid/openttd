#!/usr/bin/env python3
# GPL-2.0-only. Makes the drone port, spaceport, reusable rocket, hyperloop track and data centre graphics, and the
# parts of future_logistics.nml that refer to them (between the "Made by tools/make_buildings.py" marks).
# Needs Pillow and numpy.
#
#   python3 tools/make_buildings.py
#
# The data centre is the handoff art, cut into tiles. The rest are small 3D models in the handoff art's colours,
# drawn in the game's projection (render3d.py), so they fit the places where the game puts the vehicles.
import random
import re
from pathlib import Path

import numpy as np
from PIL import Image

from render3d import Scene, Sheet

HERE = Path(__file__).resolve().parent.parent
GFX = HERE / "gfx"
CONCRETE, PALE, ASPHALT, DARK = (152, 152, 147), (178, 177, 170), (66, 69, 76), (44, 47, 56)
WALL, WHITE, BLUE, GLASS = (92, 97, 108), (232, 236, 242), (20, 96, 235), (70, 150, 205)
YELLOW, ORANGE, STEEL, RED = (246, 194, 40), (232, 120, 40), (150, 158, 170), (225, 45, 40)
blocks = {}


# Airports

def pad(s, x, y, r, z=0.2):
    """A landing pad as in the handoff art: dark, with a blue ring, a centre mark and yellow ticks."""
    s.disc(x, y, z, r, DARK, texture=3)
    s.disc(x, y, z + .02, r * .97, BLUE, inner=r * .80)
    for i in range(8):
        a = i * np.pi / 4
        s.disc(x, y, z + .04, r * .98, WHITE, inner=r * .79, n=1, a0=a - .07, a1=a + .07)
    s.disc(x, y, z + .02, r * .26, WHITE)
    s.disc(x, y, z + .04, r * .12, BLUE)


def posts(s, points, height=3.2):
    """Low yellow marker posts along the edge."""
    for x, y in points:
        s.cylinder(x, y, .28, 0, height, YELLOW, n=8)


def lamp(s, x, y, height):
    s.cylinder(x, y, .22, 0, height, DARK, n=8)
    s.dome(x, y, .5, height, YELLOW, n=10)


def mast(s, x, y, z, height):
    s.cylinder(x, y, .25, z, z + height, DARK, n=8)
    s.dome(x, y, .45, z + height, RED, n=10)


def windows(s, axis, wall, start, end, z0, z1, step=2.0, colour=GLASS):
    """A row of windows on a wall facing x or y."""
    at = start
    while at + step * .7 <= end:
        (s.wall_x if axis == "x" else s.wall_y)(wall + .03, at, at + step * .7, z0, z1, colour, lit=False)
        at += step


def hangar(s, x0, x1, depth, height, colour):
    """A hangar for the depot tile, open towards the south-east."""
    s.box(x0, 1.5, 0, x1, depth, height, colour, top=(118, 122, 130))
    for i in range(4):
        a = x0 + 1 + (x1 - x0 - 2) * i / 4
        s.rect(a, 2.6, a + (x1 - x0 - 2) / 4 * .55, depth - 1, height + .05, BLUE)
    s.wall_y(depth + .03, x0, x1, height - 2.4, height - .8, BLUE)
    s.wall_y(depth + .03, x0 + 1.4, x1 - 1.4, 0, height - 3.4, (26, 28, 34))
    s.wall_y(depth + .05, x0 + 1.4, x1 - 1.4, height - 4.3, height - 3.4, YELLOW)
    s.wall_x(x1 + .03, 2.4, depth - .8, height - 5, height - 2.6, GLASS, lit=False)


def drone_port():
    """4 by 2 tiles, on the helistation's movements: hangar at (0, 0), pads at (40, 8), (56, 8) and (56, 24)."""
    s = Scene()
    s.ground = True
    s.rect(0, 0, 64, 32, 0, CONCRETE, texture=5)
    for i in range(1, 8):
        s.rect(i * 8 - .08, 0, i * 8 + .08, 32, .02, (128, 128, 124))
    for i in range(1, 4):
        s.rect(0, i * 8 - .08, 64, i * 8 + .08, .02, (128, 128, 124))
    s.rect(32.6, .6, 63.4, 31.4, .06, ASPHALT, texture=4)
    for x0, y0, x1, y1 in ((32.6, .6, 63.4, .95), (32.6, 31.05, 63.4, 31.4), (32.6, .6, 32.95, 31.4), (63.05, .6, 63.4, 31.4)):
        s.rect(x0, y0, x1, y1, .09, YELLOW)
    s.rect(3, 13, 13, 25, .06, ASPHALT, texture=4)
    s.rect(3, 18.5, 33, 25, .06, ASPHALT, texture=4)
    for x in range(5, 46, 4):
        s.rect(x, 21.7, x + 2, 22.3, .1, YELLOW)
    for x, y in ((40, 8), (56, 8), (56, 24)):
        pad(s, x, y, 6.6)
    # The fourth corner of the deck: charging bays.
    for i in range(3):
        s.rect(35 + i * 4, 26, 38 + i * 4, 30.2, .1, BLUE)
        s.rect(35.4 + i * 4, 26.4, 37.6 + i * 4, 29.8, .12, ASPHALT)
    s.ground = False
    hangar(s, 2, 14, 12.5, 15, WALL)
    # Parcel building.
    s.box(17.5, 2, 0, 30.5, 13, 20, WALL, top=(122, 126, 134))
    s.wall_y(13.03, 17.5, 30.5, 17.2, 18.8, BLUE)
    s.wall_x(30.53, 2, 13, 17.2, 18.8, BLUE)
    windows(s, "y", 13, 18.4, 30.2, 11, 15)
    windows(s, "x", 30.5, 2.8, 12.8, 11, 15)
    windows(s, "x", 30.5, 2.8, 12.8, 4, 8)
    for x in (18.6, 22.8, 27):
        s.wall_y(13.05, x, x + 2.8, 0, 7, PALE)
        s.wall_y(13.07, x, x + 2.8, 6.2, 7, YELLOW)
    s.box(19.5, 4, 20, 23, 8, 24, PALE)
    s.disc(21.2, 6, 24.05, 1.3, DARK)
    s.box(25, 4, 20, 28.5, 7, 23, PALE)
    mast(s, 29, 10.5, 20, 13)
    # Parcel lockers and crates in front.
    for x, colour in ((3, WHITE), (7.4, WHITE), (11.8, BLUE), (19, WHITE), (23.4, BLUE)):
        s.box(x, 28, 0, x + 3.6, 30.6, 5, colour, top=PALE)
        s.wall_y(30.63, x + .5, x + 3.1, 1, 3.6, (180, 186, 196))
    posts(s, [(x, 31.6) for x in range(1, 64, 5)] + [(63.6, y) for y in range(1, 32, 5)])
    lamp(s, 63, 16, 9)
    lamp(s, 48, 31, 9)
    lamp(s, 33.4, 31, 9)
    return s, (4, 2)


def spaceport():
    """5 by 4 tiles, on the commuter airport's movements: hangar at (4, 0); the game lands and
    launches helicopters at (40, 8) and (56, 8), so the launch pads are there."""
    s = Scene()
    s.ground = True
    s.rect(0, 0, 80, 64, 0, CONCRETE, texture=5)
    for i in range(1, 10):
        s.rect(i * 8 - .08, 0, i * 8 + .08, 64, .02, (130, 130, 126))
    for i in range(1, 8):
        s.rect(0, i * 8 - .08, 80, i * 8 + .08, .02, (130, 130, 126))
    s.rect(4, 18.5, 78, 26, .06, ASPHALT, texture=4)
    s.rect(64.5, 12, 77, 26, .06, ASPHALT, texture=4)
    for x in range(6, 76, 4):
        s.rect(x, 21.9, x + 2, 22.4, .1, YELLOW)
    for x in (40, 56):
        s.disc(x, 8, .1, 7.9, (120, 112, 100), n=8, a0=np.pi / 8, a1=np.pi / 8 + 2 * np.pi, texture=5)
        s.disc(x, 8, .12, 6.8, (86, 82, 78), texture=6)
        s.disc(x, 8, .14, 6.8, BLUE, inner=5.9)
        s.disc(x, 8, .14, 2.9, YELLOW, inner=2.5)
        s.disc(x, 8, .13, 2.5, (52, 48, 46), texture=6)
        for a in range(4):
            s.disc(x, 8, .16, 5.9, WHITE, inner=3.0, n=1, a0=a * np.pi / 2 - .05, a1=a * np.pi / 2 + .05)
        s.rect(x - 1.2, 15.8, x + 1.2, 18.6, .11, ASPHALT, texture=4)
    # Road and car park in front.
    s.rect(4, 31, 78, 35, .06, ASPHALT, texture=4)
    for x in range(6, 76, 4):
        s.rect(x, 32.8, x + 2, 33.1, .1, WHITE)
    s.rect(24, 55, 58, 62.5, .06, ASPHALT, texture=4)
    rng = random.Random(4)
    for i in range(16):
        s.rect(25 + i * 2, 55.4, 25.15 + i * 2, 58.2, .1, WHITE)
        if rng.random() < .7:
            colour = rng.choice([WHITE, BLUE, RED, STEEL, DARK, YELLOW])
            s.box(25.5 + i * 2, 55.8, .1, 26.7 + i * 2, 57.9, 1.6, colour)
            s.box(25.6 + i * 2, 56.3, 1.6, 26.6 + i * 2, 57.3, 2.6, GLASS)
    s.ground = False
    # Mission control.
    s.box(2, 2, 0, 14, 13, 16, WALL, top=(122, 126, 134))
    windows(s, "y", 13, 2.8, 13.8, 4, 12, step=1.8)
    windows(s, "x", 14, 2.8, 12.8, 4, 12, step=1.8)
    s.wall_y(13.03, 2, 14, 13.6, 15, BLUE)
    s.wall_x(14.03, 2, 13, 13.6, 15, BLUE)
    s.cylinder(8, 7.5, 3.6, 16, 21, WHITE)
    s.cylinder(8, 7.5, 4.0, 21, 24, GLASS, top=PALE)
    mast(s, 3.2, 3.2, 16, 14)
    s.dome(12, 4, 1.7, 16, WHITE)
    # Water tower beside the first pad.
    s.cylinder(19.5, 4.5, .7, 0, 22, STEEL)
    s.dome(19.5, 4.5, 3.1, 24, WHITE)
    s.turned(19.5, 4.5, [(.7, 18, STEEL), (3.1, 24, WHITE)])
    s.turned(19.5, 4.5, [(3.13, 24, BLUE), (3.05, 26, BLUE)])
    # Launch tower between the pads, with an arm to each.
    x0, x1, y0, y1, top = 46.7, 49.3, 1.0, 3.6, 66
    for x in (x0, x1):
        for y in (y0, y1):
            s.line((x, y, 0), (x, y, top), .42, (205, 172, 138))
    for i in range(11):
        a, b = i * 6, i * 6 + 6
        for p, q in (((x0, y1), (x1, y1)), ((x1, y0), (x1, y1))):
            s.line((*p, b), (*q, b), .3, (190, 158, 125))
            s.line((*p, a), (*q, b), .22, STEEL)
            s.line((*q, a), (*p, b), .22, STEEL)
    s.box(x0 - .6, y0 - .6, top, x1 + .6, y1 + .6, top + 5, DARK, top=PALE)
    windows(s, "y", y1 + .6, x0 - .4, x1 + .8, top + 1.4, top + 3.6, step=1.1)
    windows(s, "x", x1 + .6, y0 - .4, y1 + .8, top + 1.4, top + 3.6, step=1.1)
    mast(s, 48, 2.3, top + 5, 7)
    for z in (30, 48):
        for x in (42.2, 53.8):
            s.line((48, 3.2, z), (x, 5.4, z), .55, DARK)
            s.line((48, 3.2, z - 5), (x, 5.4, z), .3, DARK)
            s.box(x - .6, 4.8, z - 1.5, x + .6, 6, z + 1.5, STEEL)
    # Fuel tanks beside the first pad.
    for x in (25.6, 29.3):
        s.cylinder(x, 3.2, 1.6, 0, 17, WHITE)
        s.dome(x, 3.2, 1.6, 17, WHITE, height=2.5)
        s.turned(x, 3.2, [(1.64, 11, BLUE), (1.64, 13, BLUE)])
    s.line((30.9, 3.2, 1.5), (36, 3.2, 1.5), .5, STEEL)
    hangar(s, 65.5, 78.5, 12, 17, PALE)
    # Terminal, with a glass front and solar panels.
    s.box(26, 39, 0, 57, 52, 9, PALE, top=(202, 204, 206))
    windows(s, "y", 52, 27, 56.8, 1, 7, step=1.6)
    windows(s, "x", 57, 39.8, 51.8, 1, 7, step=1.6)
    s.wall_y(52.03, 26, 57, 7.4, 8.6, BLUE)
    s.wall_x(57.03, 39, 52, 7.4, 8.6, BLUE)
    for i in range(6):
        for j in range(2):
            x, y = 27.5 + i * 4.9, 40.5 + j * 5.6
            s.box(x, y, 9, x + 3.9, y + 4.4, 9.8, (34, 58, 116))
            for k in (1.3, 2.6):
                s.rect(x + k - .06, y, x + k + .06, y + 4.4, 9.85, (110, 140, 200))
    # Fuel farm.
    for x, y in ((6, 42), (12.5, 42), (6, 49), (12.5, 49)):
        s.dome(x, y, 2.6, 4.5, WHITE)
        s.cylinder(x, y, 2.6, 1, 4.5, WHITE)
        s.turned(x, y, [(2.64, 3, BLUE), (2.64, 4.3, BLUE)])
    s.line((2.5, 45.5, 1), (17, 45.5, 1), .5, STEEL)
    s.box(4, 55, 0, 13, 60, 6, WALL, top=PALE)
    s.wall_y(60.03, 5, 8, 0, 4.4, YELLOW)
    # Tracking dish.
    s.cylinder(68, 46, 2.4, 0, 5, PALE)
    s.line((68, 46, 5), (68, 46, 11), .9, STEEL)
    aim = np.array([.55, .55, .63]) / np.linalg.norm([.55, .55, .63])
    side = np.cross(aim, [0, 0, 1.0]) / np.linalg.norm(np.cross(aim, [0, 0, 1.0]))
    up = np.cross(side, aim)

    def tilt(p, direction=False):
        moved = side * p[0] + up * p[1] + aim * p[2]
        return moved if direction else np.array([68, 46, 13]) + moved * (1, 1, 2.45)
    rings = [(5.2, 1.6), (3.9, .9), (2.6, .4), (1.3, .1), (.01, 0)]
    for (r0, a0), (r1, a1) in zip(rings[:-1], rings[1:]):
        for i in range(28):
            a, b = i * 2 * np.pi / 28, (i + 1) * 2 * np.pi / 28
            quad = [(r0 * np.cos(a), r0 * np.sin(a), a0), (r0 * np.cos(b), r0 * np.sin(b), a0),
                    (r1 * np.cos(b), r1 * np.sin(b), a1), (r1 * np.cos(a), r1 * np.sin(a), a1)]
            inward = np.array([-(a0 - a1) * np.cos((a + b) / 2), -(a0 - a1) * np.sin((a + b) / 2), 1.0])
            s.face([tilt(p) for p in quad], WHITE, shade=tilt(inward / np.linalg.norm(inward), True))
    s.line(tilt((0, 0, 0)), tilt((0, 0, 3)), .3, DARK)
    s.box(64, 55, 0, 74, 60, 6, WALL, top=PALE)
    windows(s, "y", 60, 64.8, 74, 2, 4.4)
    posts(s, [(x, 63.6) for x in range(1, 80, 5)] + [(79.6, y) for y in range(1, 64, 5)] +
          [(x, .5) for x in range(1, 80, 5)] + [(.5, y) for y in range(1, 64, 5)])
    for x, y in ((24.5, 17), (64, 17), (22, 36.5), (60, 36.5), (79, 30), (40, 63)):
        lamp(s, x, y, 10)
    return s, (5, 4)


def airport(name, model):
    scene, (width, height) = model
    sheet, text, layout = Sheet(name), [], []
    for y in range(height):
        for x in range(width):
            clip = (x * 16, y * 16, x * 16 + 16, y * 16 + 16)
            number, tag = y * width + x, f"{name}_{x}_{y}"
            text.append(sheet_entry(sheet, f"{tag}_ground", [scene.render(True, clip, (*clip[:2], 0))]))
            building, bounds = "", scene.bounds(clip)
            if bounds:
                origin = (int(bounds[0]) - clip[0], int(bounds[1]) - clip[1])
                size = [max(1, int(np.ceil(bounds[i + 3])) - clip[i] - origin[i]) for i in (0, 1)]
                part = scene.render(False, clip, (clip[0] + origin[0], clip[1] + origin[1], 0))
                text.append(sheet_entry(sheet, f"{tag}_building", [part]))
                building = (f"    building {{ sprite: {tag}_building(0); xoffset: {origin[0]}; yoffset: {origin[1]}; "
                            f"xextent: {size[0]}; yextent: {size[1]}; zextent: {min(127, int(np.ceil(bounds[5])))}; }}\n")
            text.append(f"spritelayout {tag}_layout {{\n    ground {{ sprite: {tag}_ground(0); }}\n{building}}}\n"
                        f"item(FEAT_AIRPORTTILES, {tag}, {TILE_IDS[name] + number}) {{\n"
                        f"    property {{ substitute: 0; }}\n    graphics {{ default: {tag}_layout; }}\n}}")
            layout.append(f"    {x}, {y}: {tag};")
    # The picture in the build window: the whole airport at a smaller size.
    pixels, _, _, _ = scene.render()
    step = 2
    h, w = pixels.shape[0] // (4 * step) * 4 * step, pixels.shape[1] // (4 * step) * 4 * step
    small = pixels[:h, :w].reshape(h // step, step, w // step, step, 4).mean((1, 3))
    text.append(sheet_entry(sheet, f"{name}_preview", [(small, 0, 0, True)]))
    text.append(f"tilelayout {name}_tiles {{\n    rotation: DIRECTION_NORTH;\n" + "\n".join(layout) + "\n}")
    finish_block(name, sheet, text)


# Sprites are placed in a sheet first, and the text that refers to them is written once the sheet is complete.

def sheet_entry(sheet, identifier, sprites):
    return identifier, [sheet.add(sprite) for sprite in sprites]


def finish_block(name, sheet, text):
    sheet.save(GFX)
    blocks[name] = "\n".join(sheet.nml(*part) if isinstance(part, tuple) else part for part in text)


TILE_IDS = {"drone_port": 0, "spaceport": 8}


# Reusable rocket

SKIN = (288, 292, 300)  # Brighter than white: a rocket has no lit top, only sides.
ROCKET = [(1.0, 0, DARK), (1.45, 3, (70, 74, 84)), (1.6, 5, SKIN), (1.6, 21, BLUE), (1.6, 23, SKIN), (1.6, 33, DARK),
          (1.6, 38, SKIN), (1.6, 45, BLUE), (1.6, 46.5, SKIN), (1.75, 47.5, SKIN), (1.75, 52, SKIN), (1.45, 55, DARK),
          (.9, 57.8, DARK), (.05, 59.5, DARK)]


def rocket_model(matrix=None, legs=True):
    s = Scene()
    put = matrix or (lambda p, direction=False: np.asarray(p, float))
    s.turned(0, 0, ROCKET, 24, matrix=matrix)
    for i in range(4):
        a = i * np.pi / 2 + .5
        ca, sa = np.cos(a), np.sin(a)
        if legs:  # Landing legs out, for standing on the pad.
            s.line(put((1.4 * ca, 1.4 * sa, 9)), put((4.0 * ca, 4.0 * sa, 0)), .5, DARK)
            s.line(put((1.3 * ca, 1.3 * sa, 3.5)), put((3.7 * ca, 3.7 * sa, .8)), .35, STEEL)
            s.line(put((3.5 * ca, 3.5 * sa, .2)), put((4.5 * ca, 4.5 * sa, .2)), .6, DARK)
        else:
            s.line(put((1.6 * ca, 1.6 * sa, 3.5)), put((1.7 * ca, 1.7 * sa, 12)), .7, DARK)
        s.line(put((1.5 * ca, 1.5 * sa, 35)), put((3.0 * ca, 3.0 * sa, 35.3)), .8, STEEL)  # Grid fins.
    return s


def flame(frame, plume):
    """Engine flame, and for launch and landing an exhaust cloud, below a rocket whose foot is at (0, 0)."""
    rng = random.Random(frame * 7 + plume)
    top, w, h = -8, 88, 62
    yy, xx = np.mgrid[0:h * 4, 0:w * 4] / 4 + .125
    xx, yy = xx - w / 2, yy + top
    out = np.zeros((h * 4, w * 4, 4))

    def over(rgb, alpha):
        out[..., :3] = np.asarray(rgb) * alpha[..., None] + out[..., :3] * (1 - alpha[..., None])
        out[..., 3] = 255 * alpha + out[..., 3] * (1 - alpha)
    if plume:
        for _ in range(34):
            spread = rng.random()
            x, y = rng.uniform(-1, 1) * (8 + 28 * spread), rng.uniform(2, 14) + 14 * spread * rng.random()
            r = rng.uniform(4, 8) * (.8 + .4 * spread)
            shade = rng.randint(196, 244)
            over((shade, shade, shade + 4), .75 * np.clip(1.5 * (1 - np.hypot(xx - x, (yy - y) * 1.5) / r), 0, 1))
    length = 26 + 5 * frame
    for colour, wide, long in ((ORANGE, 4.6, 1.0), ((255, 190, 50), 3.2, .8), ((255, 248, 214), 1.8, .55)):
        t = np.clip((yy + 1) / (length * long), 0, 1)
        edge = wide * np.sqrt(np.clip(1 - t, 0, 1)) * (.62 + .5 * np.sin(np.pi * np.clip(t * 1.4, 0, 1)))
        over(colour, np.where((yy > -1) & (t < 1), np.clip((edge - np.abs(xx)) * 1.6, 0, 1), 0) * (1 - .5 * t))
    return out, -w // 2 * 4, top * 4


def stack(lower, upper):
    """Draw one rendered sprite over another."""
    (a, ax, ay, *_), (b, bx, by, *_) = lower, upper
    x0, y0 = min(ax, bx), min(ay, by)
    x1, y1 = max(ax + a.shape[1], bx + b.shape[1]), max(ay + a.shape[0], by + b.shape[0])
    out = np.zeros((y1 - y0, x1 - x0, 4))
    out[ay - y0:ay - y0 + a.shape[0], ax - x0:ax - x0 + a.shape[1]] = a
    part = out[by - y0:by - y0 + b.shape[0], bx - x0:bx - x0 + b.shape[1]]
    part[:] = b + part * (1 - b[..., 3:] / 255)
    return out, x0, y0, False


def rocket():
    sheet, text = Sheet("rocket"), []
    standing = rocket_model().render()
    text.append(sheet_entry(sheet, "rocket_standing", [standing] * 8))
    # Lying on a transporter: between the pad and the hangar, and in lists and windows.
    lying = []
    for dx, dy in ((-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1)):
        along = np.array([dx, dy, 0]) / np.hypot(dx, dy)
        side = np.array([-along[1], along[0], 0])
        s = Scene()

        def lay(p, direction=False):
            if direction:
                return side * p[0] + np.array([0, 0, 1.0]) * p[1] + along * p[2]
            return along * (p[2] / 59.5 * 20 - 10) + side * p[0] + np.array([0, 0, 6.6 + p[1] * 2.45])
        for a in (-7, -2.5, 2, 6):
            for b in (-1.5, 1.5):
                c = along * a + side * b
                s.line(c - along * .8 + (0, 0, .9), c + along * .8 + (0, 0, .9), .8, DARK)
        s.line(along * -9 + (0, 0, 2.2), along * 8 + (0, 0, 2.2), 1.6, YELLOW)
        for a in (-6, 4):
            s.line(along * a + side * -1.6 + (0, 0, 3), along * a + side * 1.6 + (0, 0, 3), .9, STEEL)
        s.faces += rocket_model(lay, legs=False).faces
        lying.append(s.render())
    text.append(sheet_entry(sheet, "rocket_lying", lying))
    # In the air the rocket is drawn as the helicopter's rotor, which the game draws 5 pixels higher.
    folded, landing = rocket_model(legs=False).render(), rocket_model().render()
    frames = [None]
    for frame in range(3):
        pixels, x, y, _ = stack(flame(frame, False), folded)
        frames.append((pixels, x, y + 20, False))
    text.append(sheet_entry(sheet, "rocket_flying", frames))
    frames = [None]
    for frame in range(3):
        pixels, x, y, _ = stack(flame(frame, True), landing)
        frames.append((pixels, x, y + 20, False))
    text.append(sheet_entry(sheet, "rocket_launching", frames))
    text.append(sheet_entry(sheet, "rocket_hidden", [None] * 8))
    text.append(sheet_entry(sheet, "rocket_no_flame", [None] * 4))
    finish_block("rocket", sheet, text)


# Hyperloop

DECK, RAIL = 4.4, 1.5  # Half widths of the guideway and of the space between its rails.
PATHS = {  # Where each piece of track runs: two points on the tile's edge.
    "x": ((0, 8), (16, 8)), "y": ((8, 0), (8, 16)), "n": ((8, 0), (0, 8)), "s": ((16, 8), (8, 16)),
    "e": ((0, 8), (8, 16)), "w": ((8, 0), (16, 8)),
}
HEIGHTS = {  # Height of the ground at a point of the tile, for each kind of slope.
    "flat": lambda x, y: 0, "ne": lambda x, y: 8 - x / 2, "se": lambda x, y: y / 2, "sw": lambda x, y: x / 2,
    "nw": lambda x, y: 8 - y / 2,
}


def frame_of(track):
    a, b = (np.array(p, float) for p in PATHS[track])
    along = (b - a) / np.linalg.norm(b - a)
    return a, b, along, np.array([-along[1], along[0]])


def strip(s, track, slope, from_side, to_side, z, colour, texture=0, start=0.0, end=1.0, extend=0.0):
    """A band along a piece of track, cut off at the tile's edge."""
    a, b, along, side = frame_of(track)
    length = np.linalg.norm(b - a)
    corners = []
    for t, across in ((start * length - extend, from_side), (end * length + extend, from_side),
                      (end * length + extend, to_side), (start * length - extend, to_side)):
        corners.append(a + along * t + side * across)
    points = [(x, y, HEIGHTS[slope](x, y) + z) for x, y in clip_to_tile(corners)]
    if len(points) > 2:
        up = np.zeros(3)
        for i in range(len(points)):
            up += np.cross(points[i], points[(i + 1) % len(points)])
        s.face(points if up[2] > 0 else points[::-1], colour, shade=(0, 0, 1), texture=texture)


def clip_to_tile(points):
    for axis in (0, 1):
        for limit, sign in ((0, 1), (16, -1)):
            out = []
            for p, q in zip(points, points[1:] + points[:1]):
                a, b = (p[axis] - limit) * sign, (q[axis] - limit) * sign
                if a >= 0:
                    out.append(p)
                if a * b < 0:
                    out.append(p + (q - p) * a / (a - b))
            points = out
            if not points:
                return []
    return points


def guideway(s, track, slope="flat", deck=True, rails=True):
    diagonal = track in "nsew"
    extend = 5 if diagonal else 0
    if deck:
        strip(s, track, slope, -DECK, DECK, .1, (120, 122, 126), 4, extend=extend)
        strip(s, track, slope, -DECK + .7, DECK - .7, .15, (74, 78, 88), 3, extend=extend)
    if rails:
        for i in range(4):
            strip(s, track, slope, -RAIL, RAIL, .18, (104, 110, 122), start=i / 4 + .06, end=i / 4 + .16)
        for sign in (-1, 1):
            strip(s, track, slope, sign * RAIL - .32, sign * RAIL + .32, .2, (196, 206, 220), extend=extend)
            strip(s, track, slope, sign * 2.9 - .22, sign * 2.9 + .22, .2, (40, 128, 255), extend=extend)


def track_sprites(sheet, deck):
    """The ten pieces that ground and overlay sprites share: X, Y, N, S, E, W and four slopes."""
    out = []
    for track, slope in (("x", "flat"), ("y", "flat"), ("n", "flat"), ("s", "flat"), ("e", "flat"), ("w", "flat"),
                         ("x", "ne"), ("y", "se"), ("x", "sw"), ("y", "nw")):
        s = Scene()
        guideway(s, track, slope, deck=deck)
        out.append(s.render())
    return out


def junction(tracks, rails=False):
    s = Scene()
    for track in tracks:
        guideway(s, track, rails=False)
    if rails:
        for track in tracks:
            guideway(s, track, deck=False)
    return s.render()


def tube(track, slope, anchor):
    """A piece of the glass tube, drawn over the train. The game's overhead wire takes its place."""
    a, b, along, side = frame_of(track)
    length = np.linalg.norm(b - a)
    wide, tall, steps = 4.1, 9.6, 26
    s = Scene()
    angles = np.linspace(-.05 * np.pi, 1.05 * np.pi, steps + 1)

    def point(t, angle, grow=0.0):
        x, y = a + along * t + side * np.cos(angle) * (wide + grow)
        return x, y, HEIGHTS[slope](*(np.clip(a + along * t, 0, 16))) + max(0, np.sin(angle)) * (tall + grow * 2.45)
    ribs = [0, length / 2 - .3, length] if track in "xy" else [0, length]
    for p, q in zip(angles[:-1], angles[1:]):
        m = (p + q) / 2
        out = np.append(side * np.cos(m), np.sin(m))
        facing = out @ np.array([1, 1, .82]) / np.linalg.norm([1, 1, .82])
        if facing <= 0:
            continue
        glint = max(0.0, 1 - abs(facing - .93) / .07)
        rgba = (170 + 85 * glint, 212 + 43 * glint, 245 + 10 * glint, 58 + 90 * (1 - facing) ** 2 + 95 * glint)
        s.face([point(0, p), point(length, p), point(length, q), point(0, q)], rgba, shade=out if out @ np.array([1, 1, .82]) > 0 else None, lit=False)
        for start in ribs:
            begin, stop = max(0, start - .3), min(length, start + .3)
            s.face([point(begin, p, .12), point(stop, p, .12), point(stop, q, .12), point(begin, q, .12)],
                   (206, 214, 226, 235), shade=out, lit=False)
    return s.render(anchor=anchor, solid=False)


def tubes():
    """In the order of the game's overhead wires. Each comes three times, for different pylon positions, which make no
    difference here. The anchors are where the game places each wire (table/elrail_data.h)."""
    one = [tube("x", "flat", (0, 7, 10)), tube("y", "flat", (7, 0, 10)), tube("s", "flat", (15, 8, 10)),
           tube("w", "flat", (8, 0, 10)), tube("x", "ne", (0, 7, 17)), tube("y", "se", (7, 0, 19)),
           tube("x", "sw", (0, 7, 19)), tube("y", "nw", (7, 0, 17))]
    return one * 3 + [None] * 4


def depot(direction):
    """A depot shaped like a wide tube. Returns the parts behind and in front of the vehicle, open to the south-east
    or south-west, or the closed back for the other two."""
    along_y = direction in ("se", "nw")
    wide, tall = 6.2, 15
    back, front = Scene(), Scene()

    def place(across, along, z):
        return (8 + across, along, z) if along_y else (along, 8 + across, z)
    angles = np.linspace(0, np.pi, 25)
    for p, q in zip(angles[:-1], angles[1:]):
        m = (p + q) / 2
        points = [place(np.cos(p) * wide, 2, np.sin(p) * tall), place(np.cos(p) * wide, 15.4, np.sin(p) * tall),
                  place(np.cos(q) * wide, 15.4, np.sin(q) * tall), place(np.cos(q) * wide, 2, np.sin(q) * tall)]
        out = np.array(place(np.cos(m), 0, np.sin(m))) - (place(0, 0, 0))
        colour = BLUE if abs(m - np.pi / 2) < .14 else (GLASS if .5 < abs(m - np.pi / 2) < .72 else WHITE)
        front.face(points, colour, shade=out)
        back.face(points, (58, 62, 72), shade=-out)
        for start in (2, 8.4, 14.8):
            ring = [place(np.cos(p) * (wide + .15), start, np.sin(p) * (tall + .4)), place(np.cos(p) * (wide + .15), start + .6, np.sin(p) * (tall + .4)),
                    place(np.cos(q) * (wide + .15), start + .6, np.sin(q) * (tall + .4)), place(np.cos(q) * (wide + .15), start, np.sin(q) * (tall + .4))]
            front.face(ring, STEEL, shade=out)
        # Rim of the mouth, and the end wall.
        toward = np.array([0, 1.0, 0]) if along_y else np.array([1.0, 0, 0])
        rim = [place(np.cos(p) * wide, 15.42, np.sin(p) * tall), place(np.cos(q) * wide, 15.42, np.sin(q) * tall),
               place(np.cos(q) * wide * .86, 15.42, np.sin(q) * tall * .88), place(np.cos(p) * wide * .86, 15.42, np.sin(p) * tall * .88)]
        front.face(rim, STEEL, shade=toward)
        end = [place(0, 0, 0), place(np.cos(p) * wide, 0, np.sin(p) * tall), place(np.cos(q) * wide, 0, np.sin(q) * tall)]
        back.face([np.array(e) + place(-8 if along_y else 0, 2, 0) * np.array([0, 1, 0] if along_y else [0, 0, 0]) + ([0, 0, 0] if along_y else [2, 0, 0]) for e in end],
                  (40, 43, 52), shade=toward)
        if direction in ("ne", "nw"):
            shut = [np.array(e) + ([0, 15.44, 0] if along_y else [15.44, 0, 0]) for e in end]
            front.face(shut, WALL, shade=toward)
    if direction == "se":
        return back.render(anchor=(2, 2, 0)), front.render(anchor=(13, 2, 0))
    if direction == "sw":
        return back.render(anchor=(2, 2, 0)), front.render(anchor=(2, 13, 0))
    return (front.render(anchor=(2, 13, 0)) if direction == "ne" else front.render(anchor=(13, 2, 0))),


def hyperloop():
    sheet, text = Sheet("hyperloop_track"), []
    ground = track_sprites(sheet, True)
    text.append(sheet_entry(sheet, "tube_ground", ground + [
        junction("xy", rails=True), junction("xsw"), junction("xne"), junction("yse"), junction("ynw"), junction("xynsew")]))
    text.append(sheet_entry(sheet, "tube_rails", track_sprites(sheet, False)))
    text.append(sheet_entry(sheet, "tube_bridge", ground[:2] + ground[6:]))
    # In a tunnel mouth, by the direction the tunnel leads: only the half outside is track.
    mouths = []
    for track, start, end in (("x", .45, 1), ("y", 0, .55), ("x", 0, .55), ("y", .45, 1)):
        s = Scene()
        strip(s, track, "flat", -DECK, DECK, .1, (120, 122, 126), 4, start, end)
        strip(s, track, "flat", -DECK + .7, DECK - .7, .15, (74, 78, 88), 3, start, end)
        for sign in (-1, 1):
            strip(s, track, "flat", sign * RAIL - .32, sign * RAIL + .32, .2, (196, 206, 220), 0, start, end)
            strip(s, track, "flat", sign * 2.9 - .22, sign * 2.9 + .22, .2, (40, 128, 255), 0, start, end)
        mouths.append(s.render())
    text.append(sheet_entry(sheet, "tube_tunnel", mouths))
    text.append(sheet_entry(sheet, "tube_glass", tubes()))
    text.append(sheet_entry(sheet, "tube_no_pylons", [None] * 8))
    text.append(sheet_entry(sheet, "tube_depot", [*depot("se"), *depot("sw"), *depot("ne"), *depot("nw")]))
    finish_block("hyperloop_track", sheet, text)


# Data centre

def data_centre():
    """The handoff art over 4 by 4 tiles. The tiles along the front each draw the part of the picture in their own
    32-pixel column, and the others only ground, so nothing is drawn twice and it sorts with its neighbours."""
    art = Image.open(HERE / "art/originals/data_centre.webp").convert("RGBA")
    art = art.crop(art.getchannel("A").point(lambda a: 255 if a > 128 else 0).getbbox())
    width = 238 * 4
    height = round(art.height * width / art.width)
    art = np.asarray(art.convert("RGBa").resize((width, height), Image.LANCZOS)).astype(float)
    canvas = np.zeros((226 * 4, 256 * 4, 4))
    bottom, left = canvas.shape[0] - 4 * 4, (canvas.shape[1] - width) // 2
    canvas[bottom - height:bottom, left:left + width] = art
    top = 128 * 4 - canvas.shape[0]  # The canvas ends at the front corner of the site, 128 pixels below its back corner.
    sheet, text, tiles, layout = Sheet("data_centre"), [], [], []
    s = Scene()
    s.ground = True
    s.rect(-1, -1, 17, 17, 0, (146, 143, 138), texture=5)
    text.append(sheet_entry(sheet, "data_centre_ground", [s.render(True, (0, 0, 16, 16))]))
    text.append("spritelayout data_centre_site {\n    ground { sprite: data_centre_ground(0); }\n}")
    number = 0
    parts = {(3, k): (32 * k, 32 * k + 32) for k in range(3)}
    parts.update({(k, 3): (256 - 32 * k - 32, 256 - 32 * k) for k in range(3)})
    parts[3, 3] = (96, 160)
    for y in range(4):
        for x in range(4):
            if (x, y) not in parts:
                layout.append(f"    {x}, {y}: data_centre_plain;")
                continue
            a, b = parts[x, y]
            number += 1
            tag = f"data_centre_{x}_{y}"
            origin_x, origin_y = (y - x) * 32 * 4, (x + y) * 16 * 4
            sprite = (canvas[:, a * 4:b * 4], (a - 128) * 4 - origin_x, top - origin_y, True)
            text.append(sheet_entry(sheet, f"{tag}_picture", [sprite]))
            text.append(f"spritelayout {tag}_layout {{\n    ground {{ sprite: data_centre_ground(0); }}\n"
                        f"    building {{ sprite: {tag}_picture(0); xextent: 16; yextent: 16; zextent: 100; }}\n}}\n"
                        f"switch (FEAT_INDUSTRYTILES, SELF, {tag}_stage, construction_state) {{\n"
                        f"    0..1: data_centre_site;\n    {tag}_layout;\n}}")
            tiles.append((tag, number, f"{tag}_stage"))
            layout.append(f"    {x}, {y}: {tag};")
    for tag, number, graphics in [("data_centre_plain", 0, "data_centre_site")] + tiles:
        text.append(f"item(FEAT_INDUSTRYTILES, {tag}, {number}) {{\n    property {{\n        substitute: 0;\n"
                    f"        land_shape_flags: bitmask(LSF_ONLY_ON_FLAT_LAND);\n"
                    f'        accepted_cargos: [[VALU, 8], [GOLD, 8], [DIAM, 8]];\n    }}\n'
                    f"    graphics {{\n        default: {graphics};\n        autoslope: CB_RESULT_NO_AUTOSLOPE;\n    }}\n}}")
    text.append("tilelayout data_centre_tiles {\n" + "\n".join(layout) + "\n}")
    finish_block("data_centre", sheet, text)


def main():
    airport("drone_port", drone_port())
    airport("spaceport", spaceport())
    rocket()
    hyperloop()
    data_centre()
    path = HERE / "future_logistics.nml"
    source = path.read_text()
    for name, text in blocks.items():
        pattern = re.compile(rf"(/\* Made by tools/make_buildings\.py: {name} \*/\n).*?(/\* End of {name} \*/)", re.S)
        source, count = pattern.subn(lambda m: m[1] + text + "\n" + m[2], source)
        assert count == 1, f"no place for {name} in future_logistics.nml"
    path.write_text(source)


if __name__ == "__main__":
    main()
