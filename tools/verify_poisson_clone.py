import os
from typing import Tuple

import numpy as np
from PIL import Image, ImageDraw

# Ensure workspace root is on sys.path when running as a file
import sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from poisson.poisson_edit import poisson_clone, save_image


def make_synthetic_images(out_dir: str) -> Tuple[str, str, str]:
    os.makedirs(out_dir, exist_ok=True)

    # Source: 128x128, white background with high-contrast shapes
    src_size = (128, 128)
    src_img = Image.new("RGB", src_size, (255, 255, 255))
    d = ImageDraw.Draw(src_img)
    # Black rectangle
    d.rectangle([20, 40, 108, 88], fill=(0, 0, 0))
    # Blue diagonal stripe
    d.line([0, 0, 127, 127], fill=(0, 128, 255), width=6)
    # Red circle
    d.ellipse([48, 48, 88, 88], fill=(255, 32, 32))

    # Mask: circular region centered at (64,64), radius 40
    mask_img = Image.new("L", src_size, 0)
    dm = ImageDraw.Draw(mask_img)
    dm.ellipse([24, 24, 104, 104], fill=255)

    # Target: 256x256, smooth horizontal gradient background
    tgt_size = (256, 256)
    x = np.linspace(0, 1, tgt_size[0], dtype=np.float64)
    grad = np.tile(x, (tgt_size[1], 1)).T  # HxW
    tgt_arr = np.stack([grad * 0.2 + 0.3, grad * 0.2 + 0.3, grad * 0.2 + 0.3], axis=-1)
    tgt_img = Image.fromarray(np.clip(np.round(tgt_arr * 255.0), 0, 255).astype(np.uint8), mode="RGB")

    src_path = os.path.join(out_dir, "src.png")
    tgt_path = os.path.join(out_dir, "tgt.png")
    mask_path = os.path.join(out_dir, "mask.png")

    src_img.save(src_path)
    tgt_img.save(tgt_path)
    mask_img.save(mask_path)

    return src_path, tgt_path, mask_path


def compute_target_domain_mask(tgt_h: int, tgt_w: int, src_h: int, src_w: int, mask_src: np.ndarray, off_y: int, off_x: int) -> np.ndarray:
    mask_tgt = np.zeros((tgt_h, tgt_w), dtype=bool)
    for y in range(tgt_h):
        ys = y - off_y
        if ys < 0 or ys >= src_h:
            continue
        for x in range(tgt_w):
            xs = x - off_x
            if xs < 0 or xs >= src_w:
                continue
            if mask_src[ys, xs]:
                mask_tgt[y, x] = True
    return mask_tgt


def mse(a: np.ndarray, b: np.ndarray, where: np.ndarray) -> float:
    diff = a - b
    # average over channels and selected pixels
    if diff.ndim == 3:
        diff = np.linalg.norm(diff, axis=2)  # per-pixel L2 across channels
    sel = diff[where]
    if sel.size == 0:
        return 0.0
    return float(np.mean(sel ** 2))


def boundary_band(mask: np.ndarray) -> np.ndarray:
    # 1-pixel band around True-region
    from scipy.ndimage import binary_dilation, binary_erosion
    dil = binary_dilation(mask)
    ero = binary_erosion(mask)
    band = np.logical_and(dil, np.logical_not(ero))
    return band


def main():
    out_dir = os.path.join("result", "verify")
    src_path, tgt_path, mask_path = make_synthetic_images(out_dir)

    offset_x, offset_y = 60, 50

    # Run import gradients
    out_import = poisson_clone(
        src_path=src_path,
        tgt_path=tgt_path,
        mask_path=mask_path,
        offset_x=offset_x,
        offset_y=offset_y,
        mode="import",
    )
    save_image(out_import, os.path.join(out_dir, "out_import.png"))

    # Run mixed gradients
    out_mixed = poisson_clone(
        src_path=src_path,
        tgt_path=tgt_path,
        mask_path=mask_path,
        offset_x=offset_x,
        offset_y=offset_y,
        mode="mixed",
    )
    save_image(out_mixed, os.path.join(out_dir, "out_mixed.png"))

    # Metrics
    tgt = np.asarray(Image.open(tgt_path).convert("RGB"), dtype=np.float64) / 255.0
    mask_src = np.asarray(Image.open(mask_path).convert("L"), dtype=np.uint8) > 0
    tgt_h, tgt_w, _ = tgt.shape
    src_h, src_w = mask_src.shape
    mask_tgt = compute_target_domain_mask(tgt_h, tgt_w, src_h, src_w, mask_src, offset_y, offset_x)

    outside = np.logical_not(mask_tgt)
    inside = mask_tgt
    band = boundary_band(mask_tgt)

    m_out_import = mse(out_import, tgt, outside)
    m_out_mixed = mse(out_mixed, tgt, outside)
    m_band_import = mse(out_import, tgt, band)
    m_band_mixed = mse(out_mixed, tgt, band)
    m_in_delta_import = mse(out_import, tgt, inside)
    m_in_delta_mixed = mse(out_mixed, tgt, inside)

    print("=== Verification results ===")
    print(f"Output images: {os.path.join(out_dir, 'out_import.png')} | {os.path.join(out_dir, 'out_mixed.png')}")
    print(f"Outside-Ω MSE (import): {m_out_import:.6f}")
    print(f"Outside-Ω MSE (mixed):  {m_out_mixed:.6f}")
    print(f"Boundary band MSE (import): {m_band_import:.6f}")
    print(f"Boundary band MSE (mixed):  {m_band_mixed:.6f}")
    print(f"Inside-Ω change vs target MSE (import): {m_in_delta_import:.6f}")
    print(f"Inside-Ω change vs target MSE (mixed):  {m_in_delta_mixed:.6f}")
    print("Expectations: Outside MSE ~ 0, boundary band small, inside change significant.")


if __name__ == "__main__":
    main()
