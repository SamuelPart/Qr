#!/usr/bin/env python3
"""Verifica las herramientas del estudio de producción (Node, npm, Python, FFmpeg, HyperFrames, GSAP y Skills)."""
import json
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def run_ver(cmd: list[str]) -> str:
    if not shutil.which(cmd[0]):
        return "NOT FOUND"
    out = subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT).strip()
    return out.splitlines()[0]


def main() -> int:
    pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    hf_pkg = json.loads((ROOT / "node_modules/hyperframes/package.json").read_text(encoding="utf-8"))
    gsap_pkg = json.loads((ROOT / "node_modules/gsap/package.json").read_text(encoding="utf-8"))
    skills_dir = ROOT / ".agents/skills"
    skills = sorted(p.name for p in skills_dir.iterdir() if p.is_dir()) if skills_dir.exists() else []

    print("=== ESTUDIO DE PRODUCCIÓN MULTIMEDIA (1080p/4K @ 60fps) ===")
    print(f"Node.js     : {run_ver(['node', '-v'])}")
    print(f"npm         : {run_ver(['npm', '-v'])}")
    print(f"Python 3    : {sys.version.split()[0]}")
    print(f"FFmpeg      : {run_ver(['ffmpeg', '-version'])}")
    print(f"FFprobe     : {run_ver(['ffprobe', '-version'])}")
    print(f"HyperFrames : v{hf_pkg['version']}")
    print(f"GSAP        : v{gsap_pkg['version']}")
    print(f"Skills ({len(skills)}) : {', '.join(skills)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
