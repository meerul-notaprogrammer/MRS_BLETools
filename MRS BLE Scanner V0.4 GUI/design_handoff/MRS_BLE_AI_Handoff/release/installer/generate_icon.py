from pathlib import Path
import sys


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    source = root / "MRS-Logo.png"
    target_dir = root / "assets" / "logo"
    target = target_dir / "MRS-Logo.ico"
    target_dir.mkdir(parents=True, exist_ok=True)

    if not source.exists():
        print(f"[ERROR] Missing logo source: {source}")
        return 1

    try:
        from PIL import Image
    except Exception:
        print("[ERROR] Pillow is required to generate icon. Install requirements first.")
        return 1

    img = Image.open(source).convert("RGBA")
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    img.save(target, format="ICO", sizes=sizes)
    print(f"[OK] Icon generated: {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
