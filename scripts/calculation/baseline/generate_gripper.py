"""FreeCAD 1.1 bundled Python. Run: python.exe generate_gripper.py [--solve-only].

Angles are radians internally. Local finger coordinates are radial distance
and downward depth. CAD world Z points upward.
"""

from dataclasses import asdict, dataclass
from functools import lru_cache
from itertools import combinations
from pathlib import Path
import json
import math
import sys

import FreeCAD as App
import Part


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
V = App.Vector
DEG = math.pi / 180


@dataclass
class Parameters:
    pivot_radius: float = 61
    pivot_depth: float = 0
    finger_pitch_deg: float = 120
    palm_radius: float = 55
    proximal_length: float = 44
    distal_length: float = 40
    root_open_deg: float = -16
    elbow_open_deg: float = -24
    root_max_deg: float = 62
    elbow_max_deg: float = 78
    root_cam: float = 10
    elbow_cam: float = 7
    root_stiffness: float = 150
    elbow_stiffness: float = 280
    elbow_preload: float = 45
    tendon_limit: float = 42
    stroke_limit: float = 24
    primary_long: float = 32
    primary_short: float = 16
    secondary_arm: float = 25
    rocker_limit_deg: float = 28
    contact_margin: float = 0.13
    pad_radius: float = 3.3
    proximal_pad_radius: float = 5.1
    proximal_pad_offset: float = 8.4
    bone_radius: float = 4.0


P = Parameters()
FIXTURES = {
    "Nut": {"type": "nut", "label": "Гайка M8", "depth": 59, "offset": [0, 0],
            "across_flats": 13, "height": 6.5, "bore": 6.8},
    "Egg": {"type": "egg", "label": "Куриное яйцо", "depth": 34, "offset": [0, 0],
            "height": 58, "diameter": 43},
    "Ball": {"type": "ball", "label": "Теннисный мяч", "depth": 28, "offset": [0, 0],
             "diameter": 67},
    "Bottle": {"type": "bottle", "label": "Бутылка 0,5 л", "depth": 26, "offset": [0, 0],
               "diameter": 64, "height": 204},
    "Offset": {"type": "ball", "label": "Теннисный мяч со смещением", "depth": 35,
               "offset": [11, -6], "diameter": 67},
}
CASES = {"Open": {"label": "Полностью раскрыт"}, **FIXTURES}

PALETTE = {
    "frame": (0.29, 0.37, 0.45), "prox": (0.28, 0.49, 0.66),
    "dist": (0.39, 0.62, 0.75), "pad": (0.10, 0.22, 0.25),
    "pin": (0.62, 0.68, 0.73), "drive": (0.26, 0.32, 0.40),
    "rocker": (0.79, 0.47, 0.19), "cable": (0.82, 0.60, 0.26),
    "sheath": (0.48, 0.53, 0.56), "nut": (0.72, 0.68, 0.57),
    "spring": (0.74, 0.78, 0.80),
    "egg": (0.91, 0.77, 0.62), "ball": (0.68, 0.77, 0.34),
    "bottle": (0.42, 0.70, 0.64),
}


def bottle_profile(data):
    r, h = data["diameter"] / 2, data["height"]
    return [(0, 0), (14, 0), (15, 2), (15, 15), (13, 16),
            (13, 22), (19, 28), (r-5, 32), (r, 42), (r, h-11),
            (r-3, h-4), (r-9, h), (0, h)]


def egg_profile(data):
    h, r = data["height"]/2, data["diameter"]/2
    samples = [(math.sin(i * math.pi / 40) * (1 + .16 * math.cos(i * math.pi / 40)),
                math.cos(i * math.pi / 40)) for i in range(41)]
    scale = r / max(radius for radius, z in samples)
    return [(radius * scale if 0 < i < 40 else 0, z * h)
            for i, (radius, z) in enumerate(samples)]


def hex_profile(data):
    radius = data["across_flats"] / math.sqrt(3)
    return [(radius * math.cos(i*math.pi/3), radius * math.sin(i*math.pi/3))
            for i in range(6)]


def signed_polygon(x, y, polygon, skip_axis=False):
    inside = False
    nearest = math.inf
    for (x0, y0), (x1, y1) in zip(polygon, polygon[1:] + polygon[:1]):
        dx, dy = x1-x0, y1-y0
        if (y0 > y) != (y1 > y) and x < x0 + (y-y0)*dx/dy:
            inside = not inside
        if skip_axis and x0 == x1 == 0:
            continue
        fraction = max(0, min(1, ((x-x0)*dx+(y-y0)*dy)/(dx*dx+dy*dy)))
        nearest = min(nearest, (x-x0-fraction*dx)**2+(y-y0-fraction*dy)**2)
    return (-1 if inside else 1) * math.sqrt(nearest)


def distance_field(data):
    if "type" not in data:
        return lambda x, y, z: math.inf
    kind = data["type"]
    ox, oy = data["offset"]
    depth = data["depth"]
    if kind == "ball":
        return lambda x, y, z: math.dist((x, y, z), (ox, oy, depth))-data["diameter"]/2
    if kind == "nut":
        vertices = hex_profile(data)
        def nut(x, y, z):
            radial = max(signed_polygon(x-ox, y-oy, vertices),
                         data["bore"]/2-math.hypot(x-ox, y-oy))
            axial = abs(z-depth)-data["height"]/2
            return math.hypot(max(0, radial), max(0, axial))+min(0, max(radial, axial))
        return nut
    profile = (egg_profile if kind == "egg" else bottle_profile)(data)
    return lambda x, y, z: signed_polygon(math.hypot(x-ox, y-oy), z-depth, profile, True)


def finger_geometry(angles):
    a, b = angles
    knee = (P.pivot_radius-P.proximal_length*math.sin(a),
            P.pivot_depth+P.proximal_length*math.cos(a))
    segments = []
    for name, origin, angle, length in (
        ("Prox", (P.pivot_radius, P.pivot_depth), a, P.proximal_length),
        ("Dist", knee, a+b, P.distal_length),
    ):
        def point(s, offset=0):
            return (origin[0]-s*math.sin(angle)-offset*math.cos(angle),
                    origin[1]+s*math.cos(angle)-offset*math.sin(angle))
        segments.append((name+"Body", point(5), point(length-11 if name == "Prox" else length-2), P.bone_radius))
        pad_offset = P.proximal_pad_offset if name == "Prox" else 5.9
        pad_radius = P.proximal_pad_radius if name == "Prox" else P.pad_radius
        segments.append((name+"Pad", point(12 if name == "Prox" else 10, pad_offset),
                         point(length-10 if name == "Prox" else length, pad_offset), pad_radius))
    return knee, segments


def finger_direction(index):
    angle = index * P.finger_pitch_deg * DEG
    return math.cos(angle), math.sin(angle)


def clearances(angles, direction, sdf, spacing=2):
    knee, segments = finger_geometry(angles)
    cx, cy = direction
    result = {}
    for name, start, end, radius in segments + [("Elbow", knee, knee, 5.5)]:
        steps = max(1, math.ceil(math.dist(start, end)/spacing))
        clearance = math.inf
        for k in range(steps+1):
            fraction = k / steps
            r, z = (u+(v-u)*fraction for u, v in zip(start, end))
            clearance = min(clearance, sdf(r*cx, r*cy, z)-radius)
        result[name] = clearance
    return result


def takeup(angles):
    a, b = angles
    return P.root_cam*(a-P.root_open_deg*DEG)+P.elbow_cam*(b-P.elbow_open_deg*DEG)


def transmission(angles):
    first, second, third = map(takeup, angles)
    pair = (second+third)/2
    pitch_primary = (pair-first)/(P.primary_long+P.primary_short)
    pitch_secondary = (third-second)/(2*P.secondary_arm)
    return {
        "branch_mm": [first, second, third],
        "stroke_mm": (P.primary_short*first+P.primary_long*pair)/(P.primary_long+P.primary_short),
        "primary_deg": math.asin(max(-1, min(1, pitch_primary)))/DEG,
        "secondary_deg": math.asin(max(-1, min(1, pitch_secondary)))/DEG,
    }


def equilibrium(previous, tension, feasible):
    a0, b0 = P.root_open_deg*DEG, P.elbow_open_deg*DEG
    amax, bmax = P.root_max_deg*DEG, P.elbow_max_deg*DEG

    def energy(position):
        a, b = position[0]-a0, position[1]-b0
        return (P.root_stiffness*a*a+P.elbow_stiffness*b*b)/2+P.elbow_preload*b-tension*takeup(position)

    natural = (min(amax, a0+tension*P.root_cam/P.root_stiffness),
               max(b0, min(bmax, b0+(tension*P.elbow_cam-P.elbow_preload)/P.elbow_stiffness)))
    if math.dist(previous, natural) < 3*DEG and feasible(natural):
        return natural
    best = previous
    for step_deg in (1.25, .4, .12, .035):
        step = step_deg*DEG
        for _ in range(70):
            candidates = [(max(a0, min(amax, best[0]+da*step)),
                           max(b0, min(bmax, best[1]+db*step)))
                          for da, db in ((1, 0), (0, 1), (-1, 0), (0, -1),
                                         (1, 1), (1, -1), (-1, 1), (-1, -1))]
            value = energy(best)
            improved = next((q for q in sorted(candidates, key=energy)
                             if energy(q) < value-1e-8 and feasible(q)), best)
            if improved == best:
                break
            best = improved
    return best


def solve(data):
    angles = [(P.root_open_deg*DEG, P.elbow_open_deg*DEG)]*3
    sdf = distance_field(data)
    history = [(0, angles)]
    weight = P.primary_short/(P.primary_long+P.primary_short)
    gains = (3*weight, 1.5*(1-weight), 1.5*(1-weight))
    symmetric = (data.get("offset") == [0, 0] and abs(P.finger_pitch_deg-120) < 1e-6
                 and abs(gains[0]-gains[1]) < 1e-6)
    directions = [finger_direction(i) for i in range(1 if symmetric else 3)]
    if "type" not in data:
        return history

    def constraint(direction):
        cache = {}
        def feasible(angles):
            key = tuple(round(angle, 7) for angle in angles)
            if key not in cache:
                spacing = .7 if data.get("type") == "nut" else 2
                cache[key] = min(clearances(angles, direction, sdf, spacing).values()) >= P.contact_margin
            return cache[key]
        return feasible

    constraints = [constraint(direction) for direction in directions]
    for step in range(1, int(P.tendon_limit*2)+1):
        tension = step/2
        candidate = [equilibrium(previous, tension*gain, feasible)
                     for previous, feasible, gain in zip(angles, constraints, gains)]
        if symmetric:
            candidate *= 3
        pose = transmission(candidate)
        if (pose["stroke_mm"] > P.stroke_limit
                or max(abs(pose["primary_deg"]), abs(pose["secondary_deg"])) > P.rocker_limit_deg):
            break
        angles = candidate
        history.append((tension, angles))
    return history


def capsule(start, end, radius):
    vector = end-start
    cylinder = Part.makeCylinder(radius, vector.Length, start, vector)
    return cylinder.fuse([Part.makeSphere(radius, start), Part.makeSphere(radius, end)]).removeSplitter()


def cylinder_between(start, end, radius):
    direction = end-start
    return Part.makeCylinder(radius, direction.Length, start, direction)


def rod_path(points, radius):
    return Part.makeCompound([cylinder_between(a, b, radius)
                              for a, b in zip(points, points[1:]) if (b-a).Length > 1e-6])


def block(x, y, z, dx, dy, dz):
    return Part.makeBox(dx, dy, dz, V(x-dx/2, y-dy/2, z))


def object_shape(data):
    ox, oy = data["offset"]
    depth = data["depth"]
    kind = data["type"]
    if kind == "ball":
        return Part.makeSphere(data["diameter"]/2, V(ox, oy, -depth))
    if kind == "nut":
        bottom = -depth-data["height"]/2
        points = [V(x+ox, y+oy, bottom) for x, y in hex_profile(data)]
        prism = Part.Face(Part.makePolygon(points+[points[0]])).extrude(V(0, 0, data["height"]))
        return prism.cut(Part.makeCylinder(data["bore"]/2, data["height"]+2, V(ox, oy, bottom-1)))
    profile = (egg_profile if kind == "egg" else bottle_profile)(data)
    points = [V(ox+r, oy, -depth-z) for r, z in profile]
    return Part.Face(Part.makePolygon(points+[points[0]])).revolve(V(ox, oy, 0), V(0, 0, 1), 360)


def palm():
    return Part.makeCylinder(P.palm_radius, 10, V(0, 0, 9-P.pivot_depth))


def make_finger_reference(index, angles):
    cx, cy = finger_direction(index)

    def xyz(radial_depth, lateral=0):
        r, depth = radial_depth
        return V(cx*r-cy*lateral, cy*r+cx*lateral, -depth)

    def axial(radial_depth, width, radius):
        return cylinder_between(xyz(radial_depth, -width/2), xyz(radial_depth, width/2), radius)

    knee, segments = finger_geometry(angles)
    root = (P.pivot_radius, P.pivot_depth)
    tangent = V(-cy, cx, 0)
    parts = {}
    for name, start, end, radius in segments:
        shape = capsule(xyz(start), xyz(end), radius)
        if name == "ProxBody":
            hub = axial(root, 7.6, 5.5).cut(axial(root, 9, 2.05))
            ears = []
            for side in (-1, 1):
                lateral = side*5.8
                eye = cylinder_between(xyz(knee, lateral-1.4), xyz(knee, lateral+1.4), 4.4)
                neck = capsule(xyz(end), xyz(knee, lateral), 2.5)
                eye = eye.fuse(neck).cut(cylinder_between(
                    xyz(knee, lateral-3), xyz(knee, lateral+3), 2.05))
                # Leave the central pocket free for the distal hub.
                relief = axial(knee, 8.5, 9.5)
                eye = eye.cut(relief)
                ears.append(eye)
            shape = shape.fuse([hub, *ears]).cut(axial(knee, 16, 2.05)).cut(axial(root, 17, 2.05)).removeSplitter()
        if name == "DistBody":
            shape = shape.fuse(axial(knee, 7.6, 5.2)).cut(axial(knee, 9, 2.05)).removeSplitter()
        parts[name] = (shape, {"ProxBody":"prox", "DistBody":"dist"}.get(name, "pad"))
    parts["RootPin"] = (axial(root, 17, 2), "pin")
    parts["ElbowPin"] = (axial(knee, 15, 2), "pin")
    cheeks = []
    for side in (-1, 1):
        lateral = side*6.4
        upper = xyz((P.pivot_radius-9, P.pivot_depth-11), lateral)
        joint = xyz(root, lateral)
        cheek = capsule(upper, joint, 2.1)
        ring = cylinder_between(joint-tangent*1.5, joint+tangent*1.5, 4.2)
        hole = cylinder_between(joint-tangent*5, joint+tangent*5, 2.05)
        cheeks.append(cheek.fuse(ring).cut(hole))
    parts["RootBracket"] = (Part.makeCompound(cheeks), "frame")
    for name, position in (("Root", root), ("Elbow", knee)):
        rings = [Part.makeTorus(2.85, .31, xyz(position, 9.15+i*.66), tangent)
                 for i in range(3)]
        parts[name+"SpringSymbol"] = (Part.makeCompound(rings), "spring")
    return parts


@lru_cache(maxsize=4)
def reference_finger(parameter_key):
    return make_finger_reference(0, (-16*DEG, -24*DEG))


def finger_parts(index, angles):
    root = V(P.pivot_radius, 0, -P.pivot_depth)
    reference = (-16*DEG, -24*DEG)
    (r0, d0), _ = finger_geometry(reference)
    (r, d), _ = finger_geometry(angles)
    knee_reference, knee = V(r0, 0, -d0), V(r, 0, -d)
    a, b = angles
    parts = {}
    for name, (reference_shape, color) in reference_finger(tuple(asdict(P).values())).items():
        shape = reference_shape.copy()
        if name.startswith("Prox"):
            shape.rotate(root, V(0, 1, 0), (a-reference[0])/DEG)
        if name.startswith("Dist"):
            shape.rotate(knee_reference, V(0, 1, 0), (a+b-sum(reference))/DEG)
        if name.startswith(("Dist", "Elbow")):
            shape.translate(knee-knee_reference)
        shape.rotate(V(), V(0, 0, 1), index*P.finger_pitch_deg)
        parts[name] = (shape, color)
    return parts


def drive_parts(angles):
    t = transmission(angles)
    u, (s1, s2, s3) = t["stroke_mm"], t["branch_mm"]
    pair = (s2+s3)/2
    ap = t["primary_deg"]*DEG
    bp = t["secondary_deg"]*DEG
    z_base = 37-P.pivot_depth
    xp = P.primary_short*math.cos(ap)
    x1 = -P.primary_long*math.cos(ap)
    y2 = -P.secondary_arm*math.cos(bp)
    y3 = -y2
    left, center, right = V(x1, 0, z_base+s1), V(0, 0, z_base+u), V(xp, 0, z_base+pair)
    secondary_center = right+V(0, 0, 8)
    end2, end3 = V(xp, y2, z_base+8+s2), V(xp, y3, z_base+8+s3)
    parts = {
        "Motor": (block(-17, 0, 19-P.pivot_depth, 24, 16, 13), "drive"),
        "LinearActuator": (rod_path([V(-5, 0, 25-P.pivot_depth), V(0, 0, 25-P.pivot_depth), center], 2), "drive"),
        "PrimaryRocker": (cylinder_between(left, right, 2.1), "rocker"),
        "SecondaryRocker": (cylinder_between(end2, end3, 2.0), "rocker"),
        "SecondaryPivot": (cylinder_between(right, secondary_center, 1.45), "pin"),
        "InputPivot": (cylinder_between(center+V(0,-3,0), center+V(0,3,0), 1.5), "pin"),
    }
    for index, end in enumerate((left, end2, end3)):
        cx, cy = finger_direction(index)
        root = V(cx*P.pivot_radius, cy*P.pivot_radius, -P.pivot_depth)
        guide_x = -P.primary_long if index == 0 else P.primary_short
        guide_y = (0, -P.secondary_arm, P.secondary_arm)[index]
        guide = V(guide_x, guide_y, 26-P.pivot_depth)
        traveler = V(guide_x, guide_y, end.z)
        exit_pt = root+V(cx*3-cy*7, cy*3+cx*7, 9)
        parts[f"Shoe{index+1}"] = (Part.makeSphere(1.55, traveler), "pin")
        if (traveler-end).Length > 0.01:
            parts[f"Slot{index+1}"] = (cylinder_between(end, traveler, 1.05), "pin")
        parts[f"Tendon{index+1}"] = (cylinder_between(guide, traveler, .75), "cable")
        lanes = (((-31, 13), (35, 13), (64, 7)),
                 ((37, -25), (40, 33), (10, 46), (-21, 52)),
                 ((6, 34), (-44, 30), (-46, -31), (-26, -53)))
        level = (23, 28, 33)[index]-P.pivot_depth
        lane = [V(x, y, level) for x, y in lanes[index]]
        parts[f"Sheath{index+1}"] = (rod_path([guide, V(guide.x, guide.y, level),
            *lane, V(exit_pt.x, exit_pt.y, level), exit_pt], 1.25), "sheath")
        knee, segments = finger_geometry(angles[index])
        def inner_anchor(segment, fraction):
            _, start, end, _ = segment
            radial, depth = [p+(q-p)*fraction for p, q in zip(start, end)]
            return V(cx*radial-cy*6.35, cy*radial+cx*6.35, -depth)
        # Conditional tendon centerline. Actual wrap and retention need detailed design.
        parts[f"FingerTendon{index+1}"] = (rod_path(
            [exit_pt, inner_anchor(segments[1], 0), inner_anchor(segments[1], 1),
             inner_anchor(segments[3], 0), inner_anchor(segments[3], 1)], .49), "cable")
    return parts


def evaluated_parts(angles):
    result = {"Palm": (palm(), "frame")}
    for index, q in enumerate(angles):
        result.update({f"F{index+1}_{name}": part for name, part in finger_parts(index, q).items()})
    result.update(drive_parts(angles))
    return result


def bound_overlap(sa, sb):
    a, b = sa.BoundBox, sb.BoundBox
    return all(min(getattr(a, axis+"Max"), getattr(b, axis+"Max")) >
               max(getattr(a, axis+"Min"), getattr(b, axis+"Min"))+0.0001 for axis in "XYZ")


def audit(angles, object_cad, full=False):
    parts = evaluated_parts(angles)
    structural = {name: shape for name, (shape, color) in parts.items()
                  if not name.endswith("SpringSymbol")
                  and (name == "Palm" or name.startswith(("F1_", "F2_", "F3_")))}
    pairs = []

    def collision(name_a, shape_a, name_b, shape_b):
        if bound_overlap(shape_a, shape_b):
            volume = abs(shape_a.common(shape_b).Volume)
            if volume > .01:
                pairs.append([name_a, name_b, round(volume, 3)])

    for (name_a, sa), (name_b, sb) in combinations(structural.items(), 2):
        if name_a == "Palm" and name_b.endswith("RootBracket"):
            continue
        if name_a[:3] == name_b[:3] and any(
                {name_a[3:], name_b[3:]} == pair
                for pair in ({"ProxBody", "ProxPad"}, {"DistBody", "DistPad"})):
            continue
        collision(name_a, sa, name_b, sb)
    contacts = {}
    if object_cad:
        for name, shape in structural.items():
            collision(name, shape, "Object", object_cad)
            if name.endswith("Pad"):
                contacts[name] = round(shape.distToShape(object_cad)[0], 3)
    invalid = [name for name, shape in structural.items() if not shape.isValid()] if full else []
    return {"collisions_mm3": pairs, "pad_gap_mm": contacts, "invalid": invalid}


def result_data(data, history):
    tension, angles = history[-1]
    sdf = distance_field(data)
    result = {"fixture": data, "tension_N_virtual": tension, **transmission(angles),
              "angles_deg": [[round(q/DEG, 3) for q in finger] for finger in angles],
              "model_pad_gap_mm": [
                  {name: round(gap, 3) for name, gap in clearances(q, finger_direction(i), sdf).items()
                   if name.endswith("Pad") and math.isfinite(gap)}
                  for i, q in enumerate(angles)]}
    obj = object_shape(data) if "type" in data else None
    return result, obj


def spreadsheet(doc):
    sheet = doc.addObject("Spreadsheet::Sheet", "Parameters")
    sheet.Label = "Параметры V0.1"
    sheet.set("A1", "PARAMETER")
    sheet.set("B1", "VALUE")
    sheet.set("C1", "UNIT")
    notes = {"root_stiffness": "N mm/rad", "elbow_stiffness": "N mm/rad",
             "elbow_preload": "N mm", "tendon_limit": "N (virtual)"}
    for row, (key, value) in enumerate(asdict(P).items(), 2):
        sheet.set(f"A{row}", key)
        sheet.set(f"B{row}", str(value))
        sheet.set(f"C{row}", notes.get(key, "deg" if key.endswith("_deg") else "mm"))
    sheet.setColumnWidth("A", 190)
    sheet.setColumnWidth("B", 100)
    sheet.setColumnWidth("C", 120)
    sheet.setBackground("A1:C1", (.78, .85, .91))
    return sheet


PART_LABELS = {"Palm": "Корпус", "Motor": "Условный электропривод",
               "LinearActuator": "Тяга привода", "PrimaryRocker": "Первичное коромысло 32/16",
               "SecondaryRocker": "Вторичное коромысло 25/25", "InputPivot": "Ось входа",
               "SecondaryPivot": "Ось связи коромысел", "ProxBody": "Первое звено",
               "DistBody": "Второе звено", "ProxPad": "Проксимальная накладка",
               "DistPad": "Дистальная накладка", "RootPin": "Корневая ось",
               "ElbowPin": "Межзвенная ось", "RootBracket": "Корневой кронштейн",
               "RootSpringSymbol": "Возврат у корпуса (условно)",
               "ElbowSpringSymbol": "Межзвенный возврат (условно)"}


def make_feature(doc, group, name, label, shape, color):
    feature = doc.addObject("Part::Feature", name)
    feature.Label = label
    feature.Shape = shape
    feature.addProperty("App::PropertyColor", "DisplayColor", "View")
    feature.DisplayColor = PALETTE[color]
    if App.GuiUp:
        feature.ViewObject.ShapeColor = PALETTE[color]
        feature.ViewObject.LineColor = (.17, .21, .26)
        feature.ViewObject.DisplayMode = "Flat Lines"
    group.addObject(feature)
    return feature


def put_pose(doc, name, data, parts, fixture, result, visible):
    group = doc.addObject("App::Part", "Pose_"+name)
    group.Label = f"{name} | {data['label']}"
    for index, q in enumerate(result["angles_deg"], 1):
        for joint, value in zip(("Root", "Elbow"), q):
            key = f"{joint}{index}"
            group.addProperty("App::PropertyAngle", key, "Solved")
            setattr(group, key, value)
            group.setEditorMode(key, 1)
    group.addProperty("App::PropertyLength", "InputStroke", "Solved")
    group.InputStroke = result["stroke_mm"]
    group.setEditorMode("InputStroke", 1)
    finger_groups = []
    for index in range(1, 4):
        child = doc.addObject("App::Part", f"{name}_Finger{index}")
        child.Label = f"Палец {index}"
        group.addObject(child)
        finger_groups.append(child)
    drive = doc.addObject("App::Part", name+"_Drive")
    drive.Label = "Привод, дифференциал и тросы"
    group.addObject(drive)
    for key, (shape, color) in parts.items():
        if key.startswith(("F1_", "F2_", "F3_")):
            folder = finger_groups[int(key[1])-1]
            label = PART_LABELS.get(key[3:], key)
        elif key == "Palm":
            folder = group
            label = PART_LABELS[key]
        else:
            folder = drive
            label = PART_LABELS.get(key, key)
        make_feature(doc, folder, name+"_"+key, label, shape, color)
    if fixture:
        make_feature(doc, group, name+"_Fixture", data["label"], fixture, data["type"])
    if App.GuiUp:
        group.ViewObject.Visibility = visible
    return group


def step_compound(shapes, path):
    compound = Part.makeCompound(list(shapes))
    compound.exportStep(str(path))
    return len(compound.Solids)


def sweep(poses, fixture):
    selected = [0, len(poses)//4, len(poses)//2, 3*len(poses)//4, len(poses)-1]
    output = []
    for index in sorted(set(selected)):
        force, angles = poses[index]
        checked = audit(angles, fixture)
        output.append({"sample": index, "tension_N_virtual": force, **transmission(angles),
                       "collisions_mm3": checked["collisions_mm3"]})
    return output


def build(render=True, manual=None):
    OUT.mkdir(exist_ok=True)
    (OUT/"fixtures").mkdir(exist_ok=True)
    (OUT/"views").mkdir(exist_ok=True)
    doc = App.newDocument("AdaptiveGripperV01")
    spreadsheet(doc)
    report = {"parameters": asdict(P), "case_results": {}}
    from render_views import render_pose, render_kinematics
    for name, data in CASES.items():
        history = solve(data)
        tension, angles = history[-1]
        result, fixture = result_data(data, history)
        print("CASE", name, result["angles_deg"], flush=True)
        parts = evaluated_parts(angles)
        result.update(audit(angles, fixture, full=True))
        pad_sites = {}
        if fixture:
            for key, gap in result["pad_gap_mm"].items():
                if gap <= .35:
                    distance, points, _ = parts[key][0].distToShape(fixture)
                    first, second = points[0]
                    pad_sites[key] = [round(value, 3) for value in first]
            result["near_contacts_xyz_mm"] = pad_sites
        result["sweep_checkpoints"] = sweep(history, fixture)
        result["trace"] = [{"tension_N_virtual": f, **transmission(q),
                            "angles_deg": [[round(a/DEG, 4) for a in finger] for finger in q]}
                           for f, q in history]
        report["case_results"][name] = result
        put_pose(doc, name, data, parts, fixture, result, name == "Open")
        if name in ("Nut", "Egg", "Ball", "Bottle"):
            neutral = object_shape(dict(data, depth=0, offset=[0, 0]))
            result["step_solids_fixture"] = step_compound([neutral], OUT/"fixtures"/(name+".step"))
        if name == "Open":
            result["step_solids"] = step_compound((shape for shape, color in parts.values()), OUT/"Gripper_V01.step")
        if render:
            render_pose(OUT/"views", name, data, parts, fixture, result)
    if manual:
        angles = [tuple(value*DEG for value in q) for q in manual]
        data = {"label": "Ручные углы (проверочная поза)"}
        result, _ = result_data(data, [(0, angles)])
        put_pose(doc, "Manual", data, evaluated_parts(angles), None, result, False)
        report["manual_cad_check"] = audit(angles, None, full=True)
    doc.recompute()
    render_kinematics(OUT/"views", P)
    (OUT/"verification.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    if App.GuiUp:
        gui = __import__("FreeCADGui")
        gui.activeDocument().activeView().viewAxonometric()
        gui.activeDocument().activeView().fitAll()
    doc.saveAs(str(OUT/"Gripper_V01.FCStd"))
    return doc


if __name__ == "__main__" and "--solve-only" in sys.argv:
    for name, case in CASES.items():
        result, obj = result_data(case, solve(case))
        print(name, result["angles_deg"], result["model_pad_gap_mm"], audit(
            [[angle*DEG for angle in q] for q in result["angles_deg"]], obj), flush=True)
elif __name__ == "__main__":
    config_path = ROOT/"parameters.json"
    manual = None
    if config_path.is_file():
        config = json.loads(config_path.read_text(encoding="utf-8-sig"))
        P = Parameters(**config.get("geometry", {}))
        manual = config.get("manual_angles_deg")
        for name, overrides in config.get("fixtures", {}).items():
            FIXTURES[name].update(overrides)
        CASES.update(FIXTURES)
    build(manual=manual)
