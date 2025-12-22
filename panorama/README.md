# Panorama Stitching (Feature Matching + RANSAC)

本项目基于 Brown & Lowe 论文流程，实现基础的特征匹配与图像拼接：
- SIFT 特征提取（使用 OpenCV 实现）
- 特征匹配（Lowe 比率测试）
- RANSAC 估计单应矩阵
- 透视变换与线性权重融合（基础版）

## 快速开始

### 1. 安装依赖
```bash
pip install -r requirements.txt
```

### 2. 运行（相对路径简化）
基根目录为 `C:\Myfiles\AR\Image`，所有相对路径以此为参照。

示例：对已切片目录进行拼接并输出到统一结果目录：
```bash
python run.py --images images/slice --output result/panorama.jpg --max_width 1600
```
参数说明：
- `--images`：输入图像文件夹，支持相对路径（默认 `images/slice`）。
- `--output`：输出全景图路径，支持相对路径（默认 `result/panorama.jpg`）。
- `--order by_name|none|bundle`：按文件名顺序（默认）、自动排序（图匹配图），或启用 Bundle Adjustment 全局优化。
- `--max_width 1600`：加载时限制最大宽度以提升稳定性与速度。
- `--verbose`：打印过程性输出（特征数、匹配数、RANSAC内点、图匹配图边数、BA候选与耗时等）。
 - `--straighten`：在 bundle 模式中启用自动直化（第5节）。
 - `--gain`：在 bundle 模式中启用增益补偿（第6节），根据重叠区域平均亮度估计每张图的全局增益并统一亮度。

## 说明
- 这是基础版本，重点覆盖“特征匹配与图像拼接”的作业要求。
- 为了尽快得到可用结果，SIFT暂使用 OpenCV 接口；后续可替换为自研 SIFT 复现模块。
- 融合支持两种方式：
	- Feather Blending（默认）：使用距离变换的软权重做线性融合，速度快。
	- Multi-Band Blending（论文第7节，`--multiband`）：按频带分别融合，低频范围大、高频范围小，减少缝隙与模糊。

### 模式说明
- 顺序拼接（`--order by_name`）：按文件名顺序两两拼接。
- 自动排序（`--order none`）：构建匹配图，使用 Kruskal 最大生成树 + DFS 派生线性序列，再拼接。
- 全局优化（`--order bundle`）：依据论文第4节进行 Bundle Adjustment，优化每张图的旋转向量 `theta(3)` 与焦距 `f`，使用 Huber 损失与参数先验，得到全局一致的 `H_ij = K_i R_i R_j^T K_j^{-1}` 后再融合。
	- 自动直化（论文第5节，`--straighten`）：根据各相机的水平轴 `X` 向量求取上向量 `u`，计算全局旋转使 `u` 与竖直方向对齐，减少输出全景的波浪形失真；由于本实现为平面拼接，默认不启用，需手动加 `--straighten`。

示例（自动排序 + 过程日志）：
```bash
python run.py --images images/slice --output result/panorama_auto.jpg --order none --max_width 1600 --verbose
```

示例（Bundle Adjustment + 过程日志）：
```bash
python run.py --images images/slice --output result/panorama_ba.jpg --order bundle --max_width 1600 --verbose
```
（可选）增加直化开关：
```bash
python run.py --images images/slice --output result/panorama_ba.jpg --order bundle --max_width 1600 --verbose --straighten

### 多带融合示例

启用多带融合并设定层数与基础 σ：

```
python run.py --images images/slice --output result/panorama_mb.jpg \
	--order bundle --gain --multiband --mb-levels 5 --mb-sigma 2.0 --verbose
```

过程化输出示例：
- `multiband: level=1/5 sigma=2.00 sigma_w=1.41`
- `warp_and_blend[multiband]: canvas=(W x H) levels=5 sigma0=2.0 elapsed=...s`

注意：多带融合在平面画布坐标系中进行，若要获得与论文更一致的几何一致性，可在后续版本迁移到球面坐标域后再融合。
```
注意：直化在论文中以球面渲染坐标系进行，若在平面拼接中启用，可能在部分数据上引入竖直错位；建议先在 `--verbose` 模式下观察直化旋转角度（通常应较小），必要时关闭直化后再执行拼接。

### 增益补偿（第6节）
- 原理：在每对重叠图像的公共区域，计算两图的平均亮度 `\bar{I}_{ij}` 与 `\bar{I}_{ji}`，建立加权二次目标 `∑ N_{ij} (g_i \bar{I}_{ij} - g_j \bar{I}_{ji})^2 + λ∑(g_i-1)^2`，求解每张图的全局增益 `g_i`。
- 实现：
	- 使用全局单应 `H_{ij}` 将图 `j` 的灰度低分辨率图像透视到 `i` 的低分辨率坐标中，得到重叠掩码与均值。
	- 以 `N_{ij}` 像素数作为权重，构建对称线性系统并加入先验 `(g_i-1)^2/σ_g^2`，求解 `g`。
	- 对原图像按 `g_i` 做线性缩放后再进行拼接与融合。
- 使用示例：
```bash
python run.py --images images/slice --output result/panorama_ba_gain.jpg --order bundle --gain --max_width 1600 --verbose
```
备注：为稳定性，增益在低分辨率上估计，并对 `g_i` 做合理范围裁剪（默认 [0.5, 2.0]）。

### 性能与调优
- 建议在 `--max_width` 1000–1600 之间选择，降低计算开销。
- BA 路径默认使用 FLANN 加速匹配，并仅对每张图的 Top-6 候选执行 RANSAC；每对最多取 400 内点参与优化，以控制规模。
- 若仍较慢，可进一步降低输入尺寸；如需更细的速度/质量权衡，可在代码中调整 `m_candidates` 与 `max_inliers_per_pair`。

### 辅助工具
- 切片脚本位于 `tools/slice_images.py`，用于从大图生成带重叠的子图以验证拼接：
```bash
python tools/slice_images.py --input images --output images/slice --rows 2 --cols 3 --overlap 0.2
```

## 目录结构
- `stitch.py`：核心算法，特征提取/匹配/RANSAC/变换/融合
- `run.py`：命令行入口，读取图像并保存输出
- `requirements.txt`：依赖列表
 - `tools/slice_images.py`：生成重叠切片的辅助脚本

## 注意
- 建议提供拍摄顺序的图像，重叠区域充足、相机绕同一中心旋转效果更好。
- 若存在明显曝光差异、径向畸变或遮挡，基础融合可能出现缝；可后续加入增益补偿与多频带融合。
