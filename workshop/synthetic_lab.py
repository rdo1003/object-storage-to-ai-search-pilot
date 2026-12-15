"""Generate workshop snapshots or check an Azure AI Search JSON export offline."""

import argparse
import json
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit


INITIAL = {
    "update.txt": "orchard copper lantern",
    "rename.txt": "harbor quartz compass",
    "delete.txt": "meadow silver kite",
}
ADDED = {**INITIAL, "update.txt": "orchard amber lantern", "new.txt": "alpine violet map"}
RENAMED = {name: text for name, text in ADDED.items() if name != "rename.txt"}
RENAMED["renamed.txt"] = ADDED["rename.txt"]
SNAPSHOTS = {
    "initial": INITIAL,
    "add-update": ADDED,
    "rename": RENAMED,
    "delete": {name: text for name, text in RENAMED.items() if name != "delete.txt"},
}


def generate(output: Path) -> None:
    output.mkdir()
    for stage, files in SNAPSHOTS.items():
        directory = output / stage
        directory.mkdir()
        for name, text in sorted(files.items()):
            (directory / name).write_bytes((text + "\n").encode("utf-8"))


def check_export(export: object, stage: str, shortcut: str) -> list[str]:
    if not isinstance(export, dict) or not isinstance(export.get("value"), list):
        raise ValueError("Expected a Search response object with a 'value' array.")
    rows = export["value"]
    count = export.get("@odata.count")
    if (
        type(count) is not int
        or count != len(rows)
        or export.get("@odata.nextLink")
        or export.get("@search.nextPageParameters")
    ):
        raise ValueError("Expected a complete, unfiltered Search response with count enabled.")

    expected = SNAPSHOTS[stage]
    errors = []
    seen_names = set()
    seen_keys = set()
    fields = ("id", "metadata_storage_name", "metadata_storage_path", "content")
    for number, row in enumerate(rows, start=1):
        if not isinstance(row, dict) or any(
            not isinstance(row.get(field), str) or not row[field].strip() for field in fields
        ):
            errors.append(f"Row {number}: missing or empty key, name, path, or content.")
            continue
        key, name, path, content = (row[field] for field in fields)
        try:
            uri = urlsplit(path)
        except ValueError:
            errors.append(f"Row {number}: invalid path URI.")
            continue
        parts = unquote(uri.path).split("/")
        if uri.scheme != "https" or not uri.hostname or parts[-3:] != ["Files", shortcut, name]:
            errors.append(f"Row {number}: path does not match the file at the shortcut root.")
            continue
        if name in seen_names or key in seen_keys:
            errors.append(f"Row {number}: duplicate file name or key.")
        seen_names.add(name)
        seen_keys.add(key)
        if name not in expected:
            errors.append(f"Unexpected or stale file: {name}")
        elif " ".join(content.split()) != expected[name]:
            errors.append(f"Incorrect or stale content: {name}")
    errors.extend(f"Missing file: {name}" for name in sorted(expected.keys() - seen_names))
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    fixtures = commands.add_parser("generate", help="Write snapshots to a new directory.")
    fixtures.add_argument("output", type=Path)
    checker = commands.add_parser("check", help="Compare a full Search export to a snapshot.")
    checker.add_argument("export", type=Path)
    checker.add_argument("--stage", choices=SNAPSHOTS, required=True)
    checker.add_argument("--shortcut", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            generate(args.output)
            print(f"Wrote {len(SNAPSHOTS)} snapshots to {args.output}")
        else:
            export = json.loads(args.export.read_text(encoding="utf-8-sig"))
            errors = check_export(export, args.stage, args.shortcut)
            if errors:
                print("\n".join(errors), file=sys.stderr)
                return 1
            print(f"Export matches the {args.stage} snapshot.")
    except (OSError, ValueError) as error:
        print(f"{args.command}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
