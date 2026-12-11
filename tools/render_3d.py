#!/usr/bin/env python3
"""Regenerate the U-till 3D renders from the KiCad board.

Run by .githooks/pre-commit, but safe to run by hand:

    python3 tools/render_3d.py          # render only if the top view changed
    python3 tools/render_3d.py --force  # always re-render
    python3 tools/render_3d.py --check  # report what would happen, render nothing

Rule: the top view is the gate. If a fresh top-view render is visually
identical to the committed one, nothing is written. Otherwise all three
views are re-rendered and replaced in place, and the rotating turntable GIF
frames are rendered too (one frame per step around the board).

The gate always runs. A clean git checkout is not proof that the committed
renders are current: the board can be committed without them, which is
exactly the state a CI checkout starts from.

Needs: kicad-cli (KiCad 9+), python3 + Pillow. ~15-20 s for the top-view
check; ~4-5 min when all three views and the 60 GIF frames need re-rendering.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

# --- paths (repo-relative; the hook runs from the repo root) ----------------
REPO = Path(__file__).resolve().parent.parent
BOARD = REPO / "HARDWARE" / "Kicadfiles" / "u-till" / "u-till.kicad_pcb"
IMAGES = REPO / "Images"
TOP = IMAGES / "u-till-render-top.png"
BOTTOM = IMAGES / "u-till-render-bottom.png"
ISO = IMAGES / "u-till-render-iso.png"
ROTATE = {
    "light": IMAGES / "u-till-render-rotate-light.gif",
    "dark": IMAGES / "u-till-render-rotate-dark.gif",
}

# --- render settings --------------------------------------------------------
LONG_EDGE = 1080          # largest image dimension, per user request
TOP_RATIO = (7, 11)       # U-till is a 56 x 88 mm portrait board
ISO_RATIO = (4, 3)
ZOOM_TOP = 1.0            # fill the frame without clipping
ZOOM_ISO = 1.15
PRESET = "follow_plot_settings"
QUALITY = "high"
ROTATE_ISO = "-45,0,45"

# --- rotating GIF (the README turntable) -------------------------------------
ROTATE_FRAMES = 60            # one frame per 6 degrees
ROTATE_CANVAS = (500, 500)    # square: the board sweeps a circle when turning
ROTATE_ZOOM = 0.4             # fits the diagonal at every yaw angle (0.7 clipped)
ROTATE_QUALITY = "basic"      # 60 frames must stay cheap in the pre-commit hook
ROTATE_DELAY_MS = 70          # ~4.2 s per revolution
ROTATE_PAD = 10               # pixels of margin around the union of the frames

# Pixels whose strongest channel differs by <= DIFF_FLOOR are ignored as
# render noise. A change below MIN_CHANGED pixels is not visible to a human.
DIFF_FLOOR = 12
MIN_CHANGED = 600          # ~0.05 % of a 1080 x 1080 image


def dims(ratio: tuple[int, int]) -> tuple[int, int]:
    """Scale a ratio so the long edge is LONG_EDGE."""
    w, h = ratio
    if w >= h:
        return LONG_EDGE, round(LONG_EDGE * h / w)
    return round(LONG_EDGE * w / h), LONG_EDGE


def find_kicad_cli() -> str:
    found = shutil.which("kicad-cli")
    if not found:
        sys.exit(
            "render_3d: kicad-cli not found on PATH.\n"
            "  If this ran from a Flatpak app (GitKraken), the hook needs\n"
            "  'flatpak-spawn --host' permission: flatpak override --user \\\n"
            "    --talk-name=org.freedesktop.Flatpak com.axosoft.GitKraken"
        )
    return found


def run_render(
    out: Path,
    width: int,
    height: int,
    quality: str,
    zoom: float,
    side: str | None = None,
    rotate: str | None = None,
) -> None:
    cmd = [
        find_kicad_cli(), "pcb", "render", str(BOARD),
        "-o", str(out),
        "-w", str(width), "-h", str(height),
        "--quality", quality,
        "--preset", PRESET,
        "--use-board-stackup-colors",   # black mask + HASL pads, as fabricated
        "--background", "transparent",
        "--zoom", str(zoom),
    ]
    if side:
        cmd += ["--side", side]
    if rotate:
        cmd += ["--rotate", rotate]

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    if proc.returncode != 0 or not out.exists():
        sys.stderr.write(
            "render_3d: kicad-cli failed\n"
            f"  command: {' '.join(cmd)}\n"
            f"  stdout: {proc.stdout.strip()[-2000:]}\n"
            f"  stderr: {proc.stderr.strip()[-2000:]}\n"
        )
        sys.exit(1)


def render(out: Path, side: str | None, rotate: str | None) -> None:
    w, h = dims(TOP_RATIO if side in ("top", "bottom") else ISO_RATIO)
    run_render(out, w, h, QUALITY, ZOOM_TOP if side in ("top", "bottom") else ZOOM_ISO, side, rotate)


def write_webp(src: Path, dst: Path) -> None:
    """Write the WebP twin the website links to (small, fast first paint)."""
    with Image.open(src) as im:
        im.save(dst, "WEBP", quality=82, method=6)


def render_rotation(tmpdir: Path) -> list[Path]:
    """Render the turntable frames: one full turn in ROTATE_FRAMES steps."""
    frames = []
    for i in range(ROTATE_FRAMES):
        angle = 360 * i / ROTATE_FRAMES
        out = tmpdir / f"rotate-{i:02d}.png"
        run_render(
            out, ROTATE_CANVAS[0], ROTATE_CANVAS[1], ROTATE_QUALITY,
            ROTATE_ZOOM, rotate=f"-45,{-angle:.1f},45",
        )
        frames.append(out)
    return frames


def build_rotation_gif(frames: list[Path]) -> None:
    """Assemble the frames into transparent light/dark README turntable GIFs."""
    rgba_frames = []
    for path in frames:
        with Image.open(path) as im:
            rgba_frames.append(im.convert("RGBA"))

    union = None
    for im in rgba_frames:
        box = im.getchannel("A").getbbox()
        if box is None:
            continue
        union = box if union is None else (
            min(union[0], box[0]), min(union[1], box[1]),
            max(union[2], box[2]), max(union[3], box[3]),
        )
    width, height = rgba_frames[0].size
    if union is None:
        union = (0, 0, width, height)
    crop = (
        max(0, union[0] - ROTATE_PAD), max(0, union[1] - ROTATE_PAD),
        min(width, union[2] + ROTATE_PAD), min(height, union[3] + ROTATE_PAD),
    )

    # Threshold alpha to avoid anti-aliased halo on any background.
    # Opaque pixels keep their rendered RGB; transparent pixels are zeroed so
    # they don't pollute the shared palette.
    prepared = []
    for im in rgba_frames:
        im = im.crop(crop)
        r, g, b, a = im.split()
        a = a.point(lambda p: 255 if p >= 128 else 0)
        zero = Image.new("L", im.size, 0)
        clear = a.point(lambda p: 255 if p == 0 else 0)
        r = Image.composite(zero, r, clear)
        g = Image.composite(zero, g, clear)
        b = Image.composite(zero, b, clear)
        prepared.append(Image.merge("RGBA", (r, g, b, a)))

    # Shared palette across all frames: 255 content colors + 1 transparent index.
    strip = Image.new("RGBA", (prepared[0].width, prepared[0].height * len(prepared)))
    for i, frame in enumerate(prepared):
        strip.paste(frame, (0, i * frame.height))
    rgb_strip = Image.new("RGB", strip.size, (0, 0, 0))
    rgb_strip.paste(strip.convert("RGB"), mask=strip.getchannel("A"))
    palette_src = rgb_strip.quantize(colors=255, method=Image.Quantize.MEDIANCUT)

    transparent_index = 255
    gif_frames = []
    for frame in prepared:
        rgb = Image.new("RGB", frame.size, (0, 0, 0))
        rgb.paste(frame.convert("RGB"), mask=frame.getchannel("A"))
        p = rgb.quantize(palette=palette_src, dither=Image.Dither.NONE)
        pal = p.getpalette() or []
        if len(pal) < 768:
            pal = pal + [0] * (768 - len(pal))
        p.putpalette(pal)
        trans = Image.new("P", p.size, transparent_index)
        trans.putpalette(pal)
        p = Image.composite(p, trans, frame.getchannel("A"))
        gif_frames.append(p)

    # Both light/dark files are the same transparent artwork (mirrors the
    # header SVG pair) so the README <picture> theme switch still works.
    for name, dst in ROTATE.items():
        gif_frames[0].save(
            dst,
            save_all=True,
            append_images=gif_frames[1:],
            duration=ROTATE_DELAY_MS,
            loop=0,
            optimize=True,
            disposal=2,
            transparency=transparent_index,
        )
        print(f"render_3d: wrote {dst.relative_to(REPO)} ({dst.stat().st_size // 1024} KiB)")


def changed(a: Path, b: Path) -> bool:
    """True if the two images differ by a visible amount."""
    with Image.open(a) as ia, Image.open(b) as ib:
        if ia.size != ib.size:
            return True
        diff = ImageChops.difference(ia.convert("RGBA"), ib.convert("RGBA"))
    bands = diff.split()
    strongest = bands[0]
    for band in bands[1:]:
        strongest = ImageChops.lighter(strongest, band)
    return sum(strongest.histogram()[DIFF_FLOOR + 1:]) >= MIN_CHANGED


def prune_orphans() -> None:
    """Delete tracked render images this script no longer produces."""
    keep = {p.name for p in (TOP, BOTTOM, ISO)}
    keep |= {p.with_suffix(".webp").name for p in (TOP, BOTTOM, ISO)}
    keep |= {p.name for p in ROTATE.values()}
    proc = subprocess.run(
        ["git", "ls-files", "-z", "--", str(IMAGES)],
        cwd=REPO, capture_output=True, text=True,
    )
    for entry in proc.stdout.split("\0"):
        if not entry:
            continue
        rel = Path(entry)
        if rel.parent != IMAGES.relative_to(REPO) or "render" not in rel.name.lower():
            continue
        if not rel.name.startswith("u-till-render-"):
            continue
        if rel.name in keep:
            continue
        (REPO / rel).unlink(missing_ok=True)
        print(f"render_3d: removed stale {rel} (no longer generated)")


def check_readme_images() -> list[str]:
    """README must never point at an image that is not in the repo."""
    readme = REPO / "README.md"
    if not readme.exists():
        return []
    text = readme.read_text(encoding="utf-8", errors="replace")
    refs = re.findall(r'(?:src="|srcset="|\]\()\.?/?(Images/[^")\s]+)', text)
    return [r for r in refs if not (REPO / r).exists()]


def missing_models() -> list[str]:
    """3D models the board refers to but cannot find on this machine.

    A render with models missing silently produces a bare-board picture, so
    refuse to write anything instead of committing a degraded image.
    """
    text = BOARD.read_text(encoding="utf-8", errors="replace")
    refs = re.findall(r'\(model "([^"]+)"', text)
    # The board refers to a few vendor models that are not in the system
    # KiCad package. Like Lamoka1-DEV-Brain, keep tracked copies under the
    # project's components/3dmodels and resolve system-model refs there first.
    local_models = BOARD.parent / "components" / "3dmodels"
    vars = {
        "KIPRJMOD": Path(os.environ.get("KIPRJMOD", str(BOARD.parent))),
        "KICAD10_3DMODEL_DIR": Path(os.environ.get("KICAD10_3DMODEL_DIR", "/usr/share/kicad/3dmodels")),
        "KICAD9_3DMODEL_DIR": Path(os.environ.get("KICAD9_3DMODEL_DIR", "/usr/share/kicad/3dmodels")),
        "KICAD8_3DMODEL_DIR": Path(os.environ.get("KICAD8_3DMODEL_DIR", "/usr/share/kicad/3dmodels")),
        "KISYSMOD": Path(os.environ.get("KISYSMOD", "/usr/share/kicad/3dmodels")),
    }
    for env, path in vars.items():
        if not path.exists():
            print(f"render_3d: warning: {env} points at a missing dir: {path}")
    missing = []
    for ref in set(refs):
        path = ref
        if "${KICAD10_3DMODEL_DIR}" in path or "${KICAD9_3DMODEL_DIR}" in path:
            # prefer the tracked in-repo copy, fall back to the system package
            stem = Path(path).name
            local = local_models / stem
            if local.exists():
                continue
        for name, base in vars.items():
            path = path.replace("${%s}" % name, str(base))
        if "$" in path:            # unknown variable: cannot verify
            missing.append(ref)
            continue
        candidate = Path(path)
        if not candidate.is_absolute():
            candidate = BOARD.parent / candidate
        if not candidate.exists():
            missing.append(ref)
    return sorted(missing)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--force", action="store_true", help="re-render even if unchanged")
    ap.add_argument("--check", action="store_true", help="report only, write nothing")
    args = ap.parse_args()

    if not BOARD.exists():
        sys.exit(f"render_3d: board not found: {BOARD}")

    problems = check_readme_images()
    for ref in problems:
        sys.stderr.write(f"render_3d: README references a missing image: {ref}\n")

    missing = missing_models()
    if missing:
        sys.stderr.write(
            f"render_3d: {len(missing)} 3D model(s) missing; refusing to render.\n"
            + "".join(f"  {m}\n" for m in missing[:10])
            + "  Rendering now would replace good images with a bare board.\n"
        )
        return 2

    with tempfile.TemporaryDirectory(prefix="u-till-render-") as tmp:
        tmpdir = Path(tmp)
        new_top = tmpdir / "top.png"
        print("render_3d: rendering top view (change gate)...", flush=True)
        render(new_top, "top", None)

        stale = args.force or not TOP.exists() or changed(TOP, new_top)
        if not stale:
            print("render_3d: top view unchanged, keeping existing renders.")
            return 1 if problems else 0

        if args.check:
            print("render_3d: top view CHANGED (would re-render all three).")
            return 1 if problems else 0

        print("render_3d: visible change, rendering bottom + iso...", flush=True)
        new_bottom = tmpdir / "bottom.png"
        new_iso = tmpdir / "iso.png"
        render(new_bottom, "bottom", None)
        render(new_iso, None, ROTATE_ISO)
        print("render_3d: rendering rotation frames...", flush=True)
        build_rotation_gif(render_rotation(tmpdir))

        for src, dst in ((new_top, TOP), (new_bottom, BOTTOM), (new_iso, ISO)):
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), dst)
            print(f"render_3d: wrote {dst.relative_to(REPO)} ({dst.stat().st_size // 1024} KiB)")
            webp = dst.with_suffix(".webp")
            write_webp(dst, webp)
            print(f"render_3d: wrote {webp.relative_to(REPO)} ({webp.stat().st_size // 1024} KiB)")
        prune_orphans()
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
