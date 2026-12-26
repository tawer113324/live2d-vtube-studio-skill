"""Read-only inventory of a Cubism model and optional comparison with an installed copy."""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path, PureWindowsPath
import sys


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for buf in iter(lambda: stream.read(1024**2), b""):
            h.update(buf)
    return h.digest()


def inspect(path):
    if path.is_dir():
        matches = list(path.glob("*.model3.json"))
        if len(matches) != 1:
            raise ValueError(f"Expected one .model3.json in {path}. Specify the file itself.")
        path = matches[0]
    if not path.name.endswith(".model3.json") or not path.is_file():
        raise ValueError(f"Not a model descriptor: {path}")
    root = path.parent.resolve()
    files = {}

    def add(relative):
        if not isinstance(relative, str) or not relative or PureWindowsPath(relative).anchor or ":" in relative:
            raise ValueError(f"Invalid reference: {relative!r}")
        file = (root / relative.replace("\\","/")).resolve()
        if not file.is_relative_to(root) or not file.is_file() or file.stat().st_size == 0:
            raise ValueError(f"Missing, empty or external file: {relative}")
        files[file.relative_to(root).as_posix()] = sha(file)
        return file

    refs = load(add(path.name))["FileReferences"]
    moc = add(refs["Moc"])
    with moc.open("rb") as f:
        if f.read(4) != b"MOC3":
            raise ValueError("MOC3 header missing")
    if not refs["Textures"]:
        raise ValueError("No textures")
    for t in refs["Textures"]:
        add(t)
    for k in ("Physics","Pose","UserData","DisplayInfo"):
        if refs.get(k):
            load(add(refs[k]))
    motions = [m for group in refs.get("Motions",{}).values() for m in group]
    for entry in refs.get("Expressions",[]) + motions:
        load(add(entry["File"]))
        if entry.get("Sound"):
            add(entry["Sound"])
    vts = path.with_name(path.name[:-len(".model3.json")]+".vtube.json")
    profile = None
    if vts.is_file():
        if not vts.resolve().is_relative_to(root):
            raise ValueError("External profile")
        data = load(vts)
        ref = data["FileReferences"]
        if add(ref["Model"]) != path.resolve():
            raise ValueError("VTS points at another model")
        if ref.get("Icon"):
            add(ref["Icon"])
        profile = (data.get("ModelID"), sha(vts))
    print(root, len(files), "referenced files,", len(refs["Textures"]), "textures,",
          len(motions), "motion entries, profile:", "present" if profile else "not found by stem")
    return files, profile


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("model",type=Path)
    parser.add_argument("--against",type=Path,help="Compare the same layout, ignoring saved profile preferences")
    args = parser.parse_args()
    base, a = inspect(args.model)
    if args.against:
        other, b = inspect(args.against)
        diff = sorted(k for k in base.keys() | other.keys() if base.get(k) != other.get(k))
        if a != b:
            if not (a and b) or a[0] != b[0]:
                diff.append("VTube profile presence or ModelID")
            else:
                print("Profile contents differ. Preserve live settings and inspect routes separately.")
        if diff:
            raise ValueError("Differences: " + ", ".join(diff))
        print("Referenced files match byte for byte.")


if __name__ == "__main__":
    try:
        main()
    except (OSError,ValueError,TypeError,KeyError) as e:
        sys.exit(f"Inventory failed: {e}")
