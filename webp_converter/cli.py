#!/usr/bin/env python3

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from webp_converter import __version__

SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tiff", ".tif", ".pnm", ".pgm", ".ppm", ".pam", ".webp"}

PRESETS = ["default", "photo", "picture", "drawing", "icon", "text"]
ALPHA_FILTERS = ["none", "fast", "best"]
HINTS = ["photo", "picture", "graph"]
METADATA_OPTIONS = ["all", "none", "exif", "icc", "xmp"]


class WebpConverterError(Exception):
    pass


class CwebpNotFoundError(WebpConverterError):
    pass


class UnsupportedFileError(WebpConverterError):
    pass


class NoFilesFoundError(WebpConverterError):
    pass


class PathNotFoundError(WebpConverterError):
    pass


def check_cwebp():
    if shutil.which("cwebp") is None:
        raise CwebpNotFoundError(
            "cwebp is not installed or not found on PATH.\n"
            "Install it with:\n"
            "  Ubuntu/Debian: sudo apt install webp\n"
            "  macOS:         brew install webp\n"
            "  Arch:          sudo pacman -S libwebp"
        )


def _prompt_int(prompt_text, lo, hi):
    while True:
        value = input(prompt_text).strip()
        if not value:
            return None
        try:
            n = int(value)
        except ValueError:
            print(f"    Invalid input. Enter an integer between {lo} and {hi}.")
            continue
        if n < lo or n > hi:
            print(f"    Out of range. Enter a value between {lo} and {hi}.")
            continue
        return str(n)


def _prompt_float(prompt_text, lo, hi):
    while True:
        value = input(prompt_text).strip()
        if not value:
            return None
        try:
            n = float(value)
        except ValueError:
            print(f"    Invalid input. Enter a number between {lo} and {hi}.")
            continue
        if n < lo or n > hi:
            print(f"    Out of range. Enter a value between {lo} and {hi}.")
            continue
        return str(n)


def prompt_options():
    opts = []

    print("\n--- cwebp options (press Enter to skip any option) ---\n")

    preset = input("Preset ({}) [skip]: ".format(", ".join(PRESETS))).strip()
    if preset and preset in PRESETS:
        opts += ["-preset", preset]
    elif preset:
        print("    Unknown preset, skipping.")

    quality = _prompt_float("Quality (0-100) [75]: ", 0, 100)
    if quality:
        opts += ["-q", quality]

    alpha_q = _prompt_int("Alpha quality (0-100) [100]: ", 0, 100)
    if alpha_q:
        opts += ["-alpha_q", alpha_q]

    lossless = input("Lossless? (y/n) [n]: ").strip().lower()
    if lossless == "y":
        opts.append("-lossless")
        near = _prompt_int("  Near-lossless level (0-100, 100=off) [100]: ", 0, 100)
        if near:
            opts += ["-near_lossless", near]
        z_level = _prompt_int("  Lossless preset level (0=fast..9=slowest) [skip]: ", 0, 9)
        if z_level:
            opts += ["-z", z_level]

    method = _prompt_int("Compression method (0=fast..6=slowest) [4]: ", 0, 6)
    if method:
        opts += ["-m", method]

    resize = input("Resize (WxH, e.g. 800x600) [skip]: ").strip()
    if resize and "x" in resize.lower():
        parts = resize.lower().split("x", 1)
        try:
            w, h = int(parts[0].strip()), int(parts[1].strip())
            if w > 0 and h > 0:
                opts += ["-resize", str(w), str(h)]
            else:
                print("    Width and height must be positive, skipping.")
        except ValueError:
            print("    Invalid resize format, skipping.")

    crop = input("Crop (x,y,w,h e.g. 0,0,800,600) [skip]: ").strip()
    if crop:
        parts = [p.strip() for p in crop.split(",")]
        if len(parts) == 4:
            try:
                values = [int(p) for p in parts]
                if all(v >= 0 for v in values) and values[2] > 0 and values[3] > 0:
                    opts += ["-crop"] + [str(v) for v in values]
                else:
                    print("    Crop width/height must be positive, skipping.")
            except ValueError:
                print("    Invalid crop values, skipping.")
        else:
            print("    Crop needs 4 comma-separated values, skipping.")

    mt = input("Multi-threading? (y/n) [n]: ").strip().lower()
    if mt == "y":
        opts.append("-mt")

    sharp_yuv = input("Sharp YUV conversion? (y/n) [n]: ").strip().lower()
    if sharp_yuv == "y":
        opts.append("-sharp_yuv")

    sns = _prompt_int("Spatial noise shaping (0-100) [50]: ", 0, 100)
    if sns:
        opts += ["-sns", sns]

    f_strength = _prompt_int("Filter strength (0-100) [60]: ", 0, 100)
    if f_strength:
        opts += ["-f", f_strength]

    sharpness = _prompt_int("Sharpness (0=most..7=least) [0]: ", 0, 7)
    if sharpness:
        opts += ["-sharpness", sharpness]

    alpha_filter = input("Alpha filter ({}) [fast]: ".format(", ".join(ALPHA_FILTERS))).strip()
    if alpha_filter and alpha_filter in ALPHA_FILTERS:
        opts += ["-alpha_filter", alpha_filter]
    elif alpha_filter:
        print("    Unknown alpha filter, skipping.")

    noalpha = input("Discard transparency? (y/n) [n]: ").strip().lower()
    if noalpha == "y":
        opts.append("-noalpha")

    hint = input("Image hint ({}) [skip]: ".format(", ".join(HINTS))).strip()
    if hint and hint in HINTS:
        opts += ["-hint", hint]
    elif hint:
        print("    Unknown hint, skipping.")

    metadata = input("Metadata to copy ({}) [none]: ".format(", ".join(METADATA_OPTIONS))).strip()
    if metadata and metadata in METADATA_OPTIONS:
        opts += ["-metadata", metadata]
    elif metadata:
        print("    Unknown metadata option, skipping.")

    passes = _prompt_int("Analysis passes (1-10) [skip]: ", 1, 10)
    if passes:
        opts += ["-pass", passes]

    size_target = _prompt_int("Target file size in bytes [skip]: ", 1, 2**31)
    if size_target:
        opts += ["-size", size_target]

    low_mem = input("Low memory mode? (y/n) [n]: ").strip().lower()
    if low_mem == "y":
        opts.append("-low_memory")

    exact = input("Preserve RGB in transparent areas? (y/n) [n]: ").strip().lower()
    if exact == "y":
        opts.append("-exact")

    extra = input("Any extra cwebp flags (raw string) [skip]: ").strip()
    if extra:
        opts += extra.split()

    return opts


def convert_file(input_path, opts, overwrite=None, quiet=False):
    output_path = input_path.with_suffix(".webp")

    if not os.access(input_path, os.R_OK):
        if not quiet:
            print("  {} ... FAILED (no read permission)".format(input_path.name), file=sys.stderr)
        return "failed"

    if not os.access(output_path.parent, os.W_OK):
        if not quiet:
            print("  {} ... FAILED (output directory not writable)".format(input_path.name), file=sys.stderr)
        return "failed"

    if output_path.exists():
        if overwrite is False:
            if not quiet:
                print("  {} -> {} ... SKIPPED (already exists)".format(input_path.name, output_path.name))
            return "skipped"
        if overwrite is None:
            answer = input("  {} already exists. Overwrite? (y/n/a=all) [n]: ".format(output_path.name)).strip().lower()
            if answer == "a":
                pass  # caller should update overwrite mode; for now treat as yes
            elif answer != "y":
                if not quiet:
                    print("  {} -> {} ... SKIPPED".format(input_path.name, output_path.name))
                return "skipped"

    cmd = ["cwebp"] + opts + [str(input_path), "-o", str(output_path)]
    if not quiet:
        print("  {} -> {} ... ".format(input_path.name, output_path.name), end="", flush=True)

    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError:
        if not quiet:
            print("FAILED")
        print("    cwebp not found", file=sys.stderr)
        return "failed"
    except PermissionError:
        if not quiet:
            print("FAILED")
        print("    permission denied running cwebp", file=sys.stderr)
        return "failed"
    except OSError as e:
        if not quiet:
            print("FAILED")
        print("    OS error: {}".format(e), file=sys.stderr)
        return "failed"

    if result.returncode == 0:
        if not quiet:
            print("OK")
        return "ok"
    else:
        if not quiet:
            print("FAILED")
        print("    stderr: {}".format(result.stderr.strip()), file=sys.stderr)
        return "failed"


def collect_files(path, recursive=False):
    if path.is_file():
        if path.suffix.lower() in SUPPORTED_EXTENSIONS:
            return [path]
        raise UnsupportedFileError("Unsupported file type: {}".format(path.suffix))
    if path.is_dir():
        try:
            if recursive:
                files = sorted(
                    f for f in path.rglob("*")
                    if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS
                )
            else:
                files = sorted(
                    f for f in path.iterdir()
                    if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS
                )
        except PermissionError:
            raise WebpConverterError("Permission denied reading directory: {}".format(path))
        if not files:
            raise NoFilesFoundError("No supported image files found in {}".format(path))
        return files
    raise PathNotFoundError("Path not found: {}".format(path))


def main():
    parser = argparse.ArgumentParser(
        prog="webp-converter",
        description="Convert images to WebP using cwebp",
    )
    parser.add_argument("path", help="File or folder to convert")
    parser.add_argument("--version", action="version", version="%(prog)s {}".format(__version__))
    parser.add_argument("-r", "--recursive", action="store_true", help="Recursively search nested directories")

    overwrite_group = parser.add_mutually_exclusive_group()
    overwrite_group.add_argument("--overwrite", action="store_true", default=False, help="Overwrite existing .webp files")
    overwrite_group.add_argument("--no-overwrite", action="store_true", default=False, help="Skip files that already have .webp output")

    args = parser.parse_args()

    try:
        check_cwebp()
    except CwebpNotFoundError as e:
        print("Error: {}".format(e), file=sys.stderr)
        sys.exit(1)

    target = Path(args.path).resolve()
    try:
        files = collect_files(target, recursive=args.recursive)
    except WebpConverterError as e:
        print("Error: {}".format(e), file=sys.stderr)
        sys.exit(1)

    if args.overwrite:
        overwrite = True
    elif args.no_overwrite:
        overwrite = False
    else:
        overwrite = None

    print("\nFound {} file(s) to convert:".format(len(files)))
    for f in files:
        print("  - {}".format(f.name))

    try:
        opts = prompt_options()
    except KeyboardInterrupt:
        print("\n\nAborted.")
        sys.exit(130)

    print("\ncwebp flags: {}\n".format(" ".join(opts) if opts else "(defaults)"))

    ok, fail, skipped = 0, 0, 0
    try:
        for f in files:
            result = convert_file(f, opts, overwrite=overwrite)
            if result == "ok":
                ok += 1
            elif result == "skipped":
                skipped += 1
            else:
                fail += 1
    except KeyboardInterrupt:
        remaining = len(files) - ok - fail - skipped
        print("\n\nInterrupted. {} converted, {} failed, {} skipped, {} remaining.".format(ok, fail, skipped, remaining))
        sys.exit(130)

    print("\nDone: {} converted, {} failed, {} skipped.".format(ok, fail, skipped))
    sys.exit(1 if fail > 0 else 0)


if __name__ == "__main__":
    main()
