"""Character likeness. Measure each identity and appearance, including nonhuman cast."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import grouped
import character_action as action
import incremental as inc

BASE = "whole_likeness face_proportions eyes brows nose jaw_chin hair silhouette body_proportions color markings clothing accessories style expression".split()
ANIMAL = "whole_likeness face_proportions eyes muzzle jaw_chin fur ears silhouette body_proportions color coat_pattern markings accessories style expression tail gait".split()
OPTIONAL = {"clothing", "accessories", "hair", "brows", "markings", "fur", "horns", "tail", "coat_pattern", "ears"}
BIRD = ("whole_likeness face_proportions eyes beak plumage left_wing right_wing tail silhouette "
        "body_proportions color markings accessories style expression gait flight").split()
KINDS = {"bird", "human", "humanoid", "deity", "animal", "cattle", "creature"}


EYE_STATIC = ("whole_likeness eyes brows silhouette color markings style expression "
              "inner_corner upper_lid lower_lid lashes iris pupil skin_detail reflection").split()
EYE_MOTION = ("temporal_identity", "gaze", "lid_motion", "brow_motion", "reflection_motion")


def eye_axes(char, moving):
    """A single anonymous insert is its own design, never a partial pass for a cast member."""
    span = char.get("insert_frames")
    omitted = char.get("omissions", {})
    required = set(BASE) - set(EYE_STATIC)
    if (char.get("kind") != "human" or char.get("role") != "anonymous-insert"
            or not inc.text(char.get("design_basis")) or not inc.text(char.get("insert_shot"))
            or not isinstance(char.get("design_sources"), dict) or not char["design_sources"]
            or not isinstance(span, list) or len(span) != 2
            or any(type(x) is not int for x in span) or not 0 <= span[0] < span[1]
            or set(omitted) != required or not all(map(inc.text, omitted.values()))
            or char.get("silhouette_only") or char.get("body_references")):
        raise ValueError("Require a source-bound anonymous eye insert with one shot, interval and reasons")
    extra = char.get("features", [])
    if (not isinstance(extra, list) or not all(map(inc.text, extra)) or len(extra) != len(set(extra))
            or set(extra).intersection([*BASE, *EYE_STATIC, *EYE_MOTION, "head_connection"])):
        raise ValueError("Invalid eye insert feature")
    return [*EYE_STATIC, *extra] + (list(EYE_MOTION) if moving else [])


def check_insert_instances(name, char, rows):
    # No authorization can spill into a wider shot or another character.
    a, b = char["insert_frames"]
    windows = {s: [] for s in ("blocking", "shot", "delivery")}
    for row in rows:
        stage = row["stage"]
        if (row.get("framing") != "eye-insert" or row.get("defer")
                or row.get("reference") not in char["references"]):
            raise ValueError(f"{name}: require a matched eye insert without deferrals")
        if stage in ("asset", "rig") and row["shot"] == "isolated":
            continue
        span = row.get("frame_range")
        if (stage not in windows or row["shot"] != char["insert_shot"]
                or not isinstance(span, list) or len(span) != 2
                or any(type(x) is not int for x in span)
                or not a <= span[0] < span[1] <= b or not inc.text(row.get("window"))):
            raise ValueError(f"{name}: outside the eye insert scope")
        windows[stage].append(span)
    for stage, spans in windows.items():
        end = a
        for first, last in sorted(spans):
            if first != end:
                raise ValueError(f"{name}: gap or overlap in {stage} eye insert")
            end = last
        if end != b:
            raise ValueError(f"{name}: incomplete {stage} eye insert")


def criteria(character, moving):
    if character.get("framing") == "eye-insert":
        return eye_axes(character, moving)
    kind = character["kind"]
    if kind not in KINDS:
        raise ValueError("Declare the species or design type")
    names = list(ANIMAL if kind in ("animal", "cattle", "creature") else BASE)
    if kind == "bird":
        names = list(BIRD)
        if not moving:
            names.remove("flight")
    if kind == "cattle":
        names.extend(("horns", "snout"))
    if moving:
        names.append("temporal_identity")
    elif "gait" in names:
        names.remove("gait")
    names.extend(character.get("features", []))
    omissions = character.get("omissions", {})
    # A deliberately simplified flight silhouette still needs independent
    # wing, outline and motion checks. Poor visibility alone is not an exclusion.
    allowed = OPTIONAL.intersection(names)
    # A standalone face motif has no torso by design. A cropped photograph
    # or a partially occluded actor can never claim this exemption.
    if character.get("framing") == "standalone-face":
        if (kind != "humanoid" or character.get("role") != "abstract"
                or not inc.text(character.get("design_basis")) or not character.get("design_sources")
                or not {"body_proportions", "clothing"} <= set(omissions)):
            raise ValueError("Require a source-bound abstract face design and explicit body omissions")
        allowed.add("body_proportions")
    if kind in ("human", "humanoid") and character.get("silhouette_only") is True:
        # This exemption concerns a designed faceless background symbol, never
        # a principal photographed from behind or hidden in a particular shot.
        if (character.get("role") != "background" or character.get("framing") != "full-body"
                or not inc.text(character.get("design_basis")) or not character.get("design_sources")
                or character.get("locomotion") not in ("walking", "undifferentiated")):
            raise ValueError("Require a source-bound background silhouette and locomotion type")
        allowed.update({"face_proportions", "eyes", "nose", "jaw_chin", "expression"})
        names.extend(["head_contour", "head_attachment"])
        if moving:
            names.append("gait" if character["locomotion"] == "walking" else "body_motion")
    if kind == "bird":
        # Validate motion-only reasons without adding motion to a still.
        allowed.update({"plumage", "gait", "flight"})
        if character.get("silhouette_only") is True and inc.text(character.get("design_basis")):
            allowed.update({"face_proportions", "eyes", "beak", "expression"})
    if ("head_connection" in names or len(names) != len(set(names)) or not set(omissions) <= allowed
            or (kind == "bird" and {"gait", "flight"} <= set(omissions))
            or not all(map(inc.text, omissions.values()))):
        raise ValueError("Only reasoned species or design exclusions are permitted")
    return [name for name in names if name not in omissions]


def sheet(character):
    # Scope approval to the design, views, expressions and tolerances. Approval
    # is an explicit human record, never inferred from a generated picture.
    return inc.digest({k: v for k, v in character.items() if k not in ("approval", "reference_root")})


def side(points, uncertainty):
    """Return the screen side of a feature relative to an ordered top-to-bottom axis."""
    if (type(uncertainty) not in (int, float) or not math.isfinite(uncertainty) or uncertainty <= 0
            or len(points) != 3 or any(len(p) != 2 for p in points)
            or any(type(x) not in (float, int) or not math.isfinite(x) for p in points for x in p)):
        raise ValueError("Require three finite points and positive coordinate uncertainty")
    # Signed area is affine in each coordinate independently. Its extrema
    # over the entire uncertainty box occur at one of these 64 corners.
    from itertools import product
    coords = [x for p in points for x in p]
    if points[1][1] - points[0][1] <= 2 * uncertainty:
        raise ValueError("Ambiguous or reversed centerline")
    bounds = []
    for signs in product((-1, 1), repeat=6):
        x, y, u, v, a, b = [n + sign * uncertainty for n, sign in zip(coords, signs)]
        bounds.append((a - x) * (v - y) - (b - y) * (u - x))
    if not all(map(math.isfinite, bounds)) or min(bounds) <= 0 <= max(bounds):
        raise ValueError("Feature side uncertain at this resolution")
    return 1 if min(bounds) > 0 else -1


def calibrated_measure(calibration, reference, sample):
    """A side match checks orientation only. Position and likeness remain independent."""
    if calibration["method"] != "side":
        return measure(calibration["method"], reference, sample)
    a = side(reference, calibration["uncertainty"])
    b = side(sample, calibration["uncertainty"])
    return a, b, int(a != b)


def measure(method, ref, sample):
    """Comparable annotated points use [distance, normalizer] landmark pairs."""
    if method == "ratio":
        def ratio(points):
            a, b, c, d = points
            if any(len(p) != 2 for p in points) or math.dist(c, d) <= 0:
                raise ValueError("Invalid anchors")
            return math.dist(a, b) / math.dist(c, d)
        a, b = ratio(ref), ratio(sample)
        return a, b, abs(a-b)
    if method == "contour":
        if len(ref) != len(sample) or len(ref) < 4 or any(len(p) != 2 for p in ref+sample):
            raise ValueError("Use matching ordered normalized contour points")
        return ref, sample, max(math.dist(a, b) for a, b in zip(ref, sample))
    if method == "rgb":
        if len(ref) != 3 or len(sample) != 3 or any(not 0 <= v <= 255 for v in ref+sample):
            raise ValueError("Use matched patches in the same RGB space")
        return ref, sample, math.dist(ref, sample)
    raise ValueError("Unsupported measurement")


def attachment(path, registration):
    """Test a local silhouette connection. Never infer anatomy from connectivity."""
    from PIL import Image, ImageDraw, ImageFilter
    size, box, points = (registration[k] for k in ("size", "box", "anchors"))
    if (len(size) != 2 or len(box) != 4 or len(points) != 2 or any(len(p) != 2 for p in points)
            or any(type(x) is not int for x in [*size, *box, *points[0], *points[1]])):
        raise ValueError("Register two pixel anchors and an isolated joint region")
    x, y, right, bottom = box
    if not (0 <= x < right <= size[0] and 0 <= y < bottom <= size[1]
            and all(x+1 <= u < right-1 and y+1 <= v < bottom-1 for u,v in points)
            and math.dist(*points) >= 4):
        raise ValueError("Attachment anchors outside the registered joint or too close")
    with Image.open(path) as image:
        if (list(image.size) != size or image.mode != "RGBA" or image.format != "PNG"
                or getattr(image, "n_frames", 1) != 1):
            raise ValueError("Require one matched transparent PNG at registered scale")
        mask = image.getchannel("A").crop(box).point(lambda a: 255 if a >= 128 else 0)
    anchors = [(u-x,v-y) for u,v in points]
    inner = mask.filter(ImageFilter.MinFilter(3))
    if mask.getextrema() != (0,255) or not all(inner.getpixel(p) for p in anchors):
        raise ValueError("Missing background or ambiguous attachment anchors")

    def joined(layer):
        # Four-neighbour fill rejects an accidental diagonal corner touch.
        ImageDraw.floodfill(layer, anchors[0], 128)
        return layer.getpixel(anchors[1]) == 128

    connected, robust = joined(mask), joined(inner)
    score = 5 if robust else 4 if connected else 1
    return dict(connected=connected, survives_erosion=robust, score=score,
                registration=registration, threshold=128, kernel=3,
                observation=("Continuous after one pixel erosion" if robust else
                             "Connection lost after one pixel erosion" if connected else
                             "Separated foreground components at the joint"))


def grade(delta, tolerance):
    if (not math.isfinite(delta) or type(tolerance) not in (int, float)
            or not math.isfinite(tolerance) or tolerance <= 0 or delta < 0):
        raise ValueError("Require a finite error and a positive calibrated tolerance")
    # Half the permitted deviation earns full marks. The tolerance is the 4.5 boundary.
    return next((value for step, value in ((.5, 5), (1, 4.5), (1.5, 4), (2, 3), (3, 2))
                 if delta <= step * tolerance), 1)


def inventory(spec, required_parts=()):
    cast = spec["characters"]
    if not cast or spec.get("complete") is not True:
        raise ValueError("Inventory every identity including unnamed and background characters")
    seen, parts = set(), set()
    for name, char in cast.items():
        if not all(inc.text(char.get(k)) for k in ("version", "role", "design")):
            raise ValueError(f"{name}: name the role, version and design")
        if not char.get("views") or not char.get("expressions"):
            raise ValueError(f"{name}: require reference views and expressions")
        criteria(char, True)
        members = set(char.get("parts", []))
        if members & parts:
            raise ValueError("A part cannot belong to two identities")
        parts.update(members)
    if not set(required_parts) <= parts:
        raise ValueError("Missing cast association for inventoried characters")
    for row in spec["instances"]:
        if (not inc.text(row.get("id")) or "/" in row["id"] or row["id"] in seen
                or row["character"] not in cast):
            raise ValueError("Duplicate or unassigned identity instance")
        seen.add(row["id"])
        if not all(inc.text(row.get(k)) for k in ("id", "shot", "pose", "view", "expression",
                                                   "lighting", "location", "representation")):
            raise ValueError("Declare the shot, pose, matched conditions and location")
        # Only unfinished surface details can wait for a refined view. Never
        # defer the face, body geometry, silhouette or whole-design comparison.
        deferred = row.get("defer", {})
        if deferred and (row["stage"] != "asset" or not set(deferred) <=
                         {"color", "clothing", "accessories", "markings", "coat_pattern"}
                         or not all(map(inc.text, deferred.values()))):
            raise ValueError("Only reasoned blockout detail deferrals are permitted")
        if row["stage"] != "asset":
            action.checks(row, cast[row["character"]], criteria(cast[row["character"]],
                          row["stage"] in ("blocking", "shot", "delivery")))
        if row["stage"] not in ("asset", "rig", "blocking", "shot", "image", "delivery"):
            raise ValueError("Unknown identity stage")
    for name, char in cast.items():
        if char.get("framing") == "eye-insert":
            occurrences = [(key, item) for key, item in spec.get("visibility", {}).get("occurrences", {}).items()
                           if item["character"] == name]
            rows = [r for r in spec["instances"] if r["character"] == name]
            if (len(occurrences) != 1 or occurrences[0][1]["shot"] != char["insert_shot"]
                    or occurrences[0][1]["interval"] != char["insert_frames"]
                    or any(r.get("visibility_id") != occurrences[0][0] for r in rows
                           if r["stage"] in ("blocking", "shot", "delivery"))):
                raise ValueError(f"{name}: require exactly one matching eye occurrence")
            check_insert_instances(name, char, rows)
    if not seen:
        raise ValueError("Missing character instances")


def reference_file(root, row, file):
    """Resolve a study-local source without allowing either boundary to escape."""
    folder = Path(row.get("reference_root", "."))
    base = (root / folder).resolve()
    path = (base / file).resolve()
    if (folder.is_absolute() or Path(file).is_absolute() or not base.is_relative_to(root)
            or not path.is_relative_to(base)):
        raise ValueError("Reference path escapes study or draft")
    return path


# Static body evidence can be shared by several portraits at the same angle.
# All acted instances still get independent judgments on their own pixels.
BODY = {"silhouette", "body_proportions", "clothing"}
ASSEMBLED = {"whole_likeness", "style", "accessories", "markings", "color"}


def body_gaps(char):
    framing = char.get("framing")
    if framing not in ("portrait", "full-body", "standalone-face", "eye-insert"):
        raise ValueError("Declare sheet framing as portrait, full-body, standalone-face or eye-insert")
    bodies = char.get("body_references", {})
    if framing != "portrait":
        if bodies or any("body_reference" in r for r in char["references"].values()):
            raise ValueError("Use portrait framing for separate body references")
        return {}
    if not isinstance(bodies, dict) or set(bodies) & set(char["references"]):
        raise ValueError("Use distinct body and portrait panel IDs")
    gaps = {}
    for key, ref in char["references"].items():
        anchor = ref.get("body_reference")
        body = bodies.get(anchor)
        if not body:
            gaps[key] = "missing full-body panel"
        elif any(body.get(k) != ref[k] for k in ("view", "lighting")):
            gaps[key] = "body view or lighting mismatch"
    for key, body in bodies.items():
        if (not inc.text(key) or body.get("framing") != "full-body"
                or not all(inc.text(body.get(k)) for k in ("pose", "panel", "view", "lighting"))):
            raise ValueError("Name the full-body pose, panel, view and lighting")
        if body["view"] not in char["views"]:
            raise ValueError("Undeclared body view")
    return gaps


def design_checks(char):
    axes = criteria(char, False)
    split = char.get("framing") == "portrait"
    for key in char["references"]:
        for axis in axes:
            if not split or axis not in BODY:
                yield key, axis
    for key in char.get("body_references", {}):
        for axis in axes:
            if axis in BODY:
                yield key, axis


def anchor_for(char, ref, axis, instance):
    if char.get("framing") == "portrait" and axis in BODY:
        return char.get("body_references", {}).get(instance.get("body_reference", ref.get("body_reference")), {})
    return ref


def validate_design(root, name, row, *, attachment_cache=None, measurements=None):
    """Verify the pinned drawing inputs and panels even before a human decision."""
    if measurements is None:
        measurements = []
    if attachment_cache is None:
        attachment_cache = {}
    if not row.get("views") or not row.get("expressions") or not row.get("references"):
        raise ValueError(f"{name}: missing reference views or expressions")
    for key in ("guide", "brief"):
        if key in row or key + "_sha256" in row:
            path = reference_file(root, row, row[key])
            if inc.fingerprint(path) != row.get(key + "_sha256"):
                raise ValueError(f"{name}: {key} changed")
    # A raster export can outlive an edit to the SVG, rig or linked base plate.
    # Keep the source dependencies local to this character's design revision.
    for source, digest in row.get("design_sources", {}).items():
        path = reference_file(root, row, source)
        if inc.fingerprint(path) != digest:
            raise ValueError(f"{name}: stale design source {source}")

    if row.get("framing") == "eye-insert":
        # The actual storyboard crop, including its side and bounds, is signed.
        eye_axes(row, True)
        for ref in row["references"].values():
            if (not ref.get("panel_box") or ref.get("panel") != row["insert_shot"]
                    or row["design_sources"].get(ref["path"]) != ref["sha256"]):
                raise ValueError("Bind each eye panel to its source and shot")
        for axis in [*EYE_STATIC, *EYE_MOTION]:
            cal = row.get("calibration", {}).get(axis, {})
            if (cal.get("method") != "visual" or not inc.text(cal.get("basis"))
                    or (axis == "whole_likeness" and cal.get("route") != "human")):
                raise ValueError(f"Require independent eye review for {axis}")
    gaps = body_gaps(row)
    cells, inspected, boxes = set(), {}, set()
    for ref in [*row["references"].values(), *row.get("body_references", {}).values()]:
        # A sheet can contain many panels. Never silently reuse the same
        # panel as a second view or an expression change.
        cell = (ref["sha256"], ref.get("panel", "whole"))
        if (cell in cells or not inc.text(cell[1]) or not inc.text(ref.get("lighting"))
                or any(d == cell[0] and "whole" in (label, cell[1]) for d, label in cells)):
            raise ValueError(f"{name}: identify a distinct panel and lighting for each reference")
        cells.add(cell)
        from PIL import Image
        file = reference_file(root, row, ref["path"])
        # Multiple panels can occupy one contact sheet. Inspect its bytes once.
        revision = (file, ref["sha256"])
        if revision not in inspected:
            if inc.fingerprint(file) != ref["sha256"]:
                raise ValueError(f"{name}: reference bytes changed")
            with Image.open(file) as image:
                inspected[revision] = image.size
                image.verify()
        if "panel_box" in ref:
            box = ref["panel_box"]
            w, h = inspected[revision]
            if (not isinstance(box, list) or len(box) != 4 or not all(type(v) is int for v in box)
                    or not (0 <= box[0] < box[2] <= w and 0 <= box[1] < box[3] <= h)
                    or cell[1] == "whole" or (ref["sha256"], tuple(box)) in boxes):
                raise ValueError(f"{name}: invalid or duplicated panel bounds")
            boxes.add((ref["sha256"], tuple(box)))
    expected = {(view, exp) for view in row["views"] for exp in row["expressions"]}
    if not expected <= {(r["view"], r["expression"]) for r in row["references"].values()}:
        raise ValueError(f"{name}: missing matched expression view")
    for axis in criteria(row, False):
        calibration = row.get("calibration", {}).get(axis, {})
        if not inc.text(calibration.get("basis")) or calibration.get("method") not in (
                "ratio", "contour", "rgb", "visual", "side"):
            raise ValueError(f"{name}: missing calibration for {axis}")
        if axis == "head_attachment" and row.get("silhouette_only") is True:
            if calibration["method"] != "visual":
                raise ValueError("Keep the independent visual attachment review")
            for key, ref in row["references"].items():
                file = reference_file(root, row, ref["path"])
                # Scope measurement reuse to this one verified roster. Every
                # file and registration must still match the current inputs.
                token = inc.digest([ref["sha256"], ref["attachment"]])
                reused = token in attachment_cache
                if not reused:
                    attachment_cache[token] = attachment(file, ref["attachment"])
                measurements.append(dict(panel=key, criterion="head_connection", token=token,
                                         reused=reused, result=attachment_cache[token]))
                if attachment_cache[token]["score"] < inc.FLOOR:
                    raise ValueError(f"{name}/{key}: disconnected or fragile head attachment")
        if calibration["method"] == "side":
            # Lock the intended side for each named view before any asset can
            # inherit a design. Never replace a whole anatomy axis with this test.
            if (axis not in row.get("features", []) or calibration.get("tolerance") != 0.5
                    or set(calibration.get("sides", {})) != set(row["references"])):
                raise ValueError(f"{name}/{axis}: require a separate calibrated side feature")
            for key, ref in row["references"].items():
                expected_side = calibration["sides"][key]
                points = ref["landmarks"][axis]
                observed = side(points, calibration["uncertainty"])
                if type(expected_side) is not int or expected_side not in (-1, 1):
                    raise ValueError(f"{name}/{key}/{axis}: invalid expected side")
                measurements.append(dict(panel=key, criterion=axis, reused=False,
                    token=inc.digest([ref["sha256"], points, calibration, expected_side]),
                    result=dict(expected=expected_side, observed=observed, landmarks=points,
                                uncertainty=calibration["uncertainty"],
                                score=grade(int(observed != expected_side), calibration["tolerance"]))))
                if observed != expected_side:
                    raise ValueError(f"{name}/{key}/{axis}: wrong reference side")
        if calibration["method"] != "visual":
            # Reject invalid calibration even before a first asset exists.
            grade(0, calibration.get("tolerance"))
    if gaps:
        raise ValueError(f"{name}: incomplete matched body evidence for {', '.join(gaps)}")


def drawing_revision(name, char, implementation):
    """Only an identical anonymous background drawing can share static observations."""
    shared = char.get("role") == "background" and char.get("silhouette_only") is True
    design = {k: v for k, v in char.items() if k != "approval" and not (shared and k == "parts")}
    return inc.digest(["sheet-inspection-v1", implementation, None if shared else name, design])


def inspection_queue(roster, identities):
    """Map all I02 decisions to exact drawings. Do not deduplicate actors in production."""
    implementation = inc.version()
    drawings, decisions, missing = {}, {}, {}
    total = 0
    for name, char in roster.items():
        state = identities[name]
        if not state["design_verified"]:
            missing[name] = state["reason"]
            continue
        revision = drawing_revision(name, char, implementation)
        decisions[name] = dict(sheet=sheet(char), revision=revision, approved=state["approved"])
        if revision not in drawings:
            panels = {}
            for key, axis in design_checks(char):
                ref = char["references"].get(key) or char["body_references"][key]
                if key not in panels:
                    panels[key] = dict(reference=ref, criteria={})
                panels[key]["criteria"][axis] = action.basis(axis, char["calibration"][axis]["basis"])
            drawings[revision] = dict(design=char["design"], identities=[], panels=panels,
                                      reference_root=char.get("reference_root", "."),
                                      guide=char.get("guide"), guide_sha256=char.get("guide_sha256"),
                                      sources=char.get("design_sources", {}))
        if state.get("findings"):
            drawings[revision]["findings"] = state["findings"]
        drawings[revision]["identities"].append(name)
        if state["approved"] and state.get("shared_inspection"):
            drawings[revision].setdefault("verified_links", {})[name] = state["shared_inspection"]
        total += sum(len(panel["criteria"]) for panel in drawings[revision]["panels"].values())
    count = sum(len(panel["criteria"]) for d in drawings.values() for panel in d["panels"].values())
    measured = [obs for item in identities.values() for obs in item.get("measurements", [])]
    return dict(implementation=implementation, mapped=total, distinct=count, duplicate_mappings=total-count,
                deterministic=sum(not m["reused"] for m in measured), reused=sum(m["reused"] for m in measured),
                ai_calls=0,
                decisions=decisions, drawings=drawings, missing=missing)


def shared_ratings(root, name, char, decision, implementation, cache):
    """Read one reviewed drawing without transferring a decision to its other wearers."""
    link = decision["inspection"]
    if ("ratings" in decision or decision.get("identity") != name
            or char.get("role") != "background" or char.get("silhouette_only") is not True):
        raise ValueError(f"{name}: require an individual decision for a background silhouette")
    path = reference_file(root, char, link["path"])
    revision = drawing_revision(name, char, implementation)
    token = (path, link["sha256"], revision)
    if token not in cache:
        if inc.fingerprint(path) != link["sha256"]:
            raise ValueError(f"{name}: stale drawing inspection")
        record = inc.parse(path.read_bytes())
        if (record.get("actor") != "human" or not inc.text(record.get("reviewer"))
                or record.get("revision") != revision):
            raise ValueError(f"{name}: wrong reviewer, drawing or evaluation revision")
        ratings = record["ratings"]
        validate_ratings(name, char, ratings)
        cache[token] = ratings
    return cache[token]


def screen_basis(char):
    """Bind a screen to the design without a circular hash of the report itself."""
    return sheet({key: value for key, value in char.items() if key != "design_screen"})


def design_screen(root, name, char, implementation):
    """A recorded negative finding can veto a drawing, never authorize it."""
    if "design_screen" not in char:
        return {}
    link = char["design_screen"]
    path = reference_file(root, char, link["path"])
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != link["sha256"]:
        raise ValueError(f"{name}: changed design screen")
    report = inc.parse(raw)
    if (report["identity"] != name or report["basis"] != screen_basis(char)
            or report["implementation"] != implementation or not inc.text(report["evaluator"])
            or not isinstance(report["inputs"], dict) or not report["inputs"]):
        raise ValueError(f"{name}: stale or unbound design screen")
    for file, fingerprint in report["inputs"].items():
        if inc.fingerprint(reference_file(root, char, file)) != fingerprint:
            raise ValueError(f"{name}: changed screen evidence {file}")
    required = {(p, a) for p, a in design_checks(char) if a in FOUNDATION}
    findings, notes = {}, set()
    for item in report["results"]:
        panel, axis = item["panel"], item["axis"]
        row = char["references"].get(panel) or char.get("body_references", {}).get(panel)
        note = item["observation"]
        if ((panel, axis) not in required or item["location"] != row.get("panel", panel)
                or not inc.text(note) or len(note.strip()) < 12
                or " ".join(note.casefold().split()) in notes):
            raise ValueError(f"{name}: duplicate or unsupported design screen judgment")
        required.remove((panel, axis))
        notes.add(" ".join(note.casefold().split()))
        score = item["score"]
        if score is None and item["defect"] is None:
            state = "unresolved"
        elif type(score) in (float, int) and 0 <= score <= 5 and type(item["defect"]) is bool:
            state = "failed" if score < 4.5 or item["defect"] else "aligned"
        else:
            raise ValueError(f"{name}: invalid design screen score")
        if state != "aligned":
            if not inc.text(item["correction"]):
                raise ValueError(f"{name}: missing next action for {panel}/{axis}")
            findings.setdefault(panel, {})[axis] = dict(item, state=state)
    if required:
        raise ValueError(f"{name}: incomplete design screen")
    return findings


def validate_receipt(root, name, row, *, implementation=None, inspections=None, result=None):
    findings = design_screen(root, name, row, implementation or inc.version())
    if result is not None:
        result["design_verified"] = True
    if findings:
        if result is not None:
            result["findings"] = findings
        raise ValueError(f"{name}: resolve the design screen before approval")
    approval = row.get("approval", {})
    if not approval.get("record"):
        raise ValueError(f"{name}: missing explicit human sheet decision")
    file = reference_file(root, row, approval["record"])
    if (approval.get("decision") != "approved" or not inc.text(approval.get("reviewer"))
            or approval.get("sheet") != sheet(row) or inc.fingerprint(file) != approval.get("sha256")):
        raise ValueError(f"{name}: missing or stale human sheet approval")
    decision = inc.parse(file.read_bytes())
    if (decision.get("actor") != "human" or decision.get("decision") != "approved"
            or decision.get("reviewer") != approval.get("reviewer")
            or decision.get("sheet") != sheet(row) or not inc.text(decision.get("note"))):
        raise ValueError(f"{name}: missing explicit human sheet decision")
    if "inspection" in decision:
        shared_ratings(root, name, row, decision, implementation or inc.version(),
                       {} if inspections is None else inspections)
        return decision["inspection"]
    # The sheet digest survives a verified folder handoff. It does not bind
    # a roster key or validator build, so pin both in inline decisions too.
    if decision.get("identity") != name or decision.get("implementation") != (implementation or inc.version()):
        raise ValueError(f"{name}: unbound identity or stale inspection implementation")
    validate_ratings(name, row, decision.get("ratings", {}))


def rating_states(criteria, ratings):
    """Evaluate each panel independently, including both sides of a copied observation."""
    notes, states = {}, {}
    for axis in criteria:
        row = ratings.get(axis)
        states[axis] = "open"
        if not isinstance(row, dict) or not inc.text(row.get("observation")):
            continue
        key = " ".join(row["observation"].casefold().split())
        if key in notes:
            states[axis] = states[notes[key]] = "duplicate"
            continue
        notes[key] = axis
        score = row.get("score")
        if (type(score) in (int, float) and 0 <= score <= 5 and inc.text(row.get("location"))
                and type(row.get("defect")) is bool):
            states[axis] = "verified" if score >= 4.5 and not row["defect"] else "failed"
    return states


def design_work(queue, pending):
    """Put only actionable comparisons into bounded, single-panel review groups."""
    packets, held, blocked = [], {}, {}
    eligible = 0
    for revision, panels in pending.items():
        drawing = queue["drawings"][revision]
        # Complete the assembled design across its matched views before
        # inspecting fine details. Another drawing can progress independently.
        first = {p: [axis for axis in rows if axis in FOUNDATION] for p, rows in panels.items()}
        first = {p: keys for p, keys in first.items() if keys}
        if first:
            blocked[revision] = first
        for panel, rows in panels.items():
            item = drawing["panels"][panel]
            groups = {}
            for axis, status in rows.items():
                if first and axis not in FOUNDATION:
                    held.setdefault(revision, {}).setdefault(panel, []).append(axis)
                    continue
                # An assembled inspection needs both the portrait and matching
                # body. Do not send a portrait-only feature to the body panel.
                body = item["reference"].get("body_reference") if axis in ASSEMBLED else None
                route = {"failed": "correct", "unresolved": "collect"}.get(status, "inspect")
                groups.setdefault((body, route), []).append(axis)
            for (body, route), axes in groups.items():
                evidence = [panel, body] if body else [panel]
                for start in range(0, len(axes), 8):
                    checks = axes[start:start+8]
                    eligible += len(checks)
                    packets.append(dict(revision=revision, panel=panel, evidence=evidence,
                                        phase="foundation" if first else "detail", route=route,
                                        checks={k: rows[k] for k in checks}))
                    actions = drawing.get("findings", {}).get(panel, {})
                    if any(k in actions for k in checks):
                        packets[-1]["findings"] = {k: actions[k] for k in checks if k in actions}
    return dict(packets=packets, eligible=eligible, held=held, blockers=blocked,
                waiting=sum(len(keys) for panels in held.values() for keys in panels.values()))


def resume_inspections(queue, drafts):
    """Drafts reduce human rework only. They never authorize a production transition."""
    if not isinstance(drafts, dict):
        raise ValueError("Expected a map of drawing revisions to review drafts")
    pending, invalid = {}, sorted(set(drafts) - set(queue["drawings"]))
    reused = {}
    counts = dict(verified=0, failed=0, open=0, duplicate=0, approved=0)
    for revision, drawing in queue["drawings"].items():
        panels = drawing["panels"]
        if all(queue["decisions"][name]["approved"] for name in drawing["identities"]):
            counts["approved"] += sum(len(panel["criteria"]) for panel in panels.values())
            continue
        # A signed shared inspection is evidence for this drawing, never a
        # substitute for a sibling's decision. A new draft must stand on its own.
        if revision not in drafts and drawing.get("verified_links"):
            count = sum(len(panel["criteria"]) for panel in panels.values())
            counts["verified"] += count
            reused[revision] = dict(count=count, links=drawing["verified_links"])
            continue
        ratings = {}
        if revision in drafts:
            record = drafts[revision]
            if (isinstance(record, dict) and record.get("actor") == "human"
                    and inc.text(record.get("reviewer")) and record.get("revision") == revision
                    and isinstance(record.get("ratings"), dict)):
                ratings = record["ratings"]
                if any(panel not in panels or not isinstance(rows, dict)
                       or set(rows) - panels[panel]["criteria"].keys() for panel, rows in ratings.items()):
                    invalid.append(revision)
                    ratings = {}
            else:
                invalid.append(revision)
        for panel, spec in panels.items():
            states = rating_states(spec["criteria"], ratings.get(panel, {}))
            # Human drafts can add a failure but cannot erase an existing one.
            for axis, finding in drawing.get("findings", {}).get(panel, {}).items():
                if states[axis] != "failed":
                    states[axis] = finding["state"]
            for axis, status in states.items():
                counts[status] = counts.get(status, 0) + 1
                if status != "verified":
                    pending.setdefault(revision, {}).setdefault(panel, {})[axis] = status
    return dict(counts=counts, pending=pending, ignored=invalid, draft_digest=inc.digest(drafts),
                work=design_work(queue, pending), reused_inspections=reused,
                decisions_required=[name for name, decision in queue["decisions"].items()
                                    if not decision["approved"]])


def validate_ratings(name, row, ratings):
    # Reject contradictory extras in either kind of receipt.
    if (not isinstance(ratings, dict) or any(not isinstance(v, dict) or not v for v in ratings.values())
            or {(panel, axis) for panel in ratings for axis in ratings[panel]} != set(design_checks(row))):
        raise ValueError(f"{name}: incomplete or unexpected drawing judgments")
    for view, panel in ratings.items():
        for axis, state in rating_states(panel, panel).items():
            if state == "duplicate":
                raise ValueError(f"{name}/{view}/{axis}: blanket judgment")
            if state != "verified":
                raise ValueError(f"{name}/{view}/{axis}: incomplete or below 4.5")


def references(spec, root):
    root = Path(root).resolve()
    identities = {}
    implementation, inspections = inc.version(), {}
    attachment_cache = {}
    for name, char in spec["characters"].items():
        result = dict(approved=False, design_verified=False, sheet=sheet(char), omissions=char.get("omissions", {}))
        try:
            if char.get("framing") == "portrait":
                result["body_gaps"] = body_gaps(char)
                result["mapped_checks"] = sum(1 for _ in design_checks(char))
            result["measurements"] = []
            validate_design(root, name, char, attachment_cache=attachment_cache,
                            measurements=result["measurements"])
            # Only expose packets after checking the screen and its evidence.
            shared = validate_receipt(root, name, char, implementation=implementation,
                                      inspections=inspections, result=result)
            if shared:
                result["shared_inspection"] = shared
            result["approved"] = True
        except (ValueError, OSError, KeyError, TypeError, AttributeError, SyntaxError) as error:
            # One unreviewed background character must not discard other cast evidence.
            result["reason"] = str(error)
        identities[name] = result
    return identities


def visibility(root, spec, stages):
    """Verify a source-pinned scan before relying on any omitted motion interval."""
    scope = spec.get("visibility")
    moving = set(stages).intersection({"blocking", "shot", "delivery"})
    if not moving:
        return {}
    rows = [row for row in spec["instances"] if row["stage"] in moving]
    if scope is None:
        if any("visibility_id" in row or "frame_range" in row for row in rows):
            raise ValueError("Missing visibility scan")
        return {}
    root = Path(root).resolve()

    def pinned(file, sha):
        path = (root / file).resolve()
        if (Path(file).is_absolute() or not path.is_relative_to(root)
                or not path.is_file() or inc.fingerprint(path) != sha):
            raise ValueError(f"Missing or stale visibility evidence: {file}")
        return path

    def interval(pair):
        if (not isinstance(pair, list) or len(pair) != 2 or any(type(n) is not int for n in pair)
                or not 0 <= pair[0] < pair[1] <= frames):
            raise ValueError("Invalid visibility frame interval")
        return tuple(pair)

    # The frozen inventory must be independent of what a scanner found.
    frames = scope["frames"]
    expected = scope["occurrences"]
    if type(frames) is not int or frames <= 0 or not expected:
        raise ValueError("Require original occurrences and frame count")
    scan = inc.parse(pinned(scope["path"], scope["sha256"]).read_bytes())
    if (not scan["sources"] or set(scan["ranges"]) != set(expected)
            or not inc.text(scan.get("method"))):
        raise ValueError("Visibility scan must cover the original inventory and identify its method")
    for file, sha in scan["sources"].items():
        pinned(file, sha)
    required, excluded = set(), {}
    for key, occurrence in expected.items():
        start, stop = interval(occurrence["interval"])
        if occurrence["character"] not in spec["characters"] or not inc.text(occurrence.get("shot")):
            raise ValueError("Unknown visibility subject or shot")
        portions = scan["ranges"][key]
        if set(portions) != {"possible", "outside", "not_drawn"}:
            raise ValueError("Unknown visibility must remain possible")
        # Half-open intervals must tile the source occurrence exactly once.
        cursor = start
        for (a, b), status in sorted((interval(pair), status)
                                    for status, pairs in portions.items() for pair in pairs):
            if a != cursor or b > stop:
                raise ValueError(f"{key}: gap or overlap in visibility evidence")
            cursor = b
            if status == "possible":
                required.update((stage, key, a, b) for stage in moving)
            else:
                if not inc.text(scan.get("reasons", {}).get(status)):
                    raise ValueError(f"{key}: missing visibility exclusion reason")
                excluded.setdefault(key, []).append(dict(interval=[a, b], reason=scan["reasons"][status]))
        if cursor != stop:
            raise ValueError(f"{key}: incomplete visibility coverage")
    for row in rows:
        key = row.get("visibility_id")
        a, b = interval(row.get("frame_range"))
        link = (row["stage"], key, a, b)
        if (link not in required or row["window"] != f"frames [{a},{b})"
                or any(row[field] != expected[key][field] for field in ("shot", "character"))):
            raise ValueError(f"{row['id']}: mismatched or duplicate visibility interval")
        required.remove(link)
    if required:
        raise ValueError(f"Missing visible identity intervals: {sorted(required)[:3]}")
    # Only a complete, source-pinned partition of every occurrence can
    # justify the absence of a character at a motion stage.
    absent = {occ["character"] for occ in expected.values()} - {
        occ["character"] for key, occ in expected.items() if scan["ranges"][key]["possible"]}
    return dict(scan=scope["sha256"], method=scan["method"], exclusions=excluded, fully_outside=sorted(absent),
                occurrences=len(expected), review_windows=len(rows))


def face_signature(contours):
    """Normalize one registered tracing, never the rendered artwork or its color."""
    if not isinstance(contours, dict) or set(contours) != {"outline", "eye", "profile"}:
        raise ValueError("Trace outline, eye and nose, muzzle or beak")
    for path in contours.values():
        if (not isinstance(path, list) or len(path) != 32
                or any(not isinstance(p, list) or len(p) != 2 or any(
                    type(v) not in (int, float) or not math.isfinite(v) for v in p) for p in path)
                or len({tuple(p) for p in path}) < 8):
            raise ValueError("Require 32 ordered finite samples per facial contour")
    origin = [min(p[k] for p in contours["outline"]) for k in (0, 1)]
    spans = [max(p[k] for p in contours["outline"]) - origin[k] for k in (0, 1)]
    if min(spans) <= 0:
        raise ValueError("Degenerate face outline")
    # Preserve feature placement relative to the face. Independent x/y scale
    # catches an otherwise identical face widened for another actor.
    points = {key: [[round((v-origin[k])/spans[k], 6) for k, v in enumerate(p)]
                    for p in path] for key, path in contours.items()}
    if (any(len({tuple(p) for p in path}) < 8 for path in points.values())
            or any(abs(v) > 2 for path in points.values() for p in path for v in p)):
        raise ValueError("Unregistered facial contour")
    outline = points["outline"]
    area = sum(x * b - y * a for (x, y), (a, b) in zip(outline, outline[1:] + outline[:1]))
    if abs(area) < 1e-6:
        raise ValueError("Degenerate face outline")

    def canonical(path):
        # Editors can reverse a stroke or rotate its first vertex on export.
        return min(order[i:] + order[:i] for order in (path, path[::-1]) for i in range(len(path)))

    return inc.digest({key: canonical(path) for key, path in points.items()})


def compare_faces(roster, instances, candidates, local, issue):
    """Screen matched isolated drawings once per instance, without awarding likeness."""
    groups = {}
    for row in instances.values():
        name = row["character"]
        char = roster[name]
        if row["stage"] != "asset" or "face_proportions" not in criteria(char, False):
            continue
        kind = char["kind"]
        family = ("human" if kind in ("human", "humanoid", "deity") else
                  "animal" if kind in ("animal", "cattle", "creature") else kind)
        groups.setdefault((family, row["view"], row["expression"]), []).append(row)
    checked, collisions, missing = {}, [], []
    implementation = inc.version()
    for group, rows in groups.items():
        if len({r["character"] for r in rows}) < 2:
            continue
        matches = {}
        for row in rows:
            ident, name = row["id"], row["character"]
            data = candidates.get(ident, {})
            try:
                trace = data["face_trace"]
                asset = local(data["path"])
                if (not asset or data.get("sha256") != asset or trace.get("sha256") != asset
                        or data.get("character") != name or trace.get("instance") != ident
                        or trace.get("sheet") != sheet(roster[name])
                        or not inc.text(trace.get("location")) or not inc.text(trace.get("extractor"))):
                    raise ValueError("Unbound or stale facial trace")
                signature = face_signature(trace["contours"])
                checked[ident] = dict(signature=signature, trace=inc.digest(trace), character=name)
                matches.setdefault(signature, []).append(ident)
            except (KeyError, TypeError, ValueError, AttributeError, OverflowError, OSError):
                missing.append(ident)
                issue(ident+"/face_trace", "Missing, unsupported or stale matched facial tracing")
        for signature, ids in matches.items():
            if len({checked[i]["character"] for i in ids}) < 2:
                continue
            # One group instead of pairwise calls. Any revision to a member
            # invalidates the shared context and each independent decision.
            token = inc.digest([implementation, group, {i: checked[i] for i in ids}])
            cluster = dict(token=token, signature=signature, members=sorted(ids), reviews={})
            collisions.append(cluster)
            notes = {}
            for ident in ids:
                record = candidates[ident].get("shared_face_review", {})
                if isinstance(record, dict) and inc.text(record.get("observation")):
                    notes.setdefault(" ".join(record["observation"].casefold().split()), []).append(ident)
            unique = {keys[0] for keys in notes.values() if len(keys) == 1}
            for ident in ids:
                record = candidates[ident].get("shared_face_review", {})
                record = record if isinstance(record, dict) else {}
                score = record.get("score")
                valid = (record.get("actor") == "human" and record.get("instance") == ident
                         and record.get("token") == token and inc.text(record.get("reviewer"))
                         and inc.text(record.get("location")) and inc.text(record.get("reason"))
                         and ident in unique
                         and type(score) in (int, float) and 1 <= score <= 5
                         and type(record.get("defect")) is bool)
                status = ("open" if not valid else "failing" if record["defect"] or score < inc.FLOOR
                          else "reviewed")
                cluster["reviews"][ident] = dict(status=status, score=score if valid else None)
                if status != "reviewed":
                    issue(ident+"/shared_face", "Identical facial geometry across identities. Review against the designs")
    return dict(checked=checked, missing=missing, collisions=collisions)


# The first comparison decides whether this design is worth refining. Keep
# separate scores even when the evidence fits in one inspection packet.
FOUNDATION = frozenset(("whole_likeness", "silhouette", "face_proportions",
                        "body_proportions", "style", "head_contour", "head_connection"))


def refinement_order(instances, graph, results, faces):
    """Gate asset details across sibling views, localize later checks to one state."""
    def scope(ident):
        row = instances[ident]
        return ("asset", row["character"]) if row["stage"] == "asset" else ("state", ident)

    blockers = {}
    for ident in faces["missing"]:
        blockers.setdefault(scope(ident), []).append(ident + "/face_trace")
    for cluster in faces["collisions"]:
        for ident, decision in cluster["reviews"].items():
            if decision["status"] != "reviewed":
                blockers.setdefault(scope(ident), []).append(ident + "/shared_face")

    foundation, details = [], []
    for key, row in graph["requirements"].items():
        ident, axis = key.split("/", 1)
        if axis in FOUNDATION:
            foundation.append(key)
            if results[key]["status"] not in ("verified", "reused"):
                blockers.setdefault(scope(ident), []).append(key)
        else:
            details.append(key)

    # Keep evidence already recorded, including defects. Suppress scheduling
    # and repair, never convert an unresolved detail into an exclusion.
    held = {}
    for key in details:
        ident = key.split("/", 1)[0]
        group = scope(ident)
        if group in blockers:
            held[key] = "/".join(group)
    return dict(foundation=foundation, held=held,
                blockers={"/".join(group): keys for group, keys in blockers.items()})


def check(root, spec, evidence, stage, output=None, previous=None):
    inventory(spec)
    root = Path(root).resolve()
    graph = dict(rubric="identity-v1", evaluator=spec["evaluator"], inputs={}, requirements={})
    issues, raw, observations, identities, covered = [], {}, {}, {}, set()
    connections = {}
    connection_cache = {}
    levels = {"asset": ["asset"], "proof": ["asset", "shot"],
              "master": ["asset", "shot", "delivery"], "image": ["asset", "image"]}
    # Revalidate the bound asset observations. A new performance does
    # not change their tokens or require a new drawing or model decision.
    levels.update({k: ["asset", k] for k in ("rig", "blocking", "shot")})
    stages = levels[stage]
    if isinstance(output, dict):
        required = {r["id"] for r in spec["instances"] if r["stage"] == stage}
        if stage not in ("asset", "rig", "blocking", "shot") or not output or set(output) != required:
            raise ValueError("Require an exact stage output or a complete isolated instance map")
    coverage = visibility(root, spec, stages)
    cache = {}

    def local(path):
        entry = (root / path).resolve()
        if Path(path).is_absolute() or not entry.is_relative_to(root):
            raise ValueError("Use local identity evidence")
        if entry not in cache:
            cache[entry] = inc.fingerprint(entry) if entry.is_file() else None
        return cache[entry]

    def issue(key, why):
        issues.append(dict(key=key, reason=why))

    identities = references(spec, root)
    for key, value in identities.items():
        if not value["approved"]:
            issue(key, value["reason"])

    # Exact delivery requires fresh observations. A malformed new submission
    # must also stay open instead of silently falling back to cached evidence.
    reusable = dict((previous or {}).get("results", {}))
    candidates = evidence.get("instances", {})
    by_id = {row["id"]: row for row in spec["instances"] if row["stage"] in stages}
    expected = set(by_id)
    if set(candidates)-expected:
        raise ValueError("Unexpected identity evidence")
    assets = {k: r for k, r in by_id.items() if r["stage"] == "asset"}
    layers, bindings = {}, {}
    faces = compare_faces(spec["characters"], by_id, candidates, local, issue)
    for row in spec["instances"]:
        if row["stage"] not in stages:
            continue
        name, ident = row["character"], row["id"]
        char = spec["characters"][name]
        covered.add((name, row["stage"]))
        cand = candidates.get(ident, {})
        ref = char["references"].get(row.get("reference"))
        initial = row["stage"] == "asset"
        model = None
        if not initial:
            # Select the approved comparison view, independent of the current
            # body pose and acting beat. Ambiguity requires an explicit model ID.
            choices = [key for key, source in assets.items() if source["character"] == name
                       and source["view"] == row["view"] and source["representation"] == row["representation"]]
            model = row.get("model")
            if model is None:
                exact = [key for key in choices if assets[key].get("reference") == row.get("reference")]
                if len(exact or choices) == 1:
                    model = (exact or choices)[0]
            if model not in choices:
                model = None
                issue(ident, "Missing or ambiguous verified model view")
            else:
                ref = char["references"].get(assets[model].get("reference"))
                bindings[ident] = model
        match = ref and (all(ref.get(k) == row[k] for k in ("view", "lighting")) if initial
                         else model and candidates.get(model, {}).get("path"))
        # Keep the actual evidence locator in the packet, not just its digest.
        # A motion guide supplements the matched state on the same sheet.
        panels = row.get("motion_panels", [])
        if "motion_panels" in row:
            if (row["stage"] not in ("blocking", "shot", "delivery")
                    or not isinstance(panels, list) or not 2 <= len(panels) <= 8
                    or not all(map(inc.text, panels)) or len(set(panels)) != len(panels)
                    or row.get("reference") not in panels or not inc.text(row.get("window"))):
                raise ValueError("Declare an ordered motion panel set including the matched state")
            for label in panels:
                guide = char["references"].get(label, {})
                if (not ref or not guide.get("panel_box")
                        or any(guide.get(k) != ref.get(k) for k in ("path", "sha256", "view", "lighting"))):
                    match = False
                    issue(ident, "Missing matched motion panel or changed guide")
        path = cand.get("path")
        actual = local(path) if path else None
        valid = (identities[name]["approved"] and match and actual and actual == cand.get("sha256")
                 and cand.get("character") == name and cand.get("sheet") == sheet(char))
        # A versioned editable source must still match its isolated inspection.
        if initial and "model_sources" in row:
            sources = row["model_sources"]
            if (not isinstance(sources, dict) or not sources
                    or not all(inc.text(pin) and local(file) == pin for file, pin in sources.items())):
                valid = False
                issue(ident, "Changed editable model. Recheck affected design evidence.")
        if row["stage"] == stages[-1]:
            if isinstance(output, dict):
                valid = valid and output[ident] == dict(
                    path=(root / path).resolve().relative_to(root).as_posix(), sha256=actual)
            else:
                valid = valid and output and actual == output
        if not valid:
            issue(ident, "Unapproved sheet, missing evidence, mismatched view, light, identity or exact output")
        deps = []
        if path and ref and identities[name]["design_verified"]:
            reference = (reference_file(root, char, ref["path"]).relative_to(root).as_posix()
                         if initial else candidates.get(model, {}).get("path", ""))
            if not reference:
                issue(ident, "Supply the isolated model and its evidence")
                reference = path
            for label, file in (("ref", reference), ("candidate", path)):
                key = ident + "/" + label
                deps.append(key)
                graph["inputs"][key] = dict(path=file)
        split = initial and char.get("framing") == "portrait"
        body = anchor_for(char, ref or {}, "silhouette", row) if split else None
        body_deps = []
        if body and deps:
            label = ident + "/body"
            file = reference_file(root, char, body["path"]).relative_to(root).as_posix()
            graph["inputs"][label] = dict(path=file)
            body_deps = [label]
        # Pixel connectivity is additional evidence, independent of the
        # reviewer's judgment. A good contour score cannot cancel a broken neck.
        if (row["stage"] == "asset" and char.get("silhouette_only") is True
                and char["kind"] in ("human", "humanoid")):
            joint = ident + "/head_connection"
            graph["requirements"][joint] = dict(
                applicable=True if valid else None, subject=name, criterion="head_connection",
                scope="pose", method="deterministic", role=char["role"], style=char["design"],
                representation=row["representation"], context=inc.digest(row), view=row["view"],
                location=row["location"], inputs=deps, reference_revision=sheet(char))
            reusable.pop(joint, None)
            if "head_connection" in cand.get("ratings", {}):
                issue(joint, "Only the mask evaluator can supply a connectivity result")
        if valid and ident + "/head_connection" in graph["requirements"]:
            try:
                pin = inc.digest([actual, ref["attachment"]])
                if pin not in connection_cache:
                    connection_cache[pin] = attachment(root / path, ref["attachment"])
                connections[joint] = dict(connection_cache[pin], path=path, sha256=actual)
                if connections[joint]["score"] < inc.FLOOR:
                    issue(joint, connections[joint]["observation"])
            except (OSError, KeyError, TypeError, ValueError) as error:
                issue(joint, str(error))
                connections[joint] = dict(score=None, observation=str(error))
        moving = row["stage"] in ("blocking", "shot", "delivery")
        axes = criteria(char, moving)
        if not initial:
            axes, independent = action.checks(row, char, axes)
            for axis, question in independent.items():
                key = ident + "/" + axis
                layers[key] = ("structure" if axis in ("anatomy","deformation","joint_integrity")
                               or axis.startswith(("joint.", "part.")) else
                               "staging" if axis == "staging" else "performance")
                # Do not send any guide or model pixels to action reviewers.
                # Only declared story constraints can constrain a performance.
                temporal = moving or row["stage"] == "rig"
                required = valid and (not temporal or inc.text(row.get("window")))
                target = {k:row.get(k) for k in ("id","shot","pose","view","location","lighting",
                                                  "expression","window","frame_range","stage","beat")}
                if axis == "staging":
                    target["staging"] = row["staging"]
                graph["requirements"][key] = dict(
                    applicable=True if required else None, subject=name, criterion=axis, scope="pose",
                    family=layers[key], method="human" if char["calibration"]["whole_likeness"].get("route") == "human" else "ai",
                    role=char["role"], style=char["design"], representation=row["representation"],
                    context=inc.digest(target), location=row["location"], view=row["view"],
                    inputs=[ident+"/candidate"] if deps else [], action=target,
                    modality="video" if temporal else "image", question=question)
                if row["stage"] == "delivery" or axis in cand.get("ratings", {}):
                    reusable.pop(key, None)
                observation = cand.get("ratings", {}).get(axis, {})
                if observation.get("location") == row["location"]:
                    observations[key] = observation
        for axis in axes:
            if initial and axis in row.get("defer", {}):
                continue
            key = ident + "/" + axis
            layers[key] = "model" if initial else "drift"
            calibration = char.get("calibration", {}).get(axis, {})
            method = calibration.get("method")
            if method == "rgb" and axis != "color":
                method = None
            if axis in ("whole_likeness", "style", "expression", "temporal_identity") and method != "visual":
                method = None
            applicable = bool(valid and inc.text(calibration.get("basis"))
                              and method in ("visual", "ratio", "contour", "rgb", "side"))
            if moving and axis in ("gait", "flight", "body_motion", *EYE_MOTION):
                applicable = applicable and inc.text(row.get("window")) and method == "visual"
            data = graph["requirements"][key] = dict(
                applicable=True if applicable else None, subject=name, criterion=axis, scope="pose",
                method="ai" if method == "visual" else "deterministic", role=char["role"],
                style=char["design"], representation=row["representation"], context=inc.digest(row),
                view=row["view"], location=row["location"], inputs=deps, reference_revision=sheet(char),
                modality="video" if moving else "image", question=calibration.get("basis"))
            data["question"] = action.POLICY+" "+action.basis(axis, (calibration.get("basis") or "") if initial else
                "Inspect "+axis+" for drift relative to the verified model.")
            if not initial:
                data.update(model=model, window=row.get("window"), frame_range=row.get("frame_range"),
                            context=inc.digest({k:v for k,v in row.items() if k not in
                                ("joints","parts","contacts","staging","beat","identity_changes")}))
            if not initial and method not in ("visual", None):
                # The normalized model landmarks, not an illustrated pose,
                # define drift. Reuse requires the exact same approved anchors.
                ratings = candidates.get(model, {}).get("ratings", {})
                mark = ratings.get(axis, {}).get("sample")
                if axis not in ratings:
                    mark = (previous or {}).get("measurements", {}).get(str(model)+"/"+axis, {}).get("sample")
                data["model_anchor"] = mark
                if mark is None:
                    data["applicable"] = None
                    issue(key, "Missing normalized model anchors")
                    continue
            if ref and initial:
                data.update(pose=row["pose"], expression=row["expression"], lighting=row["lighting"])
                if moving:
                    data.update(window=row.get("window"), frame_range=row.get("frame_range"))
                for label, panel in (("reference", ref), ("body", body)):
                    if panel and (label != "body" or axis in BODY | ASSEMBLED or axis == "temporal_identity"):
                        if label == "reference" and split and axis in BODY:
                            continue
                        data[label + "_panel"] = panel.get("panel", "whole")
                        if "panel_box" in panel:
                            data[label + "_box"] = panel["panel_box"]
                if panels and match:
                    data["motion_panels"] = [dict(id=k, box=char["references"][k]["panel_box"],
                                                  expression=char["references"][k]["expression"]) for k in panels]
            if split and not body_deps and (axis in BODY | ASSEMBLED or axis == "temporal_identity"):
                data["applicable"] = None
                issue(key, "Missing body reference")
                continue
            if body_deps:
                # Send only the necessary panels. Keep registration, lighting and
                # pose in the request so different evidence cannot share a batch.
                if axis in BODY or axis in ASSEMBLED or moving and axis == "temporal_identity":
                    data["inputs"] = body_deps + (deps[1:] if axis in BODY else deps)
                    data.update(body_panel=body["panel"], reference_pose=body["pose"])
                    if any(body[k] != row[k] for k in ("lighting", "view")):
                        data["applicable"] = None
                        issue(key, "Missing matched view or lighting")
                        continue
                else:
                    # Sheet approval remains global. A newly approved body-only
                    # change need not evict a measured, unchanged face anchor.
                    data["reference_revision"] = sheet({k: v for k, v in char.items()
                                                        if k != "body_references"})
                if axis not in BODY:
                    data["portrait_panel"] = ref.get("panel", "whole")
            if not applicable:
                continue
            if row["stage"] == "delivery" or axis in cand.get("ratings", {}):
                reusable.pop(key, None)
            observed = cand.get("ratings", {}).get(axis, {})
            if method == "visual":
                # AI responses must pass the packet validator. Located human
                # observations are a separate route with the same input binding.
                if calibration.get("route") == "human":
                    data.update(method="human")
                if observed.get("location") == row["location"]:
                    observations[key] = observed
            elif observed:
                try:
                    anchor = (anchor_for(char, ref, axis, row)["landmarks"][axis] if initial else data["model_anchor"])
                    metrics = calibrated_measure(calibration, anchor, observed["sample"])
                    score = grade(metrics[2], calibration["tolerance"])
                    raw[key] = dict(method=method, metrics=metrics, tolerance=calibration["tolerance"],
                                    sample=observed["sample"], reference=anchor)
                    observations[key] = dict(observed, score=score, defect=score < inc.FLOOR,
                                             location=row["location"])
                except (KeyError, TypeError, ValueError, ArithmeticError):
                    issue(key, "Unsupported or insufficient measurement")
    for name in identities:
        # Every required reference angle and expression needs a matching isolated asset.
        assets = [row for row in spec["instances"] if row["character"] == name and row["stage"] == "asset"]
        if "asset" in stages:
            char = spec["characters"][name]
            covered_pairs = {(r["view"], r["expression"]) for r in assets}
            for view in char["views"]:
                for expression in char["expressions"]:
                    if (view, expression) not in covered_pairs:
                        issue(name, f"Missing isolated asset for {view} / {expression}")
        for level in stages:
            if level in ("blocking", "shot", "delivery") and name in coverage.get("fully_outside", ()):
                continue
            if (name, level) not in covered:
                issue(name, "Missing "+level+" instance")
    if not graph["requirements"]:
        raise ValueError("No identity evidence planned for this stage")
    # Bind the generated measurements to the same request as visual observations.
    base = inc.evaluate(root, graph, {})
    for key, measurement in connections.items():
        if measurement["score"] is None:
            continue
        # These observations were derived here from the exact pinned pixels.
        observations[key] = dict(token=base["results"][key]["token"], reviewer="alpha-connectivity-v1",
                                 location=graph["requirements"][key]["location"],
                                 observation=measurement["observation"], score=measurement["score"],
                                 defect=measurement["score"] < inc.FLOOR,
                                 correction="Connect the head and shoulders inside the joint box")
    # Measurements must be located on this exact revision. Never mint a fresh
    # request token for a stale sample supplied by the caller.
    for key in raw:
        if observations[key].get("token") != base["results"][key].get("token"):
            issue(key, "Measurement belongs to a different identity revision")
    # Keep the original anchors with valid reused measurements. Recompute
    # the score from them before allowing any deterministic cache hit.
    for key, data in graph["requirements"].items():
        if key not in reusable or data["method"] != "deterministic":
            continue
        cached = reusable[key]
        measurement = (previous or {}).get("measurements", {}).get(key, {})
        observed = cached.get("observation", {})
        ident, axis = key.split("/", 1)
        char = spec["characters"][data["subject"]]
        calibration = char.get("calibration", {}).get(axis, {})
        if not data["applicable"] or cached.get("token") != base["results"][key].get("token"):
            reusable.pop(key)
            continue
        try:
            ref = (data["model_anchor"] if ident in bindings else
                   anchor_for(char, char["references"][by_id[ident]["reference"]], axis, by_id[ident])["landmarks"][axis])
            method = calibration["method"]
            metrics = calibrated_measure(calibration, ref, observed["sample"])
            if (measurement.get("sample") != observed["sample"]
                    or observed.get("score") != grade(metrics[2], calibration["tolerance"])):
                raise ValueError("Invalid cached measurement")
            raw[key] = dict(method=method, metrics=metrics, tolerance=calibration["tolerance"],
                            sample=observed["sample"], reference=ref)
        except (KeyError, TypeError, ValueError, ArithmeticError):
            reusable.pop(key)
    report = inc.evaluate(root, graph, observations, dict(results=reusable))
    raw = {k: v for k, v in raw.items() if k in observations or report["results"][k]["status"] == "reused"}
    order = refinement_order(by_id, graph, report["results"], faces)
    report["refinement"] = order
    # A failed model blocks its dependent actions but not another actor.
    unfinished = {key.split("/", 1)[0] for key, r in report["results"].items()
                  if r["status"] not in ("verified", "reused")}
    for key in report["results"]:
        model = bindings.get(key.split("/", 1)[0])
        if model in unfinished:
            order["held"][key] = "model/"+model
    packets, routes = grouped.schedule(graph, report, held=order["held"])
    deferred = {row["id"]: row["defer"] for row in spec["instances"] if stage == "asset" and row.get("defer")}
    # A reviewed intentional match cannot raise the weakest score.
    for cluster in faces["collisions"]:
        for row in cluster["reviews"].values():
            if row["score"] is not None:
                report["weakest"] = min(report["weakest"] or 5, row["score"])
    report.update(layers=layers, model_bindings=bindings, face_comparison=faces, visibility=coverage, attachments=connections, issues=issues, identities=identities, measurements=raw, routes=routes, deferred=deferred,
                  packets=[grouped.packet(graph, report, keys, 0) for keys in packets],
                  ready=bool(report["ready"] and not issues), stage=stage)
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--spec", type=Path, required=True)
    cli.add_argument("--evidence", type=Path)
    cli.add_argument("--stage", choices=("design", "asset", "rig", "blocking", "shot", "proof", "master", "image"), required=True)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--previous", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()

    def load(path):
        return inc.parse(path.read_bytes()) if path else {}

    if args.stage == "design":
        roster = load(args.spec)
        if not roster:
            cli.error("Provide the design roster")
        identities = references(dict(characters=roster), args.root)
        queue = inspection_queue(roster, identities)
        report = dict(stage="design", identities=identities, inspection=queue,
                      resume=resume_inspections(queue, load(args.evidence)),
                      ready=all(result["approved"] for result in identities.values()))
    else:
        report = check(args.root, load(args.spec), load(args.evidence), args.stage,
                       inc.fingerprint(args.output) if args.output else None, load(args.previous))
    with args.out.open("x", encoding="utf8") as fp:
        json.dump(report, fp, indent=2)
    if not report["ready"]:
        cli.exit(2, "REVIEW: missing or weak identity evidence\n")


if __name__ == "__main__":
    main()
