#!/usr/bin/env python3
"""
Cross-platform environment checker for the video-growth-engine skill.
Works on macOS, Windows, and Linux using Python stdlib only.
"""
import argparse
import importlib.util
import platform
import shutil
import subprocess
import sys
from pathlib import Path


def cmd_version(binary: str, args=("--version",)) -> str | None:
    path = shutil.which(binary)
    if not path:
        return None
    try:
        out = subprocess.check_output([path, *args], stderr=subprocess.STDOUT, text=True, timeout=8)
        return out.strip().splitlines()[0] if out.strip() else path
    except Exception:
        return path


def has_py_module(mod: str, python_bin: str | None = None) -> bool:
    if not python_bin:
        return importlib.util.find_spec(mod) is not None
    try:
        subprocess.run([python_bin, "-c", f"import {mod}"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8)
        return True
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser(description="Verify required and optional tools for video-growth-engine.")
    ap.add_argument("--whisper-python", default=None, help="Optional Python binary for an isolated Whisper/faster-whisper env")
    ap.add_argument("--pymol-bin", default=None, help="Optional explicit path to Open-Source PyMOL binary")
    args = ap.parse_args()

    os_name = platform.system()
    print(f"=== Video Growth Engine Environment Check ({os_name} {platform.machine()}, Python {sys.version.split()[0]}) ===\n")

    required_ok = True

    def report(label: str, ok: bool, detail: str, required: bool = True):
        nonlocal required_ok
        tag = "[OK]" if ok else ("[MISSING - REQUIRED]" if required else "[OPTIONAL - NOT FOUND]")
        print(f"  {tag:24s} {label:22s} {detail}")
        if required and not ok:
            required_ok = False

    # Required binaries
    for b in ("ffmpeg", "ffprobe"):
        ver = cmd_version(b, ("-version",))
        report(b, ver is not None, ver or "Not found on PATH", required=True)

    # Required Python libs
    for mod, pkg in (("PIL", "pillow"), ("numpy", "numpy")):
        ok = has_py_module(mod)
        report(f"python:{pkg}", ok, "installed" if ok else f"pip install {pkg}", required=True)

    # Local Whisper (either CLI or faster-whisper in current or --whisper-python)
    w_cli = cmd_version("whisper", ("--help",))
    fw_sys = has_py_module("faster_whisper")
    fw_ext = bool(args.whisper_python and has_py_module("faster_whisper", args.whisper_python))
    ow_sys = has_py_module("whisper")
    ow_ext = bool(args.whisper_python and has_py_module("whisper", args.whisper_python))
    w_ok = any([w_cli, fw_sys, fw_ext, ow_sys, ow_ext])
    w_detail = []
    if w_cli:
        w_detail.append("whisper CLI")
    if fw_sys:
        w_detail.append("faster-whisper (current python)")
    if fw_ext:
        w_detail.append(f"faster-whisper ({args.whisper_python})")
    if ow_sys:
        w_detail.append("openai-whisper (current python)")
    if ow_ext:
        w_detail.append(f"openai-whisper ({args.whisper_python})")
    report("local Whisper ASR", w_ok, ", ".join(w_detail) if w_ok else "Install faster-whisper or openai-whisper", required=True)

    print()
    # Optional tools
    for b in ("git", "gh", "curl", "micromamba", "conda"):
        ver = cmd_version(b)
        report(b, ver is not None, ver or "not found", required=False)

    report("python:pyyaml", has_py_module("yaml"), "installed (needed only for .yaml configs)" if has_py_module("yaml") else "not needed if using config.json", required=False)
    report("python:rdkit", has_py_module("rdkit"), "installed (2D chemistry renders)" if has_py_module("rdkit") else "optional (for chemistry/biotech videos)", required=False)

    pymol_path = args.pymol_bin if (args.pymol_bin and Path(args.pymol_bin).exists()) else shutil.which("pymol")
    if pymol_path:
        pver = cmd_version(pymol_path, ("--version",)) or pymol_path
        is_oss = "open-source" in pver.lower()
        note = f"{pver}" if is_oss else f"{pver} (WARN: confirm Open-Source build to avoid evaluation watermarks)"
        report("Open-Source PyMOL", True, note, required=False)
    else:
        report("Open-Source PyMOL", False, "optional (install via conda-forge: pymol-open-source)", required=False)

    print("\n" + ("Result: READY for core pipeline." if required_ok else "Result: Missing required dependencies. See references/installation-guide.md."))
    sys.exit(0 if required_ok else 1)


if __name__ == "__main__":
    main()
