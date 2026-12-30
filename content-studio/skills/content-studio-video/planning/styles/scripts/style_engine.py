#!/usr/bin/env python3
"""Deterministic scene-aware style planner; no third-party dependencies."""
import argparse
import importlib.util
import json
import os
import shutil
import sys
from functools import lru_cache
from pathlib import Path

STYLES = {
    "core-explainer": {"label": "Core Explainer", "keywords": ["explain", "mechanism", "system", "payment", "cache", "deploy", "browser", "web"], "techniques": ["semantic-state-change", "dimensional-hero", "kinetic-type", "camera-detail"], "renderer": "remotion"},
    "math-visual": {"label": "Mathematical visualization", "keywords": ["math", "gradient", "equation", "vector", "algorithm", "neural", "geometry"], "techniques": ["animated-equations", "geometric-transform", "graph-animation"], "renderer": "manim"},
    "vector-science": {"label": "Illustrated science storytelling", "keywords": ["space", "biology", "planet", "science", "physics", "animal"], "techniques": ["layered-vector", "parallax", "shape-morph"], "renderer": "remotion"},
    "rapid-tech": {"label": "Rapid technical explainer", "keywords": ["code", "software", "api", "programming", "developer", "cloud"], "techniques": ["code-highlight", "kinetic-type", "rapid-cut"], "renderer": "remotion"},
    "editorial-map": {"label": "Editorial geography explainer", "keywords": ["map", "country", "geography", "history", "route", "border"], "techniques": ["route-trace", "map-camera", "data-overlay"], "renderer": "remotion"},
    # Include rendered subject and treatment cues so an unnamed visual style can still reach Blender planning.
    "cinematic-3d": {"label": "Cinematic 3D reconstruction", "keywords": ["machine", "hardware", "engineering", "mechanism", "3d", "blender", "clamp", "crate", "beetle", "guardian", "banner", "orb", "corridor", "hall", "lamp", "courier", "heroine", "detective", "noir", "pendulum", "sculpture", "sprout", "flower", "spaceship", "asteroid", "fox", "waterfall", "traveler", "lantern", "bridge", "castle", "drawbridge", "medieval", "fantasy", "keep", "moat", "cyberpunk", "alley", "neon", "drone", "dashboard", "aqua", "bubble", "leaf", "aperture", "portal", "cosmic", "eldritch", "void", "hand", "finger", "flesh", "mutation", "training", "security", "vhs", "tape", "footage", "pool", "poolrooms", "liminal", "backrooms", "field", "village", "wicker", "effigy", "ritual", "puppet", "mascot", "felt", "playground", "nursery", "alphabet", "toy", "dreamcore", "weirdcore", "cabin", "trail", "flashlight", "forest", "windmill", "bouncy", "rocket", "gaze", "chest", "teacup", "river", "sailboat", "butterfly", "chibi", "pixel", "vehicle", "creature", "voxel", "isometric", "psx", "lowpoly"], "techniques": ["cutaway", "orbit-camera", "dramatic-light"], "renderer": "blender"},
    "engineering-cutaway": {"label": "3D engineering cutaway explainer", "keywords": ["processor", "chip", "engine", "circuit", "electronics", "inside", "assembly", "architecture", "mechanical"], "techniques": ["layered-exploded-view", "transparent-shell", "component-isolation", "cross-section", "assembly-sequence", "camera-dolly"], "renderer": "blender"},
    "documentary": {"label": "Evidence-led documentary", "keywords": ["investigation", "documentary", "evidence", "archive", "interview"], "techniques": ["archival-composite", "timeline", "source-callout"], "renderer": "remotion"},
    "travel-scrapbook": {"label": "Travel scrapbook", "keywords": ["travel", "vlog", "trip", "beach", "hotel", "journey"], "techniques": ["postcard", "photo-parallax", "travel-route"], "renderer": "remotion"},
}
ALIASES = {"3blue1brown": "math-visual", "kurzgesagt": "vector-science", "fireship": "rapid-tech", "vox": "editorial-map", "lemmino": "cinematic-3d", "johnny-harris": "documentary", "branch-education": "engineering-cutaway", "brancheducation": "engineering-cutaway"}
# Period cues can suggest Blender even when the scene never names a visual style.
STYLES["cinematic-3d"]["keywords"].extend([
    "viking", "longship", "fjord", "apocalypse", "apocalyptic", "wasteland",
    "scavenger", "outpost", "roadside", "fuel", "station", "underwater",
    "kelp", "reef", "seabed", "fish", "bubbles", "cozy", "hygge",
    "wholesome", "reading", "nook", "rocking", "gritty", "rusty",
    "freight", "depot", "gantry", "dreamlike", "surreal",
    "doorway", "levitating", "tide", "retrowave", "synthwave",
    "outrun", "highway", "striped", "sunset", "chrome",
    "brutalist", "brutalism", "monumental", "concrete", "shutter",
    "combat", "arena", "sparring", "brawler", "shield", "sword",
    "shooter", "fps", "tps", "rooftop", "sightline", "extraction",
    "rpg", "jrpg", "quest", "guild", "rarity", "loot",
    "survival", "crafting", "refuge", "shelter", "salvage",
    "stealth", "infiltration", "patrol",
    "puzzle", "platformer", "pressure pad", "spike gap",
    "metroidvania", "roguelike", "roguelite", "ability gate", "room modules",
    "soulslike", "bonfire", "fog gate", "ruined causeway",
    "strategy tile settlement", "strategy resource dispatch", "isometric colony sim", "tower defense settlement",
    "sprint", "race", "racing", "stadium", "cars",
    "novel", "narrative", "letter", "deck", "card", "idle",
    "sandbox", "exploration", "traversable", "biome", "ps1", "ps5",
    "material", "lookdev", "lighting", "swatch", "ceramic",
    "camera", "keyframe", "eevee", "nodes", "post", "kit",
    "parametric", "walkway", "modular", "assembly",
    # A measured interior walkthrough is a Blender scene, not an engineering cutaway.
    "archviz", "studio walkthrough",
])
EXECUTABLES = {"manim": "manim", "remotion": "node", "blender": "blender"}
# Node presence is only a prerequisite; Remotion package/project availability is not validated.


@lru_cache(maxsize=1)
def blender_catalog():
    """Read the existing animation route only when a scene requests Blender art."""
    script = (Path(__file__).resolve().parents[3] / "animation" / "blender" /
              "scripts" / "catalog.py")
    spec = importlib.util.spec_from_file_location("content_studio_blender_catalog", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def renderer_executable(renderer):
    """Find installed Blender without treating its presence as proof of a scene builder."""
    if renderer != "blender":
        return shutil.which(EXECUTABLES[renderer])
    override = os.environ.get("CONTENT_STUDIO_BLENDER_EXE")
    if override:
        return override if Path(override).is_file() else None
    found = shutil.which("blender")
    if found:
        return found
    if sys.platform == "win32":
        root = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        installed = sorted((root / "Blender Foundation").glob("Blender */blender.exe"))
        return str(installed[-1]) if installed else None
    return None

def resolve(name):
    name = ALIASES.get(name, name)
    if name not in STYLES:
        raise ValueError(f"Unknown style: {name}. Choose from {', '.join(STYLES)}")
    return name

def recommend(text, fallback="documentary"):
    words = set(__import__("re").findall(r"[a-z0-9]+", text.lower()))
    scores = {key: len(words.intersection(data["keywords"])) for key, data in STYLES.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] else fallback

def plan(data, selected="auto"):
    if not isinstance(data.get("scenes"), list) or not data["scenes"]:
        raise ValueError("scenes must be a nonempty array")
    output = {"schema_version": 1, "topic": data.get("topic", ""), "format": data.get("format", "video"), "scenes": [], "warnings": []}
    if "timing_note" in data:
        output["timing_note"] = data["timing_note"]
    seen = set()
    for scene in data["scenes"]:
        if not isinstance(scene, dict) or not scene.get("id") or scene["id"] in seen:
            raise ValueError("Each scene needs a unique nonempty id")
        seen.add(scene["id"])
        duration = scene.get("duration_seconds")
        if not isinstance(duration, (int, float)) or isinstance(duration, bool) or duration <= 0:
            raise ValueError(f"Invalid duration for scene {scene['id']}")
        text = " ".join(str(scene.get(k, "")) for k in ("narration", "visual_intent"))
        requested = scene.get("style", selected)
        blender_style_ids = {item["id"] for item in blender_catalog().MANIFEST["entries"]
                             if item["category"] in blender_catalog().STYLE_CATEGORIES}
        blender_world_ids = {item["id"] for item in blender_catalog().MANIFEST["entries"]
                             if item["category"] == blender_catalog().WORLD_CATEGORY}
        blender_genre_ids = {item["id"] for item in blender_catalog().MANIFEST["entries"]
                             if item["category"] == blender_catalog().GENRE_CATEGORY}
        blender_era_ids = {item["id"] for item in blender_catalog().MANIFEST["entries"]
                           if item["category"] == blender_catalog().ERA_CATEGORY}
        blender_capability_ids = {item["id"] for item in blender_catalog().MANIFEST["entries"]
                                  if item["category"] in blender_catalog().CRAFT_CATEGORIES}
        implicit_blender_style = requested if requested in blender_style_ids else None
        implicit_blender_world = requested if requested in blender_world_ids else None
        implicit_blender_genre = requested if requested in blender_genre_ids else None
        implicit_blender_era = requested if requested in blender_era_ids else None
        implicit_blender_capability = requested if requested in blender_capability_ids else None
        if requested == "auto":
            style = ("cinematic-3d" if scene.get("blender_style") or scene.get("blender_subject")
                     or scene.get("blender_world") or scene.get("blender_genre")
                     or scene.get("blender_era") or scene.get("blender_capability")
                     else recommend(text + " " + data.get("topic", "")))
        else:
            style = ("cinematic-3d" if (implicit_blender_style or implicit_blender_world
                                      or implicit_blender_genre or implicit_blender_era
                                      or implicit_blender_capability)
                     else resolve(requested))
        definition = STYLES[style]
        renderer = definition["renderer"]
        available = renderer_executable(renderer) is not None
        planned = {
            "id": scene["id"], "duration_seconds": duration, "style": style,
            "label": definition["label"], "techniques": definition["techniques"],
            "renderer": renderer, "renderer_detected": available,
            "status": "planned_not_rendered" if available else "needs_renderer",
            "evidence": scene.get("evidence", []), "visual_intent": scene.get("visual_intent", ""),
        }
        if style == "cinematic-3d":
            explicit_blender_style = scene.get("blender_style", implicit_blender_style)
            if (implicit_blender_style and explicit_blender_style != implicit_blender_style):
                raise ValueError(f"Conflicting Blender styles for scene {scene['id']}")
            explicit_blender_world = scene.get("blender_world", implicit_blender_world)
            if implicit_blender_world and explicit_blender_world != implicit_blender_world:
                raise ValueError(f"Conflicting Blender worlds for scene {scene['id']}")
            explicit_blender_genre = scene.get("blender_genre", implicit_blender_genre)
            if implicit_blender_genre and explicit_blender_genre != implicit_blender_genre:
                raise ValueError(f"Conflicting Blender genres for scene {scene['id']}")
            explicit_blender_era = scene.get("blender_era", implicit_blender_era)
            if implicit_blender_era and explicit_blender_era != implicit_blender_era:
                raise ValueError(f"Conflicting Blender eras for scene {scene['id']}")
            explicit_blender_capability = scene.get("blender_capability",
                                                    implicit_blender_capability)
            if (implicit_blender_capability and
                    explicit_blender_capability != implicit_blender_capability):
                raise ValueError(f"Conflicting Blender capabilities for scene {scene['id']}")
            # This is a proposal for review; only proven examples return a builder.
            selection = blender_catalog().route(text + " " + data.get("topic", ""),
                                                explicit_blender_style,
                                                scene.get("blender_subject"),
                                                explicit_blender_world,
                                                explicit_blender_genre,
                                                explicit_blender_era,
                                                explicit_blender_capability)
            planned["blender"] = selection
            if not selection["render_method"]:
                planned["status"] = "needs_builder"
                output["warnings"].append(
                    f"No reviewed Blender builder matches scene {scene['id']} and its style")
        elif (scene.get("blender_style") or scene.get("blender_subject") or
              scene.get("blender_world") or scene.get("blender_genre") or
              scene.get("blender_era") or scene.get("blender_capability")):
            raise ValueError(f"Blender overrides require a cinematic-3d scene: {scene['id']}")
        # Keep the exact paired review material through style selection.
        for field in ("image", "title", "source", "narration", "silent_reason", "shots", "transition"):
            if field in scene:
                planned[field] = scene[field]
        output["scenes"].append(planned)
        if not available:
            warning = f"{renderer} executable not detected; scene {scene['id']} cannot be rendered by this planner"
            output["warnings"].append(warning)
    output["review_required"] = True
    return output

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    p = sub.add_parser("plan")
    p.add_argument("input")
    p.add_argument("--style", default="auto")
    p.add_argument("--output", required=True)
    args = parser.parse_args()
    if args.command == "list":
        print(json.dumps({"styles": STYLES, "aliases": ALIASES}, indent=2))
    else:
        source = json.loads(Path(args.input).read_text(encoding="utf-8"))
        result = plan(source, args.style)
        dest = Path(args.output)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {dest} ({len(result['scenes'])} scenes, {len(result['warnings'])} warnings)")

if __name__ == "__main__":
    main()
