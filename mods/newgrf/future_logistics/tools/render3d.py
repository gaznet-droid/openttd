# GPL-2.0-only. A small 3D renderer in the game's own projection, for make_buildings.py. Needs Pillow and numpy.
#
# World units: 16 to a tile along x (down and to the left) and y (down and to the right); z is in pixels at
# normal zoom. A point is drawn at ((y - x) * 2, x + y - z). Everything is drawn at 4x zoom with supersampling and
# reduced from there, so the three zoom levels always match.
import numpy as np
from PIL import Image

ZOOMS = (1, 2, 4)
SS = 2
SCALE = 4 * SS  # Drawn pixels for each pixel at normal zoom.
VIEW = np.array([1, 1, 0.82]) / np.linalg.norm([1, 1, 0.82])


def light(normal):
    """Brightness of a surface: from above and the left, as the base graphics are lit."""
    return float(np.clip(0.60 + 0.40 * normal[2] + 0.22 * normal[0] - 0.08 * normal[1], 0.3, 1.1))


class Scene:
    """A list of flat polygons. Everything added belongs to the current layer: ground (drawn under vehicles) or not."""

    def __init__(self):
        self.faces = []  # (points, rgba, ground, texture)
        self.ground = False

    def face(self, points, colour, shade=None, texture=0, lit=True):
        points = np.asarray(points, float)
        normal = np.zeros(3)
        for i in range(len(points)):  # Newell's method.
            a, b = points[i], points[(i + 1) % len(points)]
            normal += np.cross(a, b)
        length = np.linalg.norm(normal)
        if length < 1e-9:
            return
        normal /= length
        if shade is not None:
            normal = np.asarray(shade, float)
        if normal @ VIEW <= 0:
            return
        rgb = np.array(colour[:3], float) * (light(normal) if lit else 1.0)
        alpha = colour[3] if len(colour) > 3 else 255
        self.faces.append((points, np.append(np.clip(rgb, 0, 255), alpha), self.ground, texture))

    def box(self, x0, y0, z0, x1, y1, z1, colour, top=None, texture=0):
        self.face([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], top or colour, texture=texture)
        self.face([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], colour, texture=texture)
        self.face([(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)], colour, texture=texture)

    def rect(self, x0, y0, x1, y1, z, colour, texture=0):
        self.face([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], colour, texture=texture)

    def wall_x(self, x, y0, y1, z0, z1, colour, lit=True):
        """A panel on a wall that faces down and to the left."""
        self.face([(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)], colour, lit=lit)

    def wall_y(self, y, x0, x1, z0, z1, colour, lit=True):
        """A panel on a wall that faces down and to the right."""
        self.face([(x0, y, z0), (x0, y, z1), (x1, y, z1), (x1, y, z0)], colour, lit=lit)

    def disc(self, cx, cy, z, r, colour, inner=0.0, n=48, a0=0.0, a1=2 * np.pi, texture=0):
        angles = np.linspace(a0, a1, n + 1)
        for a, b in zip(angles[:-1], angles[1:]):
            ca, sa, cb, sb = np.cos(a), np.sin(a), np.cos(b), np.sin(b)
            points = [(cx + r * ca, cy + r * sa, z), (cx + r * cb, cy + r * sb, z)]
            if inner:
                points += [(cx + inner * cb, cy + inner * sb, z), (cx + inner * ca, cy + inner * sa, z)]
            else:
                points.append((cx, cy, z))
            self.face(points, colour, texture=texture)

    def turned(self, cx, cy, profile, n=28, matrix=None):
        """A solid of revolution about a vertical line. profile: (radius, z, colour of the band above) from the bottom up.
        z is in pixels; matrix, if given, maps the local points (x, y, z) to the world instead."""
        angles = np.linspace(0, 2 * np.pi, n + 1)
        for (r0, z0, colour), (r1, z1, _) in zip(profile[:-1], profile[1:]):
            slope = (r0 - r1) / max(abs(z1 - z0) / 2.45, 1e-3)
            for a, b in zip(angles[:-1], angles[1:]):
                m = (a + b) / 2
                shade = np.array([np.cos(m), np.sin(m), slope if z1 >= z0 else -slope])
                points = [(r0 * np.cos(a), r0 * np.sin(a), z0), (r0 * np.cos(b), r0 * np.sin(b), z0),
                          (r1 * np.cos(b), r1 * np.sin(b), z1), (r1 * np.cos(a), r1 * np.sin(a), z1)]
                if matrix is None:
                    points = [(cx + x, cy + y, z) for x, y, z in points]
                else:
                    points, shade = [matrix(p) for p in points], matrix(shade, True)
                shade = shade / np.linalg.norm(shade)
                self.face(points, colour, shade=shade)

    def cylinder(self, cx, cy, r, z0, z1, colour, top=None, n=28):
        self.turned(cx, cy, [(r, z0, colour), (r, z1, colour)], n)
        self.disc(cx, cy, z1, r, top or colour, n=n)

    def dome(self, cx, cy, r, z0, colour, height=None, n=28):
        height = height or r * 2.45
        steps = np.linspace(0, np.pi / 2, 9)
        self.turned(cx, cy, [(r * np.cos(t), z0 + height * np.sin(t), colour) for t in steps], n)

    def line(self, a, b, width, colour):
        """A thin square bar between two points; width in world units."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        real = (b - a) / np.array([1, 1, 2.45])
        real /= np.linalg.norm(real)
        side = np.cross(real, [0, 0, 1.0]) if abs(real[2]) < 0.9 else np.array([1.0, 0, 0])
        side /= np.linalg.norm(side)
        up = np.cross(side, real)
        corners = [(side * i + up * j) * width / 2 * np.array([1, 1, 2.45]) for i, j in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
        for i, normal in enumerate((up, -side, -up, side)):
            p, q = corners[i], corners[(i + 1) % 4]
            self.face([a + p, a + q, b + q, b + p], colour, shade=normal)

    def bounds(self, clip):
        """Bounding box of the parts that are not ground inside a clip rectangle."""
        low, high = np.full(3, 1e9), np.full(3, -1e9)
        for points, _, ground, _ in self.faces:
            if ground:
                continue
            a, b = points.min(0), points.max(0)
            if b[0] <= clip[0] or a[0] >= clip[2] or b[1] <= clip[1] or a[1] >= clip[3]:
                continue
            low, high = np.minimum(low, a), np.maximum(high, b)
        if low[0] > 1e8:
            return None
        return (max(low[0], clip[0]), max(low[1], clip[1]), max(low[2], 0), min(high[0], clip[2]), min(high[1], clip[3]), high[2])

    def render(self, ground=None, clip=None, anchor=(0, 0, 0), margin=0.25, solid=True, seed=1, detailed=False):
        """Draw the faces of one layer (None for all) inside a clip rectangle. Returns (image at 4x, x, y): the
        position of the image's top left corner relative to the anchor, in 4x pixels and a multiple of 4."""
        faces = [f for f in self.faces if ground is None or f[2] == ground]
        if clip is not None:
            lo, hi = (clip[0] - 0.02, clip[1] - 0.02), (clip[2] + margin, clip[3] + margin)
            faces = [f for f in faces if f[0][:, 0].max() >= lo[0] and f[0][:, 0].min() <= hi[0]
                     and f[0][:, 1].max() >= lo[1] and f[0][:, 1].min() <= hi[1]]
        if not faces:
            return None
        ax, ay = (anchor[1] - anchor[0]) * 2, anchor[0] + anchor[1] - anchor[2]
        projected = [np.column_stack([(p[:, 1] - p[:, 0]) * 2 - ax, p[:, 0] + p[:, 1] - p[:, 2] - ay]) for p, *_ in faces]
        every = np.vstack(projected)
        x0, y0 = np.floor(every.min(0)).astype(int) - 2
        x1, y1 = np.ceil(every.max(0)).astype(int) + 2
        if clip is not None:
            x0, x1 = max(x0, int((clip[1] - clip[2]) * 2 - ax) - 2), min(x1, int((clip[3] - clip[0]) * 2 - ax) + 2)
        w, h = (x1 - x0) * SCALE, (y1 - y0) * SCALE
        depth = np.full((h, w), -1e9)
        image = np.zeros((h, w, 4))
        noise = np.random.default_rng(seed).normal(0, 1, (h // SS + 1, w // SS + 1)).repeat(SS, 0).repeat(SS, 1)[:h, :w]
        for (points, colour, _, texture), screen in zip(faces, projected):
            s = (screen - (x0, y0)) * SCALE
            key = points[:, 0] + points[:, 1] + points[:, 2]
            for i in range(1, len(points) - 1):
                self._triangle(image, depth, noise, s[[0, i, i + 1]], key[[0, i, i + 1]], points[[0, i, i + 1]], colour, texture,
                               None if clip is None else (*lo, *hi))
        if detailed:
            detail(image, depth, seed)
        image[..., :3] *= image[..., 3:] / 255
        small = image.reshape(h // SS, SS, w // SS, SS, 4).mean((1, 3))
        return finish(small, x0 * 4, y0 * 4, solid)

    @staticmethod
    def _triangle(image, depth, noise, s, key, world, colour, texture, clip):
        h, w = depth.shape
        x0, y0 = np.maximum(np.floor(s.min(0)).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(s.max(0)).astype(int) + 1, (w, h))
        if x1 <= x0 or y1 <= y0:
            return
        (ax, ay), (bx, by), (cx, cy) = s
        area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(area) < 1e-9:
            return
        px, py = np.arange(x0, x1)[None] + 0.5, np.arange(y0, y1)[:, None] + 0.5
        u = ((px - ax) * (cy - ay) - (cx - ax) * (py - ay)) / area
        v = ((bx - ax) * (py - ay) - (px - ax) * (by - ay)) / area
        inside = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        k = key[0] + u * (key[1] - key[0]) + v * (key[2] - key[0])
        window = np.s_[y0:y1, x0:x1]
        inside &= k > depth[window]
        if clip is not None:
            for axis in (0, 1):
                t = world[0, axis] + u * (world[1, axis] - world[0, axis]) + v * (world[2, axis] - world[0, axis])
                inside &= (t >= clip[axis]) & (t <= clip[axis + 2])
        if not inside.any():
            return
        depth[window][inside] = k[inside]
        rgba = np.broadcast_to(colour, inside.shape + (4,))[inside].copy()
        if texture:
            rgba[:, :3] = np.clip(rgba[:, :3] + texture * noise[window][inside][:, None], 0, 255)
        image[window][inside] = rgba


def detail(image, depth, seed):
    """Pixel detail as in the handoff art: dark outlines, lit edges, weathering and dither. Works at drawing size."""
    solid = image[..., 3] > 128
    rng = np.random.default_rng(seed)
    h, w = depth.shape
    step = SS  # One pixel at 4x zoom.
    around = [np.roll(depth, move, axis) for axis in (0, 1) for move in (step, -step)]
    outline = solid & np.any([other < depth - 60 for other in around], axis=0)  # Against nothing at all behind.
    behind = solid & np.any([(other > depth + 2.5) & (other < 1e8) for other in around], axis=0)  # Beside something nearer.
    blocks = rng.normal(0, 1, (h // (4 * step) + 1, w // (4 * step) + 1)).repeat(4 * step, 0).repeat(4 * step, 1)[:h, :w]
    grain = rng.normal(0, 1, (h // step + 1, w // step + 1)).repeat(step, 0).repeat(step, 1)[:h, :w]
    shade = 1 + .025 * blocks + .035 * grain
    image[..., :3] = np.clip(image[..., :3] * shade[..., None], 0, 255)
    luminance = image[..., :3].mean(-1)
    above = np.roll(luminance, step, 0)
    lit = solid & (luminance > above + 26) & ~outline
    image[..., :3][lit] = np.clip(image[..., :3][lit] * 1.12 + 10, 0, 255)
    image[..., :3][behind] *= .5
    image[..., :3][outline] = (22, 24, 30)


def finish(small, x, y, solid):
    """Crop premultiplied pixels at 4x to a multiple of 4 and turn them into an image."""
    alpha = small[..., 3]
    rows, columns = np.where(alpha.max(1) > 8)[0], np.where(alpha.max(0) > 8)[0]
    if not len(rows):
        return None
    top, left = rows[0] // 4 * 4, columns[0] // 4 * 4
    bottom, right = min(-(-(rows[-1] + 1) // 4) * 4, len(alpha)), min(-(-(columns[-1] + 1) // 4) * 4, alpha.shape[1])
    return small[top:bottom, left:right], x + left, y + top, solid


def align(sprite):
    """Crop a sprite at 4x to what is in it, with edges on multiples of 4, so that all zoom levels match."""
    pixels, x, y, solid = sprite
    rows, columns = np.where(pixels[..., 3].max(1) > 8)[0], np.where(pixels[..., 3].max(0) > 8)[0]
    if not len(rows):
        return np.zeros((4, 4, 4)), 0, 0, False
    pixels = pixels[rows[0]:rows[-1] + 1, columns[0]:columns[-1] + 1]
    x, y = x + int(columns[0]), y + int(rows[0])
    left, top = x // 4 * 4, y // 4 * 4
    h, w = pixels.shape[:2]
    out = np.zeros((-(-(y - top + h) // 4) * 4, -(-(x - left + w) // 4) * 4, 4))
    out[y - top:y - top + h, x - left:x - left + w] = pixels
    return out, left, top, solid


class Sheet:
    """Sprites packed into one image for each zoom level, and the NML that refers to them."""

    def __init__(self, name, width=2048):
        self.name, self.width = name, width
        self.x = self.y = self.row = 0
        self.placed = []
        self.known = []

    def add(self, sprite):
        """Add a rendered sprite, or None for a blank one. Returns its number."""
        if sprite is None:
            sprite = (np.zeros((4, 4, 4)), 0, 0, False)
        for number, known in enumerate(self.known):
            if known is sprite:
                return number
        self.known.append(sprite)
        sprite = align(sprite)
        h, w = sprite[0].shape[:2]
        if self.x + w + 4 > self.width:
            self.x, self.y, self.row = 0, self.y + self.row + 4, 0
        self.placed.append((sprite, self.x, self.y))
        self.x += w + 4
        self.row = max(self.row, h)
        return len(self.placed) - 1

    def save(self, folder):
        size = (max(x + s[0].shape[1] for s, x, _ in self.placed), max(y + s[0].shape[0] for s, _, y in self.placed))
        for zoom in ZOOMS:
            step = 4 // zoom
            sheet = Image.new("RGBA", (-(-size[0] // 4) * zoom, -(-size[1] // 4) * zoom))
            for (pixels, _, _, solid), x, y in self.placed:
                h, w = pixels.shape[:2]
                small = pixels.reshape(h // step, step, w // step, step, 4).mean((1, 3))
                alpha = small[..., 3]
                rgb = small[..., :3] * 255 / np.maximum(alpha, 1)[..., None]
                alpha = np.where(alpha >= 110, 255, 0) if solid else np.where(alpha < 6, 0, alpha)
                rgba = np.dstack([np.clip(rgb, 0, 255), alpha]).round().astype(np.uint8)
                rgba[alpha == 0] = 0
                sheet.paste(Image.fromarray(rgba), (x // step, y // step))
            sheet.save(folder / f"{self.name}_{zoom}x.png")

    def nml(self, identifier, numbers):
        """A spriteset, at all three zoom levels, of the numbered sprites."""
        out = []
        for zoom, level in zip(ZOOMS, ("NORMAL", "IN_2X", "IN_4X")):
            step = 4 // zoom
            head = "spriteset" if zoom == 1 else "alternative_sprites"
            out.append(f'{head}({identifier}, ZOOM_LEVEL_{level}, BIT_DEPTH_32BPP, "gfx/{self.name}_{zoom}x.png") {{')
            for number in numbers:
                (pixels, ox, oy, _), x, y = self.placed[number]
                h, w = pixels.shape[:2]
                out.append(f"    [{x // step}, {y // step}, {w // step}, {h // step}, {ox // step}, {oy // step}]")
            out.append("}")
        return "\n".join(out)
