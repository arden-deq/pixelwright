"""Logical-cell artwork for two boxers. Joint positions are in the common 256×144 camera."""
from math import floor, hypot

from PIL import Image, ImageDraw

INK = "#211e2e"
NAVY = ("#272b3c", "#3c4256", "#586877", "#889a98", "#c4c9ad", "#ffe6b9")
SKIN = {
    "left": ("#432937", "#683942", "#914d46", "#b76b51", "#d99062", "#f2b378"),
    "right": ("#704048", "#9d5550", "#be7560", "#df9872", "#f2bd90", "#ffdbac"),
}
TRUNKS = {
    "left": ("#634044", "#955739", "#c58347", "#efb762"),
    "right": ("#203b47", "#345861", "#4c8080", "#83a99b"),
}
HAIR = ("#523642", "#965846", "#d39461")
GLOVE_COLORS = {
    "left": ("#783044", "#b23f46", "#d95949", "#ef7955", "#ffab72"),
    "right": ("#174249", "#21665f", "#339385", "#55b69b", "#91dab1"),
}
BADGE_COLORS = {"left": "#ffdb79", "right": "#aeedc3"}
SOLE_COLOR = "#343447"
PALETTE = list(dict.fromkeys((INK, *NAVY, *SKIN["left"], *SKIN["right"], *TRUNKS["left"],
                              *TRUNKS["right"], *HAIR, *GLOVE_COLORS["left"], *GLOVE_COLORS["right"],
                              *BADGE_COLORS.values(), SOLE_COLOR)))


def snap(value):
    return floor(value + .5)


class Brush:
    """Local outlines can face the actor's opponent or follow a moving limb."""
    def __init__(self, draw, origin, across=(1, 0), down=(0, 1)):
        self.draw, self.origin = draw, origin
        self.across, self.down = across, down

    def xy(self, u, v):
        return (snap(self.origin[0] + self.across[0]*u + self.down[0]*v),
                snap(self.origin[1] + self.across[1]*u + self.down[1]*v))

    def poly(self, color, *points):
        self.draw.polygon([self.xy(*p) for p in points], fill=color)

    def line(self, color, *points, width=1):
        self.draw.line([self.xy(*p) for p in points], fill=color, width=width)

    def dot(self, color, x, y):
        self.draw.point(self.xy(x, y), fill=color)


def along(draw, a, b):
    dx, dy = b[0]-a[0], b[1]-a[1]
    length = hypot(dx, dy)
    if length < .01:
        return Brush(draw, a), 0
    ux, uy = dx/length, dy/length
    # The brighter side of each plane faces the top-left arena lamp.
    vx, vy = uy, -ux
    if vx*.45 + vy > 0:
        vx, vy = -vx, -vy
    return Brush(draw, a, (vx, vy), (ux, uy)), length


def flesh_segment(draw, a, b, radius, end, colors, far=False, soft_light=False):
    q, n = along(draw, a, b)
    if n < 1:
        return
    dark, shade, base, warm, light, rim = colors
    q.poly(dark, (-radius*.65, -2), (radius*.55, -2), (radius, n*.18), (radius+.4, n*.36),
           (end, n*.84), (end*.7, n), (-end*.65, n+1), (-end, n*.74), (-radius, n*.35))
    q.poly(shade if far else base, (-radius*.55,-1), (radius*.5,-1), (radius-.6,n*.18),
           (radius-.5,n*.38), (end-.5,n*.78), (end*.5,n), (-end*.5,n-1), (-end+.8,n*.63))
    q.poly(base if far else warm, (radius*.15,0), (radius*.62,1), (radius-1,n*.2),
           (radius-1,n*.40), (end-.8,n*.65), (0,n*.86), (radius*.09,n*.53), (-1,n*.32))
    q.poly(warm if far or soft_light else light, (radius*.35,n*.08), (radius*.70,n*.13),
           (radius-1,n*.29), (radius*.55,n*.43), (radius*.20,n*.45))
    if not far and not soft_light and n >= 12:
        q.line(rim, (radius*.53,n*.12), (radius*.71,n*.19))


def joint(draw, at, direction, size, colors, far):
    q = Brush(draw, at, (direction, 0))
    s = size
    q.poly(colors[0], (-s,-2), (-1,-s), (s-1,-2), (s,1), (2,s), (-2,s),(-s,2))
    q.poly(colors[1] if far else colors[2], (-s+1,-2), (-1,-s+1), (s-1,-1),
           (s-1,1), (1,s-1), (-2,s-1), (-s+1,1))
    q.line(colors[2] if far else colors[4], (-s+1,-1), (-1,-s+2), (1,-s+2))


def boot(draw, foot, d, side, far):
    q = Brush(draw, foot, (d, 0), (0, .82))
    kit = TRUNKS[side]
    q.poly(INK, (-7,0),(-7,-4),(-5,-7),(-6,-14),(-4,-16),(1,-16),(3,-15),(2,-8),
           (4,-5),(7,-4),(8,-2),(7,0))
    if side == "left":
        base, plane, top = (NAVY[2],NAVY[3],NAVY[4]) if far else (NAVY[3],NAVY[4],NAVY[5])
    else:
        base, plane, top = (NAVY[0],kit[1],kit[2]) if far else (NAVY[1],kit[2],kit[3])
    q.poly(base, (-6,-1),(-6,-4),(-4,-7),(-5,-14),(-3,-15),(1,-14),(1,-7),
           (4,-4),(6,-4),(7,-2),(6,-1))
    q.poly(plane, (-4,-14),(-1,-14),(0,-12),(-1,-8),(-3,-5),(-5,-4),(-4,-8))
    q.poly(plane, (0,-6),(3,-4),(5,-4),(6,-3),(5,-2),(-1,-2),(-2,-3))
    q.line(top, (-4,-14),(-2,-15),(0,-14))
    q.line(kit[0], (-4,-11),(-1,-12),(1,-12))
    q.line(top, (-3,-10),(0,-11))
    q.line(kit[0], (-3,-8),(0,-9))
    q.line(top, (-2,-7),(0,-8))
    q.line(top, (3,-4),(5,-3))
    q.line(NAVY[3] if far else NAVY[4], (-6,-1),(5,-1))
    q.line(SOLE_COLOR,(-6,0),(6,0))


def lower_leg(draw, knee, ankle, d, colors, near):
    """The shin has a flat front ridge; the calf belly tapers into the Achilles."""
    k, length = along(draw, knee, ankle)
    if length < 1:
        return
    if k.across[0]*d < 0:
        k.across = (-k.across[0], -k.across[1])
    dark, shade, base, warm, light, rim = colors
    belly = 5.3 if near else 4.5
    k.poly(dark,(-3,-1),(1,-2),(3,-1),(3.2,length*.25),(2,length*.70),
           (1.7,length),(-2,length),(-2.4,length*.82),(-belly+.8,length*.62),
           (-belly,length*.38),(-belly+.6,length*.22))
    k.poly(base if near else shade,(-3,0),(1,-1),(2,0),(2,length*.23),
           (1,length*.56),(1,length*.91),(-1,length*.93),(-1.7,length*.78),
           (-belly+1,length*.56),(-belly+1,length*.33))
    k.poly(warm if near else base,(-2,0),(1,0),(1,length*.24),(0,length*.42),
           (-1,length*.65),(-3,length*.50),(-3.4,length*.32))
    k.poly(light if near else warm,(1,length*.15),(2,length*.19),(1,length*.43),
           (0,length*.64),(0,length*.36))
    if near:
        k.line(light,(-3,length*.27),(-3,length*.38))
    # A shallow patellar edge connects the turning thigh with the calf.
    k.poly(shade,(-3,-2),(1,-3),(3,-1),(2,1),(0,2),(-2,1))
    k.poly(warm if near else base,(-2,-2),(0,-2),(2,-1),(1,0),(-1,0))
    if near:
        k.dot(rim,1,-1)


def leg(draw, pose, side, near):
    d = 1 if side == "left" else -1
    name = "near" if near else "far"
    hip = pose["hip"]
    start = (hip[0]+d*(-5 if near else 5),hip[1]+3)
    knee, foot = pose[name+"_knee"], pose[name+"_foot"]
    ankle = (foot[0]-d*2, foot[1]-9)
    colors = SKIN[side]
    flesh_segment(draw,start,knee,6.7 if near else 5.6,4.0,colors,not near)
    lower_leg(draw,knee,ankle,d,colors,near)
    boot(draw,foot,d,side,not near)


def torso(draw, pose, side, d):
    hip, chest, head = pose["hip"], pose["chest"], pose["head"]
    colors = SKIN[side]
    dark, shade, base, warm, light, rim = colors
    length = max(1, hypot(hip[0]-chest[0], hip[1]-chest[1]))
    dx, dy = (hip[0]-chest[0])/length, (hip[1]-chest[1])/length
    q = Brush(draw,chest,(dy*d,-dx*d),(dx,dy))
    q.poly(dark,(-14,1),(-12,-4),(-7,-6),(-1,-6),(5,-5),(11,-3),(14,1),(14,6),(11,11),
           (9,length*.61),(8,length*.89),(8,length+1),(-9,length+1),(-9,length*.74),
           (-11,length*.52),(-14,9),(-15,4))
    q.poly(base,(-13,1),(-11,-3),(-6,-5),(0,-5),(6,-4),(11,-2),(13,1),(13,6),(10,10),
           (7,length*.63),(7,length),(-8,length),(-8,length*.74),(-10,length*.48),(-13,8))
    # Rounded pectoral volume and serratus share broad contiguous clusters.
    q.poly(warm,(-11,0),(-6,-4),(1,-3),(4,-1),(5,4),(4,7),(1,10),(-4,11),(-8,9),(-11,5))
    q.poly(light,(-10,1),(-6,-2),(-1,-2),(2,0),(3,3),(-1,4),(-6,4),(-8,5),(-11,4))
    q.line(rim,(-9,1),(-6,-1),(-3,-1))
    q.poly(shade,(4,-1),(7,-3),(12,0),(13,3),(11,7),(8,8),(5,6))
    q.poly(warm,(6,-2),(10,-1),(12,1),(12,3),(9,4),(6,3))
    q.line(light,(7,-2),(10,-1))
    q.poly(shade,(-11,8),(-7,9),(-4,11),(1,10),(4,7),(5,8),(3,11),(-1,13),(-5,13),(-7,15),(-9,14))
    q.poly(shade,(-9,length*.54),(-6,length*.55),(-3,length*.70),(-5,length*.84),
           (-7,length*.89),(-8,length*.80))
    q.poly(warm,(-2,13),(2,12),(5,13),(6,15),(2,16),(-1,16))
    q.poly(warm,(-1,17),(3,16),(5,17),(5,19),(1,20),(-2,19))
    q.line(light,(-1,13),(2,12))
    q.line(light,(1,17),(3,17))
    q.line(shade,(6,11),(8,10),(10,8))
    q.line(shade,(5,length*.78),(3,length*.86),(3,length*.92))
    # Neck connects the skull to the clavicles even in a deep forward lean.
    neck_start=(head[0]-d*3,head[1]+5)
    neck_end=(chest[0]-d, chest[1]-1)
    flesh_segment(draw,neck_start,neck_end,5.0,5.7,colors,soft_light=True)
    q.line(shade,(-6,-2),(-2,-3),(1,-2),(3,-1))


def shorts(draw,hip,d,side):
    q = Brush(draw,hip,(d,0))
    a,b,c,e = TRUNKS[side]
    q.poly(INK,(-10,-7),(8,-7),(10,-4),(10,1),(13,7),(11,9),(5,12),(1,9),(-2,8),
           (-4,12),(-12,10),(-14,8),(-12,1))
    q.poly(a,(-10,-6),(8,-6),(9,-3),(9,1),(12,7),(6,10),(2,7),(-2,6),(-5,10),(-12,8),(-11,2))
    q.poly(b,(-9,-2),(4,-3),(7,-2),(6,2),(9,7),(6,9),(1,5),(-2,4),(-5,9),(-11,7),(-10,2))
    q.poly(c,(-9,-2),(-4,-2),(-3,0),(-6,3),(-7,7),(-10,7),(-9,2))
    q.poly(c,(2,-2),(6,-2),(6,1),(8,5),(7,6),(4,3))
    q.line(e,(-8,-1),(-9,2),(-10,6))
    q.line(a,(-3,-1),(-1,1),(0,4))
    q.line(e,(-12,8),(-7,9),(-5,9))
    q.line(e,(5,10),(10,7))
    q.poly(NAVY[1],(-10,-7),(-5,-8),(6,-8),(9,-7),(9,-3),(4,-2),(-5,-2),(-10,-3))
    q.poly(NAVY[3],(-9,-7),(-5,-7),(6,-7),(8,-6),(8,-4),(4,-3),(-5,-3),(-9,-4))
    q.line(NAVY[4],(-8,-7),(-4,-7),(6,-7))
    q.line(NAVY[2],(-6,-6),(-6,-4))
    q.line(NAVY[2],(5,-6),(5,-4))
    q.poly(a,(-3,-6),(2,-6),(3,-5),(2,-3),(-3,-3))
    mark = BADGE_COLORS[side]
    if side=="left":
        q.line(mark,(-2,-4),(0,-5),(2,-5))
        q.dot(mark,0,-3)
    else:
        q.line(mark,(-3,-5),(-2,-4),(0,-3),(2,-5))
        q.dot(mark,-3,-4)


def face(draw,pose,d,side):
    at = pose["head"]
    q=Brush(draw,at,(d,0))
    dark,shade,base,warm,light,rim=SKIN[side]
    q.poly(INK,(-9,-6),(-7,-10),(-3,-12),(3,-12),(7,-10),(8,-7),(8,-3),(10,-1),
           (10,1),(8,2),(8,5),(5,8),(2,10),(-3,9),(-6,6),(-8,2),(-10,0))
    q.poly(base,(-8,-6),(-6,-9),(-2,-11),(3,-11),(6,-9),(7,-7),(7,-3),(9,-1),
           (9,0),(7,1),(7,5),(4,7),(1,9),(-2,8),(-5,6),(-7,1),(-9,-1))
    q.poly(warm,(-3,-8),(2,-10),(5,-8),(7,-6),(6,-4),(6,-2),(8,0),(5,1),
           (6,4),(4,7),(1,8),(-2,6),(-3,2),(-2,-2))
    q.poly(light,(0,-9),(3,-9),(6,-7),(6,-5),(3,-6),(0,-5),(-2,-6))
    q.poly(light,(-1,0),(2,-1),(4,-1),(3,1),(0,3),(-2,3))
    q.line(rim,(0,0),(2,-1))
    q.poly(shade,(-2,-4),(1,-5),(5,-5),(6,-4),(4,-3),(1,-3),(-1,-2))
    q.line(INK,(1,-4),(3,-5),(5,-5))
    q.line(NAVY[4],(1,-3),(3,-3))
    q.dot(INK,4,-3)
    q.line(light,(6,-4),(6,-2),(8,0))
    q.line(dark,(6,1),(8,1))
    q.poly(shade,(-4,1),(-2,4),(1,6),(4,6),(6,5),(4,7),(1,9),(-3,7),(-5,4))
    q.line(dark,(2,4),(4,3),(7,3))
    q.line(light,(3,5),(6,4))
    q.line(warm,(-1,7),(2,8),(4,7))
    q.poly(shade,(-7,-4),(-4,-3),(-3,-1),(-5,2),(-7,1),(-8,-2))
    q.line(light,(-7,-3),(-5,-3),(-5,-2))
    q.dot(dark,-6,-1)
    if side=="left":
        # Short flat twists have a broken outer silhouette and two lit front coils.
        q.poly(INK,(-10,-3),(-11,-6),(-10,-9),(-11,-11),(-9,-13),(-7,-13),(-6,-15),
               (-3,-15),(-2,-14),(0,-16),(3,-16),(4,-14),(6,-14),(8,-12),(7,-10),
               (5,-10),(4,-8),(2,-9),(0,-8),(-2,-9),(-4,-6),(-6,-6),(-7,-3))
        q.poly(NAVY[0],(-10,-9),(-8,-12),(-4,-12),(-3,-14),(-1,-13),(1,-14),
               (4,-12),(6,-12),(6,-11),(3,-10),(0,-11),(-2,-10),(-5,-9),(-7,-6),(-9,-6))
        q.line(NAVY[1],(-8,-11),(-6,-12),(-5,-12))
        q.line(NAVY[2],(-3,-13),(-1,-14))
        q.line(HAIR[0],(1,-13),(3,-14),(4,-13))
        q.line(NAVY[2],(-8,-9),(-7,-10),(-6,-10))
        q.line(SKIN["left"][2],(1,-12),(2,-13))
        q.dot(SKIN["left"][4],6,-12)
        q.line(dark,(-7,0),(-6,3),(-4,5))
        q.line(dark,(-3,6),(-1,8),(2,9))
        q.dot(shade,0,5)
    else:
        # Swept auburn pompadour and a tight tapered undercut.
        q.poly(INK,(-9,-1),(-10,-4),(-9,-7),(-12,-10),(-9,-10),(-11,-13),(-7,-12),
               (-6,-15),(-2,-14),(2,-16),(5,-15),(8,-13),(8,-10),(6,-8),(3,-8),
               (1,-9),(-2,-7),(-5,-5),(-6,-2))
        q.poly(HAIR[0],(-9,-5),(-7,-8),(-10,-10),(-7,-10),(-9,-12),(-4,-11),
               (-4,-13),(-1,-12),(2,-14),(5,-14),(7,-12),(6,-10),(3,-9),(0,-10),(-3,-8),(-6,-5))
        q.poly(HAIR[1],(-7,-11),(-3,-11),(0,-13),(3,-14),(5,-13),(6,-12),(3,-12),(1,-11),(-2,-10))
        q.line(HAIR[2],(-2,-12),(1,-14),(3,-14))
        q.line(HAIR[2],(3,-11),(5,-12),(6,-12))
        q.line(HAIR[0],(-6,-5),(-4,-6),(-3,-7))
        q.line(light,(-4,6),(-3,7))

    # The brow and mouth follow compression and recoil, below the fixed hairline.
    ahead = d*(at[0] - pose["hip"][0])
    clearance = pose["hip"][1] - at[1]
    if clearance <= 41:
        q.line(shade,(1,-5),(3,-5),(5,-5))
        q.line(INK,(0,-5),(2,-4),(5,-4))
        q.line(NAVY[4],(1,-3),(2,-3))
        q.dot(INK,3,-3)
        q.line(dark,(2,4),(5,4),(7,3))
        q.line(NAVY[4],(4,4),(5,4))
        q.dot(shade,2,5)
    elif ahead < -3:
        q.line(warm,(1,-3),(4,-4))
        q.line(INK,(1,-6),(3,-6),(5,-5))
        q.line(NAVY[4],(1,-3),(3,-3))
        q.dot(INK,4,-3)
        q.poly(dark,(3,4),(5,3),(7,3),(6,5),(4,5))
        q.dot(rim,5,3)
        q.line(light,(4,6),(6,5))


def glove(draw, elbow, center, side, d, far):
    dx,dy=center[0]-elbow[0],center[1]-elbow[1]
    length=hypot(dx,dy)
    ux,uy=(dx/length,dy/length) if length else (d,0)
    # Maintain handedness even when a bent forearm crosses the vertical.
    vx,vy=-uy*d,ux*d
    q=Brush(draw,center,(ux,uy),(vx,vy))
    dark,shade,base,light,rim=GLOVE_COLORS[side]
    q.poly(INK,(-10,-3),(-8,-5),(-4,-5),(-2,-7),(3,-7),(6,-5),(7,-2),(7,2),(5,5),
           (2,6),(-2,6),(-4,5),(-7,5),(-9,3))
    q.poly(dark,(-9,-3),(-7,-4),(-4,-4),(-3,-6),(2,-6),(5,-5),(6,-2),(6,2),
           (4,4),(1,5),(-3,5),(-4,4),(-7,4),(-8,2))
    q.poly(shade if far else base,(-5,-2),(-3,-5),(0,-6),(3,-5),(5,-4),(6,-1),
           (5,2),(3,4),(0,4),(-3,2),(-3,0))
    q.poly(base if far else light,(-3,-3),(-1,-5),(2,-5),(4,-4),(5,-2),
           (4,-1),(1,-2),(-2,-1))
    q.line(light if far else rim,(-2,-4),(0,-5),(2,-5))
    q.poly(shade,(-4,0),(-2,0),(0,2),(1,4),(-1,5),(-3,4),(-5,2))
    q.line(base if far else light,(-4,0),(-2,1),(-1,2))
    q.poly(dark,(-9,-3),(-7,-4),(-5,-3),(-5,1),(-6,4),(-8,2))
    q.line(shade if far else light,(-8,-3),(-7,-3),(-7,2))
    q.dot(NAVY[3] if far else NAVY[4],-6,-2)
    q.dot(base,0,0)


def arm(draw,pose,side,d,near):
    chest=pose["chest"]
    shoulder=(chest[0]+d*(-6 if near else 4),chest[1]+(1 if near else -2))
    prefix="near" if near else "far"
    elbow,hand=pose[prefix+"_elbow"],pose[prefix+"_glove"]
    colors=SKIN[side]
    flesh_segment(draw,shoulder,elbow,6.5 if near else 5.2,3.9,colors,not near,soft_light=True)
    q=Brush(draw,shoulder,(d,0))
    q.poly(colors[0],(-6,0),(-4,-4),(-1,-5),(3,-4),(5,-2),(5,2),(3,5),(0,6),(-3,5),(-6,2))
    q.poly(colors[2] if near else colors[1],(-5,0),(-3,-3),(-1,-4),(3,-3),(4,-1),(4,2),(1,5),(-2,4),(-4,3))
    q.poly(colors[3] if near else colors[2],(-4,-1),(-2,-3),(1,-3),(3,-2),(2,0),(-1,2),(-4,2))
    # Carry the deltoid plane into the upper arm; the folded forearm then
    # overlaps it in guard rather than reading as a circular shoulder plate.
    muscle, span = along(draw,shoulder,elbow)
    muscle.poly(colors[2] if near else colors[1],(-3,2),(1,2),(3,4),(2,min(7,span*.6)),
                (-1,min(9,span*.7)),(-2,6))
    if near:
        q.line(colors[4],(-3,-2),(-1,-3),(1,-3))
    joint(draw,elbow,d,3,colors,not near)
    flesh_segment(draw,elbow,hand,4.6 if near else 4.0,2.9,colors,not near)
    glove(draw,elbow,hand,side,d,not near)


def render_fighter(side: str, pose: dict) -> Image.Image:
    """Draw one boxer at the supplied screen-space joints on a transparent canvas."""
    if side not in SKIN:
        raise ValueError("side must be left or right")
    d=1 if side=="left" else -1
    image=Image.new("RGBA",(256,144))
    draw=ImageDraw.Draw(image)
    leg(draw,pose,side,False)
    arm(draw,pose,side,d,False)
    leg(draw,pose,side,True)
    torso(draw,pose,side,d)
    shorts(draw,pose["hip"],d,side)
    face(draw,pose,d,side)
    arm(draw,pose,side,d,True)
    return image
