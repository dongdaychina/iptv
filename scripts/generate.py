#!/usr/bin/env python3
"""Build a combined IPTV playlist and per-country playlists from streams/*.m3u."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "streams"
OUTPUT_DIR = ROOT / "dist"
COUNTRY_DIR = OUTPUT_DIR / "countries"

def read_playlist(path: Path):
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except UnicodeDecodeError as exc:
        raise ValueError(f"{path}: file must be UTF-8 encoded") from exc

    # Ignore blank lines and comments other than EXTINF; retain stream directives.
    entries = []
    current_extinf = None
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#EXTM3U"):
            continue
        if line.startswith("#EXTINF:"):
            if current_extinf is not None:
                raise ValueError(f"{path}: an #EXTINF line has no URL before the next #EXTINF")
            current_extinf = line
            continue
        if line.startswith("#"):
            # Preserve per-entry directives (e.g. #EXTVLCOPT) after EXTINF.
            if current_extinf is not None:
                entries.append(line)
            continue
        if current_extinf is None:
            raise ValueError(f"{path}: found a URL without a preceding #EXTINF: {line}")
        entries.extend([current_extinf, line])
        current_extinf = None

    if current_extinf is not None:
        raise ValueError(f"{path}: final #EXTINF line has no URL")
    if not entries:
        raise ValueError(f"{path}: no channel entries found")
    return entries

def main():
    if not SOURCE_DIR.is_dir():
        print("Missing streams/ directory", file=sys.stderr)
        return 1

    sources = sorted(SOURCE_DIR.glob("*.m3u"))
    if not sources:
        print("No .m3u source files found in streams/", file=sys.stderr)
        return 1

    playlists = {}
    errors = []
    for path in sources:
        code = path.stem.lower()
        if not re.fullmatch(r"[a-z0-9_-]+", code):
            errors.append(f"{path.name}: use a simple filename such as cn.m3u or vn.m3u")
            continue
        try:
            playlists[code] = read_playlist(path)
        except ValueError as exc:
            errors.append(str(exc))

    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    COUNTRY_DIR.mkdir(parents=True, exist_ok=True)

    combined = ["#EXTM3U"]
    for code in sorted(playlists):
        combined.extend(playlists[code])
        (COUNTRY_DIR / f"{code}.m3u").write_text(
            "#EXTM3U\n" + "\n".join(playlists[code]) + "\n",
            encoding="utf-8"
        )

    # Remove stale per-country outputs if a source file was deleted.
    for old_file in COUNTRY_DIR.glob("*.m3u"):
        if old_file.stem not in playlists:
            old_file.unlink()

    (OUTPUT_DIR / "index.m3u").write_text(
        "\n".join(combined) + "\n", encoding="utf-8"
    )
    print(f"Generated index.m3u and {len(playlists)} country playlist(s).")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
