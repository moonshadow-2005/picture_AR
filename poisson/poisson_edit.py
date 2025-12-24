from __future__ import annotations

import numpy as np
from typing import Tuple, Literal

from scipy.sparse import lil_matrix, csr_matrix
from scipy.sparse.linalg import spsolve, cg
from PIL import Image


Mode = Literal["import", "mixed", "overlay"]


def _to_numpy_rgb(path: str) -> np.ndarray:
    img = Image.open(path).convert("RGB")
    arr = np.asarray(img, dtype=np.float64) / 255.0
    return arr


def _to_numpy_mask(path: str) -> np.ndarray:
    img = Image.open(path).convert("L")
    arr = np.asarray(img, dtype=np.uint8)
    # 非零视为掩码区域
    return arr > 0


def _clip01(x: np.ndarray) -> np.ndarray:
    return np.clip(x, 0.0, 1.0)


def _neighbors(y: int, x: int, h: int, w: int):
    if y - 1 >= 0:
        yield (y - 1, x)
    if y + 1 < h:
        yield (y + 1, x)
    if x - 1 >= 0:
        yield (y, x - 1)
    if x + 1 < w:
        yield (y, x + 1)


def _build_system_for_channel(
    src_c: np.ndarray,
    tgt_c: np.ndarray,
    mask_src: np.ndarray,
    offset_xy: Tuple[int, int],
    mode: Mode,
) -> Tuple[csr_matrix, np.ndarray, dict]:
    """
    构建 A, b，并返回坐标到变量索引的映射。
    src_c: 源图像单通道，H_s x W_s
    tgt_c: 目标图像单通道，H_t x W_t
    mask_src: 源图像掩码（布尔），与 src_c 同尺寸
    offset_xy: (offset_y, offset_x)，表示源图像坐标加上该偏移后贴到目标坐标
    mode: "import" 或 "mixed"
    """
    Hs, Ws = src_c.shape
    Ht, Wt = tgt_c.shape
    off_y, off_x = offset_xy

    # 选取目标域中的 Ω：即那些映射回源坐标后在掩码内的像素
    omega_coords = []  # 列表[(y, x)]
    for y_t in range(Ht):
        y_s = y_t - off_y
        if y_s < 0 or y_s >= Hs:
            continue
        for x_t in range(Wt):
            x_s = x_t - off_x
            if x_s < 0 or x_s >= Ws:
                continue
            if mask_src[y_s, x_s]:
                omega_coords.append((y_t, x_t))

    if not omega_coords:
        raise ValueError("掩码与偏移组合后的 Ω 为空，无法构建系统。")

    # 坐标 -> 变量索引
    idx_of = {coord: i for i, coord in enumerate(omega_coords)}
    n = len(omega_coords)

    A = lil_matrix((n, n), dtype=np.float64)
    b = np.zeros((n,), dtype=np.float64)

    for p_idx, (y, x) in enumerate(omega_coords):
        degree = 0

        # 源/目标当前像素坐标
        y_s = y - off_y
        x_s = x - off_x
        f_p_star = tgt_c[y, x]

        for (yq, xq) in _neighbors(y, x, Ht, Wt):
            degree += 1

            # 邻居对应的源坐标
            yq_s = yq - off_y
            xq_s = xq - off_x

            # 边界项：如果 q 不在 Ω 中，则加入目标边界值
            if (yq, xq) not in idx_of:
                b[p_idx] += tgt_c[yq, xq]
            else:
                q_idx = idx_of[(yq, xq)]
                A[p_idx, q_idx] = -1.0

            # v_{pq}
            v_pq = 0.0
            in_src_edge = (0 <= y_s < Hs and 0 <= x_s < Ws and 0 <= yq_s < Hs and 0 <= xq_s < Ws)
            if in_src_edge:
                s_diff = src_c[y_s, x_s] - src_c[yq_s, xq_s]
                t_diff = f_p_star - tgt_c[yq, xq]
                if mode == "import":
                    v_pq = s_diff
                else:  # mixed
                    v_pq = t_diff if abs(t_diff) > abs(s_diff) else s_diff
            else:
                # 源边越界：import 时置 0，mixed 时可以用目标差值维持边界一致性
                if mode == "mixed":
                    v_pq = f_p_star - tgt_c[yq, xq]
                else:
                    v_pq = 0.0

            b[p_idx] += v_pq

        A[p_idx, p_idx] = degree

    return A.tocsr(), b, idx_of


def _solve(A: csr_matrix, b: np.ndarray) -> np.ndarray:
    # 优先直接法，失败再尝试共轭梯度
    try:
        x = spsolve(A, b)
        return x
    except Exception:
        x, info = cg(A, b, maxiter=500)
        if info != 0:
            raise RuntimeError(f"线性系统求解失败，CG info={info}")
        return x


def poisson_clone(
    src_path: str,
    tgt_path: str,
    mask_path: str,
    offset_x: int,
    offset_y: int,
    mode: Mode = "import",
) -> np.ndarray:
    """
    执行无缝克隆。
    mode="import" 为导入梯度（经典无缝克隆），mode="mixed" 为混合梯度。
    mode="overlay" 为直接覆盖（传统剪切粘贴，用于对比）。
    返回结果图像（float64, 0..1）。
    """
    src = _to_numpy_rgb(src_path)
    tgt = _to_numpy_rgb(tgt_path)
    mask = _to_numpy_mask(mask_path)

    Ht, Wt, _ = tgt.shape
    out = tgt.copy()
    
    # 如果是直接覆盖模式，不用泊松求解
    if mode == "overlay":
        Hs, Ws, _ = src.shape
        for y_t in range(Ht):
            y_s = y_t - offset_y
            if y_s < 0 or y_s >= Hs:
                continue
            for x_t in range(Wt):
                x_s = x_t - offset_x
                if x_s < 0 or x_s >= Ws:
                    continue
                if mask[y_s, x_s]:
                    out[y_t, x_t] = src[y_s, x_s]
        return _clip01(out)

    for ch in range(3):
        A, b, idx_of = _build_system_for_channel(
            src[:, :, ch], tgt[:, :, ch], mask, (offset_y, offset_x), mode
        )
        x_sol = _solve(A, b)

        # 回填解
        for (y, x), i in idx_of.items():
            out[y, x, ch] = x_sol[i]

    return _clip01(out)


def save_image(arr01: np.ndarray, path: str) -> None:
    img = Image.fromarray(np.round(_clip01(arr01) * 255.0).astype(np.uint8), mode="RGB")
    img.save(path)
