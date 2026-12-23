#!/usr/bin/env python3
# GPL-2.0-only. Makes the Starship NewGRF's game sprites from the handoff art. Needs Pillow and numpy.
#
#   python3 tools/make_sprites.py
#
# Rocket: a rocket stands upright, so the same sprite serves all eight directions. In the air it is drawn as the
# helicopter's rotor, in layers: exhaust cloud, flame, rocket, and the front of the cloud. The game launches and lands
# at three different spots, none of them the launch mount, so near the ground every layer is shifted onto the mount,
# and the shift fades as the rocket climbs. The sprites and the parts of starship.nml that refer to them, between the
# "Made by tools/make_sprites.py" marks, are written here with the tools of the Future Logistics NewGRF.
# Launch pad: the empty spaceport image is scaled to be 4 tiles wide, with a tank yard along the back of it on the
# rest of the 5x4 layout, and cut into one piece per tile, which is that tile's ground sprite. So nothing is drawn over
# anything else, and the pieces rebuild the image whatever order the tiles are drawn in. In OpenTTD's view a tile's
# x axis runs down and to the left and its y axis down and to the right.
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent.parent
ART = HERE.parent / "future_logistics" / "art" / "originals"
GFX = HERE / "gfx"
sys.path.insert(0, str(HERE.parent / "future_logistics" / "tools"))
from make_buildings import (GREEN_HALL, LYING_TANK, OFFICE, STEEL, TANKS, TILT_FROM, WHITE, Port, art_lamp, cloud, cut, dish,  # noqa: E402
                            fence, flame, flying, moved, slabs, sphere_tank, van)
from render3d import Scene, Sheet  # noqa: E402

# Rocket body height at normal zoom, in pixels: standing on the launch mount, its top reaches the upper clamp
# arm of the tower (measured in game).
ROCKET_HEIGHT = 116
LAYOUT_TILES = (5, 4)  # The launch site's layout, in tiles along x and y.
# The art's footprint is 4 tiles along y and about 3.4 along x, and shares the layout's south corner. Points in its pixels.
ART_WEST, ART_SOUTH = (34, 890), (677, 1213)
YARD = 25.6  # Width of the tank yard behind it, in sixteenths of a tile.
ROTOR_Z_OFFSET = 5  # A helicopter's rotor is drawn this many pixels above its body (aircraft.h).
# Where the game launches and lands rockets at the launch site, in sixteenths of a tile (measured in game: launches are
# at one of two spots, depending on the way from the stand), and the low four bits of y that tell them apart.
SPOTS = {"launch_near": ((49, 27), 11), "launch_far": ((53, 23), 7), "landing": ((51.5, 40), 8)}
MOUNT = (565, 700)  # The clamp opening on top of the launch mount, in thousandths of the art.
FLIGHT_SHIFT = (25, -18)  # Pixels at normal zoom that a rocket in flight is shifted by, between those of the spots.
STRAIGHT = 40  # Up to this height a rocket stays right above the mount; the shift has faded at TILT_FROM, where it tips over.
FADE_STEPS = 9
CLOUD_STEPS = 12  # The cloud stays on the mount, for 4 pixels of height each.


def rocket_picture():
    """The handoff art's rocket at 4x, foot at (0, 0)."""
    art = Image.open(ART / "rocket_idle.png").convert("RGBA")
    art = art.crop(art.getchannel("A").point(lambda a: 255 if a > 200 else 0).getbbox())
    pixels = np.asarray(art).copy()
    pixels[..., 3] = np.where(pixels[..., 3] > 128, 255, 0)
    size = round(art.width * ROCKET_HEIGHT * 4 / art.height), ROCKET_HEIGHT * 4
    small = np.asarray(Image.fromarray(pixels).convert("RGBa").resize(size, Image.LANCZOS)).astype(float)
    return small, -size[0] // 2, -size[1], False


def rocket_sprites(mount):
    sheet, text = Sheet("starship"), []

    def entry(identifier, sprites):
        text.append((identifier, [sheet.add(sprite) for sprite in sprites]))

    def rotor(sprites, shift):
        """Rotor frames: blank when stopped, then the others. The rotor is drawn ROTOR_Z_OFFSET above the body."""
        right, down = round(shift[0]), round(shift[1])
        return [None] + [moved(sprite, -down - ROTOR_Z_OFFSET, right) for sprite in sprites]

    body, size = rocket_picture(), 1.35
    flames = [flame(frame, None, size) for frame in range(3)]
    entry("starship_body", [moved(body, -2)] * 8)
    entry("starship_hidden", [None] * 8)
    entry("starship_no_flame", [None] * 4)
    text.extend(flying("starship", entry, body, flames, -FLIGHT_SHIFT[1] - ROTOR_Z_OFFSET, FLIGHT_SHIFT[0]))
    clouds = {(step, front): [cloud(f, step / (CLOUD_STEPS - 1), front, 1.7) for f in range(3)]
              for step in range(CLOUD_STEPS) for front in (False, True)}
    height = "(var[0x44, 8, 0xFF] - 1)"  # Above the ground; 1 on the ground.
    for name, ((x, y), _) in SPOTS.items():
        shift = np.array([mount[0] - (y - x) * 2, mount[1] - (x + y)])
        tag = f"starship_{name}"
        rows = {"back": [], "front": [], "burn": [], "body": [], "flame": []}
        for step in range(CLOUD_STEPS):
            for front, part in ((False, "back"), (True, "front")):
                entry(f"{tag}_{part}_{step}", rotor([moved(c, -step * 4) for c in clouds[step, front]], shift))
                rows[part].append(f"    {step}: {tag}_{part}_{step};")
            if step < 9:
                entry(f"{tag}_burn_{step}", rotor([flame(f, step * 4, size) for f in range(3)], shift))
                rows["burn"].append(f"    {step}: {tag}_burn_{step};")
        for step in range(FADE_STEPS):
            faded = shift + (np.array(FLIGHT_SHIFT) - shift) * step / (FADE_STEPS - 1)
            entry(f"{tag}_body_{step}", rotor([body], faded)[1:])
            entry(f"{tag}_flame_{step}", rotor(flames, faded))
            rows["body"].append(f"    {step}: {tag}_body_{step};")
            rows["flame"].append(f"    {step}: {tag}_flame_{step};")
        fade = f"max(0, {height} - {STRAIGHT}) / {(TILT_FROM - STRAIGHT) // (FADE_STEPS - 1)}"
        for part, by, other in (("body", fade, f"{tag}_body_{FADE_STEPS - 1}"), ("flame", fade, f"{tag}_flame_{FADE_STEPS - 1}"),
                                ("burn", f"{height} / 4", f"{tag}_flame"), ("back", f"{height} / 4", "starship_no_flame"),
                                ("front", f"{height} / 4", "starship_no_flame")):
            lines = "\n".join(rows[part])
            text.append(f"switch (FEAT_AIRCRAFT, SELF, {tag}_{part}, {by}) {{\n{lines}\n    {other};\n}}")
        text.append(f"switch (FEAT_AIRCRAFT, SELF, {tag}, getbits(extra_callback_info1, 8, 8)) {{\n"
                    f"    0: {tag}_back;\n    1: {tag}_burn;\n    2: {tag}_body;\n    {tag}_front;\n}}")
    lines = "\n".join(f"    {nibble}: starship_{name};" for name, (_, nibble) in SPOTS.items())
    text.append("/* The spot follows from its place in the y direction. */\n"
                f"switch (FEAT_AIRCRAFT, SELF, starship_launch_layers, var[0x9C, 0, 0x0F]) {{\n{lines}\n    starship_landing;\n}}")
    write("rocket", sheet, text)


def write(section, sheet, text):
    """Save the sprites and replace a section of starship.nml."""
    sheet.save(GFX)
    made = "\n".join(sheet.nml(*part) if isinstance(part, tuple) else part for part in text)
    path = HERE / "starship.nml"
    source, count = re.subn(rf"(/\* Made by tools/make_sprites\.py: {section} \*/\n).*?(/\* End of {section} \*/)",
                            lambda m: m[1] + made + "\n" + m[2], path.read_text(), flags=re.S)
    assert count == 1
    path.write_text(source)


def tank_yard():
    """The back of the layout, x from 0 to YARD: propellant tanks, a tracking dish, an office and a fence."""
    port = Port(*LAYOUT_TILES)
    s = Scene()
    slabs(s, 0, 0, YARD + 2, 64, (142, 139, 132), seed=5)
    s.rect(19.6, 1, 24.4, 63, .1, (70, 72, 77), texture=6)
    for y in range(3, 62, 4):
        s.rect(21.8, y, 22.2, y + 2, .14, WHITE)
    fence(s, YARD / 16, 4, gaps=(("y", YARD - .5, 0, 64),))
    port.paint_scene(s)
    s = Scene()
    for y in (6, 13, 20, 27):
        sphere_tank(s, 5, y)
    s.line((8.4, 3, 1.5), (8.4, 30, 1.5), .55, STEEL)
    dish(s, 13.6, 7)
    van(s, 20, 37, WHITE)
    van(s, 22, 15, (246, 194, 40))
    port.paint_scene(s)
    for y in (38, 45):
        port.paint_cut(cut(*TANKS, .15), 7.6, y)
    for y in (17, 22, 27, 32):
        port.paint_cut(cut(*LYING_TANK, .125), 15.6, y)
    port.paint_cut(cut(*GREEN_HALL, .165), 16, 45)
    port.paint_cut(cut(*OFFICE, .165), 14.6, 61.6)
    s = Scene()
    for y in (13, 34, 48):
        art_lamp(s, 18.4, y)
    port.paint_scene(s)
    return port


def launch_site():
    """Returns the place of the launch mount relative to the layout's north corner, in pixels at normal zoom."""
    port = tank_yard()
    room = 1000  # Above the ground picture, for the tower.
    canvas = np.zeros((port.ground.shape[0] + room, port.ground.shape[1], 4))
    canvas[room:] = port.ground
    north_x, north_y = port.left, port.top + room
    art = Image.open(ART / "spaceport_empty.webp").convert("RGBA")
    scale = LAYOUT_TILES[1] * 128 / (ART_SOUTH[0] - ART_WEST[0])  # To pixels at 4x.
    size = round(art.width * scale), round(art.height * scale)
    pixels = np.asarray(art.convert("RGBa").resize(size, Image.LANCZOS)).astype(float)
    left = north_x + (LAYOUT_TILES[1] - LAYOUT_TILES[0]) * 128 - round(ART_SOUTH[0] * scale)
    top = north_y + sum(LAYOUT_TILES) * 64 - round(ART_SOUTH[1] * scale)
    y0 = max(0, -top)
    part = canvas[top + y0:top + size[1], left:left + size[0]]
    pixels = pixels[y0:y0 + part.shape[0], :part.shape[1]]
    part[:] = pixels + part * (1 - pixels[..., 3:] / 255)
    mount = ((MOUNT[0] / 1000 * size[0] + left - north_x) / 4, (MOUNT[1] / 1000 * size[0] + top - north_y) / 4)

    # Where each pixel would be if it lay on the ground, in tiles. What is above the back edges goes with the back row.
    yy, xx = np.mgrid[0:canvas.shape[0], 0:canvas.shape[1]]
    sx, sy = (xx + .5 - north_x) / 128, (yy + .5 - north_y) / 64
    rim = .04  # Neighbours draw the same rim, so that no gap shows between them.
    sheet, text, layout = Sheet("launch_site"), [], []
    for y in range(LAYOUT_TILES[1]):
        for x in range(LAYOUT_TILES[0]):
            keep = np.ones(sx.shape, bool)
            for at, tile, last in (((sy - sx) / 2, x, LAYOUT_TILES[0] - 1), ((sy + sx) / 2, y, LAYOUT_TILES[1] - 1)):
                keep &= (at >= tile - rim) | (tile == 0)
                keep &= (at <= tile + 1 + rim) | (tile == last)
            sprite = canvas * keep[..., None], -north_x - (y - x) * 128, -north_y - (x + y) * 64, True
            text.append((f"pad_{x}_{y}_sprite", [sheet.add(sprite)]))
            text.append(f"spritelayout pad_layout_{x}_{y} {{\n    ground {{ sprite: pad_{x}_{y}_sprite(0); }}\n}}\n"
                        f"item(FEAT_AIRPORTTILES, pad_tile_{x}_{y}, {y * LAYOUT_TILES[0] + x}) {{\n"
                        f"    property {{ substitute: 0; }}\n    graphics {{ default: pad_layout_{x}_{y}; }}\n}}")
            layout.append(f"    {x}, {y}: pad_tile_{x}_{y};")
    # The picture in the build window, at half size.
    h, w = canvas.shape[0] // 8 * 8, canvas.shape[1] // 8 * 8
    text.append(("launch_site_preview", [sheet.add((canvas[:h, :w].reshape(h // 2, 2, w // 2, 2, 4).mean((1, 3)), 0, 0, True))]))
    text.append("tilelayout starship_pad_layout {\n    rotation: DIRECTION_NORTH;\n" + "\n".join(layout) + "\n}")
    write("launch site", sheet, text)
    return mount


def main():
    GFX.mkdir(exist_ok=True)
    mount = launch_site()
    print("Launch mount at", [round(v, 1) for v in mount])
    rocket_sprites(mount)


if __name__ == "__main__":
    main()
