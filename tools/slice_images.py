import os
import argparse
from pathlib import Path
import cv2
import numpy as np

EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff")


def list_images(folder: str):
    return [f for f in sorted(os.listdir(folder)) if f.lower().endswith(EXTS)]


def ensure_dir(path: str):
    if not os.path.isdir(path):
        os.makedirs(path, exist_ok=True)


def _resolve_path(path_str: str, base_root: Path) -> str:
    p = Path(path_str)
    return str(p if p.is_absolute() else (base_root / p))


def slice_image(img, rows: int, cols: int, overlap_ratio: float):
    h, w = img.shape[:2]
    # 基于均匀网格的切片，并在内部块上扩展重叠
    tile_h = h // rows
    tile_w = w // cols
    ov_h = int(tile_h * overlap_ratio)
    ov_w = int(tile_w * overlap_ratio)

    tiles = []
    for r in range(rows):
        for c in range(cols):
            y0 = r * tile_h - (ov_h if r > 0 else 0)
            y1 = (r + 1) * tile_h + (ov_h if r < rows - 1 else 0)
            x0 = c * tile_w - (ov_w if c > 0 else 0)
            x1 = (c + 1) * tile_w + (ov_w if c < cols - 1 else 0)
            y0 = max(0, y0)
            x0 = max(0, x0)
            y1 = min(h, y1)
            x1 = min(w, x1)
            tiles.append(((r, c), img[y0:y1, x0:x1].copy()))
    return tiles


def main():
    parser = argparse.ArgumentParser(description="切割图像为带重叠的网格切片")
    parser.add_argument("--input", type=str, default="images", help="输入图像文件夹（相对路径解析到基根目录）")
    parser.add_argument("--output", type=str, default="images/slice", help="输出切片文件夹（相对路径解析到基根目录）")
    parser.add_argument("--rows", type=int, default=1, help="行数，默认 1（仅水平切片）")
    parser.add_argument("--cols", type=int, default=4, help="列数，默认 4")
    parser.add_argument("--overlap", type=float, default=0.2, help="块内重叠比例，默认 0.2")
    parser.add_argument("--max_width", type=int, default=None, help="可选：加载时限制最大宽度")
    args = parser.parse_args()

    # 基根目录：Image 目录
    base_root = Path(__file__).resolve().parents[1]
    input_dir = _resolve_path(args.input, base_root)
    output_dir = _resolve_path(args.output, base_root)

    if not os.path.isdir(input_dir):
        raise RuntimeError("输入文件夹不存在: %s" % input_dir)
    ensure_dir(output_dir)

    files = list_images(input_dir)
    if not files:
        print("输入文件夹内未发现图像文件")
        return

    total_tiles = 0
    for name in files:
        in_path = os.path.join(input_dir, name)
        img = cv2.imread(in_path)
        if img is None:
            print(f"跳过无法读取的图像: {name}")
            continue
        if args.max_width and img.shape[1] > args.max_width:
            scale = args.max_width / img.shape[1]
            img = cv2.resize(img, (int(img.shape[1] * scale), int(img.shape[0] * scale)))

        tiles = slice_image(img, rows=args.rows, cols=args.cols, overlap_ratio=args.overlap)
        base = os.path.splitext(name)[0]
        for (r, c), tile in tiles:
            out_name = f"{base}_r{r}_c{c}.jpg"
            out_path = os.path.join(output_dir, out_name)
            cv2.imwrite(out_path, tile)
        total_tiles += len(tiles)
        print(f"{name}: 生成切片 {len(tiles)} 个")

    print(f"全部完成，共生成切片 {total_tiles} 个，输出到: {output_dir}")


if __name__ == "__main__":
    main()
