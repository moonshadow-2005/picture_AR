import os
import time
from typing import List, Tuple, Dict
import numpy as np
import cv2
from scipy.optimize import least_squares

# Verbose logging
_VERBOSE = False

def set_verbose(v: bool):
    global _VERBOSE
    _VERBOSE = bool(v)

def _log(msg: str):
    if _VERBOSE:
        print(msg)

# ----------------------
# Feature Extraction
# ----------------------

def detect_and_describe(img_gray: np.ndarray):
    sift = cv2.SIFT_create()
    keypoints, descriptors = sift.detectAndCompute(img_gray, None)
    _log(f"SIFT: keypoints={len(keypoints)} desc={'None' if descriptors is None else descriptors.shape}")
    return keypoints, descriptors

# ----------------------
# Feature Matching
# ----------------------

def match_features(desc1: np.ndarray, desc2: np.ndarray, ratio: float = 0.75, method: str = 'bf'):
    if desc1 is None or desc2 is None:
        return []
    if method == 'flann':
        # FLANN KD-Tree for SIFT (float descriptors)
        index_params = dict(algorithm=1, trees=5)  # FLANN_INDEX_KDTREE = 1
        search_params = dict(checks=64)
        flann = cv2.FlannBasedMatcher(index_params, search_params)
        raw_matches = flann.knnMatch(desc1, desc2, k=2)
    else:
        bf = cv2.BFMatcher(cv2.NORM_L2, crossCheck=False)
        raw_matches = bf.knnMatch(desc1, desc2, k=2)
    good = []
    for pair in raw_matches:
        if len(pair) < 2:
            continue
        m, n = pair
        if m.distance < ratio * n.distance:
            good.append(m)
    _log(f"match_features(method={method}): raw={len(raw_matches)} good={len(good)}")
    return good

# ----------------------
# Homography Estimation
# ----------------------

def estimate_homography(kp_base, kp_next, matches: List[cv2.DMatch], ransac_thresh: float = 5.0):
    """
    估计从 next_img 到 base_img 的单应矩阵 H，使得 base ≈ H * next。
    kp_base 对应第一张（当前拼接结果/基准），kp_next 对应第二张（待拼接）。
    """
    if len(matches) < 4:
        return None, None
    # 构造从 next -> base 的对应点集合
    src_pts = np.float32([kp_next[m.trainIdx].pt for m in matches]).reshape(-1, 1, 2)
    dst_pts = np.float32([kp_base[m.queryIdx].pt for m in matches]).reshape(-1, 1, 2)
    H, mask = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, ransac_thresh)
    _log(f"estimate_homography: matches={len(matches)} inliers={int(mask.sum()) if mask is not None else 0}")
    return H, mask

# ----------------------
# Multi-image Matching Graph
# ----------------------

def compute_features(images: List[np.ndarray]):
    feats = []
    for img in images:
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        kp, desc = detect_and_describe(g)
        feats.append((kp, desc))
    _log(f"compute_features: images={len(images)}")
    return feats


def verify_match_probabilistic(n_inliers: int, n_candidates: int, alpha: float = 8.0, beta: float = 0.3) -> bool:
    # 论文中的近似判定：n_i > alpha + beta * n_f
    return (n_inliers > (alpha + beta * n_candidates))


def build_match_graph(images: List[np.ndarray], ratio: float = 0.75, ransac_thresh: float = 5.0):
    n = len(images)
    feats = compute_features(images)
    edges: List[Tuple[int, int, int, np.ndarray]] = []  # (i, j, inliers, H)
    t0 = time.time()
    for i in range(n):
        kp_i, d_i = feats[i]
        if d_i is None or len(kp_i) == 0:
            continue
        for j in range(i + 1, n):
            kp_j, d_j = feats[j]
            if d_j is None or len(kp_j) == 0:
                continue
            good = match_features(d_i, d_j, ratio=ratio)
            if len(good) < 4:
                continue
            H, mask = estimate_homography(kp_i, kp_j, good, ransac_thresh=ransac_thresh)
            if H is None or mask is None:
                continue
            n_inliers = int(mask.sum())
            n_candidates = len(good)
            if verify_match_probabilistic(n_inliers, n_candidates):
                edges.append((i, j, n_inliers, H))
    _log(f"build_match_graph: edges={len(edges)} elapsed={time.time()-t0:.2f}s")
    return feats, edges


def derive_sequence_from_graph(n: int, edges: List[Tuple[int, int, int, np.ndarray]]) -> List[int]:
    # 使用 Kruskal 构建最大生成树，然后找到度为1的端点，做DFS线性遍历
    parent = list(range(n))
    rank = [0] * n

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra == rb:
            return False
        if rank[ra] < rank[rb]:
            parent[ra] = rb
        elif rank[ra] > rank[rb]:
            parent[rb] = ra
        else:
            parent[rb] = ra
            rank[ra] += 1
        return True

    edges_sorted = sorted(edges, key=lambda e: e[2], reverse=True)  # by inliers desc
    adj: Dict[int, List[int]] = {i: [] for i in range(n)}
    used = 0
    for i, j, w, _H in edges_sorted:
        if union(i, j):
            adj[i].append(j)
            adj[j].append(i)
            used += 1
            if used == n - 1:
                break

    # 如果图不连通，退化为原始顺序
    comp = set(find(k) for k in range(n))
    if len(comp) > 1:
        return list(range(n))

    # 找端点（度为1），若无端点则从0开始
    endpoints = [idx for idx in range(n) if len(adj[idx]) == 1]
    start = endpoints[0] if endpoints else 0

    # DFS线性遍历
    visited = [False] * n
    order = []

    def dfs(u, prev=-1):
        visited[u] = True
        order.append(u)
        for v in adj[u]:
            if v != prev and not visited[v]:
                dfs(v, u)

    dfs(start)
    # 若还有未访问（可能有环或多分支），补全
    for k in range(n):
        if not visited[k]:
            order.append(k)
    _log(f"derive_sequence_from_graph: order={order}")
    return order

# ----------------------
# Image Warping & Canvas
# ----------------------

_BLEND_MULTIBAND = False
_MB_LEVELS = 5
_MB_SIGMA = 2.0

def set_blend(multiband: bool = False, mb_levels: int = 5, mb_sigma: float = 2.0):
    global _BLEND_MULTIBAND, _MB_LEVELS, _MB_SIGMA
    _BLEND_MULTIBAND = bool(multiband)
    _MB_LEVELS = int(max(1, mb_levels))
    _MB_SIGMA = float(max(0.5, mb_sigma))
    _log(f"blend: multiband={_BLEND_MULTIBAND} levels={_MB_LEVELS} sigma={_MB_SIGMA}")

def warp_and_blend(base: np.ndarray, next_img: np.ndarray, H: np.ndarray):
    """Warp next_img into base image coordinates and blend overlap (feather or multi-band)."""
    h1, w1 = base.shape[:2]
    h2, w2 = next_img.shape[:2]

    # Warp corners to find canvas size
    corners = np.array([[0,0],[w2,0],[w2,h2],[0,h2]], dtype=np.float32).reshape(-1,1,2)
    warped_corners = cv2.perspectiveTransform(corners, H)
    all_pts = np.vstack((warped_corners.reshape(-1,2), np.array([[0,0],[w1,0],[w1,h1],[0,h1]], dtype=np.float32)))

    x_min, y_min = np.floor(all_pts.min(axis=0)).astype(int)
    x_max, y_max = np.ceil(all_pts.max(axis=0)).astype(int)

    # Translate to keep positive coordinates
    tx, ty = -x_min, -y_min
    T = np.array([[1,0,tx],[0,1,ty],[0,0,1]], dtype=np.float32)

    # Warp next image
    out_w = x_max - x_min
    out_h = y_max - y_min
    warped_next = cv2.warpPerspective(next_img, T @ H, (out_w, out_h))

    # Place base image on the canvas
    canvas = np.zeros((out_h, out_w, 3), dtype=np.uint8)
    canvas[ty:ty+h1, tx:tx+w1] = base

    # Create masks for blending
    mask_base = np.zeros((out_h, out_w), dtype=np.float32)
    mask_next = np.zeros((out_h, out_w), dtype=np.float32)
    mask_base[ty:ty+h1, tx:tx+w1] = 1.0
    mask_next[(warped_next.sum(axis=2) > 0)] = 1.0

    # Feather weights via distance-to-edge (higher at image interior, lower near boundary)
    def dist_to_edge(mask: np.ndarray):
        # Distance to nearest zero for foreground (1) pixels -> larger inside
        dist = cv2.distanceTransform((mask > 0).astype(np.uint8), cv2.DIST_L2, 3)
        return dist / (dist.max() + 1e-6)

    d_base = dist_to_edge(mask_base)
    d_next = dist_to_edge(mask_next)

    # Soft weights: ratio of distances (classic feather)
    w_sum = d_base + d_next + 1e-6
    w_base = d_base / w_sum
    w_next = d_next / w_sum

    if not _BLEND_MULTIBAND:
        blended = (canvas.astype(np.float32) * (w_base[...,None]) + warped_next.astype(np.float32) * (w_next[...,None]))
        blended = np.clip(blended, 0, 255).astype(np.uint8)
        _log(f"warp_and_blend: canvas=({out_w}x{out_h}) base=({w1}x{h1}) next=({w2}x{h2})")
        return blended, T.astype(np.float64)

    # Multi-Band Blending (Burt & Adelson)
    t0 = time.time()
    # Soft responsibility mask in [0,1] from distance ratio
    W = w_next.astype(np.float32)

    def _gauss(img: np.ndarray, sigma: float) -> np.ndarray:
        k = max(3, int(round(sigma * 6)) | 1)  # odd kernel size
        return cv2.GaussianBlur(img, (k, k), sigmaX=sigma, sigmaY=sigma, borderType=cv2.BORDER_REFLECT)

    base_f = canvas.astype(np.float32)
    next_f = warped_next.astype(np.float32)

    K = _MB_LEVELS
    sigma0 = _MB_SIGMA
    bands_base = []
    bands_next = []
    weights = []

    # Precompute blurred images for all levels
    I_base_prev = base_f
    I_next_prev = next_f
    W_prev = W
    for k in range(K):
        sigma_k = sigma0 * (k + 1)
        sigma_w_k = (sigma0 * ((2 * k + 1) ** 0.5))
        I_base_blur = _gauss(I_base_prev, sigma_k)
        I_next_blur = _gauss(I_next_prev, sigma_k)
        # band-pass in [0, sigma_k]
        B_base_k = I_base_prev - I_base_blur
        B_next_k = I_next_prev - I_next_blur
        W_k = _gauss(W_prev, sigma_w_k)
        bands_base.append(B_base_k)
        bands_next.append(B_next_k)
        weights.append(W_k)
        _log(f"multiband: level={k+1}/{K} sigma={sigma_k:.2f} sigma_w={sigma_w_k:.2f}")
        # prepare for next level
        I_base_prev = I_base_blur
        I_next_prev = I_next_blur
        W_prev = W_k

    # Low-frequency residual (last blurred images)
    W_low = _gauss(W_prev, sigma0 * ((2 * K + 1) ** 0.5))
    I_low = I_base_prev * (1.0 - W_low[..., None]) + I_next_prev * (W_low[..., None])

    # Blend all bands
    blended_f = I_low
    for k in range(K):
        Wk = weights[k]
        Bb = bands_base[k]
        Bn = bands_next[k]
        blended_f = blended_f + (Bb * (1.0 - Wk[..., None]) + Bn * (Wk[..., None]))

    blended = np.clip(blended_f, 0, 255).astype(np.uint8)
    _log(f"warp_and_blend[multiband]: canvas=({out_w}x{out_h}) levels={K} sigma0={sigma0} elapsed={time.time()-t0:.2f}s")
    return blended, T.astype(np.float64)

# ----------------------
# Stitch Sequence
# ----------------------

def stitch_pair(img_base: np.ndarray, img_next: np.ndarray) -> np.ndarray:
    g1 = cv2.cvtColor(img_base, cv2.COLOR_BGR2GRAY)
    g2 = cv2.cvtColor(img_next, cv2.COLOR_BGR2GRAY)
    kp1, d1 = detect_and_describe(g1)
    kp2, d2 = detect_and_describe(g2)
    matches = match_features(d1, d2)
    H, mask = estimate_homography(kp1, kp2, matches)
    if H is None:
        raise RuntimeError("未能估计单应矩阵，匹配不足")
    # 使用从 next -> base 的 H，将 img_next 透视到基准坐标并融合
    result, _T = warp_and_blend(img_base, img_next, H)
    _log("stitch_pair: done")
    return result


def stitch_images(images: List[np.ndarray]) -> np.ndarray:
    if len(images) == 0:
        raise ValueError("无图像")
    if len(images) == 1:
        return images[0]
    pano = images[0]
    for i in range(1, len(images)):
        _log(f"stitch_images: pair {i-1}->{i}")
        pano = stitch_pair(pano, images[i])
    return pano


def stitch_images_auto_order(images: List[np.ndarray]) -> np.ndarray:
    if len(images) == 0:
        raise ValueError("无图像")
    if len(images) == 1:
        return images[0]
    feats, edges = build_match_graph(images)
    order = derive_sequence_from_graph(len(images), edges)
    # 依据顺序拼接
    pano = images[order[0]]
    for idx in order[1:]:
        _log(f"stitch_images_auto_order: next idx={idx}")
        pano = stitch_pair(pano, images[idx])
    return pano

# ----------------------
# Bundle Adjustment
# ----------------------

def _rodrigues(theta: np.ndarray) -> np.ndarray:
    R, _ = cv2.Rodrigues(theta.reshape(3,))
    return R

def _K(f: float) -> np.ndarray:
    return np.array([[f, 0, 0], [0, f, 0], [0, 0, 1]], dtype=np.float64)

def _project_homography(H: np.ndarray, pt: np.ndarray) -> np.ndarray:
    x, y = pt
    v = np.array([x, y, 1.0], dtype=np.float64)
    pv = H @ v
    if pv[2] == 0:
        return np.array([pv[0], pv[1]], dtype=np.float64)
    return (pv[:2] / pv[2])

def build_pairwise_correspondences(images: List[np.ndarray], ratio: float = 0.75, ransac_thresh: float = 5.0,
                                   m_candidates: int = 6, max_inliers_per_pair: int = 400, use_flann: bool = True):
    n = len(images)
    feats = compute_features(images)
    pairs = []  # dicts: {i, j, pts_i (Nx2), pts_j (Nx2), inliers}
    edges: List[Tuple[int, int, int, np.ndarray]] = []
    for i in range(n):
        kp_i, d_i = feats[i]
        if d_i is None or len(kp_i) == 0:
            continue
        # 第一阶段：为 i 选出 top-m 候选 j（按 ratio 通过的匹配数量排序）
        candidates = []
        for j in range(i + 1, n):
            kp_j, d_j = feats[j]
            if d_j is None or len(kp_j) == 0:
                continue
            good = match_features(d_i, d_j, ratio=ratio, method=('flann' if use_flann else 'bf'))
            if len(good) >= 4:
                candidates.append((j, len(good), good))
        candidates.sort(key=lambda x: x[1], reverse=True)
        selected = candidates[:m_candidates] if m_candidates and len(candidates) > m_candidates else candidates
        _log(f"BA candidates: i={i} found={len(candidates)} selected={len(selected)}")

        # 第二阶段：仅对选中的候选做 RANSAC 与残差构建
        for (j, _score, good) in selected:
            kp_j, d_j = feats[j]
            H, mask = estimate_homography(kp_i, kp_j, good, ransac_thresh=ransac_thresh)
            if H is None or mask is None:
                continue
            mask = mask.ravel()
            n_inliers = int(mask.sum())
            n_candidates = len(good)
            if not verify_match_probabilistic(n_inliers, n_candidates):
                continue
            pts_i_all = np.float64([kp_i[m.queryIdx].pt for m in good])[mask == 1]
            pts_j_all = np.float64([kp_j[m.trainIdx].pt for m in good])[mask == 1]
            if len(pts_i_all) < 4:
                continue
            # 限制每对的内点数量以加速优化
            if max_inliers_per_pair and len(pts_i_all) > max_inliers_per_pair:
                step = max(1, len(pts_i_all) // max_inliers_per_pair)
                pts_i = pts_i_all[::step]
                pts_j = pts_j_all[::step]
            else:
                pts_i, pts_j = pts_i_all, pts_j_all
            pairs.append({"i": i, "j": j, "pts_i": pts_i, "pts_j": pts_j, "inliers": n_inliers})
            edges.append((i, j, n_inliers, H))
            _log(f"BA pair: ({i},{j}) inliers={n_inliers} used={len(pts_i)}")
    return feats, pairs, edges

def _params_to_mats(params: np.ndarray):
    mats = []
    N = params.size // 4
    for idx in range(N):
        th = params[4*idx:4*idx+3]
        f = float(params[4*idx+3])
        R = _rodrigues(th)
        K = _K(f)
        mats.append((R, K))
    return mats

def _bundle_residuals(params: np.ndarray, pairs: List[Dict], sigma_theta: float, sigma_f: float, theta0: np.ndarray, f0: np.ndarray, huber_sigma: float, pp_xy: np.ndarray):
    mats = _params_to_mats(params)
    res = []
    # data residuals
    for pr in pairs:
        i, j = pr["i"], pr["j"]
        R_i, K_i = mats[i]
        R_j, K_j = mats[j]
        # principal points (cx, cy) for images i and j
        cx_i, cy_i = float(pp_xy[i, 0]), float(pp_xy[i, 1])
        cx_j, cy_j = float(pp_xy[j, 0]), float(pp_xy[j, 1])
        T_i_inv = np.array([[1.0, 0.0, cx_i], [0.0, 1.0, cy_i], [0.0, 0.0, 1.0]], dtype=np.float64)
        T_j = np.array([[1.0, 0.0, -cx_j], [0.0, 1.0, -cy_j], [0.0, 0.0, 1.0]], dtype=np.float64)
        H_ij_cam = K_i @ (R_i @ R_j.T) @ np.linalg.inv(K_j)
        # pixel-domain homography around principal points
        H_ij = T_i_inv @ H_ij_cam @ T_j
        pts_j = pr["pts_j"]
        pts_i = pr["pts_i"]
        for u_j, u_i in zip(pts_j, pts_i):
            p_i = _project_homography(H_ij, u_j)
            res.extend(list((u_i - p_i)))
    # prior residuals (scaled)
    N = params.size // 4
    for idx in range(N):
        th = params[4*idx:4*idx+3]
        f = params[4*idx+3]
        res.extend(list((th - theta0[3*idx:3*idx+3]) / sigma_theta))
        res.append((f - f0[idx]) / sigma_f)
    return np.array(res, dtype=np.float64)

def bundle_adjust_cameras(images: List[np.ndarray], ratio: float = 0.75, ransac_thresh: float = 5.0):
    feats, pairs, edges = build_pairwise_correspondences(images, ratio=ratio, ransac_thresh=ransac_thresh,
                                                        m_candidates=6, max_inliers_per_pair=400, use_flann=True)
    if len(pairs) == 0:
        return None, feats, edges
    N = len(images)
    # principal points at image centers
    pp_xy = np.array([[img.shape[1] * 0.5, img.shape[0] * 0.5] for img in images], dtype=np.float64)
    f_init = np.array([max(img.shape[0], img.shape[1]) for img in images], dtype=np.float64)
    theta_init = np.zeros((3*N,), dtype=np.float64)
    params0 = []
    for k in range(N):
        params0.extend([0.0, 0.0, 0.0, f_init[k]])
    params0 = np.array(params0, dtype=np.float64)
    sigma_theta = np.pi / 16.0
    sigma_f = float(np.mean(f_init) / 10.0)
    huber_sigma = 2.0
    def fun(p):
        return _bundle_residuals(p, pairs, sigma_theta, sigma_f, theta_init, f_init, huber_sigma, pp_xy)
    # 预计算初始残差维度，便于用户了解问题规模
    try:
        res0 = fun(params0)
        res_dim = res0.size
    except Exception:
        res_dim = None
    _log(f"BA start: images={N} pairs={len(pairs)} params={params0.size} residuals={res_dim} sigma_theta={sigma_theta:.3f} sigma_f={sigma_f:.2f}")
    t0 = time.time()
    result = least_squares(fun, params0, method='trf', loss='huber', f_scale=huber_sigma, max_nfev=100,
                           verbose=(2 if _VERBOSE else 0))
    _log(f"BA done: success={result.success} cost={getattr(result,'cost',None)} nfev={result.nfev} elapsed={time.time()-t0:.2f}s")
    if not result.success:
        return None, feats, edges
    return result.x, feats, edges

def stitch_images_bundle(images: List[np.ndarray], straighten: bool = False, gain: bool = False, projection: str = "planar") -> np.ndarray:
    if len(images) == 0:
        raise ValueError("无图像")
    if len(images) == 1:
        return images[0]
    params, feats, edges = bundle_adjust_cameras(images)
    if params is None:
        return stitch_images_auto_order(images)
    order = derive_sequence_from_graph(len(images), edges)
    mats = _params_to_mats(params)
    N = len(images)
    # principal points at image centers (for all images)
    pp_xy = np.array([[img.shape[1] * 0.5, img.shape[0] * 0.5] for img in images], dtype=np.float64)
    # 计算连通分量
    def _components(n: int, edges_list: List[Tuple[int,int,int,np.ndarray]]):
        parent = list(range(n))
        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        def union(a,b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra
        for (i,j,_,_) in edges_list:
            union(i,j)
        comps = {}
        for i in range(n):
            r = find(i)
            comps.setdefault(r, []).append(i)
        return list(comps.values())

    comps = _components(N, edges)
    comps_sorted = sorted(comps, key=lambda c: len(c), reverse=True)
    chosen = comps_sorted[0] if len(comps_sorted) > 0 else list(range(N))
    if len(comps_sorted) > 1:
        _log(f"bundle: detected {len(comps_sorted)} components, choose largest {chosen}")
    # 构造子问题的索引映射
    idx_map = {old: new for new, old in enumerate(chosen)}
    images_sub = [images[i] for i in chosen]
    mats_sub = [mats[i] for i in chosen]
    pp_xy_sub = np.array([pp_xy[i] for i in chosen], dtype=np.float64)
    edges_sub = []
    for (i,j,inl,H) in edges:
        if i in idx_map and j in idx_map:
            edges_sub.append((idx_map[i], idx_map[j], inl, H))
    order_sub = derive_sequence_from_graph(len(images_sub), edges_sub)
    
    # Automatic Panorama Straightening (Section 5)
    def _compute_up_vector(mats_local):
        # Camera X-axis vectors in world: first column of R
        S = np.zeros((3,3), dtype=np.float64)
        count = 0
        for R, K in mats_local:
            # R is world->camera. Camera X-axis in world is R^T * e_x
            X = R.T[:, 0]
            S += np.outer(X, X)
            count += 1
        _log(f"straighten: cameras={count}\nS=\n{S}")
        # Null vector of covariance matrix S -> eigenvector with smallest eigenvalue
        w, V = np.linalg.eigh(S)
        idx = np.argmin(w)
        u = V[:, idx]
        _log(f"straighten: eigvals={w} chosen_idx={idx} u={u}")
        # normalise
        n = np.linalg.norm(u)
        if n > 0:
            u = u / n
        return u

    def _rotation_between_vectors(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        # Returns rotation matrix R such that R*a ~ b
        a = a.astype(np.float64)
        b = b.astype(np.float64)
        na = np.linalg.norm(a)
        nb = np.linalg.norm(b)
        if na == 0 or nb == 0:
            return np.eye(3)
        a = a / na
        b = b / nb
        v = np.cross(a, b)
        s = np.linalg.norm(v)
        c = float(np.clip(np.dot(a, b), -1.0, 1.0))
        if s < 1e-9:
            # Parallel or anti-parallel
            if c > 0:
                return np.eye(3)
            # 180-degree rotation around any axis orthogonal to a
            # choose axis = cross(a, e_x) or e_y if near parallel
            ex = np.array([1.0, 0.0, 0.0])
            axis = np.cross(a, ex)
            if np.linalg.norm(axis) < 1e-9:
                ey = np.array([0.0, 1.0, 0.0])
                axis = np.cross(a, ey)
            axis = axis / (np.linalg.norm(axis) + 1e-12)
            rotvec = axis * np.pi
            R, _ = cv2.Rodrigues(rotvec)
            return R
        # Rodrigues: rotvec = axis * angle, where axis = v/s, angle = atan2(s, c)
        axis = v / s
        angle = float(np.arctan2(s, c))
        rotvec = axis * angle
        R, _ = cv2.Rodrigues(rotvec)
        return R

    if straighten:
        # Compute up-vector and global rotation to align it to vertical (0,1,0)
        u = _compute_up_vector(mats_sub)
        target_up = np.array([0.0, 1.0, 0.0], dtype=np.float64)
        # 选择与目标方向夹角更小的符号，避免近180°的全局翻转
        if np.dot(u, target_up) < 0:
            _log("straighten: flip up-vector to minimize rotation")
            u = -u
        Rg = _rotation_between_vectors(u, target_up)
        # 解析全局旋转的轴与角度
        rv, _ = cv2.Rodrigues(Rg)
        angle = float(np.linalg.norm(rv))
        axis = (rv / (angle + 1e-12)).reshape(-1)
        _log(f"straighten: up={u} -> target={target_up} angle={angle:.4f} rad ({np.degrees(angle):.2f} deg) axis={axis}")
        # Apply global rotation to world frame: R' = R * Rg^T (since p_c = R p_w, with world rotated by Rg)
        mats_sub = [ (R @ Rg.T, K) for (R, K) in mats_sub ]
        _log("straighten: applied global rotation to all cameras")
    # Optional gain compensation
    imgs_for_stitch = images_sub
    if gain:
        g = gain_compensation(images_sub, mats_sub, edges_sub, order=order_sub, use_order_adjacency=True)
        # apply gains to BGR images
        imgs_for_stitch = []
        for k, img in enumerate(images_sub):
            adj = np.clip(img.astype(np.float32) * float(g[k]), 0, 255).astype(np.uint8)
            imgs_for_stitch.append(adj)
        _log("gain: applied per-image gains before stitching")

    # If using spherical projection, render in equirectangular after optional straightening
    proj = (projection or "planar").lower()
    if proj in ("spherical", "cylindrical"):
        pano = render_spherical(imgs_for_stitch, mats_sub, pp_xy_sub, mode=proj)
        return pano

    base_idx = order_sub[0]
    pano = imgs_for_stitch[base_idx]
    # cumulative transform that maps base image coords -> current pano coords
    C = np.eye(3, dtype=np.float64)
    for idx in order_sub[1:]:
        R_b, K_b = mats_sub[base_idx]
        R_n, K_n = mats_sub[idx]
        # pixel-domain homography using principal points centering
        cx_b, cy_b = float(pp_xy_sub[base_idx, 0]), float(pp_xy_sub[base_idx, 1])
        cx_n, cy_n = float(pp_xy_sub[idx, 0]), float(pp_xy_sub[idx, 1])
        T_b_inv = np.array([[1.0, 0.0, cx_b], [0.0, 1.0, cy_b], [0.0, 0.0, 1.0]], dtype=np.float64)
        T_n = np.array([[1.0, 0.0, -cx_n], [0.0, 1.0, -cy_n], [0.0, 0.0, 1.0]], dtype=np.float64)
        H_cam = K_b @ (R_b @ R_n.T) @ np.linalg.inv(K_n)
        H_base_next = T_b_inv @ H_cam @ T_n
        # map into current pano coords by composing cumulative transform
        H = C @ H_base_next
        _log(f"stitch_images_bundle: warp idx={idx} via global H")
        pano, T_step = warp_and_blend(pano, imgs_for_stitch[idx], H)
        # update cumulative transform (old pano -> new pano) is T_step
        C = T_step @ C
    return pano

# ----------------------
# Spherical/Cylindrical Rendering
# ----------------------

def _yaw_pitch_from_dir(d: np.ndarray) -> Tuple[float, float]:
    # d: (3,) world direction, up axis = y
    x, y, z = float(d[0]), float(d[1]), float(d[2])
    theta = float(np.arctan2(x, z))  # yaw in [-pi, pi]
    phi = float(np.arcsin(np.clip(y / (np.linalg.norm([x, y, z]) + 1e-12), -1.0, 1.0)))  # pitch in [-pi/2, pi/2]
    return theta, phi

def _estimate_bounds(mats: List[Tuple[np.ndarray, np.ndarray]], images: List[np.ndarray], pp_xy: np.ndarray) -> Tuple[float, float, float, float]:
    thetas = []
    phis = []
    for (R, K), img in zip(mats, images):
        h, w = img.shape[:2]
        f = float(K[0, 0])
        cx, cy = w * 0.5, h * 0.5
        # approximate FOV via four image corners rays
        pts = np.array([[0 - cx, 0 - cy, f], [w - cx, 0 - cy, f], [w - cx, h - cy, f], [0 - cx, h - cy, f]], dtype=np.float64)
        for p in pts:
            # ray in camera frame -> world (R is world-to-camera, so use R.T)
            d_w = R.T @ (p / (np.linalg.norm(p) + 1e-12))
            th, ph = _yaw_pitch_from_dir(d_w)
            thetas.append(th)
            phis.append(ph)
        # also add forward direction
        d_f = R.T @ np.array([0.0, 0.0, 1.0])
        th, ph = _yaw_pitch_from_dir(d_f)
        thetas.append(th)
        phis.append(ph)
    # unwrap theta to avoid crossing -pi/pi seam
    thetas = np.unwrap(np.array(thetas))
    theta_min, theta_max = float(np.min(thetas)), float(np.max(thetas))
    phi_min, phi_max = float(np.min(phis)), float(np.max(phis))
    # small margins
    pad_t = 0.02 * max(1e-6, theta_max - theta_min)
    pad_p = 0.02 * max(1e-6, phi_max - phi_min)
    return theta_min - pad_t, theta_max + pad_t, max(-np.pi/2, phi_min - pad_p), min(np.pi/2, phi_max + pad_p)

def render_spherical(images: List[np.ndarray], mats: List[Tuple[np.ndarray, np.ndarray]], pp_xy: np.ndarray, mode: str = "spherical", out_width: int = None, out_height: int = None) -> np.ndarray:
    assert mode in ("spherical", "cylindrical")
    # bounds
    th_min, th_max, ph_min, ph_max = _estimate_bounds(mats, images, pp_xy)
    d_theta = th_max - th_min
    # vertical extent depends on projection
    if mode == "spherical":
        d_vert = ph_max - ph_min
    else:
        d_vert = float(np.tan(ph_max) - np.tan(ph_min))
    # choose output size: roughly f pixels per radian using average f
    f_mean = float(np.mean([K[0, 0] for (_, K) in mats]))
    if out_width is None:
        out_width = int(max(640, min(4096, round(f_mean * d_theta))))
    if out_height is None:
        out_height = int(max(240, min(2048, round(f_mean * abs(d_vert)))))
    H, W = out_height, out_width
    # grids in radians
    theta = np.linspace(th_min, th_max, W, dtype=np.float64)
    TH = np.tile(theta.reshape(1, -1), (H, 1))
    if mode == "spherical":
        phi = np.linspace(ph_min, ph_max, H, dtype=np.float64)
        PH = np.tile(phi.reshape(-1, 1), (1, W))
        # unit sphere parameterization: (x,y,z)
        X = np.sin(TH) * np.cos(PH)
        Y = np.sin(PH)
        Z = np.cos(TH) * np.cos(PH)
    else:
        # cylindrical: sample linearly in v = tan(phi)
        V = np.linspace(np.tan(ph_min), np.tan(ph_max), H, dtype=np.float64)
        Vmat = np.tile(V.reshape(-1, 1), (1, W))
        denom = np.sqrt(1.0 + Vmat * Vmat) + 1e-12
        X = np.sin(TH) / denom
        Z = np.cos(TH) / denom
        Y = Vmat / denom

    # Warp all images to spherical canvas
    warped_imgs: List[np.ndarray] = []
    warped_weights: List[np.ndarray] = []
    warped_masks: List[np.ndarray] = []

    for idx, (img, mk) in enumerate(zip(images, mats)):
        R, K = mk
        f = float(K[0, 0])
        h, w = img.shape[:2]
        cx, cy = pp_xy[idx]
        # world -> camera (R is world-to-camera)
        dc_x = R[0, 0]*X + R[0, 1]*Y + R[0, 2]*Z
        dc_y = R[1, 0]*X + R[1, 1]*Y + R[1, 2]*Z
        dc_z = R[2, 0]*X + R[2, 1]*Y + R[2, 2]*Z
        visible = (dc_z > 1e-6)
        # project
        u = f * (dc_x / (dc_z + 1e-12)) + cx
        v = f * (dc_y / (dc_z + 1e-12)) + cy
        valid = visible & (u >= 0.0) & (u <= (w - 1.001)) & (v >= 0.0) & (v <= (h - 1.001))
        if not np.any(valid):
            warped_imgs.append(np.zeros((H, W, 3), dtype=np.uint8))
            warped_weights.append(np.zeros((H, W), dtype=np.float32))
            warped_masks.append(np.zeros((H, W), dtype=bool))
            continue
        map_x = u.astype(np.float32)
        map_y = v.astype(np.float32)
        sampled = cv2.remap(img, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        mask = valid
        # angle weight prefers looking direction (front-facing)
        w_ang = np.clip(dc_z.astype(np.float32), 0.0, 1.0)
        # enhance interior with distance-to-edge
        m_uint8 = (mask.astype(np.uint8))
        dist = cv2.distanceTransform(m_uint8, cv2.DIST_L2, 3)
        d_norm = dist / (dist.max() + 1e-6)
        w_tot = w_ang * d_norm
        w_tot[~mask] = 0.0
        warped_imgs.append(sampled.astype(np.float32))
        warped_weights.append(w_tot.astype(np.float32))
        warped_masks.append(mask)
        _log(f"proj[{mode}]: warped img#{idx} contrib={(w_tot>0).sum()} pixels")

    # Linear blend fallback
    if not _BLEND_MULTIBAND:
        accum = np.zeros((H, W, 3), dtype=np.float32)
        wsum = np.zeros((H, W), dtype=np.float32)
        for I, Wt in zip(warped_imgs, warped_weights):
            accum += I * Wt[..., None]
            wsum += Wt
        eps = 1e-6
        pano = np.where((wsum[..., None] > eps), accum / (wsum[..., None] + eps), 0.0)
        pano = np.clip(pano, 0, 255).astype(np.uint8)
        if mode == "spherical":
            _log(f"render_projected[{mode}]: size=({W}x{H}) theta=[{th_min:.2f},{th_max:.2f}] phi=[{ph_min:.2f},{ph_max:.2f}] (linear)")
        else:
            _log(f"render_projected[{mode}]: size=({W}x{H}) theta=[{th_min:.2f},{th_max:.2f}] v=[{np.tan(ph_min):.2f},{np.tan(ph_max):.2f}] (linear)")
        return pano

    # Multi-band blending across all warped images
    def _gauss(img: np.ndarray, sigma: float) -> np.ndarray:
        k = max(3, int(round(sigma * 6)) | 1)
        return cv2.GaussianBlur(img, (k, k), sigmaX=sigma, sigmaY=sigma, borderType=cv2.BORDER_REFLECT)

    # Max-responsibility map
    W_stack = np.stack(warped_weights, axis=0)  # (N,H,W)
    argmax_idx = np.argmax(W_stack, axis=0)
    Wmax_list: List[np.ndarray] = []
    for i in range(len(images)):
        Wmax = (argmax_idx == i).astype(np.float32)
        # zero where coverage is missing entirely
        Wmax *= (W_stack[i] > 0).astype(np.float32)
        Wmax_list.append(Wmax)

    # Band-pass blending
    Klev = _MB_LEVELS
    sigma0 = _MB_SIGMA
    # Initialize per-image current intensity and weight
    I_prev_list = [I for I in warped_imgs]  # float32
    W_prev_list = [W for W in Wmax_list]

    blended_f = np.zeros((H, W, 3), dtype=np.float32)
    for k in range(Klev):
        sigma_k = sigma0 * (k + 1)
        sigma_w_k = (sigma0 * ((2 * k + 1) ** 0.5))
        sum_w = np.zeros((H, W), dtype=np.float32)
        contrib = np.zeros((H, W, 3), dtype=np.float32)
        for i in range(len(images)):
            I_prev = I_prev_list[i]
            W_prev = W_prev_list[i]
            I_blur = _gauss(I_prev, sigma_k)
            B_i_k = I_prev - I_blur
            W_i_k = _gauss(W_prev, sigma_w_k)
            contrib += B_i_k * W_i_k[..., None]
            sum_w += W_i_k
            I_prev_list[i] = I_blur
            W_prev_list[i] = W_i_k
        eps = 1e-6
        blended_f += np.where((sum_w[..., None] > eps), contrib / (sum_w[..., None] + eps), 0.0)
        _log(f"proj-multiband[{mode}]: level={k+1}/{Klev} sigma={sigma_k:.2f} sigma_w={sigma_w_k:.2f}")

    # Low-frequency residual
    sum_w_low = np.zeros((H, W), dtype=np.float32)
    I_low_acc = np.zeros((H, W, 3), dtype=np.float32)
    for i in range(len(images)):
        W_low_i = _gauss(W_prev_list[i], sigma0 * ((2 * Klev + 1) ** 0.5))
        I_low_i = I_prev_list[i]
        I_low_acc += I_low_i * W_low_i[..., None]
        sum_w_low += W_low_i
    eps = 1e-6
    blended_f += np.where((sum_w_low[..., None] > eps), I_low_acc / (sum_w_low[..., None] + eps), 0.0)

    pano = np.clip(blended_f, 0, 255).astype(np.uint8)
    if mode == "spherical":
        _log(f"render_projected[{mode}]: size=({W}x{H}) theta=[{th_min:.2f},{th_max:.2f}] phi=[{ph_min:.2f},{ph_max:.2f}] (multiband)")
    else:
        _log(f"render_projected[{mode}]: size=({W}x{H}) theta=[{th_min:.2f},{th_max:.2f}] v=[{np.tan(ph_min):.2f},{np.tan(ph_max):.2f}] (multiband)")
    return pano

# ----------------------
# Gain Compensation (Section 6)
# ----------------------

def _resize_with_scale(img: np.ndarray, max_w: int):
    h, w = img.shape[:2]
    if w <= max_w:
        return img.copy(), 1.0
    s = max_w / float(w)
    out = cv2.resize(img, (int(round(w*s)), int(round(h*s))))
    return out, s

def _warp_mask_and_gray(gray_j: np.ndarray, H_ij: np.ndarray, shape_i: Tuple[int, int]):
    h_i, w_i = shape_i
    warped_j = cv2.warpPerspective(gray_j, H_ij, (w_i, h_i), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    mask_j = cv2.warpPerspective(np.ones_like(gray_j, dtype=np.uint8)*255, H_ij, (w_i, h_i), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    mask = mask_j > 0
    return warped_j, mask

def gain_compensation(images: List[np.ndarray], mats: List[Tuple[np.ndarray, np.ndarray]],
                      edges: List[Tuple[int, int, int, np.ndarray]],
                      max_sample_width: int = 800, sigma_N: float = 10.0, sigma_g: float = 0.1,
                      min_overlap_px: int = 500,
                      order: List[int] = None,
                      clamp_range: Tuple[float, float] = (0.8, 1.25),
                      use_order_adjacency: bool = True):
    n = len(images)
    if n < 2 or len(edges) == 0:
        _log("gain: skip (insufficient pairs)")
        return np.ones((n,), dtype=np.float64)

    # Build low-res grays and per-image scale
    grays = []
    scales = []
    for idx, img in enumerate(images):
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        g_small, s = _resize_with_scale(g, max_sample_width)
        grays.append(g_small)
        scales.append(s)
        _log(f"gain: img#{idx} lowres=({g_small.shape[1]}x{g_small.shape[0]}) scale={s:.4f}")

    # Build H_ij in low-res coordinates: H_ij_low = S_i * H_ij * S_j^{-1}
    def H_low(i, j):
        R_i, K_i = mats[i]
        R_j, K_j = mats[j]
        H = K_i @ (R_i @ R_j.T) @ np.linalg.inv(K_j)
        si = scales[i]
        sj = scales[j]
        S_i = np.array([[si,0,0],[0,si,0],[0,0,1]], dtype=np.float64)
        S_j_inv = np.array([[1.0/sj,0,0],[0,1.0/sj,0],[0,0,1]], dtype=np.float64)
        return S_i @ H @ S_j_inv

    # Assemble linear system in log-domain: h = log(g)
    # Minimize sum w (h_i - h_j - d_ij)^2 + lam sum h_i^2, where d_ij = log(mj) - log(mi)
    A = np.zeros((n, n), dtype=np.float64)
    b = np.zeros((n,), dtype=np.float64)
    weight_sum = np.zeros((n,), dtype=np.float64)
    wN = 1.0 / (sigma_N * sigma_N)
    lam = 1.0 / (sigma_g * sigma_g)

    # Build list of pairs to constrain gains:
    # 1) all matched edges
    # 2) adjacent neighbors in final rendering order (including wrap-around),
    #    so首尾亮度也被约束，避免整体漂移导致端点不一致
    pair_set = set()
    pairs_to_use: List[Tuple[int, int]] = []
    for (i, j, _inl, _H) in edges:
        p_min, p_max = (i, j) if i < j else (j, i)
        if (p_min, p_max) not in pair_set:
            pair_set.add((p_min, p_max))
            pairs_to_use.append((i, j))
    if use_order_adjacency and order and len(order) >= 2:
        # consecutive neighbors
        for u, v in zip(order[:-1], order[1:]):
            p_min, p_max = (u, v) if u < v else (v, u)
            if (p_min, p_max) not in pair_set:
                pair_set.add((p_min, p_max))
                pairs_to_use.append((u, v))
        # wrap-around seam between first and last in the final panorama
        u, v = order[0], order[-1]
        p_min, p_max = (u, v) if u < v else (v, u)
        if (p_min, p_max) not in pair_set:
            pair_set.add((p_min, p_max))
            pairs_to_use.append((u, v))

    used_pairs = 0
    for (i, j) in pairs_to_use:
        H_ij = H_low(i, j)
        gi = grays[i]
        gj = grays[j]
        warped_j, mask = _warp_mask_and_gray(gj, H_ij, gi.shape[:2])
        N = int(mask.sum())
        if N < min_overlap_px:
            continue
        mi = float(gi[mask].mean())
        mj = float(warped_j[mask].mean())
        w = N * wN
        # log-domain measurement
        eps = 1e-6
        d = np.log(mj + eps) - np.log(mi + eps)
        # contribute to Laplacian system
        A[i, i] += w
        A[j, j] += w
        A[i, j] -= w
        A[j, i] -= w
        b[i] += w * d
        b[j] -= w * d
        weight_sum[i] += w
        weight_sum[j] += w
        used_pairs += 1
        _log(f"gain: pair({i},{j}) N={N} mi={mi:.2f} mj={mj:.2f} w={w:.2f} d={d:.4f}")

    # Priors: (g_i - 1)^2 * lam
    for i in range(n):
        A[i, i] += lam

    # Anchor one image's gain to 1 to fix scale (avoid trivial g=0 solution)
    if used_pairs > 0:
        ref_idx = int(np.argmax(weight_sum))
    else:
        ref_idx = 0
    _log(f"gain: anchor index={ref_idx} to 1.0 (weight_sum={weight_sum[ref_idx]:.2f})")
    A[ref_idx, :] = 0.0
    A[:, ref_idx] = 0.0
    A[ref_idx, ref_idx] = 1.0
    b[ref_idx] = 0.0  # h_ref = 0 => g_ref = 1

    # Solve
    try:
        # regularize
        A_reg = A + 1e-8 * np.eye(n)
        h = np.linalg.solve(A_reg, b)
    except np.linalg.LinAlgError:
        h, *_ = np.linalg.lstsq(A, b, rcond=None)
    # Map back to gains
    g = np.exp(h)
    # Normalize so median gain is ~1 (optional stabilization)
    med = float(np.median(g))
    if med > 0:
        g = g / med
    # Clamp gains to a conservative range
    g = np.clip(g, clamp_range[0], clamp_range[1])
    _log(f"gain: used_pairs={used_pairs} gains={g} (min={g.min():.3f} max={g.max():.3f})")
    return g

# ----------------------
# IO Helpers
# ----------------------

def load_images_from_folder(folder: str, max_width: int = None) -> List[np.ndarray]:
    exts = (".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff")
    files = [f for f in sorted(os.listdir(folder)) if f.lower().endswith(exts)]
    imgs = []
    for name in files:
        path = os.path.join(folder, name)
        img = cv2.imread(path)
        if img is None:
            continue
        if max_width and img.shape[1] > max_width:
            scale = max_width / img.shape[1]
            img = cv2.resize(img, (int(img.shape[1]*scale), int(img.shape[0]*scale)))
        imgs.append(img)
        _log(f"load: {name} size=({img.shape[1]}x{img.shape[0]})")
    _log(f"load_images_from_folder: count={len(imgs)} from={folder}")
    return imgs
