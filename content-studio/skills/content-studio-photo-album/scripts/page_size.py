"""Shared physical size validation for planning and rendering."""
import re


def dimensions(size, dpi):
    match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)x([0-9]+(?:\.[0-9]+)?)(in|cm|mm)", str(size))
    if not match:
        raise ValueError("Page size required, e.g. 8x10in or 297x210mm (width x height)")
    units = {"in": 1, "cm": 2.54, "mm": 25.4}[match[3]]
    width, height = (float(value) / units for value in match.groups()[:2])
    # Refuse unreasonable allocations before decoding or creating any output.
    if min(width, height) < 1 or width * height > 500:
        raise ValueError("Use edges of at least 1 inch and at most 500 square inches per page")
    return round(width * dpi), round(height * dpi)
