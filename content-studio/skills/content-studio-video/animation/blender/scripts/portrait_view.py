"""Fit a bounded orthographic view of a fixed 3D study to 2D landmarks.

Use anchors outside the region being tested. Outputs are diagnostic pixel
residuals, not identity scores. There is no shape fitting or image warping.
"""
import math


def project(point, yaw, elevation):
    """Return screen X and downward Y for a Z-up model facing minus Y."""
    x, y, z = point
    a, b = math.radians(yaw), math.radians(elevation)
    return (math.cos(a)*x+math.sin(a)*y,
            math.sin(b)*(math.sin(a)*x-math.cos(a)*y)-math.cos(b)*z)


def fit(model, guide, anchors, yaw, elevation, *, max_roll=30):
    """Minimize anchor RMS over integer-degree views and solve roll and scale."""
    if len(set(anchors)) < 4 or len(set(anchors)) != len(anchors):
        raise ValueError("Need four distinct visible anchors")
    if not set(anchors) < set(guide) or not set(guide) <= set(model):
        raise ValueError("Require corresponding anchors and independent holdouts")
    for mapping, n in [(model, 3), (guide, 2)]:
        for value in mapping.values():
            if len(value) != n or not all(type(x) in (float, int) and math.isfinite(x) for x in value):
                raise ValueError("Invalid landmark")
    for limits, cap in [(yaw, 180), (elevation, 89)]:
        if (len(limits) != 2 or not all(type(x) is int for x in limits)
                or not -cap <= limits[0] <= limits[1] <= cap):
            raise ValueError("Invalid camera bounds")
    if not 0 <= max_roll <= 180:
        raise ValueError("Invalid roll limit")
    n = len(anchors)
    target = [complex(*guide[key]) for key in anchors]
    origin = sum(target)/n
    if len(set(target)) != n or len({tuple(model[k]) for k in anchors}) != n:
        raise ValueError("Coincident anchors")
    best = None
    for a in range(yaw[0], yaw[1]+1):
        for b in range(elevation[0], elevation[1]+1):
            samples = [complex(*project(model[k], a, b)) for k in anchors]
            center = sum(samples)/n
            local = [x-center for x in samples]
            norm = sum(abs(x)**2 for x in local)
            if norm < 1e-10:
                continue
            factor = sum(x.conjugate()*(y-origin) for x,y in zip(local,target))/norm
            angle = math.degrees(math.atan2(factor.imag, factor.real))
            if abs(angle) > max_roll or abs(factor) < 1e-8:
                continue
            offset = origin-factor*center
            error = math.sqrt(sum(abs(factor*x+offset-y)**2 for x,y in zip(samples,target))/n)
            if best is None or error < best[0]:
                best = error, a, b, angle, factor, offset
    if best is None:
        raise ValueError("No usable camera inside bounds")
    error, a, b, angle, factor, offset = best
    residuals = {}
    for k, xy in guide.items():
        p = complex(*project(model[k], a, b))*factor+offset
        residuals[k] = dict(role="anchor" if k in anchors else "holdout",
                            projected=[p.real, p.imag], guide=xy,
                            distance=abs(p-complex(*xy)))
    return dict(yaw=a, elevation=b, roll=angle, scale=abs(factor), offset=[offset.real, offset.imag],
                anchor_rms=error, boundary=a in yaw or b in elevation, residuals=residuals)


def residuals(fits, feature, point):
    """Compare one held-out landmark under a frozen set of camera estimates."""
    if not fits or len(point) != 3 or any(type(x) not in (float, int) or not math.isfinite(x)
                                          for x in point):
        raise ValueError("Require finite coordinates and fixed views")
    result = {}
    for label, camera in fits.items():
        record = camera["residuals"][feature]
        if record["role"] != "holdout":
            raise ValueError("Do not fit the camera to the feature being assessed")
        angle = math.radians(camera["roll"])
        scale = camera["scale"]
        x, y = project(point, camera["yaw"], camera["elevation"])
        offset = complex(*camera["offset"])
        p = complex(x, y)*complex(math.cos(angle), math.sin(angle))*scale+offset
        error = abs(p-complex(*record["guide"]))
        if not math.isfinite(error) or type(scale) not in (float, int) or not scale > 0:
            raise ValueError("Invalid camera or landmark")
        result[label] = dict(pixels=error, units=error/scale, xy=[p.real,p.imag])
    return result


def depth_search(fits, feature, point, *, step=.001, depth=100, height=40):
    """Propose a symmetric change only if it improves every view.

    Keep the zero alternative. A diagnostic proposal never authorizes an
    edit. Reopen the file and measure the actual evaluated geometry again.
    """
    if (any(type(v) is not int or not 0 <= v <= 200 for v in (depth,height))
            or type(step) not in (float,int) or not math.isfinite(step) or step <= 0):
        raise ValueError("Bound the search grid before proposing a correction")
    before = residuals(fits, feature, point)
    best, count, admissible = None, 0, 0
    for i in range(-depth, depth+1):
        for j in range(-height, height+1):
            count += 1
            candidate = [point[0], point[1]+step*i, point[2]+step*j]
            after = residuals(fits, feature, candidate)
            # The weakest improvement governs. Never exchange a worse
            # profile for a better frontal fit or vice versa.
            gain = min(before[k]["units"]-v["units"] for k,v in after.items())
            if gain < 0:
                continue
            admissible += 1
            if gain > 0 and (best is None or gain > best["minimum_gain"]):
                best = dict(delta=[0,step*i,step*j], minimum_gain=gain, measurements=after)
    return dict(before=before, count=count, non_regressing=admissible, proposal=best,
                approval=False)
