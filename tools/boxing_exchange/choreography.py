"""The two roles share a stage and tempo. Coordinates are native pixel centers."""

from bisect import bisect_right

# Hip, chest, face, near elbow, near glove, far elbow, far glove in facing space.
POSES = {
    "guard": ((0,97),(2,72),(6,51),(-9,83),(10,63),(13,79),(21,59)),
    "bounce": ((0,99),(3,75),(7,54),(-8,84),(11,65),(14,82),(19,62)),
    "load": ((-2,101),(-3,76),(-2,55),(-12,87),(4,69),(10,82),(16,60)),
    "step": ((1,98),(4,73),(7,53),(-7,85),(10,64),(15,76),(25,60)),
    "jab": ((2,96),(8,70),(11,50),(-1,82),(15,60),(28,65),(43,61)),
    "meet_jab": ((2,96),(8,70),(11,50),(-1,82),(15,60),(25,69),(39,61)),
    "take_body": ((0,101),(1,76),(4,55),(-9,85),(7,60),(7,76),(14,55)),
    "pull": ((-2,98),(-5,73),(-7,52),(-13,84),(1,63),(7,76),(15,54)),
    "block": ((0,99),(0,75),(2,54),(-10,81),(8,58),(11,76),(20,59)),
    "cross": ((2,96),(9,69),(9,49),(23,70),(43,59),(14,82),(13,60)),
    "slip": ((-1,106),(-5,86),(-6,66),(-12,95),(2,76),(8,88),(16,70)),
    "rise": ((1,101),(4,80),(6,61),(-9,90),(4,74),(17,84),(24,72)),
    "body": ((2,104),(10,84),(11,65),(4,98),(20,82),(24,87),(38,84)),
    "body_block": ((0,101),(1,76),(4,55),(3,92),(14,80),(11,79),(18,58)),
    "coil": ((-1,103),(-4,80),(-4,61),(-14,86),(-3,73),(13,86),(14,66)),
    "hook": ((2,98),(8,72),(7,51),(17,62),(26,53),(12,84),(15,65)),
    "hook_follow": ((2,98),(9,72),(9,51),(21,64),(30,57),(13,83),(15,65)),
    "shell": ((-1,101),(-3,76),(-1,55),(-8,82),(7,62),(8,72),(16,51)),
    "low_load": ((0,105),(3,83),(7,65),(-6,93),(8,78),(17,88),(22,74)),
    "up": ((3,97),(8,71),(11,52),(14,81),(20,57),(16,81),(14,62)),
    "high_block": ((0,98),(-1,74),(2,53),(-7,83),(10,60),(10,76),(22,56)),
    "break": ((-2,100),(-4,75),(-5,55),(-12,86),(2,67),(8,81),(16,61)),
}

JOINTS = ("hip", "chest", "head", "near_elbow", "near_glove", "far_elbow", "far_glove")

# Each authored sample pairs the root x with a distinct upper-body drawing.
LEFT = [
    (0,90,"guard"),(2,90,"bounce"),(4,93,"load"),(5,95,"step"),(6,96,"meet_jab"),
    (7,98,"step"),(9,99,"guard"),(10,99,"bounce"),(12,98,"slip"),(13,99,"rise"),
    (14,98,"load"),(16,100,"take_body"),(17,99,"slip"),(19,99,"rise"),
    (20,99,"guard"),(21,99,"coil"),(22,101,"load"),(23,101,"hook"),
    (24,102,"hook_follow"),(25,101,"step"),(26,100,"bounce"),(28,99,"high_block"),
    (29,97,"pull"),(30,97,"shell"),(32,95,"break"),(34,92,"bounce"),(36,90,"guard"),
]
RIGHT = [
    (0,165,"bounce"),(2,164,"guard"),(4,162,"step"),(6,164,"block"),
    (7,160,"pull"),(9,158,"load"),(10,156,"step"),(11,155,"cross"),(12,155,"jab"),
    (13,156,"step"),(14,156,"low_load"),(15,155,"rise"),(16,154,"body"),
    (17,155,"rise"),(18,155,"guard"),(20,156,"step"),(21,155,"guard"),
    (22,155,"high_block"),(23,153,"shell"),(24,155,"pull"),
    (25,155,"slip"),(26,155,"low_load"),(27,153,"rise"),(28,151,"up"),
    (29,153,"rise"),(30,155,"guard"),(31,157,"pull"),(33,160,"break"),
    (35,164,"guard"),(36,165,"bounce"),
]

# Sole centers are placed independently of the moving torso. Each step keeps
# the opposite boot on its previous screen pixel. The final segment wraps to 0.
STEPS = {
    "left": {
        "near": [(0,104,130),(2,104,130),(4,109,126),(6,114,130),(20,114,130),
                 (22,117,128),(23,118,130),(31,118,130),(33,113,126),(35,106,128),(36,104,130)],
        "far": [(0,76,127),(7,76,127),(9,80,124),(11,84,127),(27,84,127),
                (29,80,124),(31,76,127),(36,76,127)],
    },
    "right": {
        "near": [(0,151,130),(2,151,130),(4,147,126),(6,145,130),(12,145,130),
                 (14,142,127),(16,140,130),(31,140,130),(32,144,126),(34,151,130),(36,151,130)],
        "far": [(0,179,127),(7,179,127),(9,175,124),(11,170,127),(27,170,127),
                (29,174,124),(31,179,127),(36,179,127)],
    },
}

IMPACTS = {
    6: ("left","far_glove","far_glove"),
    16: ("right","far_glove","chest"),
    23: ("left","near_glove","far_glove"),
    28: ("right","near_glove","far_glove"),
}
DURATIONS = [120,80,90,80,100,60,100,60,70,70,60,80,70,70,100,60,100,60,
             70,90,90,80,60,110,60,70,90,60,110,60,80,80,90,80,90,90]


def interpolate(keys, frame):
    idx = bisect_right([item[0] for item in keys], frame) - 1
    a, b = keys[idx], keys[idx + 1]
    fraction = (frame - a[0]) / (b[0] - a[0])
    return [round(x + (y - x) * fraction) for x, y in zip(a[1:], b[1:])]


def actor(side, frame):
    track = LEFT if side == "left" else RIGHT
    direction = 1 if side == "left" else -1
    keys = [(index, root, *(n for xy in POSES[name] for n in xy)) for index, root, name in track]
    root, *points = interpolate(keys, frame)
    result = {label: [root + direction * points[2*i], points[2*i+1] - 7] for i, label in enumerate(JOINTS)}
    hx, hy = result["hip"]
    for depth in ("far", "near"):
        x, y = interpolate(STEPS[side][depth], frame)
        result[depth + "_foot"] = [x, y]
        bend = 5 + (hy - 97) // 2 + ((130 if depth == "near" else 127) - y)
        result[depth + "_knee"] = [round(hx * .30 + x * .70) + direction * bend,
                                   round(.52 * hy + .48 * y) - 1]
    return result


def timeline():
    phases = [(0,"circle"),(4,"red_lead"),(8,"blue_reply"),(12,"red_dips"),
              (14,"blue_body"),(18,"regroup"),(21,"red_hook"),(25,"blue_rises"),(30,"reset")]
    frames = []
    for i, delay in enumerate(DURATIONS):
        f = {"index": i, "duration_ms": delay, "action": next(name for start,name in reversed(phases) if i >= start),
             "left": actor("left", i), "right": actor("right", i),
             "order": ["right","left"] if i <= 8 or 19 <= i <= 24 else ["left","right"], "contacts":[]}
        if i in IMPACTS:
            side, glove, target = IMPACTS[i]
            a, b = f[side][glove], f["right" if side == "left" else "left"][target]
            f["contacts"].append({"attacker":side,"glove":glove,"target":target,
                                  "point":[110,76] if target == "chest" else [round((a[0]+b[0])/2),round((a[1]+b[1])/2)]})
        frames.append(f)
    for i, f in enumerate(frames):
        nxt = frames[(i + 1) % len(frames)]
        f["planted_feet"] = {
            side: [joint for joint, floor in (("near_foot", 130), ("far_foot", 127))
                   if f[side][joint] == nxt[side][joint] and f[side][joint][1] == floor]
            for side in ("left", "right")
        }
        if not all(f["planted_feet"].values()):
            raise ValueError(f"Unplanned airborne interval at frame {i}")
    return frames
