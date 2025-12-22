import argparse
import os
from pathlib import Path
import time
import cv2
from stitch import load_images_from_folder, stitch_images, stitch_images_auto_order, stitch_images_bundle, set_verbose, set_blend


def _resolve_path(path_str: str, base_root: Path) -> str:
    p = Path(path_str)
    return str(p if p.is_absolute() else (base_root / p))


def main():
    parser = argparse.ArgumentParser(description="Panorama stitching (SIFT + RANSAC)")
    parser.add_argument("--images", type=str, default="images/slice", help="输入图像文件夹（相对路径解析到基根目录）")
    parser.add_argument("--output", type=str, default="result/panorama.jpg", help="输出全景图（相对路径解析到基根目录）")
    parser.add_argument("--order", type=str, default="by_name", choices=["by_name", "none", "bundle"], help="图像顺序策略（bundle 使用全局优化）")
    parser.add_argument("--projection", type=str, default="planar", choices=["planar", "spherical", "cylindrical"], help="投影模型：planar=平面拼接, spherical=球面渲染, cylindrical=圆柱渲染（预留）")
    parser.add_argument("--straighten", action="store_true", help="启用自动直化（第5节），仅在 bundle 模式下生效")
    parser.add_argument("--gain", action="store_true", help="启用增益补偿（第6节），仅在 bundle 模式下生效")
    parser.add_argument("--max_width", type=int, default=1600, help="加载限制最大宽度")
    parser.add_argument("--verbose", action="store_true", help="打印过程性输出")
    parser.add_argument("--multiband", action="store_true", help="启用多带融合（第7节）")
    parser.add_argument("--mb-levels", type=int, default=5, help="多带融合层数（默认5）")
    parser.add_argument("--mb-sigma", type=float, default=2.0, help="多带融合基础σ（默认2.0）")
    args = parser.parse_args()

    # 基根目录：Image 目录
    base_root = Path(__file__).resolve().parents[1]

    images_dir = _resolve_path(args.images, base_root)
    output_path = _resolve_path(args.output, base_root)
    set_verbose(args.verbose)
    set_blend(multiband=args.multiband, mb_levels=args.mb_levels, mb_sigma=args.mb_sigma)

    if not os.path.isdir(images_dir):
        raise RuntimeError(f"图像文件夹不存在: {images_dir}")

    # 确保输出目录存在
    out_dir = Path(output_path).parent
    out_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    images = load_images_from_folder(images_dir, max_width=args.max_width)
    if len(images) < 2:
        raise RuntimeError("至少需要两张图像")
    if args.verbose:
        print(f"Loaded {len(images)} images in {time.time()-t0:.2f}s from {images_dir}")

    # 选择顺序策略
    if args.verbose:
        print(f"Mode={args.order} start")
    t1 = time.time()
    if args.order == "bundle":
        # 直化可由 --straighten 显式启用，默认关闭以避免破坏平面拼接的重叠关系
        pano = stitch_images_bundle(images, straighten=args.straighten, gain=args.gain, projection=args.projection)
    elif args.order == "none":
        pano = stitch_images_auto_order(images)
    else:
        pano = stitch_images(images)
    if args.verbose:
        print(f"Stitching done in {time.time()-t1:.2f}s")

    cv2.imwrite(output_path, pano)
    print(f"保存全景：{output_path}")


if __name__ == "__main__":
    main()
