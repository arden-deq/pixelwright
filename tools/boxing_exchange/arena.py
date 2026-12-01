"""The Meridian Hall. A 256 × 144 logical-cell backdrop for a side-on prizefight."""

from __future__ import annotations

from functools import lru_cache

from PIL import Image, ImageDraw

# Common scene inks. All marks, lamps and reflections are opaque, palette-indexable pixels.
COLORS = {
    "void": "#101122",
    "iron": "#191b32",
    "shadow": "#23243d",
    "beam": "#30324a",
    "slate": "#3e415b",
    "steel": "#565971",
    "rim": "#747889",
    "velvet": "#372a41",
    "wine": "#533346",
    "red": "#815061",
    "rose": "#ad7476",
    "leather": "#513d46",
    "brown": "#72504b",
    "bronze": "#96694e",
    "gold": "#c39363",
    "honey": "#e2b37a",
    "bulb": "#ffe0a4",
    "skin": "#bf866d",
    "navy": "#28364c",
    "storm": "#374a60",
    "canvas_dark": "#475f74",
    "canvas": "#577086",
    "light": "#688297",
    "chalk": "#8399a6",
    "cord": "#90909b",
    "silver": "#c7bdad",
    "teal": "#3b5d67",
    "aqua": "#618789",
    "apron": "#2b4255",
    "apron_hi": "#345165",
}
PALETTE = list(COLORS.values())
SIZE = (256, 144)


class Brush:
    def __init__(self, image):
        self.draw = ImageDraw.Draw(image)

    def line(self, color, points, width=1):
        self.draw.line(points, fill=COLORS[color], width=width)

    def area(self, color, points):
        self.draw.polygon(points, fill=COLORS[color])

    def box(self, color, bounds):
        self.draw.rectangle(bounds, fill=COLORS[color])

    def dot(self, color, x, y):
        self.draw.point((x, y), fill=COLORS[color])


def _lamp(b, x, y, flip):
    """Articulated lighting can with a stepped brass reflector."""
    sign = -1 if flip else 1

    def points(coords):
        return [(x + sign * dx, y + dy) for dx, dy in coords]

    b.line("void", points([(-4, -5), (-4, 1), (2, 4), (7, 0), (7, -4)]), 2)
    b.line("steel", points([(-4, -4), (-4, 0), (-2, 2)]))
    b.area("iron", points([(-5, -4), (-1, -7), (4, -6), (9, -1), (5, 3), (1, 4)]))
    b.line("slate", points([(-4, -4), (-1, -5), (1, -5), (5, -1)]), 2)
    b.line("bronze", points([(1, 4), (3, 4), (9, -1)]), 2)
    b.line("bulb", points([(3, 4), (7, 1)]))
    b.dot("honey", x + sign * 8, y)


@lru_cache(maxsize=1)
def _hall():
    image = Image.new("RGBA", SIZE, COLORS["iron"])
    b = Brush(image)
    # Brick pilasters and a shallow barrel-vaulted ceiling converge toward the ring.
    for x in (0, 36, 72, 109, 145, 182, 219, 255):
        b.line("shadow", [(x, 0), (128 + (x - 128) * 3 // 4, 51)], 2)
        b.line("beam", [(x + 2, 0), (129 + (x - 128) * 3 // 4, 49)])
    b.area("shadow", [(0, 18), (45, 30), (62, 41), (193, 41), (211, 30), (255, 18), (255, 94), (0, 94)])
    b.area(
        "beam",
        [
            (0, 30),
            (31, 35),
            (51, 43),
            (207, 43),
            (225, 35),
            (255, 29),
            (255, 51),
            (214, 54),
            (193, 62),
            (60, 62),
            (42, 55),
            (0, 50),
        ],
    )
    # The light shafts are irregular stepped wedges. Their values stay behind a fighter's face.
    for k in (False, True):
        side = lambda coords: [(255 - x if k else x, y) for x, y in coords]
        b.area("slate", side([(39, 19), (43, 19), (95, 81), (56, 81)]))
        b.area("beam", side([(44, 20), (46, 19), (111, 77), (96, 78)]))
        b.area("steel", side([(39, 23), (40, 23), (48, 38), (44, 37)]))
        b.line("shadow", side([(0, 56), (37, 58), (68, 65)]), 2)
        b.line("steel", side([(0, 54), (36, 56), (66, 63)]))
        # Side boxes and balcony rails with repeated vertical supports.
        for j in range(4):
            sx = j * 11
            yy = 45 + j // 2
            b.line("shadow", side([(sx, yy), (sx + 5, yy + 1)]), 2)
            b.line("beam", side([(sx + 7, yy + 1), (sx + 7, yy + 7)]))
    # A riveted iron bridge recedes behind a warmer painted championship medallion.
    b.line("void", [(0, 5), (255, 5)], 3)
    b.line("slate", [(0, 4), (255, 4)])
    b.line("shadow", [(0, 15), (255, 15)], 3)
    b.line("steel", [(0, 13), (255, 13)])
    for x in range(-8, 264, 16):
        b.line("slate", [(x, 6), (x + 7, 12), (x + 15, 6)])
        b.dot("rim", x + 7, 13)
    for x in (21, 39, 58, 197, 216, 235):
        b.line("void", [(x, 7), (x, 18)])
        b.dot("steel", x, 9)
    for x, flip in ((24, False), (41, False), (214, True), (231, True)):
        _lamp(b, x, 19, flip)
    # Mounted inside the lighting bridge, above the animated head and glove silhouettes.
    for x in (109, 146):
        b.line("void", [(x, 5), (x, 11)], 2)
        b.dot("steel", x, 7)
    b.area("void", [(101, 11), (108, 9), (147, 9), (154, 11), (150, 16),
                    (137, 17), (131, 21), (124, 21), (119, 17), (105, 16)])
    b.line("bronze", [(104, 11), (110, 10), (145, 10), (151, 11)])
    for flip in (False, True):
        side = lambda coords: [(255-x if flip else x, y) for x, y in coords]
        b.area("brown", side([(104, 12), (119, 12), (125, 15), (122, 17), (118, 14), (107, 14)]))
        b.line("gold", side([(107, 12), (118, 12), (121, 13)]))
        b.line("bronze", side([(110, 15), (117, 15), (121, 17)]))
    b.area("wine", [(121, 11), (134, 11), (134, 15), (131, 18), (128, 20), (124, 18), (121, 15)])
    b.line("bronze", [(122, 12), (122, 15), (125, 18), (128, 19), (133, 15)])
    b.area("honey", [(125, 12), (130, 12), (129, 14), (128, 15), (127, 15), (125, 13)])
    b.line("gold", [(127, 15), (127, 17), (129, 17)])
    # Two old corner banners, hung from the masonry. The chevron stitching is unlettered.
    for flip in (False, True):
        side = lambda coords: [(255 - x if flip else x, y) for x, y in coords]
        cloth = "navy" if flip else "velvet"
        seam = "storm" if flip else "wine"
        b.area("iron", side([(6, 28), (19, 30), (19, 46), (14, 44), (9, 47), (6, 44)]))
        b.area(cloth, side([(7, 29), (17, 30), (17, 44), (13, 42), (9, 45), (7, 43)]))
        b.line(seam, side([(8, 31), (8, 40), (9, 42), (12, 39), (15, 41), (16, 32)]))
        b.line("brown", side([(6, 28), (18, 30)]))
        b.line(seam, side([(10, 33), (12, 36), (15, 33)]))
        # Steel pillars establish the depth of the two side boxes.
        b.line("shadow", side([(50, 44), (52, 49), (52, 57)]), 2)
        b.line("slate", side([(50, 42), (54, 45), (63, 45)]))
        b.line("shadow", side([(56, 46), (59, 49), (59, 54)]))
        b.dot("steel", 55 if not flip else 200, 45)
    # Farthest balcony groups sit in small boxes separated by the stair aisles.
    # Their silhouettes are deliberately grouped; individual faces belong to the lower rows.
    for left, top, heads in (
        (-3, 48, (0, 6, 11, 17)),
        (30, 50, (1, 7, 12)),
        (60, 49, (1, 9, 16)),
        (90, 51, (0, 6, 12, 19)),
        (135, 49, (0, 8, 13)),
        (168, 50, (1, 6, 13)),
        (198, 47, (0, 6, 11, 18)),
        (238, 47, (1, 7, 13, 19)),
    ):
        for j, ox in enumerate(heads):
            x = left + ox
            y = top + (1 if j % 3 else 0)
            b.area(
                "shadow",
                [
                    (x, y),
                    (x + 1, y - 1),
                    (x + 3, y),
                    (x + 3, y + 2),
                    (x + 2, y + 3),
                    (x + 4, y + 4),
                    (x + 5, y + 6),
                    (x - 1, y + 6),
                    (x - 2, y + 5),
                    (x, y + 3),
                ],
            )
            if j % 3 == 1:
                b.line("slate", [(x + 2, y), (x + 2, y + 1)])
    # Upper row silhouettes sit between a shadowed walkway and a thin handrail.
    b.area("navy", [(0, 64), (57, 66), (89, 61), (182, 61), (206, 63), (255, 59), (255, 106), (0, 106)])
    b.line("shadow", [(0, 59), (46, 62), (78, 62), (180, 62), (213, 61), (255, 57)], 2)
    return image


def _person(b, x, y, side, outfit, face, variant, near=False):
    """One spectator from cap to lapels; y is the top of the head."""
    s = 1 if side else -1
    xy = lambda offsets: [(x + a * s, y + c) for a, c in offsets]
    jacket, trim = outfit
    head = "brown" if face == "skin" else "leather"
    b.area("iron", xy([(-3, 1), (-1, -1), (2, 0), (3, 3), (1, 7), (-2, 6), (-3, 4)]))
    b.area(face, xy([(-1, 1), (2, 1), (2, 3), (3, 4), (1, 4), (1, 6), (-1, 6), (-2, 4)]))
    b.line(head, xy([(-2, 2), (-2, 4), (-1, 5)]))
    if variant % 4 == 0:
        b.line("shadow", xy([(-3, 1), (0, 0), (3, 1), (4, 1)]), 2)
        b.line(trim, xy([(-3, 0), (0, -1), (2, 0)]))
    elif variant % 4 == 1:
        b.line("void", xy([(-3, 3), (-3, 0), (-1, -2), (2, -1)]), 2)
    elif variant % 4 == 2:
        b.line("iron", xy([(-2, 2), (1, 2), (2, 3)]))
    else:
        b.line(trim, xy([(-2, 1), (-1, -1), (2, -1)]))
    shoulders = 6 if near else 5
    b.area(
        jacket,
        xy(
            [
                (-2, 6),
                (-shoulders, 7),
                (-shoulders - 1, 11),
                (shoulders, 11),
                (shoulders - 1, 8),
                (1, 6),
                (0, 8),
            ]
        ),
    )
    b.line(trim, xy([(-shoulders, 8), (-3, 7), (-1, 10)]))
    b.line("shadow", xy([(2, 7), (1, 9)]))
    if near:
        b.line(head, xy([(0, 6), (1, 7)]))
        b.dot(trim, x + 2 * s, y + 10)
    if variant in (5, 9):
        b.line(jacket, xy([(-4, 9), (-7, 7), (-8, 2)]), 2)
        b.line(face, xy([(-8, 2), (-9, 0)]))
    elif variant == 6:
        b.line(jacket, xy([(4, 9), (7, 6), (8, 3)]), 2)
        b.line(face, xy([(8, 3), (8, 1)]))


OUTFITS = (
    ("navy", "storm"),
    ("velvet", "red"),
    ("shadow", "steel"),
    ("storm", "rim"),
    ("leather", "brown"),
    ("teal", "storm"),
    ("beam", "steel"),
    ("wine", "leather"),
)
FAR_ROWS = (
    (4, 54, 2),
    (15, 55, 4),
    (25, 53, 1),
    (38, 54, 3),
    (52, 56, 5),
    (61, 53, 1),
    (73, 55, 6),
    (84, 53, 3),
    (95, 54, 4),
    (110, 54, 2),
    (122, 51, 5),
    (134, 52, 1),
    (145, 54, 6),
    (159, 53, 1),
    (173, 54, 4),
    (182, 54, 3),
    (196, 52, 1),
    (209, 53, 5),
    (219, 51, 2),
    (232, 51, 3),
    (244, 53, 1),
    (254, 52, 4),
)
NEAR_ROWS = (
    (-1, 72, 2),
    (10, 70, 0),
    (21, 74, 5),
    (32, 69, 7),
    (45, 72, 2),
    (57, 70, 3),
    (69, 73, 4),
    (80, 70, 1),
    (94, 73, 5),
    (106, 70, 2),
    (116, 72, 7),
    (129, 68, 0),
    (141, 71, 6),
    (154, 70, 3),
    (167, 72, 5),
    (180, 70, 2),
    (191, 73, 6),
    (204, 69, 1),
    (216, 71, 4),
    (229, 68, 3),
    (240, 69, 5),
    (252, 72, 0),
)


def _crowd(b, frame):
    # Three small, offset reactions in a 36-frame event. Most spectators stay seated.
    for i, (x, y, style) in enumerate(FAR_ROWS):
        motion = -1 if i in (4, 14) and 9 <= ((frame + i * 2) % 36) < 17 else 0
        _person(b, x, y + motion, x < 128, OUTFITS[style], "brown" if i % 3 else "bronze", i % 7)
    b.area(
        "iron",
        [
            (0, 65),
            (38, 67),
            (77, 65),
            (173, 65),
            (216, 64),
            (255, 62),
            (255, 70),
            (219, 71),
            (177, 72),
            (72, 72),
            (31, 73),
            (0, 71),
        ],
    )
    b.line("slate", [(0, 64), (38, 66), (77, 64), (173, 64), (216, 63), (255, 61)])
    for x in (7, 29, 58, 85, 113, 145, 173, 199, 228, 250):
        b.line("storm", [(x, 67), (x, 69)])
    for i, (x, y, style) in enumerate(NEAR_ROWS):
        motion = -1 if i in (2, 18) and 12 <= ((frame + i) % 36) < 22 else 0
        _person(
            b,
            x,
            y + motion,
            x < 128,
            OUTFITS[style],
            "skin" if i in (4, 9, 13, 17) else "bronze",
            (5, 1, 3, 2, 0, 4, 7, 9, 1, 2, 6)[i % 11],
            True,
        )
    # A ringside announcer with headphones, a reporter holding a notebook, and an older
    # spectator with clasped hands interrupt the repeated rows of jacket shoulders.
    b.line("iron", [(29, 73), (29, 70), (31, 68), (33, 68), (34, 70)])
    b.box("steel", (28, 72, 29, 74))
    b.line("rim", [(29, 74), (31, 75)])
    b.area("brown", [(56, 78), (58, 77), (61, 79), (62, 82), (57, 81)])
    b.line("cord", [(57, 78), (59, 78), (61, 80)])
    b.line("skin", [(54, 80), (56, 81)])
    b.line("skin", [(186, 80), (188, 78), (190, 78)])
    b.line("brown", [(193, 81), (191, 79), (189, 79)])
    # A press photographer near the end of the row, camera against the cheek.
    b.box("void", (215, 74, 222, 78))
    b.box("slate", (216, 73, 219, 74))
    b.box("steel", (220, 75, 221, 76))
    b.line("bronze", [(214, 77), (216, 78)])
    if frame in (25, 26):
        b.line("honey", [(220, 73), (220, 77)])
        b.line("honey", [(218, 75), (222, 75)])
        if frame == 25:
            b.dot("bulb", 220, 75)
            b.dot("gold", 217, 72)
            b.dot("gold", 223, 78)
    b.box("iron", (0, 85, 255, 99))
    b.line("slate", [(0, 84), (255, 84)])
    b.line("beam", [(0, 88), (255, 88)])


def _ring(b):
    # Both ropes are behind the fighters. Turnbuckles extend toward the recessed back corners.
    for y in (72, 87):
        b.line(
            "shadow",
            [(2, y + 5), (18, y), (63, y + 1), (119, y + 2), (180, y + 1), (237, y), (253, y + 5)],
            2,
        )
        b.line(
            "cord", [(5, y + 4), (18, y), (62, y + 1), (119, y + 2), (180, y + 1), (237, y), (250, y + 4)]
        )
        b.line("rim", [(62, y + 1), (119, y + 2), (181, y + 1)])
    for flip in (False, True):
        side = lambda coords: [(255 - x if flip else x, y) for x, y in coords]
        base, front, bright = ("navy", "teal", "aqua") if flip else ("wine", "red", "rose")
        b.area("iron", side([(10, 66), (13, 62), (17, 63), (20, 66), (20, 101), (10, 104)]))
        b.area(base, side([(11, 66), (13, 64), (17, 64), (18, 66), (18, 100), (11, 102)]))
        b.line(front, side([(12, 66), (14, 65), (17, 65), (17, 100)]), 2)
        for y in (72, 87):
            b.line("void", side([(16, y + 1), (26, y + 1)]), 3)
            b.area(front, side([(16, y - 2), (20, y - 3), (26, y - 1), (24, y + 2), (17, y + 3)]))
            b.line(bright, side([(17, y - 2), (21, y - 2), (24, y - 1)]))
            b.line(base, side([(18, y + 2), (23, y + 1)]))
            b.line("silver", side([(25, y), (26, y)]))
    # The rear canvas seam is behind the feet; an uncluttered pool of light supports the stance.
    b.area("canvas_dark", [(-10, 107), (16, 99), (239, 99), (265, 107), (265, 140), (-10, 140)])
    b.area("canvas", [(-4, 110), (23, 100), (231, 100), (259, 108), (259, 137), (-4, 137)])
    b.area(
        "light",
        [
            (10, 138),
            (30, 124),
            (57, 111),
            (75, 106),
            (98, 103),
            (143, 103),
            (172, 106),
            (201, 115),
            (229, 130),
            (239, 137),
        ],
    )
    b.line("chalk", [(16, 100), (65, 100), (105, 101), (167, 101), (232, 100)])
    # Back-post shadows sit against the binding, away from the actors' feet.
    b.area("canvas_dark", [(10, 101), (17, 100), (29, 104), (26, 105), (17, 103)])
    b.area("canvas_dark", [(242, 101), (238, 100), (226, 104), (229, 105), (239, 103)])
    b.line("canvas_dark", [(51, 103), (90, 103), (109, 104)])
    b.line("canvas", [(150, 104), (178, 103), (200, 103)])
    # Stitched side panels and a few purposeful chalk/scuff marks, away from the foot targets.
    b.line("canvas_dark", [(1, 121), (16, 115), (36, 110)])
    b.line("canvas_dark", [(219, 111), (240, 118), (255, 124)])
    b.line("canvas", [(24, 135), (38, 130), (44, 129)])
    b.line("canvas", [(204, 128), (213, 130), (219, 130)])
    b.line("canvas", [(41, 134), (45, 133)])
    b.line("canvas", [(189, 133), (197, 134)])
    b.box("apron", (0, 138, 255, 143))
    b.line("chalk", [(0, 137), (255, 137)])
    b.line("apron_hi", [(0, 139), (255, 139)])
    for x in (5, 27, 55, 86, 119, 145, 174, 202, 229, 251):
        b.line("storm", [(x, 140), (x + 3, 143)])
        b.dot("steel", x, 139)


def render_arena(frame: int) -> Image.Image:
    """Return a fresh, fully opaque RGBA frame; any integer wraps on the 36-frame cycle."""
    image = _hall().copy()
    brush = Brush(image)
    _crowd(brush, frame % 36)
    _ring(brush)
    return image
