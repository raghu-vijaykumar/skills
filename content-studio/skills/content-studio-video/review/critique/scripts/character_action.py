"""Separate enduring character traits from the action a character performs."""
import incremental as inc

DESIGN = {
    "whole_likeness": "Recognize the individual by stable anatomy and design, independent of pose, costume cues and acting.",
    "silhouette": "Check characteristic head, hair or coat and intrinsic build in local coordinates. Ignore limb arrangement, negative space and drape.",
    "body_proportions": "Use anatomical segment ratios in matched or normalized views. Never compare seated height, projected span or joint position.",
    "face_proportions": "Compare stable normalized facial landmarks. Exclude gaze, eyelid opening, pitch and expression changes.",
    "expression": "Does the same individual remain recognizable through the expression? Do not grade the expression against the illustration.",
    "clothing": "Check garment design, construction, colors and trim. Folds and train placement follow the action.",
    "temporal_identity": "Check for identity swaps or drift against the verified model through this window, allowing pose and expression changes.",
}
POLICY = ("Inspect stable design only. Ignore posture, articulation, expression, gaze, drape and negative space. "
          "Require matched or normalized evidence for projected dimensions. Leave uncertain features open.")
ACTION = {
    "anatomy": "Is the anatomy plausible in this action, accounting for perspective and occlusion?",
    "deformation": "Does the surface deform naturally without clipping, collapse or loss of volume?",
    "joint_integrity": "Check anatomical connections, articulation and joint limits throughout the action.",
    "acting": "Does the performance communicate the intended beat, including the expression and reaction?",
    "physics": "Check balance, weight, gravity, momentum and secondary motion for the intended action.",
    "contact": "Check intended support and interactions for gaps, sliding or penetration during this action.",
}
MOTION = {"flight", "gait", "body_motion", "gaze", "lid_motion", "brow_motion", "reflection_motion"}


def basis(axis, original):
    return DESIGN.get(axis, original)


def named(row, field):
    values = row.get(field, [])
    if (not isinstance(values, list) or not all(inc.text(v) and "/" not in v for v in values)
            or len(set(values)) != len(values)):
        raise ValueError(f"Declare distinct {field} for {row['id']}")
    return values


def checks(row, char, axes):
    """A new action reopens its own evidence, never the underlying sheet."""
    changed = named(row, "identity_changes")
    if set(changed)-set(axes) or type(row.get("redraw", False)) is not bool:
        raise ValueError("Unknown changed character feature or redraw status")
    # Keep visible drift independent of the approved asset score. Only reopen
    # additional static traits when a redraw or localized edit warrants it.
    drift = {"whole_likeness", "temporal_identity", *changed}
    if row.get("redraw"):
        drift.update(axes)
    if row.get("motion_panels"):
        drift.update(("eyes", "brows"))
    drift.update(k for k in axes if char["calibration"].get(k, {}).get("method") in ("side", "ratio"))
    drift.update(k for k in axes if k in ("coat_pattern", "markings", "head_contour"))
    if char.get("kind") == "bird":
        drift.update(("left_wing", "right_wing", "plumage", "beak"))
    elif char.get("kind") in ("cattle", "animal", "creature"):
        drift.update(("ears", "horns", "tail", "snout"))
    action = dict(ACTION)
    if row["stage"] == "rig":
        action = {k: action[k] for k in ("anatomy", "deformation", "joint_integrity")}
    if char.get("framing") in ("eye-insert", "standalone-face"):
        for key in ("contact", "physics", "joint_integrity"):
            action.pop(key, None)
    for field, prefix, base in (("joints","joint","joint_integrity"), ("contacts","contact","contact"),
                                ("parts","part","anatomy")):
        for item in named(row, field):
            action[prefix+"."+item] = ACTION[base]+" Inspect "+item+"."
    if "staging" in row:
        if not inc.text(row["staging"]):
            raise ValueError("Specify the actual story constraint for staging")
        action["staging"] = "Check the required staging only. "+row["staging"]
    for key in axes:
        if key in MOTION:
            action[key] = "Inspect "+key.replace("_"," ")+" for this action and its timing."
    if set(axes).intersection(action)-MOTION:
        raise ValueError("A design feature cannot replace an action check")
    return [k for k in axes if k in drift and k not in action], action
