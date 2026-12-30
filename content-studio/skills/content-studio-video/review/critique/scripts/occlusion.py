"""Bounded render adapter for an effect that must stay behind opaque subjects."""
import hashlib
import time

import numpy as np


def repair(render, location, *, tolerance=2):
    """Ask the renderer for one matched isolated view per variant. Never replace the scene."""
    started = time.monotonic()
    if type(tolerance) is not int or not 0 <= tolerance <= 2 or not location:
        raise ValueError("Declare an evidence location and at most two levels of edge rounding")
    poses = {}

    def view(mode):
        raster = render(mode)
        if raster.ndim != 3 or raster.shape[-1] != 4 or raster.dtype != np.uint8:
            raise ValueError("Matched 8-bit RGBA or BGRA passes required")
        poses[mode] = hashlib.sha256(raster.tobytes()).hexdigest()
        return raster.copy()

    subject, effect = view("subjects"), view("effect")
    if subject.shape != effect.shape:
        raise ValueError("Mismatched evidence")
    inside = subject[..., 3] == 255
    outside = (subject[..., 3] == 0) & (effect[..., 3] > 15)
    overlap = inside & (effect[..., 3] > 15)
    if not inside.any() or not outside.any() or not overlap.any():
        raise ValueError("Insufficient evidence of occlusion and visible effect")

    def evaluate(mode):
        candidate = view(mode)
        if candidate.shape != subject.shape:
            raise ValueError("Unmatched candidate")
        # A zero-defect invariant. Never use the small percentage of affected
        # pixels to cancel an obvious bright line across the face.
        errors = {}
        for name, mask, target in (("opaque_subject", inside, subject), ("visible_effect", outside, effect)):
            changed = np.abs(candidate.astype(np.int16) - target).max(axis=2) > tolerance
            y, x = np.nonzero(mask & changed)
            errors[name] = dict(score=1 if len(x) else 5, inspected=int(mask.sum()), defects=len(x),
                                bounds=[int(x.min()), int(y.min()), int(x.max()), int(y.max())] if len(x) else None)
        return errors

    before = evaluate("baseline")
    cause = "No measured defect"
    after = None
    action = "skip"
    if before["opaque_subject"]["defects"]:
        after = evaluate("rear")
        fixed = after["opaque_subject"]["score"] >= 4.5
        safe = all(row["score"] >= max(4.5, before[key]["score"]) for key, row in after.items())
        cause = "Effect drawn over opaque subject" if fixed else "Unresolved interior change"
        action = "review_candidate" if fixed and safe else "retain_baseline"
    elif before["visible_effect"]["defects"]:
        action, cause = "retain_baseline", "Missing or changed visible effect"
    return dict(location=location, hashes=poses, cause=cause, tolerance=tolerance,
                strategy="Draw all rear effects before any subject", baseline=before,
                candidate=after, action=action, attempts=int(after is not None),
                deterministic_checks=4 if after else 2, ai_calls=0,
                seconds=round(time.monotonic()-started, 5))
