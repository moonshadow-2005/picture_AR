import argparse

from poisson.poisson_edit import poisson_clone, save_image


def main():
    parser = argparse.ArgumentParser(description="Poisson seamless cloning (import/mixed)")
    parser.add_argument("--src", required=True, help="源图像路径")
    parser.add_argument("--dst", required=True, help="目标图像路径")
    parser.add_argument("--mask", required=True, help="掩码图像路径（与源图同尺寸，白色/非零为选区）")
    parser.add_argument("--offset_x", type=int, required=True, help="将源贴到目标时的X偏移（像素）")
    parser.add_argument("--offset_y", type=int, required=True, help="将源贴到目标时的Y偏移（像素）")
    parser.add_argument("--mode", choices=["import", "mixed", "overlay"], default="import", help="导入梯度、混合梯度或直接覆盖模式")
    parser.add_argument("--out", required=True, help="输出图像路径")

    args = parser.parse_args()

    result = poisson_clone(
        src_path=args.src,
        tgt_path=args.dst,
        mask_path=args.mask,
        offset_x=args.offset_x,
        offset_y=args.offset_y,
        mode=args.mode,
    )
    save_image(result, args.out)


if __name__ == "__main__":
    main()
