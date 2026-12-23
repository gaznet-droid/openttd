#!/usr/bin/env python3
# GPL-2.0-only. Makes the drone port, spaceport, reusable rocket, hyperloop track and data centre graphics, and the
# parts of future_logistics.nml that refer to them (between the "Made by tools/make_buildings.py" marks).
# Needs Pillow and numpy.
#
#   python3 tools/make_buildings.py
#
# The data centre is the handoff art, cut into tiles, and the spaceport and rocket are put together from pieces of it.
# The rest are small 3D models in the handoff art's colours,
# drawn in the game's projection (render3d.py), so they fit the places where the game puts the vehicles.
import random
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from render3d import Scene, Sheet

HERE = Path(__file__).resolve().parent.parent
GFX = HERE / "gfx"
CONCRETE, PALE, ASPHALT, DARK = (152, 152, 147), (178, 177, 170), (66, 69, 76), (44, 47, 56)
WALL, WHITE, BLUE, GLASS = (92, 97, 108), (232, 236, 242), (20, 96, 235), (70, 150, 205)
YELLOW, ORANGE, STEEL, RED = (246, 194, 40), (232, 120, 40), (150, 158, 170), (225, 45, 40)
blocks = {}


# Airports. Each is a ground picture and a list of pieces that stand on it. A piece is cut into the 32-pixel columns
# that the game draws for a tile, and each column is drawn by the tile at the piece's front in that column.

def cut(name, polygon, anchor, scale):
    """Cut a piece out of the handoff art. Points are in thousandths of the picture; anchor is the piece's front corner on
    the ground; scale is pixels at normal zoom for each thousandth. Returns the image at 4x and the anchor's place in it."""
    art = Image.open(HERE / f"art/originals/{name}.webp").convert("RGBA")
    unit = art.width / 1000
    mask = Image.new("L", art.size)
    ImageDraw.Draw(mask).polygon([(x * unit, y * unit) for x, y in polygon], fill=255)
    alpha = np.minimum(np.asarray(art.getchannel("A")), np.asarray(mask))
    art.putalpha(Image.fromarray(alpha))
    x0, y0 = min(x for x, _ in polygon), min(y for _, y in polygon)
    x1, y1 = max(x for x, _ in polygon), max(y for _, y in polygon)
    art = art.crop([round(v * unit) for v in (x0, y0, x1, y1)])
    size = [max(1, round(v * scale * 4)) for v in (x1 - x0, y1 - y0)]
    pixels = np.asarray(art.convert("RGBa").resize(size, Image.LANCZOS)).astype(float)
    return pixels, (anchor[0] - x0) * scale * 4, (anchor[1] - y0) * scale * 4


class Port:
    def __init__(self, width, height):
        self.width, self.height = width, height
        self.left, self.top = width * 128 + 32, 160
        self.ground = np.zeros((self.top + (width + height) * 64 + 32, (width + height) * 128 + 64, 4))
        self.pieces = []

    def at(self, x, y, z=0):
        """Place of a point of the world in the ground picture."""
        return self.left + (y - x) * 8, self.top + (x + y - z) * 4

    def paint(self, pixels, x, y):
        """Draw a picture onto the ground. x and y are its top left corner in the ground picture."""
        x, y = round(x), round(y)
        h, w = pixels.shape[:2]
        part = self.ground[y:y + h, x:x + w]
        part[:] = pixels + part * (1 - pixels[..., 3:] / 255)

    def paint_scene(self, scene, seed=3):
        pixels, x, y, _ = scene.render(detailed=True, seed=seed)
        self.paint(pixels, x + self.left, y + self.top)

    def paint_cut(self, piece, x, y, z=0):
        pixels, ax, ay = piece
        gx, gy = self.at(x, y, z)
        self.paint(pixels, gx - ax, gy - ay)

    def stand(self, piece, x, y, footprint, height, roof=None):
        """Add a standing piece of the handoff art, with its anchor on a point of the ground."""
        pixels, ax, ay = piece
        self.pieces.append((pixels, round((y - x) * 8 - ax), round((x + y) * 4 - ay), footprint, height, roof))

    def model(self, scene, footprint, height, roof=None, seed=3):
        """Add a standing 3D model."""
        pixels, x, y, _ = scene.render(detailed=True, seed=seed)
        self.pieces.append((pixels, x, y, footprint, height, roof))

    def ground_tile(self, tx, ty):
        """A tile's part of the ground picture, with a rim that its neighbours draw the same."""
        yy, xx = np.mgrid[0:self.ground.shape[0], 0:self.ground.shape[1]]
        sx, sy = (xx + .5 - self.left) / 4, (yy + .5 - self.top) / 4
        wx, wy = (sy - sx / 2) / 2, (sy + sx / 2) / 2
        lift = np.maximum(0, -np.minimum(wx, wy))  # What rises above the back edges goes with the ground below it.
        keep = np.ones(wx.shape, bool)
        for at, tile, last in ((wx + lift, tx, self.width - 1), (wy + lift, ty, self.height - 1)):
            if tile > 0:
                keep &= at >= tile * 16 - .6
            if tile < last:
                keep &= at <= tile * 16 + 16.6
        part = self.ground * keep[..., None]
        ox, oy = self.at(tx * 16, ty * 16)
        rows, columns = np.where(part[..., 3].max(1) > 8)[0], np.where(part[..., 3].max(0) > 8)[0]
        r0, c0 = oy + (rows[0] - oy) // 4 * 4, ox + (columns[0] - ox) // 4 * 4
        r1, c1 = r0 + -(-(rows[-1] + 1 - r0) // 4) * 4, c0 + -(-(columns[-1] + 1 - c0) // 4) * 4
        return part[r0:r1, c0:c1], c0 - ox, r0 - oy, True

    def columns(self):
        """Every piece cut into columns: (tile, bounding box in the tile, sprite)."""
        for pixels, x, y, (x0, y0, x1, y1), height, roof in self.pieces:
            h, w = pixels.shape[:2]
            for k in range(x // 128, (x + w - 1) // 128 + 1):
                a, b = max(x, k * 128), min(x + w, k * 128 + 128)
                part = pixels[:, a - x:b - x]
                if part[..., 3].max() < 8:
                    continue
                middle = (k * 32 + 16) / 2
                fx, fy = (x1, x1 + middle) if x1 + middle <= y1 else (y1 - middle, y1)
                fx, fy = np.clip(fx, x0, x1), np.clip(fy, y0, y1)
                tx = int(np.clip((fx - .01) // 16, 0, self.width - 1))
                ty = int(np.clip((fy - .01) // 16, 0, self.height - 1))
                box = [max(x0, tx * 16), max(y0, ty * 16), min(x1, tx * 16 + 16), min(y1, ty * 16 + 16)]
                bx, by = int(box[0]), int(box[1])
                size = max(1, int(np.ceil(box[2])) - bx), max(1, int(np.ceil(box[3])) - by)
                base = 0 if roof is None else roof - 1
                ox, oy = (by - bx) * 8, (bx + by - base) * 4
                left, up = (a - ox) // 4 * 4, (y - oy) // 4 * 4
                padded = np.zeros((-(-(y - oy + h - up) // 4) * 4, -(-(b - ox - left) // 4) * 4, 4))
                padded[y - oy - up:y - oy - up + h, a - ox - left:b - ox - left] = part
                yield (tx, ty), (bx - tx * 16, by - ty * 16, *size, base, height if roof is None else 1), (padded, left, up, True)


    def picture(self):
        """The whole airport in one image, pieces from back to front."""
        room = 400
        canvas = np.zeros((self.ground.shape[0] + room, self.ground.shape[1], 4))
        canvas[room:] = self.ground
        for pixels, x, y, box, _, _ in sorted(self.pieces, key=lambda piece: piece[3][0] + piece[3][1] + piece[3][2] + piece[3][3]):
            h, w = pixels.shape[:2]
            part = canvas[y + self.top + room:y + self.top + room + h, x + self.left:x + self.left + w]
            part[:] = pixels + part * (1 - pixels[..., 3:] / 255)
        rows, columns = np.where(canvas[..., 3].max(1) > 8)[0], np.where(canvas[..., 3].max(0) > 8)[0]
        return canvas[rows[0]:rows[-1] + 1, columns[0]:columns[-1] + 1]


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


def tree(s, x, y, size=1.0):
    s.cylinder(x, y, .22, 0, 2, (96, 70, 48), n=6)
    s.dome(x, y, 1.25 * size, 1.6, (72, 128, 58), height=4.6 * size, n=9)


def van(s, x, y, colour):
    """A delivery van with its back to a building on its north-west side."""
    s.box(x, y, .5, x + 1.9, y + 2.6, 4, colour)
    s.box(x, y + 2.6, .5, x + 1.9, y + 3.5, 2.8, colour)
    s.wall_y(y + 3.53, x + .2, x + 1.7, 1.5, 2.6, GLASS, lit=False)
    s.wall_x(x + 1.93, y + .3, y + 2.3, 1.7, 2.9, BLUE if colour == WHITE else WHITE)


def curtain_wall(s, x0, x1, y0, y1, z0, z1, floor=5.0, step=2.0):
    """Glass over the two visible sides of a block: panes in several blues, with a floor line under each row."""
    rng = random.Random(int(x0 * 7 + z0))
    shades = [(52, 116, 168), (62, 134, 188), (74, 150, 205), (98, 172, 220), (44, 100, 150)]
    z = z0
    while z + floor <= z1 + .01:
        for axis, wall, a0, a1 in (("y", y1, x0, x1), ("x", x1, y0, y1)):
            count = max(1, round((a1 - a0) / step))
            wide = (a1 - a0) / count
            for i in range(count):
                colour = (255, 214, 120) if rng.random() < .07 else rng.choice(shades)
                (s.wall_y if axis == "y" else s.wall_x)(wall + .03, a0 + i * wide + .14, a0 + (i + 1) * wide - .14,
                                                       z + .9, z + floor - .3, colour, lit=False)
        z += floor


def drone_port():
    """4 by 2 tiles, on the helistation's movements. A distribution tower fills the 2 by 2 tiles at the back and four
    pads the 2 by 2 in front. The game loads drones at (40, 8), (56, 8) and (56, 24); a helistation has no fourth
    place, so the pad at (40, 24) is the one drones cross on their way out of the tower. Drones that come in for
    servicing land by (8, 22) and take off from there, so the low roof there is a landing deck."""
    port, s = Port(4, 2), Scene()
    s.rect(0, 0, 64, 32, 0, CONCRETE, texture=5)
    s.rect(0, 27, 32, 32, .04, ASPHALT, texture=4)
    for i in range(7):
        s.rect(2.6 + i * 4, 27.2, 2.8 + i * 4, 31.4, .08, WHITE)
    s.rect(32.3, .4, 63.6, 31.6, .06, (54, 57, 65), texture=4)
    for x0, y0, x1, y1 in ((32.3, .4, 63.6, .8), (32.3, 31.2, 63.6, 31.6), (32.3, .4, 32.7, 31.6), (63.2, .4, 63.6, 31.6)):
        s.rect(x0, y0, x1, y1, .09, YELLOW)
    for a, b in ((47.85, 48.15),):  # Light strips between the pads.
        for i in range(8):
            s.rect(a, 1.8 + i * 3.7, b, 3.6 + i * 3.7, .1, (90, 190, 255))
    for i in range(8):
        s.rect(33.6 + i * 3.7, 15.85, 35.4 + i * 3.7, 16.15, .1, (90, 190, 255))
    for x in (40, 56):
        for y in (8, 24):
            s.disc(x, y, .12, 7.4, (84, 88, 98), n=8, a0=np.pi / 8, a1=np.pi / 8 + 2 * np.pi, texture=3)
            pad(s, x, y, 6.5)
    posts(s, [(x, 31.7) for x in range(34, 64, 5)] + [(63.7, y) for y in range(1, 32, 5)], 2.4)
    port.paint_scene(s)
    s, top = Scene(), 86
    # Tower: glass between two solid ends, with a lit stripe as on the data centre, and drone bays in the front.
    s.box(1, 1, 0, 31, 14.4, top, WALL, top=(112, 116, 124))
    curtain_wall(s, 1.4, 21, 1.6, 14.4, 26, top - 6)
    curtain_wall(s, 28, 31, 1.6, 14.4, 6, top - 6)
    s.wall_y(14.44, 21.6, 27.4, 6, top - 6, (40, 43, 52))
    s.wall_y(14.48, 24, 25, 6, top - 6, (70, 176, 255), lit=False)
    for i in range(5):
        z = 27 + i * 11
        for a in (3.2, 12.2):  # Launch bays.
            s.wall_y(14.46, a, a + 5.6, z, z + 6.5, (24, 26, 33))
            s.wall_y(14.48, a + .3, a + 5.3, z + 5.4, z + 6.1, (110, 200, 255), lit=False)
            s.box(a - .2, 14.5, z - 1, a + 5.8, 15.9, z, PALE)
    s.wall_y(14.5, 1, 31, top - 5, top - 1, BLUE)
    s.wall_x(31.04, 1, 14.4, top - 5, top - 1, BLUE)
    s.box(1, 1, top, 31, 1.6, top + 2, PALE)
    s.box(1, 1, top, 1.6, 14.4, top + 2, PALE)
    s.box(1, 13.8, top, 31, 14.4, top + 2, PALE)
    s.box(30.4, 1, top, 31, 14.4, top + 2, PALE)
    for x in (4, 9.5, 15):
        s.box(x, 3.4, top, x + 4.2, 7.4, top + 4, PALE)
        s.disc(x + 2.1, 5.4, top + 4.05, 1.4, DARK)
        s.disc(x + 2.1, 5.4, top + 4.08, .5, STEEL)
    for i in range(5):
        s.box(3.6 + i * 3.4, 9, top + .6, 6.4 + i * 3.4, 13.2, top + 1.4, (34, 58, 116))
    s.box(22, 4, top, 28.6, 12, top + 8, WALL, top=PALE)
    windows(s, "y", 12, 22.6, 28.4, top + 2.4, top + 6, step=1.4)
    windows(s, "x", 28.6, 4.5, 11.8, top + 2.4, top + 6, step=1.4)
    mast(s, 25, 6, top + 8, 20)
    s.dome(27, 10, 1.3, top + 8, WHITE)
    port.model(s, (0, 0, 32, 14.4), 86, roof=86)
    s = Scene()
    # Low sorting hall with loading docks. Its roof is the deck for drones going in and out of the workshop.
    roof = 21
    s.box(.6, 14.4, 0, 31.4, 27, roof, (206, 210, 216), top=(96, 100, 110))
    s.wall_y(27.03, .6, 31.4, roof - 4, roof - 1.2, BLUE)
    s.wall_x(31.43, 14.4, 27, roof - 4, roof - 1.2, BLUE)
    windows(s, "y", 27, 1.4, 31, 11, 15, step=1.5)
    for i in range(7):
        s.wall_y(27.05, 1.6 + i * 4.15, 4.6 + i * 4.15, 0, 8.4, YELLOW)
        s.wall_y(27.07, 1.9 + i * 4.15, 4.3 + i * 4.15, 0, 7.6, (70, 74, 84) if i % 3 else (238, 226, 180))
    s.wall_x(31.45, 17.4, 26.4, 0, 14.6, YELLOW)  # The door the drones use.
    s.wall_x(31.47, 17.9, 25.9, 0, 13.8, (24, 26, 33))
    s.wall_x(31.49, 18.2, 25.6, 12.4, 13.2, (110, 200, 255), lit=False)
    s.disc(10.3, 20.6, roof + .05, 5.1, DARK, texture=3)
    s.disc(10.3, 20.6, roof + .1, 5.0, YELLOW, inner=4.4)
    s.disc(10.3, 20.6, roof + .1, 1.4, WHITE)
    for i in range(4):
        s.box(16.5 + i * 3.6, 18.4, roof, 19.3 + i * 3.6, 25.4, roof + 1.2, (34, 58, 116))
        s.rect(16.5 + i * 3.6, 21.7, 19.3 + i * 3.6, 22.1, roof + 1.25, (110, 140, 200))
    for i, colour in enumerate((WHITE, None, BLUE, WHITE, None, WHITE, BLUE)):
        if colour:
            van(s, 2.2 + i * 4.15, 27.6, colour)
    port.model(s, (0, 14.4, 32, 32), 21, roof=21)
    for x, y in ((63, 16), (48, .8)):
        s = Scene()
        art_lamp(s, x, y, 9)
        port.model(s, (x - .5, y - .5, x + .5, y + .5), 11)
    return port



def fence(s, width, height, gaps=()):
    """A low wall with yellow posts round the site, as in the handoff art."""
    w, h = width * 16, height * 16
    wall = (74, 78, 86)
    for axis, fixed, length in (("x", .5, w), ("y", .5, h), ("x", h - .5, w), ("y", w - .5, h)):
        for i in range(int(length // 2)):
            a = .5 + i * 2
            b = min(a + 2, length - .5)
            if any(axis == g[0] and abs(fixed - g[1]) < 1 and g[2] <= a < g[3] for g in gaps):
                continue
            box = (a, fixed - .15, 0, b, fixed + .15, 1.7) if axis == "x" else (fixed - .15, a, 0, fixed + .15, b, 1.7)
            s.box(*box, wall, top=(150, 154, 160))
            if i % 2 == 0:
                x, y = (a, fixed) if axis == "x" else (fixed, a)
                s.box(x - .24, y - .24, 0, x + .24, y + .24, 3.6, YELLOW, top=(255, 232, 130))


def slabs(s, x0, y0, x1, y1, base, size=4, z=.02, seed=1, spread=9):
    """Paving in slabs of slightly different shades, with dark joints and some stains."""
    rng = random.Random(seed)
    s.rect(x0, y0, x1, y1, z, tuple(c - 34 for c in base))
    x = x0
    while x < x1 - .01:
        y = y0
        while y < y1 - .01:
            d = rng.uniform(-spread, spread) - (14 if rng.random() < .08 else 0)
            s.rect(x + .1, y + .1, min(x + size, x1) - .06, min(y + size, y1) - .06, z + .02, tuple(c + d for c in base), texture=5)
            y += size
        x += size


def launch_mark(s, x, y, r, z=.3):
    """A flat landing pad: dark, with the blue ring and yellow ticks of the drone port's art."""
    s.disc(x, y, z, r, (92, 96, 104), n=40, texture=4)
    s.disc(x, y, z + .02, r * .93, (46, 48, 54), n=40, texture=6)
    s.disc(x, y, z + .04, r * .86, BLUE, inner=r * .70, n=40)
    for i in range(4):
        a = i * np.pi / 2
        s.disc(x, y, z + .06, r * .86, WHITE, inner=r * .70, n=1, a0=a - .16, a1=a + .16)
        s.disc(x, y, z + .06, r * .98, YELLOW, inner=r * .88, n=1, a0=a + .70, a1=a + .87)
    s.disc(x, y, z + .05, r * .30, WHITE, n=20)
    s.disc(x, y, z + .07, r * .16, BLUE, n=16)
    rng = random.Random(int(x * 3 + y))
    for _ in range(9):  # Scorching.
        a, d = rng.uniform(0, 6.3), rng.uniform(0, r * .6)
        s.disc(x + d * np.cos(a), y + d * np.sin(a), z + .045, rng.uniform(.3, .9), (34, 34, 38), n=8)


# Pieces of the handoff art, by outline, front corner and scale.
TOWER = ("spaceport_empty", [(378, 95), (500, 95), (640, 215), (640, 440), (491, 440), (491, 714), (386, 714), (376, 440)], (437, 714))
MOUNT = ("spaceport_empty", [(322, 752), (388, 712), (490, 690), (512, 660), (612, 660), (632, 690), (730, 758), (730, 772), (642, 768),
                             (688, 790), (616, 824), (455, 824), (374, 780), (322, 762)], (565, 700))
HANGAR = ("spaceport_empty", [(78, 616), (195, 548), (242, 560), (362, 620), (362, 682), (222, 760), (78, 692)], (222, 760))
TANKS = ("spaceport_empty", [(684, 556), (712, 542), (741, 556), (741, 570), (766, 566), (797, 582), (797, 690), (766, 708), (735, 692),
                             (684, 668)], (752, 706))
LYING_TANK = ("spaceport_empty", [(780, 668), (800, 654), (886, 690), (888, 725), (866, 744), (835, 738), (780, 704)], (842, 742))
TERMINAL = ("distribution_centre", [(10, 635), (98, 588), (98, 540), (112, 372), (498, 173), (984, 432), (992, 634), (496, 906)], (496, 904))
OFFICE = ("data_centre", [(285, 688), (353, 659), (485, 735), (561, 716), (561, 800), (490, 838), (420, 847), (285, 778)], (420, 846))
GREEN_HALL = ("data_centre", [(112, 662), (178, 633), (286, 690), (286, 742), (226, 769), (112, 706)], (226, 768))
CONTROL = ("drone_port", [(477, 352), (516, 334), (516, 330), (534, 328), (537, 296), (546, 296), (547, 312), (578, 291), (643, 327), (643, 343),
                          (662, 354), (662, 384), (568, 460), (477, 404)], (568, 461))


def sphere_tank(s, x, y, r=2.7):
    for i in range(6):
        a = i * np.pi / 3
        s.line((x + r * .8 * np.cos(a), y + r * .8 * np.sin(a), 0), (x + r * .8 * np.cos(a), y + r * .8 * np.sin(a), 7), .35, STEEL)
    centre = 3.2 + r * 2.45
    s.turned(x, y, [(r * np.cos(t), centre + r * 2.45 * np.sin(t), BLUE if -.12 < t < .12 else WHITE)
                    for t in np.linspace(-1.5, 1.57, 20)], 30)


def dish(s, x, y, r=4.4):
    """A tracking dish that looks up and towards the viewer."""
    s.box(x - 2.2, y - 2.2, 0, x + 2.2, y + 2.2, 5, PALE)
    s.line((x, y, 5), (x, y, 11), 1.1, (96, 102, 114))
    aim = np.array([.55, .55, .63]) / np.linalg.norm([.55, .55, .63])
    side = np.cross(aim, [0, 0, 1.0]) / np.linalg.norm(np.cross(aim, [0, 0, 1.0]))
    up = np.cross(side, aim)

    def tilt(p, direction=False):
        moved = side * p[0] + up * p[1] + aim * p[2]
        return moved if direction else np.array([x, y, 13]) + moved * (1, 1, 2.45)
    rings = [(r, 1.4), (r * .93, 1.15), (r * .7, .65), (r * .45, .27), (r * .2, .06), (.01, 0)]
    for n, ((r0, a0), (r1, a1)) in enumerate(zip(rings[:-1], rings[1:])):
        for i in range(24):
            a, b = i * 2 * np.pi / 24, (i + 1) * 2 * np.pi / 24
            quad = [(r0 * np.cos(a), r0 * np.sin(a), a0), (r0 * np.cos(b), r0 * np.sin(b), a0),
                    (r1 * np.cos(b), r1 * np.sin(b), a1), (r1 * np.cos(a), r1 * np.sin(a), a1)]
            inward = np.array([-(a0 - a1) * np.cos((a + b) / 2), -(a0 - a1) * np.sin((a + b) / 2), .8])
            colour = (120, 126, 138) if n == 0 else tuple(c - (16 if i % 3 == 0 else 0) for c in WHITE)
            s.face([tilt(p) for p in quad], colour, shade=tilt(inward / np.linalg.norm(inward), True))
    for a in (.5, 2.6, 4.7):
        s.line(tilt((r * .8 * np.cos(a), r * .8 * np.sin(a), .9)), tilt((0, 0, 3)), .22, DARK)
    s.line(tilt((0, 0, 2.4)), tilt((0, 0, 3.4)), .7, RED)


def art_lamp(s, x, y, height=11):
    """A lamp post as in the handoff art: black and yellow, with a round light."""
    s.cylinder(x, y, .42, 0, height, (34, 36, 42), n=8)
    s.cylinder(x, y, .46, height * .42, height * .58, YELLOW, n=8)
    s.dome(x, y, .75, height, (255, 214, 84), height=2.4, n=10)


def spaceport():
    """5 by 4 tiles, on the commuter airport's movements. The game lands and launches helicopters at (40, 8) and
    (56, 8), where the launch mounts are, and lands those that come for servicing at (69, 19), in front of the hangar
    at (4, 0), so there is a landing pad there too. Most buildings are cut from the handoff art."""
    port = Port(5, 4)
    s = Scene()
    slabs(s, 0, 0, 80, 64, (142, 139, 132), seed=1)
    slabs(s, 31, .6, 65, 17, (164, 154, 138), size=3, z=.06, seed=2)
    # The road the transporters use, with the rails and warning stripes of a launch site.
    s.rect(30, 18, 79, 26.4, .1, (62, 64, 70), texture=6)
    for y in (18.2, 26):
        for i in range(24):
            s.rect(30.4 + i * 2, y, 31.4 + i * 2, y + .35, .14, YELLOW)
    for y in (20.3, 23.6):
        s.rect(30, y, 79, y + .28, .14, (150, 146, 140))
        s.rect(30, y + .28, 79, y + .5, .14, (36, 38, 42))
    for x in (40, 56):
        s.rect(x - 3.4, 12, x + 3.4, 20, .13, (62, 64, 70), texture=6)
        for d in (-1.8, 1.5):
            s.rect(x + d, 13, x + d + .28, 20.3, .15, (150, 146, 140))
    s.rect(64.6, 13, 79, 26.4, .11, (62, 64, 70), texture=6)
    launch_mark(s, 69, 19, 5.6)
    # Service road, with parking.
    s.rect(1, 29, 79, 34.6, .1, (70, 72, 77), texture=6)
    for x in range(3, 77, 4):
        s.rect(x, 31.6, x + 2, 32, .14, WHITE)
    for y in (29.2, 34):
        s.rect(1, y, 79, y + .3, .14, (176, 174, 166))
    s.rect(1.2, 36, 27, 62.6, .1, (86, 88, 92), texture=6)
    for x0, y0, x1, y1 in ((2, 37, 26, 37.4), (2, 61.6, 26, 62), (2, 37, 2.4, 62), (25.6, 37, 26, 62)):
        s.rect(x0, y0, x1, y1, .14, YELLOW)
    s.rect(57, 36, 79, 46, .1, (86, 88, 92), texture=6)
    rng = random.Random(4)
    for i in range(10):
        s.rect(58 + i * 2, 36.6, 58.2 + i * 2, 40, .14, WHITE)
    fence(s, 5, 4, gaps=(("y", 79.5, 28, 35),))
    for i in range(10):
        if rng.random() < .8:
            colour = rng.choice([WHITE, BLUE, RED, STEEL, (60, 64, 74), YELLOW])
            s.box(58.5 + i * 2, 36.9, .3, 59.8 + i * 2, 39.5, 1.9, colour)
            s.box(58.65 + i * 2, 37.5, 1.9, 59.65 + i * 2, 38.7, 3, (50, 70, 96), top=colour)
    port.paint_scene(s)
    mount = cut(*MOUNT, .105)
    for x in (40, 56):
        port.paint_cut(mount, x, 8, MOUNT_HEIGHT)
        port.stand(cut(*TOWER, .108), x + .2, 1.9, (x - 2, .4, x + 2, 2.6), 72)
    port.stand(cut(*HANGAR, .19), 79.4, 13.2, (66, .4, 79.4, 13.2), 38, roof=36)
    port.stand(cut(*TANKS, .15), 30.6, 5.2, (25, .8, 30.6, 5.2), 24)
    port.stand(cut(*TANKS, .15), 24.6, 5.2, (19, .8, 24.6, 5.2), 24)
    for x in (20.5, 25.5, 30.5):
        port.stand(cut(*LYING_TANK, .125), x, 12.6, (x - 3, 8, x, 12.6), 9)
    # Control tower: the handoff art's rooftop block on a shaft.
    s = Scene()
    s.box(2, 2, 0, 15, 14, 9, (120, 124, 132), top=(142, 146, 152))
    windows(s, "y", 14, 2.8, 14.8, 2.4, 6.4, step=1.7)
    windows(s, "x", 15, 2.8, 13.8, 2.4, 6.4, step=1.7)
    s.wall_y(14.03, 2, 15, 7.6, 8.8, BLUE)
    s.wall_x(15.03, 2, 14, 7.6, 8.8, BLUE)
    s.box(4.4, 4.4, 9, 11.6, 11, 40, (104, 110, 122), top=PALE)
    for i in range(6):
        s.wall_y(11.03, 4.4, 11.6, 13 + i * 5, 13.4 + i * 5, (70, 74, 84))
        s.wall_x(11.63, 4.4, 11, 13 + i * 5, 13.4 + i * 5, (70, 74, 84))
    s.wall_y(11.04, 7.4, 8.6, 9, 40, (64, 150, 255), lit=False)
    s.wall_x(11.64, 7.2, 8.2, 11, 38, GLASS, lit=False)
    port.model(s, (2, 2, 15, 14), 60)
    pixels, ax, ay = cut(*CONTROL, .20)
    port.pieces.append((pixels, round((12.6 - 13.2) * 8 - ax), round((12.6 + 13.2 - 37) * 4 - ay), (2, 2, 15, 14), 60, None))
    port.stand(cut(*TERMINAL, .103), 55, 62.4, (30, 38.4, 50, 62.4), 28)
    port.stand(cut(*OFFICE, .165), 77.6, 60.6, (66, 49.6, 77.6, 60.6), 20)
    port.stand(cut(*GREEN_HALL, .165), 64.4, 60.6, (59.4, 51, 64.4, 60.6), 14)
    s = Scene()
    for x, y in ((7, 42), (14, 42), (7, 49), (14, 49)):
        sphere_tank(s, x, y)
    s.line((3, 45.5, 1.5), (22, 45.5, 1.5), .55, STEEL)
    s.line((10.5, 39, 1.5), (10.5, 52, 1.5), .55, STEEL)
    port.model(s, (3, 38, 17, 52), 18)
    s = Scene()
    dish(s, 21.4, 56.4)
    port.model(s, (19, 54, 24, 59), 24)
    for x in (6.6, 11.4, 16.2):
        port.stand(cut(*LYING_TANK, .125), x, 60.6, (x - 3, 56, x, 60.6), 9)
    for x, y in ((31, 27.6), (47, 27.6), (62.6, 27.6), (28.4, 46), (28.4, 60), (57, 47), (18, 27.6), (4, 27.6)):
        s = Scene()
        art_lamp(s, x, y)
        port.model(s, (x - .5, y - .5, x + .5, y + .5), 13)
    return port


# How far above the ground a rocket stands on a launch mount, in pixels at normal zoom.
MOUNT_HEIGHT = 7


def airport(name, port):
    sheet, text, layout = Sheet(name), [], []
    parts = {}
    for tile, box, sprite in port.columns():
        parts.setdefault(tile, []).append((box, sprite))
    for y in range(port.height):
        for x in range(port.width):
            number, tag = y * port.width + x, f"{name}_{x}_{y}"
            standing = parts.get((x, y), [])
            text.append(sheet_entry(sheet, f"{tag}_sprites", [port.ground_tile(x, y)] + [sprite for _, sprite in standing]))
            lines = [f"    ground {{ sprite: {tag}_sprites(0); }}\n"]
            for i, ((bx, by, wide, deep, base, tall), _) in enumerate(standing):
                lines.append(f"    building {{ sprite: {tag}_sprites({i + 1}); xoffset: {bx}; yoffset: {by}; zoffset: {base}; "
                             f"xextent: {wide}; yextent: {deep}; zextent: {tall}; }}\n")
            text.append(f"spritelayout {tag}_layout {{\n{''.join(lines)}}}\n"
                        f"item(FEAT_AIRPORTTILES, {tag}, {TILE_IDS[name] + number}) {{\n"
                        f"    property {{ substitute: 0; }}\n    graphics {{ default: {tag}_layout; }}\n}}")
            layout.append(f"    {x}, {y}: {tag};")
    # The picture in the build window: the whole airport at a smaller size.
    pixels = port.picture()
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

ROCKET_TALL = 60  # Pixels at normal zoom.


def rocket_art():
    """The handoff art's rocket at 4x, without its dark nose: the reusable rocket is white to the top, which tells it
    from Starship. Returns premultiplied pixels."""
    art = Image.open(HERE / "art/originals/rocket_idle.png").convert("RGBA")
    art = art.crop(art.getchannel("A").point(lambda a: 255 if a > 200 else 0).getbbox())
    pixels = np.asarray(art).astype(float)
    nose = round(art.height * .33)
    top = pixels[:nose, :, :3]
    grey = top.max(-1) - top.min(-1) < 26
    value = top.mean(-1)
    lighter = np.where(value > 34, np.clip(118 + value * 1.15, 0, 246), value)
    top[grey] = lighter[grey][:, None]
    pixels[..., 3] = np.where(pixels[..., 3] > 128, 255, 0)
    height = ROCKET_TALL * 4
    width = round(art.width * height / art.height * 1.12)
    small = Image.fromarray(pixels.astype(np.uint8)).convert("RGBa").resize((width, height), Image.LANCZOS)
    return np.asarray(small).astype(float)


def rocket_sprite(legs):
    """The rocket upright, foot at (0, 0). With its landing legs out it stands on them."""
    body = rocket_art()
    h, w = body.shape[:2]
    wide = 120
    canvas = Image.new("RGBA", (wide, h + 8))
    draw = ImageDraw.Draw(canvas)
    middle = wide // 2
    if legs:
        for side in (-1, 1):
            for reach, foot, top in ((31, 0, 46), (17, 6, 40)):  # The two at the back, then the two in front.
                knee, end = (middle + side * 11, h - top), (middle + side * reach, h - 5 + foot)
                draw.line([knee, end], fill=(20, 22, 28, 255), width=8)
                draw.line([knee, end], fill=(96, 104, 118, 255), width=3)
                draw.line([(middle + side * 9, h - 16), ((knee[0] + end[0]) / 2, (knee[1] + end[1]) / 2)], fill=(20, 22, 28, 255), width=4)
                draw.rectangle([end[0] - 6, end[1] - 2, end[0] + 6, end[1] + 2], fill=(20, 22, 28, 255))
    out = np.asarray(canvas.convert("RGBa")).astype(float)
    x = (wide - w) // 2
    lift = 8 if legs else 0
    part = out[:h - lift, x:x + w]
    part[:] = body[lift and 0:h - lift] + part * (1 - body[:h - lift, :, 3:] / 255)
    return out, -wide // 2, -h, False


def flame(frame, room=None, size=1.0):
    """Engine flame in the handoff art's style, below a rocket whose foot is at (0, 0). room: pixels to the ground."""
    art = Image.open(HERE / "art/originals/rocket_powered.png").convert("RGBA")
    unit = art.width / 1000
    art = art.crop([round(v * unit) for v in (400, 712, 600, 990)])
    pixels = np.asarray(art).astype(float)
    warm = (pixels[..., 0] > 150) & (pixels[..., 0] - pixels[..., 2] > 30) | (pixels[..., :3].min(-1) > 225)
    pixels[..., 3] = np.where(warm & (pixels[..., 3] > 100), 255, 0)
    size = round((56 + 4 * (frame % 2)) * size), round((92, 112, 102)[frame] * size)
    small = np.asarray(Image.fromarray(pixels.astype(np.uint8)).convert("RGBa").resize(size, Image.LANCZOS)).astype(float)
    if frame == 2:
        small = small[:, ::-1]
    if room is not None:
        small = small[:max(4, room * 4 + 10)]
    return small, -size[0] // 2, -8, False


def cloud(frame, age, front, size=1.0):
    """Exhaust on the ground round the foot of a launch or landing, in hard-edged puffs. age: 0 just lit, 1 blown away.
    front: only the low puffs nearest the viewer, which cover the rocket's foot."""
    rng = random.Random(7 + (1 if front else 0))
    w, h = round(336 * size), round(176 * size)
    image = np.zeros((h, w, 4))
    yy, xx = np.mgrid[0:h, 0:w] / size
    cx, cy = 168, 96
    puffs = []
    for _ in range(9 if front else 34):
        a = rng.uniform(.15, .85) * np.pi if front else rng.uniform(-1, 1) * np.pi
        d = rng.uniform(.35, 1.0) * (.55 + .6 * age)
        r = rng.uniform(13, 25) * (.8 if front else 1) * (1.05 - .45 * age)
        drift = (frame - 1) * 2.4 * rng.choice((-1, 1))
        puffs.append((cx + np.cos(a) * d * 116 + drift, cy + np.sin(a) * d * 44 - rng.uniform(0, 26) * (.5 + age) + (8 if front else 0), r))
    if not front and age < .75:  # Fire where the exhaust meets the mount.
        for colour, wide in (((236, 96, 22), 54), ((255, 176, 40), 40), ((255, 240, 180), 24)):
            wide *= 1.1 - age * .8 + .06 * frame
            image[((xx - cx) / wide) ** 2 + ((yy - cy) / (wide * .42)) ** 2 < 1] = (*colour, 255)
    for x, y, r in sorted(puffs, key=lambda puff: puff[1]):
        spot = ((xx - x) / r) ** 2 + ((yy - y) / (r * .8)) ** 2
        lit = ((xx - x) * .5 + (yy - y)) / r
        value = np.select([lit < -.55, lit < .1, lit < .6], [250, 230, 204], 172)
        image[spot < 1] = np.dstack([value, value, value + 4, np.full(value.shape, 255)])[spot < 1]
        image[(spot >= .9) & (spot < 1) & (lit > .35)] = (146, 146, 154, 255)
    # Thinning out: a dither pattern, as the base graphics do for smoke.
    order = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])
    grid = np.tile(order.repeat(2, 0).repeat(2, 1), (h // 8 + 1, w // 8 + 1))[:h, :w] / 16
    image[grid < (age - .35) * 1.25] = 0
    return image, -w // 2, -round(96 * size), True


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


# The game draws a helicopter's rotor this much higher than its body, in pixels at normal zoom.
ROTOR_LIFT = 5
CLOUD_STEPS = 24  # The exhaust cloud stays on the ground while the rocket is up to twice this many pixels above it.


# Where rockets are drawn while they launch and land: on a launch mount; on the service pad, where they land at (69, 19);
# and, when they launch from the hangar, at (72, 18), also on the service pad. Pixels to the right and up at normal zoom.
PLACES = {"mount": (0, MOUNT_HEIGHT), "service": (0, 0), "hangar": (8, 2)}


# A rocket launches and lands upright and flies on its side: from TILT_FROM pixels above the ground it tips over, a step
# for every TILT_STEP pixels, until it is level. HEADINGS are the game's eight directions, on the map.
TILT_FROM, TILT_STEP, TILTS = 104, 10, (15, 30, 45, 60, 75)
HEADINGS = ((-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1))


def tilted(body, fire, heading, pitch):
    """An upright rocket and its flame, tipped over by pitch degrees towards a heading, about the rocket's middle."""
    pixels, x, y, _ = stack(fire, body)
    tall = -body[2]  # The foot is at 0.
    reach = max(-x, x + pixels.shape[1])
    below = y + pixels.shape[0]
    canvas = np.zeros((tall // 2 * 2 + 2 * max(0, below), reach * 2, 4))  # The rocket's middle is in the middle.
    top = canvas.shape[0] // 2 - tall // 2
    canvas[top:top + pixels.shape[0], reach + x:reach + x + pixels.shape[1]] = pixels
    dx, dy = np.array(heading) / np.hypot(*heading)
    flat, up = np.sin(np.radians(pitch)) / 2.45, np.cos(np.radians(pitch))  # The view shows heights 2.45 times as large.
    across, rise = (dy - dx) * 2 * flat, up - (dx + dy) * flat
    if across < 0:
        canvas = canvas[:, ::-1]  # The light comes from the left, so this keeps the upper side light.
    alpha = canvas[..., 3:]
    rgba = np.dstack([canvas[..., :3] * 255 / np.maximum(alpha, 1), alpha]).clip(0, 255).round().astype(np.uint8)
    image = Image.fromarray(rgba, "RGBA")
    image = image.resize((image.width, max(8, round(image.height * np.hypot(across, rise)))), Image.LANCZOS)
    image = image.rotate(-np.degrees(np.arctan2(across, rise)), Image.BICUBIC, expand=True)
    out = np.asarray(image.convert("RGBa")).astype(float)
    return out, -(out.shape[1] // 2), -(out.shape[0] // 2) - tall // 2, False


def flying(name, entry, body, fires, up, right=0):
    """The sprites and switches of a rocket in flight (name_level) and tipping over (name_tilt). entry adds a sprite set."""
    text = []

    def by_heading(tag):
        text.append(f"switch (FEAT_AIRCRAFT, SELF, {tag}, direction) {{\n" +
                    "\n".join(f"    {n}: {tag}_{n};" for n in range(7)) + f"\n    {tag}_7;\n}}")
    for n, heading in enumerate(HEADINGS):
        entry(f"{name}_level_{n}", [None] + [moved(tilted(body, fire, heading, 90), up, right) for fire in fires])
        for step, pitch in enumerate(TILTS):
            entry(f"{name}_tilt_{step}_{n}", [moved(tilted(body, fires[0], heading, pitch), up, right)])  # One for every frame.
    by_heading(f"{name}_level")
    for step in range(len(TILTS)):
        by_heading(f"{name}_tilt_{step}")
    text.append(f"switch (FEAT_AIRCRAFT, SELF, {name}_tilt, (var[0x44, 8, 0xFF] - 1 - {TILT_FROM}) / {TILT_STEP}) {{\n" +
                "\n".join(f"    {step}: {name}_tilt_{step};" for step in range(len(TILTS))) + f"\n    {name}_level;\n}}")
    return text


def moved(sprite, up, right=0):
    pixels, x, y, solid = sprite
    return pixels, x + right * 4, y - up * 4, solid


def rocket():
    sheet, text = Sheet("rocket"), []
    standing = moved(rocket_sprite(True), MOUNT_HEIGHT)
    text.append(sheet_entry(sheet, "rocket_standing", [standing] * 8))
    # Lying on a transporter: between the pad and the hangar, and in lists and windows.
    upright = np.clip(rocket_art(), 0, 255).astype(np.uint8)
    lying = []
    for dx, dy in HEADINGS:
        along = np.array([dx, dy, 0]) / np.hypot(dx, dy)
        side = np.array([-along[1], along[0], 0])
        s = Scene()
        for a in (-7, -2.5, 2, 6):
            for b in (-1.5, 1.5):
                c = along * a + side * b
                s.line(c - along * .8 + (0, 0, .9), c + along * .8 + (0, 0, .9), .9, (30, 32, 38))
        s.line(along * -9 + (0, 0, 2.4), along * 8 + (0, 0, 2.4), 1.5, YELLOW)
        for a in (-6, 4):
            s.line(along * a + side * -1.8 + (0, 0, 3.4), along * a + side * 1.8 + (0, 0, 3.4), 1, STEEL)
        carrier = s.render(detailed=True)
        across, down = (along[1] - along[0]) * 2, along[0] + along[1]
        length = 21 * np.hypot(across, down) * 4
        image = Image.fromarray(upright, "RGBa").resize((round(upright.shape[1] * .95), max(8, round(length))), Image.LANCZOS)
        image = image.convert("RGBA").rotate(-np.degrees(np.arctan2(across, -down)), Image.BICUBIC, expand=True)
        body = np.asarray(image.convert("RGBa")).astype(float)
        sprite = stack(carrier, (body, -(body.shape[1] // 2), -(body.shape[0] // 2) - 6 * 4, False))
        if dx == 0:  # In and out of the hangar: further out, so that it does not stick out of the back.
            sprite = sprite[0], sprite[1] + 6 * 8, sprite[2] + 6 * 4, False
        lying.append(sprite)
    text.append(sheet_entry(sheet, "rocket_lying", lying))
    # In the air the rocket is the helicopter's rotor, in layers: the exhaust cloud, which stays on the ground, the flame,
    # which ends there, the rocket, and the nearest puffs of the cloud.
    up = MOUNT_HEIGHT - ROTOR_LIFT
    text += flying("rocket", lambda name, sprites: text.append(sheet_entry(sheet, name, sprites)),
                   rocket_sprite(False), [flame(frame) for frame in range(3)], up)
    text.append(sheet_entry(sheet, "rocket_hidden", [None] * 8))
    text.append(sheet_entry(sheet, "rocket_no_flame", [None] * 4))
    clouds = {(step, front): [cloud(f, step / (CLOUD_STEPS - 1), front) for f in range(3)]
              for step in range(CLOUD_STEPS) for front in (False, True)}
    for place, (right, height) in PLACES.items():
        up = height - ROTOR_LIFT
        text.append(sheet_entry(sheet, f"rocket_{place}_body", [moved(rocket_sprite(True), up, right)]))
        text.append(sheet_entry(sheet, f"rocket_{place}_flame", [None] + [moved(flame(frame), up, right) for frame in range(3)]))
        rows = {"back": [], "front": [], "burn": []}
        for step in range(CLOUD_STEPS):
            for front, name in ((False, "back"), (True, "front")):
                text.append(sheet_entry(sheet, f"rocket_{place}_{name}_{step}",
                                        [None] + [moved(sprite, up - step * 2, right) for sprite in clouds[step, front]]))
                rows[name].append(f"    {step}: rocket_{place}_{name}_{step};")
            if step < 14:
                text.append(sheet_entry(sheet, f"rocket_{place}_burn_{step}", [None] + [moved(flame(f, step * 2), up, right) for f in range(3)]))
                rows["burn"].append(f"    {step}: rocket_{place}_burn_{step};")
        # Height above the ground (the high byte of variable 0x44, 1 on the ground) in steps of two pixels.
        for name, other in (("back", "rocket_no_flame"), ("front", "rocket_no_flame"), ("burn", f"rocket_{place}_flame")):
            lines = "\n".join(rows[name])
            text.append(f"switch (FEAT_AIRCRAFT, SELF, rocket_{place}_{name}, (var[0x44, 8, 0xFF] - 1) / 2) {{\n{lines}\n    {other};\n}}")
        text.append(f"switch (FEAT_AIRCRAFT, SELF, rocket_{place}_layers, getbits(extra_callback_info1, 8, 8)) {{\n"
                    f"    0: rocket_{place}_back;\n    1: rocket_{place}_burn;\n    2: rocket_{place}_body;\n    rocket_{place}_front;\n}}")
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
                    f'        accepted_cargos: [[GOOD, 8], [VALU, 8], [GOLD, 8], [DIAM, 8]];\n    }}\n'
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
