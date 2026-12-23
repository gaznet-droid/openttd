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
# Launch pad: the empty spaceport image is scaled to a 4x4 tile footprint and cut into one piece per
# tile of the launch site's layout. Every pixel goes to exactly one tile, and each piece is its tile's
# ground sprite (with concrete where the art does not reach), so nothing is drawn over anything else
# and the pieces rebuild the image whatever order the tiles are drawn in. In OpenTTD's view a tile's x axis runs down and to the left
# and its y axis down and to the right.
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent.parent
ART = HERE.parent / "future_logistics" / "art" / "originals"
GFX = HERE / "gfx"
sys.path.insert(0, str(HERE.parent / "future_logistics" / "tools"))
from make_buildings import cloud, flame, moved  # noqa: E402
from render3d import Sheet  # noqa: E402

# Rocket body height at normal zoom, in pixels: standing on the launch mount, its top reaches the upper clamp
# arm of the tower (measured in game).
ROCKET_HEIGHT = 125
TILE_W, TILE_H = 64, 32  # A tile's ground diamond at normal zoom.
PAD_TILES = 4  # The art's footprint, in tiles each way.
# The launch site's layout, in tiles along x and y, and where the art's footprint starts in it. The offset puts
# the art's launch mount between the spots where the game launches and lands rockets. The art's
# back edge then reaches a quarter of a tile past the layout's north-east side.
LAYOUT_TILES = (5, 4)
ART_OFFSET = (0.71, -0.24)
ROTOR_Z_OFFSET = 5  # A helicopter's rotor is drawn this many pixels above its body (aircraft.h).
# Where the game launches and lands rockets at the launch site, in sixteenths of a tile (measured in game: launches are
# at one of two spots, depending on the way from the stand), and the low four bits of y that tell them apart.
SPOTS = {"launch_near": ((49, 27), 11), "launch_far": ((53, 23), 7), "landing": ((51.5, 40), 8)}
MOUNT = (565, 700)  # The clamp opening on top of the launch mount, in thousandths of the art.
FLIGHT_SHIFT = (25, -18)  # Pixels at normal zoom that a rocket in flight is shifted by, between those of the spots.
STRAIGHT = 56  # Up to this height a rocket stays right above the mount; the shift has faded at FLIGHT_HEIGHT.
FLIGHT_HEIGHT = 160
FADE_STEPS = 9
CLOUD_STEPS = 12  # The cloud stays on the mount, for 4 pixels of height each.


def drop_fringe(image, floor=24):
    """Clear the near-transparent fringe that resizing leaves around an image."""
    r, g, b, a = image.split()
    return Image.merge("RGBA", (r, g, b, a.point(lambda v: 0 if v < floor else v)))


def rocket_picture():
    """The handoff art's rocket at 4x, foot at (0, 0)."""
    art = Image.open(ART / "rocket_idle.png").convert("RGBA")
    art = art.crop(art.getchannel("A").point(lambda a: 255 if a > 200 else 0).getbbox())
    pixels = np.asarray(art).copy()
    pixels[..., 3] = np.where(pixels[..., 3] > 128, 255, 0)
    size = round(art.width * ROCKET_HEIGHT * 4 / art.height), ROCKET_HEIGHT * 4
    small = np.asarray(Image.fromarray(pixels).convert("RGBa").resize(size, Image.LANCZOS)).astype(float)
    return small, -size[0] // 2, -size[1], False


def mount_place(north, box, scale):
    """The clamp opening relative to the layout's north corner, in pixels at normal zoom."""
    return ((MOUNT[0] / 1000 * 1254 - box[0]) * scale - north[0], (MOUNT[1] / 1000 * 1254 - box[1]) * scale - north[1])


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
    entry("starship_flight_flame", rotor(flames, FLIGHT_SHIFT))
    entry("starship_flight_body", rotor([body], FLIGHT_SHIFT)[1:])  # One sprite serves every frame.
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
        fade = f"max(0, {height} - {STRAIGHT}) / {(FLIGHT_HEIGHT - STRAIGHT) // (FADE_STEPS - 1)}"
        for part, by, other in (("body", fade, "starship_flight_body"), ("flame", fade, "starship_flight_flame"),
                                ("burn", f"{height} / 4", f"{tag}_flame"), ("back", f"{height} / 4", "starship_no_flame"),
                                ("front", f"{height} / 4", "starship_no_flame")):
            lines = "\n".join(rows[part])
            text.append(f"switch (FEAT_AIRCRAFT, SELF, {tag}_{part}, {by}) {{\n{lines}\n    {other};\n}}")
        text.append(f"switch (FEAT_AIRCRAFT, SELF, {tag}, getbits(extra_callback_info1, 8, 8)) {{\n"
                    f"    0: {tag}_back;\n    1: {tag}_burn;\n    2: {tag}_body;\n    {tag}_front;\n}}")
    lines = "\n".join(f"    {nibble}: starship_{name};" for name, (_, nibble) in SPOTS.items())
    text.append("/* The spot follows from its place in the y direction. */\n"
                f"switch (FEAT_AIRCRAFT, SELF, starship_launch_layers, var[0x9C, 0, 0x0F]) {{\n{lines}\n    starship_landing;\n}}")
    sheet.save(GFX)
    made = "\n".join(sheet.nml(*part) if isinstance(part, tuple) else part for part in text)
    path = HERE / "starship.nml"
    source, count = re.subn(r"(/\* Made by tools/make_sprites\.py: rocket \*/\n).*?(/\* End of rocket \*/)",
                            lambda m: m[1] + made + "\n" + m[2], path.read_text(), flags=re.S)
    assert count == 1
    path.write_text(source)


CONCRETE = (126, 126, 122, 255)  # Fill for the parts of the layout the art does not reach.


def pad_tiles(info):
    art = Image.open(ART / "spaceport_empty.webp").convert("RGBA")
    box = art.getchannel("A").getbbox()
    art = art.crop(box)
    mount = None
    for zoom in (1, 2):
        tw, th = TILE_W * zoom, TILE_H * zoom
        width = tw * PAD_TILES
        height = round(art.height * width / art.width)
        image = drop_fringe(art.resize((width, height), Image.LANCZOS))
        r, g, b, a = image.split()
        image = Image.merge("RGBA", (r, g, b, a.point(lambda v: 255 if v >= 96 else 0)))
        # The art's footprint: its south corner is the image's bottom centre, so its north corner is width / 2 above.
        # The layout's north corner is ART_OFFSET tiles back from that along x (up and to the right on screen)
        # and y (up and to the left), snapped to whole pixels so every piece's offsets are exact.
        art_x, art_y = width / 2, height - th * PAD_TILES
        north_x = round(art_x + (ART_OFFSET[0] - ART_OFFSET[1]) * tw / 2)
        north_y = round(art_y - (ART_OFFSET[0] + ART_OFFSET[1]) * th / 2)
        mount = mount or mount_place((north_x, north_y), box, width / art.width)
        # A canvas holding both the art and the layout's whole ground, so uncovered ground can be filled.
        lw, lh = LAYOUT_TILES
        left = min(0, north_x - lh * tw // 2)
        top = min(0, north_y)
        right = max(width, north_x + lw * tw // 2)
        bottom = max(height, north_y + (lw + lh) * th // 2)
        canvas = Image.new("RGBA", (right - left, bottom - top))
        canvas.alpha_composite(image, (-left, -top))
        north_x, north_y = north_x - left, north_y - top
        source = canvas.load()
        tiles = [(x, y) for x in range(lw) for y in range(lh)]
        pieces = {key: Image.new("RGBA", canvas.size) for key in tiles}
        targets = {key: piece.load() for key, piece in pieces.items()}
        for py in range(canvas.height):
            for px in range(canvas.width):
                # Ground position the pixel would have if it lay on the ground, in tiles from the layout's north corner.
                # u runs down and to the right (the y axis), v down and to the left (the x axis).
                sx, sy = (px + 0.5 - north_x) / (tw / 2), (py + 0.5 - north_y) / (th / 2)
                u, v = (sy + sx) / 2, (sy - sx) / 2
                on_ground = 0 <= v < lw and 0 <= u < lh
                if source[px, py][3] == 0 and not on_ground:
                    continue
                tx = min(lw - 1, max(0, int(v // 1)))
                ty = min(lh - 1, max(0, int(u // 1)))
                # Each piece is its tile's ground sprite: the art where there is art, concrete on the rest of the tile.
                targets[(tx, ty)][px, py] = source[px, py] if source[px, py][3] else CONCRETE
        for (x, y), piece in pieces.items():
            box = piece.getbbox()
            name = f"pad_{x}_{y}_{zoom}x"
            piece = piece.crop(box)
            piece.save(GFX / f"{name}.png")
            # Offsets from the tile's own north corner, which is (y - x) * tw / 2 across and (x + y) * th / 2 down
            # from the layout's north corner.
            tile_x = north_x + (y - x) * tw // 2
            tile_y = north_y + (x + y) * th // 2
            info[name] = {"width": piece.width, "height": piece.height, "xrel": box[0] - tile_x, "yrel": box[1] - tile_y}
    return mount


def main():
    GFX.mkdir(exist_ok=True)
    info = {}
    rocket_sprites(pad_tiles(info))
    (GFX / "sprites.json").write_text(json.dumps(info, indent=1, sort_keys=True) + "\n")
    print(f"Wrote {len(info)} sprites to {GFX}")


if __name__ == "__main__":
    main()
