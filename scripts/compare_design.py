"""Locate visual differences between a design and a rendered admin page."""

import argparse
import json
from pathlib import Path

try:
    from PIL import Image, ImageChops, ImageOps
except ImportError:
    raise SystemExit("需要 Pillow 才能计算像素差异。也可以直接查看原图和截图进行对照。")


def read_rgb(path):
    """Apply the image orientation and composite transparency on white in memory."""
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source)
        if "A" in image.getbands() or "transparency" in image.info:
            rgba = image.convert("RGBA")
            image = Image.new("RGB", image.size, "white")
            image.paste(rgba, mask=rgba.getchannel("A"))
            return image
        return image.convert("RGB")


def rectangle(value):
    """Parse a nonempty rectangle specified in image pixel coordinates."""
    try:
        x, y, width, height = map(int, value.split(","))
    except ValueError as error:
        raise argparse.ArgumentTypeError("忽略区域需使用 x,y,width,height") from error
    if min(x, y) < 0 or min(width, height) < 1:
        raise argparse.ArgumentTypeError("坐标必须非负，宽高必须大于 0")
    return x, y, x + width, y + height


def compare(design, actual, threshold, ignored):
    """Return a pixel summary and masks without resizing either input."""
    if design.size != actual.size:
        raise ValueError(f"尺寸不一致，设计图 {design.size}，运行截图 {actual.size}。请核对截图范围与像素比。")
    width, height = design.size
    excluded = Image.new("L", design.size)
    for box in ignored:
        if box[2] > width or box[3] > height:
            raise ValueError("忽略区域超出图像边界")
        excluded.paste(255, box)
    skipped = excluded.histogram()[255]
    compared = width * height - skipped
    if not compared:
        raise ValueError("忽略区域覆盖了整张图，无法比较")

    red, green, blue = ImageChops.difference(design, actual).split()
    peak = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    changed = peak.point([255 if value > threshold else 0 for value in range(256)])
    changed.paste(0, mask=excluded)
    count = changed.histogram()[255]
    result = {
        "width": width,
        "height": height,
        "threshold": threshold,
        "compared_pixels": compared,
        "ignored_pixels": skipped,
        "changed_pixels": count,
        "changed_percent": round(100 * count / compared, 6),
        "changed_bbox_xyxy": changed.getbbox(),
    }
    return result, changed, excluded


def main():
    """Print JSON and optionally save a new diagnostic PNG without replacing files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path, help="设计图")
    parser.add_argument("actual", type=Path, help="运行截图")
    parser.add_argument("--diff", type=Path, help="保存差异图到新的 PNG 文件")
    parser.add_argument("--threshold", type=int, default=16, help="最大通道差阈值，默认 16")
    parser.add_argument("--ignore", type=rectangle, action="append", default=[],
                        metavar="x,y,width,height", help="忽略动态区域，可重复指定")
    args = parser.parse_args()
    if not 0 <= args.threshold <= 254:
        parser.error("阈值必须在 0 到 254 之间")
    if args.diff and args.diff.suffix.lower() != ".png":
        parser.error("差异图需使用 .png 扩展名")
    try:
        result, changed, excluded = compare(
            read_rgb(args.design), read_rgb(args.actual), args.threshold, args.ignore
        )
        if args.diff:
            chart = Image.new("RGB", changed.size)
            chart.paste((255, 0, 0), mask=changed)
            chart.paste((128, 128, 128), mask=excluded)
            with args.diff.open("xb") as output:
                chart.save(output, format="PNG")
            result["diff"] = str(args.diff)
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        parser.error(str(error))
    print(json.dumps(result))


if __name__ == "__main__":
    main()
