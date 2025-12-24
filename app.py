"""
Flask web服务，提供泊松克隆的前端界面与API
"""
import os
import base64
from io import BytesIO
from flask import Flask, request, jsonify, send_from_directory
import numpy as np
from PIL import Image

from poisson.poisson_edit import poisson_clone, save_image

# Panorama stitching imports
try:
    import cv2  # used for resizing and color conversion
    from panorama.stitch import (
        set_verbose as pano_set_verbose,
        set_blend as pano_set_blend,
        stitch_images as pano_stitch_by_name,
        stitch_images_auto_order as pano_stitch_auto,
        stitch_images_bundle as pano_stitch_bundle,
    )
    _PANO_AVAILABLE = True
except Exception:
    _PANO_AVAILABLE = False

app = Flask(__name__, static_folder='web', static_url_path='')

# 临时存储目录
UPLOAD_DIR = os.path.join('result', 'uploads')
os.makedirs(UPLOAD_DIR, exist_ok=True)


def base64_to_image(base64_str: str) -> Image.Image:
    """将base64字符串转为PIL Image"""
    if ',' in base64_str:
        base64_str = base64_str.split(',', 1)[1]
    img_data = base64.b64decode(base64_str)
    return Image.open(BytesIO(img_data))


def image_to_base64(img: Image.Image) -> str:
    """将PIL Image转为base64字符串"""
    buffer = BytesIO()
    img.save(buffer, format='PNG')
    img_str = base64.b64encode(buffer.getvalue()).decode()
    return f"data:image/png;base64,{img_str}"


def numpy_to_base64(arr: np.ndarray) -> str:
    """将numpy数组(0-1 float)转为base64"""
    img = Image.fromarray(np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8), mode='RGB')
    return image_to_base64(img)


def load_cjk_font(size: int):
    """优先加载系统中文字体，确保中文文字正常显示。找不到则退回默认字体。"""
    try:
        from PIL import ImageFont
    except Exception:
        return None

    windir = os.environ.get('WINDIR', 'C:\\Windows')
    fonts_dir = os.path.join(windir, 'Fonts')
    candidates = [
        os.path.join(fonts_dir, 'msyh.ttc'),     # 微软雅黑
        os.path.join(fonts_dir, 'msyh.ttf'),     # 微软雅黑（ttf）
        os.path.join(fonts_dir, 'msyhbd.ttc'),   # 微软雅黑加粗
        os.path.join(fonts_dir, 'simhei.ttf'),   # 黑体
        os.path.join(fonts_dir, 'simsun.ttc'),   # 宋体（ttc）
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    try:
        return ImageFont.load_default()
    except Exception:
        return None


@app.route('/')
def index():
    """主页"""
    return send_from_directory('web', 'index.html')


@app.route('/api/clone', methods=['POST'])
def api_clone():
    """
    泊松克隆API
    请求JSON格式：
    {
        "src": "data:image/png;base64,...",  // 源图base64
        "dst": "data:image/png;base64,...",  // 目标图base64
        "mask": "data:image/png;base64,...", // 掩码base64（灰度图，白色为选区）
        "offset_x": 100,                      // X偏移（像素）
        "offset_y": 50,                       // Y偏移（像素）
        "mode": "import"                      // "import"/"mixed"/"overlay"
        "compare": false                      // 是否生成对比图（三种模式并排）
    }
    """
    try:
        data = request.json
        
        # 解析图像
        src_img = base64_to_image(data['src'])
        dst_img = base64_to_image(data['dst'])
        mask_img = base64_to_image(data['mask']).convert('L')
        
        # 保存到临时文件
        src_path = os.path.join(UPLOAD_DIR, 'temp_src.png')
        dst_path = os.path.join(UPLOAD_DIR, 'temp_dst.png')
        mask_path = os.path.join(UPLOAD_DIR, 'temp_mask.png')
        
        src_img.save(src_path)
        dst_img.save(dst_path)
        mask_img.save(mask_path)
        
        # 执行克隆
        offset_x = int(data.get('offset_x', 0))
        offset_y = int(data.get('offset_y', 0))
        mode = data.get('mode', 'import')
        compare = data.get('compare', False)
        
        # 如果需要对比图，生成三种模式并排，并返回每个模式的单独结果
        if compare:
            results_np = {}
            for m in ['overlay', 'import', 'mixed']:
                res_np = poisson_clone(
                    src_path=src_path,
                    tgt_path=dst_path,
                    mask_path=mask_path,
                    offset_x=offset_x,
                    offset_y=offset_y,
                    mode=m
                )
                results_np[m] = res_np

            # 创建对比图（三张并排）
            h, w = results_np['overlay'].shape[:2]
            compare_img = np.zeros((h, w * 3 + 40, 3), dtype=np.float64)
            compare_img[:, :w] = results_np['overlay']
            compare_img[:, w+20:w*2+20] = results_np['import']
            compare_img[:, w*2+40:] = results_np['mixed']

            # 添加标签
            from PIL import ImageDraw
            compare_pil = Image.fromarray(np.clip(np.round(compare_img * 255.0), 0, 255).astype(np.uint8), mode='RGB')
            draw = ImageDraw.Draw(compare_pil)
            font = load_cjk_font(24)

            # 文字背景增强可读性
            def draw_label(x, y, text):
                pad = 4
                try:
                    # 估计文字尺寸
                    bbox = draw.textbbox((x, y), text, font=font)
                    bg = (0, 0, 0)
                    draw.rectangle([bbox[0]-pad, bbox[1]-pad, bbox[2]+pad, bbox[3]+pad], fill=bg)
                except Exception:
                    pass
                draw.text((x, y), text, fill=(255, 255, 0), font=font)

            draw_label(10, 10, "直接覆盖")
            draw_label(w + 30, 10, "导入梯度")
            draw_label(w*2 + 50, 10, "混合梯度")

            # 结果打包：并排图 + 每种模式单独图
            result_compare_b64 = image_to_base64(compare_pil)
            results_map_b64 = {m: numpy_to_base64(results_np[m]) for m in ['overlay', 'import', 'mixed']}

            return jsonify({
                'success': True,
                'result_compare': result_compare_b64,
                'results': results_map_b64
            })
        else:
            result = poisson_clone(
                src_path=src_path,
                tgt_path=dst_path,
                mask_path=mask_path,
                offset_x=offset_x,
                offset_y=offset_y,
                mode=mode
            )
            result_base64 = numpy_to_base64(result)

            return jsonify({
                'success': True,
                'result': result_base64
            })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


def _pil_to_cv_bgr(img: Image.Image) -> np.ndarray:
    """PIL(Image) -> OpenCV BGR uint8"""
    if img.mode != 'RGB':
        img = img.convert('RGB')
    arr = np.array(img)  # RGB
    return arr[:, :, ::-1].copy()  # BGR


def _resize_max_width_bgr(bgr: np.ndarray, max_width: int) -> np.ndarray:
    if max_width is None or max_width <= 0:
        return bgr
    h, w = bgr.shape[:2]
    if w <= max_width:
        return bgr
    s = max_width / float(w)
    new_w = int(round(w * s))
    new_h = int(round(h * s))
    return cv2.resize(bgr, (new_w, new_h), interpolation=cv2.INTER_LINEAR)


@app.route('/api/stitch', methods=['POST'])
def api_stitch():
    """
    全景拼接API
    请求JSON格式：
    {
        "images": ["data:image/png;base64,...", ...],  // 多张输入图（按文件选择顺序）
        "order": "by_name|none|bundle",                // 拼接顺序策略
        "projection": "planar|spherical|cylindrical",  // 仅 bundle 有效
        "straighten": bool,                              // 仅 bundle 可用
        "gain": bool,                                    // 仅 bundle 可用
        "multiband": bool,                               // 融合：多带
        "mb_levels": int,                                // 多带层数
        "mb_sigma": float,                               // 多带基础σ
        "max_width": int,                                // 加载最大宽度（可选）
        "verbose": bool                                  // 打印日志（服务器侧）
    }
    响应：{ success, result }
    """
    try:
        if not _PANO_AVAILABLE:
            return jsonify({
                'success': False,
                'error': 'Panorama module unavailable: missing OpenCV or panorama.stitch.'
            }), 400

        data = request.json or {}
        images_b64 = data.get('images') or []
        if not isinstance(images_b64, list) or len(images_b64) < 2:
            return jsonify({'success': False, 'error': '至少需要两张图像进行拼接'}), 400

        order = (data.get('order') or 'by_name').lower()
        projection = (data.get('projection') or 'planar').lower()
        straighten = bool(data.get('straighten', False))
        gain = bool(data.get('gain', False))
        multiband = bool(data.get('multiband', False))
        mb_levels = int(data.get('mb_levels', 5))
        mb_sigma = float(data.get('mb_sigma', 2.0))
        max_width = data.get('max_width')
        max_width = int(max_width) if max_width is not None else None
        verbose = bool(data.get('verbose', False))

        # Setup panorama configs
        pano_set_verbose(verbose)
        pano_set_blend(multiband=multiband, mb_levels=mb_levels, mb_sigma=mb_sigma)

        # Decode images as BGR and optionally resize
        imgs_bgr = []
        for b64 in images_b64:
            pil = base64_to_image(b64)
            bgr = _pil_to_cv_bgr(pil)
            bgr = _resize_max_width_bgr(bgr, max_width)
            imgs_bgr.append(bgr)

        # Run stitching according to order
        if order == 'bundle':
            pano_bgr = pano_stitch_bundle(imgs_bgr, straighten=straighten, gain=gain, projection=projection)
        elif order == 'none':
            pano_bgr = pano_stitch_auto(imgs_bgr)
        else:
            pano_bgr = pano_stitch_by_name(imgs_bgr)

        if pano_bgr is None or pano_bgr.size == 0:
            return jsonify({'success': False, 'error': '拼接失败：结果为空'}), 500

        # Convert BGR back to RGB PIL then base64
        pano_rgb = pano_bgr[:, :, ::-1]
        pano_pil = Image.fromarray(pano_rgb.astype(np.uint8), mode='RGB')
        pano_b64 = image_to_base64(pano_pil)
        return jsonify({'success': True, 'result': pano_b64})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


if __name__ == '__main__':
    print("=" * 60)
    print("泊松克隆 Web 界面")
    print("=" * 60)
    print("启动服务器...")
    print("访问地址: http://localhost:5000")
    print("按 Ctrl+C 停止服务")
    print("=" * 60)
    app.run(debug=True, host='0.0.0.0', port=5000)
