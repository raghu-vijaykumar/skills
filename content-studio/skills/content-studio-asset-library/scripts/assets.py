"""Reusable visual assets. Discovery is not approval. Only local, pinned bytes can pass."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import urllib.parse
import urllib.request

SKILLS = Path(__file__).resolve().parents[2]
POLICY = "visual-reuse-v1"
KINDS = ("model", "material", "hdri", "image", "animation", "rig", "environment", "prop", "character")
BASE = ("provenance", "integrity", "appearance", "style", "fitness")
EXTRA = {"model": ("geometry", "scale"), "prop": ("geometry", "scale"),
         "character": ("geometry", "scale", "identity"), "environment": ("geometry", "scale"),
         "material": ("mapping",), "hdri": ("lighting",), "rig": ("joints", "deformation"),
         "animation": ("motion", "continuity"), "image": ("resolution",)}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def label(value):
    require(isinstance(value, str) and value.strip() and value.strip().lower() not in
            {"unknown", "pending", "todo", "tbd", "n/a"}, "Missing or unresolved text")
    return value.strip()


def slug(value):
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,99}(?:\.[a-zA-Z0-9_-]+)*", label(value))
            and value == value.strip(), "Invalid asset ID or version")
    return value


def path(base, name):
    target = (base / name).resolve()
    require(target.is_relative_to(base.resolve()) and target != base.resolve()
            and not Path(name).is_absolute(), "Asset path escapes its root")
    return target


def sha(file):
    require(file.is_file() and file.stat().st_size > 0, f"Missing or empty asset evidence: {file}")
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()


def unique(pairs):
    result = {}
    for key, val in pairs:
        require(key not in result, f"Duplicate field or rating: {key}")
        result[key] = val
    return result


def read(file):
    return json.loads(file.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def create(file, data):
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


def channel(root):
    # Nested shots and studies share their channel's durable catalog.
    return next((p.parent for p in root.parents if p.name == "drafts"), root)


def library(root):
    return path(channel(root), "assets/reuse")


def criteria(kind):
    return BASE + EXTRA[kind]


def validate(root, row):
    require(row["policy"] == POLICY, "Recheck asset under current rubric")
    slug(row["id"])
    slug(row["version"])
    require(row["kind"] in KINDS, "Unsupported asset kind")
    for field in ("title", "source", "creator", "style", "use", "reviewer"):
        label(row[field])
    require(isinstance(row["tags"], list) and all(label(x) for x in row["tags"]), "Invalid tags")
    require(row["rights"] in ("owned", "CC0", "CC-BY", "licensed"), "Unverified rights")
    if row["rights"] == "CC-BY":
        label(row["credit"])
    require(row["cleared"] is True, "Rights not cleared for the declared use")
    for field in ("file", "rights_evidence"):
        require(sha(path(root, row[field])) == row[field + "_sha256"], f"Changed {field}")
    ratings = row["ratings"]
    require(set(criteria(row["kind"])) <= ratings.keys(), "Missing applicable asset ratings")
    checked = {}
    for axis, item in ratings.items():
        label(axis)
        score = item["score"]
        require(type(score) in (int, float) and math.isfinite(score) and 4.5 <= score <= 5
                and item["defect"] is False, f"{axis}: unresolved or below 4.5/5")
        label(item["observation"])
        label(item["location"])
        file = path(root, item["evidence"])
        if file not in checked:
            checked[file] = sha(file)
        require(checked[file] == item["sha256"], f"{axis}: changed evidence")
    for rel, expected in row.get("dependencies", {}).items():
        require(sha(path(root, rel)) == expected, f"Changed dependency: {rel}")
    return min(x["score"] for x in ratings.values())


def register(root, report):
    # Preserve relative dependencies of packages. Never execute a downloaded script.
    row = read(report)
    source = report.parent
    weakest = validate(source, row)
    folder = path(library(root), row["id"] + "/" + row["version"])
    folder.mkdir(parents=True, exist_ok=False)
    files = {row["file"], row["rights_evidence"], *row.get("dependencies", {}),
             *(r["evidence"] for r in row["ratings"].values())}
    try:
        for name in files:
            out = path(folder, name)
            out.parent.mkdir(parents=True, exist_ok=True)
            with path(source, name).open("rb") as inp, out.open("xb") as dst:
                shutil.copyfileobj(inp, dst)
        validate(folder, row)
        create(folder / "record.json", row)
    except Exception:
        # This call exclusively created the version. Never remove an existing catalog.
        shutil.rmtree(folder)
        raise
    return {"version": str(folder), "minimum": weakest, "sha256": row["file_sha256"]}


def terms(text):
    return set(re.findall(r"[^\W_]+", text.casefold()))


def match(query, row):
    words = terms(" ".join([str(row.get(k, "")) for k in
                           ("id", "title", "name", "description", "kind", "category")] + row.get("tags", [])))
    return terms(query) <= words


def local(root, request):
    found = {}
    folder = library(root)
    for file in sorted(folder.glob("*/*/record.json")):
        row = read(file)
        if row["kind"] != request["kind"] or not match(request["query"], row):
            continue
        key = "library/" + slug(row["id"]) + "/" + slug(row["version"])
        require(file.parent == path(folder, key[8:]) and key not in found, "Unexpected asset version path")
        candidate = dict(title=row["title"], record=sha(file), source=row["source"],
                         rights=row["rights"], credit=row.get("credit", ""), file=row["file_sha256"])
        try:
            candidate["minimum"] = validate(file.parent, row)
            candidate["state"] = ("eligible" if all(row[k] == request[k] for k in ("style", "use"))
                                  else "review-use")
        except (OSError, ValueError, KeyError, TypeError):
            candidate["state"] = "stale"
        found[key] = candidate
    # Search legacy indexes without promoting experimental geometry or stock by name.
    for provider, index in (("channel", channel(root) / "assets/3d/library/index.json"),
                            ("studio", SKILLS.parent / "assets/catalog.json"),
                            ("stock", SKILLS / "content-studio-video/stock-library/assets/catalogue.json")):
        if not index.is_file():
            continue
        for row in read(index)["assets"]:
            if row.get("kind") in ("sfx", "audio", "music") or not match(request["query"], row):
                continue
            key = provider + "/" + row["id"] + "/" + row.get("version", "original")
            require(key not in found, f"Duplicate catalog ID: {key}")
            found[key] = dict(title=row.get("name", row.get("title", row["id"])),
                              status=row.get("status", "unverified"), state="review-source",
                              record=digest(row), manifest=row.get("manifest", row.get("relative_path", row.get("source"))))
    return found


def remote_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "ContentStudioAssets/1.0 (visual asset search)"})
    with urllib.request.urlopen(req, timeout=18) as response:
        data = response.read(16_000_001)
    require(len(data) <= 16_000_000, "Incomplete provider response")
    return json.loads(data)


def external(request):
    # The Poly Haven catalog is filtered locally. Only a generic public material
    # keyword is sent to ambientCG. No files, draft names, style or use are uploaded.
    query, kind = request["query"], request["kind"]
    topic = {"material": "textures", "hdri": "hdris"}.get(kind, "models")
    rows = remote_json("https://api.polyhaven.com/assets?t=" + topic)
    require(isinstance(rows, dict) and rows, "Poly Haven unavailable")
    candidates = {}
    for key, item in rows.items():
        row = dict(id=key, title=item["name"], description=item.get("description", ""),
                   category=item.get("category", ""), tags=item.get("tags", []) + item.get("categories", []))
        if match(query, row):
            candidates["polyhaven/" + key] = dict(title=row["title"], rights="CC0", state="review-source",
                                                  source="https://polyhaven.com/a/" + slug(key))
    providers = ["Poly Haven"]
    if kind == "material":
        providers.append("ambientCG")
        offset = 0
        while True:
            args = urllib.parse.urlencode(dict(q=query, type="Material", limit=100, offset=offset))
            page = remote_json("https://ambientcg.com/api/v2/full_json?" + args)
            items = page["foundAssets"]
            require(isinstance(items, list) and type(page["numberOfResults"]) is int
                    and 0 <= page["numberOfResults"] <= 1000, "Incomplete search. Narrow the public keyword")
            for item in items:
                key = slug(item["assetId"])
                require("ambientcg/" + key not in candidates, "Inconsistent ambientCG pagination")
                candidates["ambientcg/" + key] = dict(title=key, state="review-source", rights="CC0",
                                                     source="https://ambientcg.com/view?id=" + key)
            offset += len(items)
            if offset >= page["numberOfResults"]:
                break
            require(items, "Incomplete ambientCG search")
    return {"providers": providers, "matches": candidates}


def search(root, request, broaden=False, local_only=False):
    for field in ("subject", "query", "use", "style"):
        label(request[field])
    require(terms(request["query"]) and request["kind"] in KINDS, "Invalid query or asset kind")
    hits = local(root, request)
    result = dict(policy=POLICY, request=request, local=hits)
    if not local_only and (broaden or not any(r["state"] == "eligible" for r in hits.values())):
        result["external"] = external(request)
    return result


def decide(root, record):
    report, decision = record["search"], record["decision"]
    request = report["request"]
    for field in ("subject", "query", "use", "style"):
        label(request[field])
    require(request["kind"] in KINDS and terms(request["query"]) and
            report["policy"] == POLICY and report["local"] == local(root, request),
            "Local results changed. Search again before proceeding")
    selection = decision["select"]
    label(decision["reviewer"])
    label(decision["reason"])
    hits = report["local"]
    if selection in hits:
        picked = hits[selection]
        require(picked["state"] == "eligible", "Register and verify the exact version and use first")
        base = path(library(root), selection[8:])
        row = read(base / "record.json")
        return dict(action="reuse", asset=selection, path=str(path(base, row["file"])),
                    sha256=picked["file"], minimum=picked["minimum"], credit=picked["credit"])
    require(selection == "generate", "Unknown selection")
    remote = report.get("external")
    require(remote and remote["providers"] == (["Poly Haven", "ambientCG"] if request["kind"] == "material"
                                                else ["Poly Haven"]), "Complete external search before generation")
    all_hits = {**hits, **remote["matches"]}
    require(not any(x["state"] == "stale" for x in hits.values()), "Resolve stale local evidence first")
    require(set(decision["reject"]) == set(all_hits), "Explain every candidate rejection before generation")
    for key in all_hits:
        label(decision["reject"][key])
    label(decision["why_not_adapt"])
    return dict(action="generate", reviewed=len(all_hits), status="source-only")


def lock(root, request, decision):
    # Re-run discovery instead of trusting an editable list claiming zero matches.
    report = search(root, request, broaden=decision["select"] == "generate")
    record = dict(search=report, decision=decision)
    result = decide(root, record)
    key = digest(record)
    dest = path(root, ".content-studio/assets/" + key + ".json")
    if dest.exists():
        require(read(dest) == record, "Conflicting search receipt")
    else:
        create(dest, record)
    return dict(result, pin=key)


def resolve(root, pin, subject=None):
    require(isinstance(pin, str) and re.fullmatch("[0-9a-f]{64}", pin), "Missing asset search pin")
    record = read(path(root, ".content-studio/assets/" + pin + ".json"))
    require(digest(record) == pin, "Changed asset search receipt")
    if subject is not None:
        require(record["search"]["request"]["subject"] == subject, "Search receipt belongs to another asset")
    return dict(decide(root, record), kind=record["search"]["request"]["kind"],
                reason=record["decision"]["reason"], reviewer=record["decision"]["reviewer"])


def subjects(plan):
    # Source a complete assembly once. Its parts still get their own authored checks.
    inv = plan.get("authored_review", {}).get("inventory", {})
    children = {part for row in inv.get("assemblies", []) for part in row["parts"]}
    speech = {x["id"] for x in inv.get("detailed_reviews", []) if x["structure"] == "speech"}
    ids = set(inv.get("ids", [])) - children - speech
    if plan.get("kind") == "design":
        ids.update(plan.get("designs", {}))
    for step in plan.get("steps", []):
        for field in ("generate_assets", "reuse_assets"):
            values = step.get(field, [])
            require(isinstance(values, list), "List asset IDs in " + field)
            ids.update(label(name) for name in values)
        if "cloud" in step:
            ids.add(label(step["cloud"]["character"]))
    return ids


def gate(root, plan):
    pins = plan.get("asset_library", {})
    require(isinstance(pins, dict), "Map each asset ID to its search pin")
    missing = subjects(plan) - pins.keys()
    require(not missing, "Missing asset-library search for " + ", ".join(sorted(missing)))
    choices = {label(name): resolve(root, pin, name) for name, pin in pins.items()}
    if plan.get("kind") == "design":
        for name in plan["designs"]:
            require(choices[name]["kind"] == "image", "Search for a design sheet as an image")
    for step in plan.get("steps", []):
        generate = step.get("generate_assets", [])
        for name in step.get("reuse_assets", []):
            require(choices[name]["action"] == "reuse", f"{name}: pin a reviewed reusable asset")
        if "cloud" in step:
            actor = step["cloud"]["character"]
            require(choices[actor]["kind"] in ("character", "model"), "Search for character geometry before cloud generation")
            generate = [*generate, actor]
        if plan.get("kind") == "design" and step.get("method_id") == "character-prompt":
            # I02 also reviews existing sheets. Default to creation for all named designs.
            generate = step.get("generate_assets", sorted(plan["designs"]))
            require(generate or not step.get("command"), "A review-only step cannot launch a generator")
            require(set(generate) <= plan["designs"].keys(), "Unknown generated design")
            for name in plan["designs"].keys() - set(generate):
                require(choices[name]["action"] == "reuse", f"{name}: require a verified existing sheet")
        elif step.get("method_id") in ("character-prompt", "hunyuan-omni-point", "colab-t4-multiview"):
            require(generate, "Name assets to generate")
        for name in generate:
            require(choices.get(name, {}).get("action") == "generate",
                    f"{name}: first search or reuse the pinned asset instead of generating")
    return choices


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Unexpected asset redirect")


def fetch(key, variant, destination, cap):
    """Stage an explicitly selected official Poly Haven file and all declared dependencies."""
    slug(key)
    kind, size, fmt = variant.split("/")
    node = remote_json("https://api.polyhaven.com/files/" + key)[slug(kind)][slug(size)][slug(fmt)]
    targets = {**node.get("include", {}), key + "." + slug(fmt): node}
    total = sum(x["size"] for x in targets.values())
    require(0 < total <= cap and all(type(x["size"]) is int and x["size"] > 0 for x in targets.values()),
            "Package exceeds byte budget or is invalid")
    require(not destination.exists(), "Use a new candidate folder")
    destination.mkdir(parents=True, exist_ok=False)
    hashes = {}
    try:
        client = urllib.request.build_opener(NoRedirect())
        for name, item in targets.items():
            url = urllib.parse.urlsplit(item["url"])
            require(url.scheme == "https" and url.netloc == "dl.polyhaven.org"
                    and url.path.startswith("/file/ph-assets/"), "Unexpected asset host")
            require(all(re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]*", part) for part in name.split("/")),
                    "Unsafe package filename")
            file = path(destination, name)
            file.parent.mkdir(parents=True, exist_ok=True)
            # Compare the provider transfer checksum, then pin a local SHA-256.
            check = hashlib.md5(usedforsecurity=False)
            req = urllib.request.Request(item["url"], headers={"User-Agent": "ContentStudioAssets/1.0"})
            with client.open(req, timeout=30) as src, file.open("xb") as dst:
                while chunk := src.read(1024 * 512):
                    require(dst.tell() + len(chunk) <= item["size"], "Unexpected download size")
                    check.update(chunk)
                    dst.write(chunk)
            require(file.stat().st_size == item["size"] and check.hexdigest() == item["md5"],
                    "Incomplete or changed provider file")
            hashes[name] = sha(file)
        source = dict(provider="Poly Haven", source="https://polyhaven.com/a/" + key, rights="CC0",
                      license="https://polyhaven.com/license", variant=variant, status="unreviewed",
                      file=key + "." + fmt, file_sha256=hashes.pop(key + "." + fmt), dependencies=hashes)
        create(destination / "source.json", source)
        return source
    except BaseException:
        shutil.rmtree(destination)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", required=True, type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("search", "lock"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--subject", required=True, help="Exact plan inventory ID")
        cmd.add_argument("--query", required=True, help="Public search terms only")
        cmd.add_argument("--kind", choices=KINDS, required=True)
        cmd.add_argument("--style", required=True)
        cmd.add_argument("--use", required=True)
        if name == "lock":
            cmd.add_argument("--decision", type=Path, required=True)
        else:
            cmd.add_argument("--local-only", action="store_true")
            cmd.add_argument("--broaden", action="store_true")
    commands.add_parser("register").add_argument("report", type=Path)
    download = commands.add_parser("fetch")
    download.add_argument("polyhaven_id")
    download.add_argument("variant", help="Example: gltf/1k/gltf")
    download.add_argument("destination", type=Path)
    download.add_argument("--max-bytes", type=int, default=128 * 1024 * 1024)
    commands.add_parser("resolve").add_argument("pin")
    commands.add_parser("subjects").add_argument("plan", type=Path)
    commands.add_parser("template").add_argument("kind", choices=KINDS)
    args = parser.parse_args()
    root = args.folder.resolve()
    require(root.is_dir(), "Missing draft directory")
    if args.command == "register":
        result = register(root, args.report.resolve())
    elif args.command == "fetch":
        result = fetch(args.polyhaven_id, args.variant, args.destination, args.max_bytes)
    elif args.command == "template":
        result = dict(policy=POLICY, id="", version="", kind=args.kind, title="", tags=[], style="", use="",
                      creator="", source="", rights="", credit="", cleared=False, reviewer="", file="",
                      file_sha256="", rights_evidence="", rights_evidence_sha256="", dependencies={},
                      ratings={k: dict(score=None, defect=None, evidence="", sha256="", location="",
                                       observation="") for k in criteria(args.kind)})
    elif args.command == "resolve":
        result = resolve(root, args.pin)
    elif args.command == "subjects":
        result = sorted(subjects(read(args.plan)))
    else:
        request = {k: vars(args)[k] for k in ("subject", "kind", "query", "style", "use")}
        if args.command == "search":
            result = search(root, request, args.broaden, args.local_only)
        else:
            result = lock(root, request, read(args.decision))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError) as exc:
        raise SystemExit(f"Asset review open: {exc}")
