# 泊松图像编辑（复现前3节：引导插值与无缝克隆）

本实现覆盖论文到第3节的核心：
- 引导插值的离散泊松求解（狄利克雷边界条件）
- 无缝克隆（导入梯度, import gradients）
- 混合梯度（mixed gradients）

目录中的关键文件：
- poisson/poisson_edit.py：核心求解与API（`poisson_clone`）
- poisson/clone.py：命令行脚本（import/mixed 两种模式）
- poisson/requirements.txt：运行所需依赖

## 环境依赖
不创建虚拟环境，直接安装（建议在当前 Python 环境）：

```bash
pip install -r poisson/requirements.txt
```

包含：numpy、scipy、Pillow。

## 数据准备
- 源图（src）：RGB 图像
- 目标图（dst）：RGB 图像
- 掩码（mask）：与源图等尺寸的单通道或任意图，非零/白色代表选区 Ω（需要克隆的区域）
- 偏移（offset_x, offset_y）：将源坐标平移后贴到目标坐标的位置（单位：像素）

> 例：`offset_x=50, offset_y=30` 表示源图 (0,0) 会放置到目标 (30,50)。

## 快速开始

- 导入梯度（经典无缝克隆）
```bash
python -m poisson.clone --src path/to/src.png \
  --dst path/to/dst.jpg \
  --mask path/to/mask.png \
  --offset_x 50 --offset_y 30 \
  --mode import \
  --out path/to/out_import.png
```

- 混合梯度（按梯度幅值选择更强的一侧）
```bash
python -m poisson.clone --src path/to/src.png \
  --dst path/to/dst.jpg \
  --mask path/to/mask.png \
  --offset_x 50 --offset_y 30 \
  --mode mixed \
  --out path/to/out_mixed.png
```

## 说明与注意
- 掩码需与源图同尺寸；掩码白色（或非零）区域将作为 Ω。
- 结果会在目标图上“无缝”插入源的内容（import），或按更强梯度融合（mixed）。
- 代码使用 4-连通离散化，自动处理目标边界（度数 < 4 的情况）。
- 矩阵使用稀疏格式构建，优先 `spsolve`，失败则退化到共轭梯度 `cg`。
- 对大掩码区域，建议先小范围尝试，确认偏移与掩码正确后再扩大。

## 常见问题
- “Ω 为空”错误：通常是偏移设置不当或掩码区域在偏移后落到目标图之外。
- 颜色溢出或发灰：算法已做裁剪 [0,1]；若视觉偏差大，检查源/目标的色彩空间与掩码是否包含孔洞。
- 透明/镂空对象：可配合“混合梯度”与合适的掩码（包含孔洞）获得更自然效果。

## 与论文对照
- 公式 (7) 的离散系统：本实现对 Ω 中每个像素构造 `|N_p| f_p - \sum f_q = \sum f_q^* + \sum v_{pq}`
- 导入梯度：`v_{pq} = g_p - g_q`
- 混合梯度：按 `|f_p^* - f_q^*|` 与 `|g_p - g_q|` 比较，选更大者的差分

如需扩展到第4节（纹理扁平化/局部照明/颜色修改等），可在 `poisson_edit.py` 中扩展 `v_{pq}` 的构造逻辑。
