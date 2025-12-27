# 文件 2：2506.17206v1.pdf

# DreamCube：通过多平面同步进行 3D 全景图生成
黄昱坤¹，周燕宁²，王家楠³，黄恺宜¹，刘西慧¹
¹香港大学 ²腾讯 ³Astribot
https://yukun-huang.github.io/DreamCube/
从单视图生成 RGB-D 全景图

## 摘要
3D 全景图合成是一项前景广阔但具有挑战性的任务，要求生成的 omnidirectional 内容具有高质量和多样化的视觉外观及几何结构。现有方法利用预训练的 2D 基础模型中的丰富图像先验来规避 3D 全景数据稀缺的问题，但 3D 全景图与 2D 单视图之间的不兼容性限制了其有效性。在本工作中，我们证明通过对 2D 基础模型中的算子应用多平面同步，可以将其能力无缝扩展到 omnidirectional 领域。基于此设计，我们进一步引入了 DreamCube，一种用于 3D 全景图生成的多平面 RGB-D 扩散模型，它最大限度地重用 2D 基础模型先验，以实现多样的外观和准确的几何结构，同时保持多视图一致性。广泛的实验证明了我们的方法在全景图像生成、全景深度估计和 3D 场景生成方面的有效性。

## 1 引言
人类生活在一个完全沉浸的 3D 环境中。模拟这种沉浸式体验对于虚拟现实、游戏和机器人等应用至关重要 [47, 58, 65]。作为构建 3D 世界的基础技术，omnidirectional 内容合成旨在生成覆盖完整 $360° \times 180°$ 视野的视觉内容，包含外观和几何结构。尽管有此必要性，现代生成模型 [8, 28, 41] 需要大量训练数据，但当前可用的 omnidirectional 资产的规模与传统透视图像相比仍然相对较小。

利用预训练的 2D 扩散模型 [41] 中的丰富图像先验，先前的工作 [1, 9, 21, 30, 51, 52, 53, 60, 62] 探索重新利用基于扩散的图像生成器来创建 $360°$ 全景图，这规避了全景数据不足的问题。虽然这些工作中的大多数 [1, 9, 52, 53, 60, 62] 为简单起见采用 equirectangular 投影 (ERP) 表示全景图，但这种方法带来了重大挑战。ERP 在两极附近引起严重的空间畸变，导致像素分布与预训练模型所训练的透视图像有根本不同。这些畸变不仅影响视觉质量，还限制了预训练知识的可迁移性，导致生成质量欠佳，特别是在两极。

全景图合成的另一种解决方案是多平面方法，它利用 2D 扩散来生成同步的多透视图像。通常，多平面图像更接近预训练 2D 扩散模型的域内分布，并且可以原生产生更高分辨率全景图。然而，多个平面的独立生成会导致严重的接缝不一致。据我们所知，所有现有的多平面全景图生成工作 [21, 51] 都采用视场 (FoV) 重叠来改善接缝不一致。虽然在一定程度上有效，但重叠平面实际上会导致计算冗余并降低有效图像分辨率。此外，我们经验性地发现，FoV 重叠的多平面在非图像域（如 LDM [41] 的潜在空间和 Z 深度域）表现出显著的不兼容性，如图 2 所示。这些不兼容性表现为重叠区域中存在冲突的非唯一 z 深度值，最终导致伪影。这些局限性引出了一个根本问题：_能否在不使用 FoV 重叠的情况下解决接缝不一致？_

为了解决这个问题，我们对 2D 扩散模型进行了首次彻底分析，以确定多平面生成中接缝不一致的原因。我们的分析表明，这些不一致的根源在于 omnidirectional 图像域中某些神经算子的平移不等价性。令人惊讶的是，我们发现通过调整这些算子使其在 omnidirectional 中平移等价，现有的 2D 扩散模型可以生成接缝一致的全景多平面，而无需微调或 FoV 重叠。在本工作中，我们将这种调整称为“多平面同步”。

基于多平面同步，我们引入了 DreamCube，这是一个新颖的框架，通过联合全景外观和几何建模，从单视图生成 RGB-Depth (RGB-D) cube map。受基于扩散的深度估计 [10, 15, 22, 26] 先前工作的启发，我们重新利用预训练的 2D 扩散模型进行多平面图像和深度生成。与之前基于 equirectangular 的 RGB-D 全景图生成方法 [49, 55] 不同，我们采用 cube map 作为全景图表示。这一选择很重要，因为 cube map 每个平面中的像素是均匀分布的（由于透视投影而非 equirectangular 投影），因此与预训练 2D 扩散模型的域内分布保持一致。表 1 比较了我们的方法与现有全景图生成方法在关键维度上的差异。结合多平面同步，我们的方法最大限度地利用预训练的 2D 扩散模型进行全景外观和几何的联合建模。由此产生的 RGB-D cube map 可以轻松提升为 3D 场景，从而有效地实现从单视图到 omnidirectional 3D 场景的生成。

我们的主要贡献如下：
* 我们彻底分析了现有 2D 扩散模型在全景多平面生成中的算子不兼容性，并提出了一种多平面同步策略，无需微调或 FoV 重叠即可实现接缝一致的 cube map 生成。
* 基于多平面同步，我们进一步引入了 DreamCube，一种从单视图生成带掩码的 RGB-D cube map 的生成器，用于全景外观和几何生成。
* 广泛的实验证明了我们的方法在 RGB-D 全景图生成、全景深度估计和 3D 场景生成方面的有效性。

## 2 相关工作
**2D 全景图生成。** 全景图生成旨在从文本提示或部分图像创建 360 度全景图。早期工作 [4, 36] 利用 GAN [11] 进行全景图生成，而最近的扩散模型则实现了更复杂的全景合成。当前方法要么从窄视场图像迭代外扩 360° 全景图 [2, 30, 33]，要么直接生成完整全景图 [51, 52, 53, 55, 60, 62]。许多方法采用 equirectangular 投影 (ERP) 来表示 360°×180° 视图，但面临几何畸变的挑战，尤其是在极地区域。PanFusion [62] 通过结合全景图和透视域的双分支扩散模型以及专门的注意力机制来解决此问题，而 DiffPano [60] 引入了球面核线感知的注意力模块以确保一致性。已经提出了各种去噪和解码策略 [52, 53, 55] 来减少拼接伪影。为了避免极地畸变并利用预训练的透视图像扩散模型，替代方法 [21, 51] 生成多个透视视图。CubeDiff [21] 引入了 cube map 表示，将 360° 视图投影到立方体的六个面上，在保持一致性的同时有效消除严重畸变。然而这些多平面方法使用 FoV 重叠来减少接缝伪影，这引入了计算冗余并限制了有效分辨率。

**生成式深度估计。** 各种方法探索扩散模型进行深度估计 [6, 20, 44, 45, 63]。Marigold [22] 将预训练的潜在扩散模型转换为以图像为条件的深度估计器。然而，直接将这些深度估计方法应用于全景图图像存在挑战：ERP 和透视图像表示之间的域差距会降低性能。或者，独立估计多个透视视图的深度需要额外的对齐步骤以确保一致性。DAC [12] 尝试在统一框架内联合学习 ERP 和透视空间中的深度，但其有效性仍然有限。

**联合外观和几何建模。** 另一类工作联合建模外观和几何 [7, 29, 57]。GeoWizard [10] 用几何切换器和场景分布解耦器扩展了 Stable Diffusion，以联合预测深度和法线。Orchid [26] 训练了一个用于新联合潜在空间的 VAE，该空间包含深度和法线。这种联合建模策略也在特定领域（例如以人为中心的场景 [19, 24, 34]）中展示了有效性。遵循这一趋势，我们为全景图生成联合建模外观和深度信息，以增强场景结构理解并为后续 3D 场景创建获取高质量深度图。与之前的 RGB-D 全景图生成方法 [49, 55] 不同，我们的方法直接在透视图像上操作，更好地利用预训练模型的先验知识，同时联合建模外观和深度以创建高质量全景场景。

## 3 多平面同步
### 3.1 初步：全景图表示
全景图表示指的是存储 360 度图像或视频的方法，允许观看者从单一视点向各个方向观看。Equirectangular 和 cube map 格式是两种主要格式，因为它们与现有的图像处理框架兼容。

**Equirectangular** 表示将全景内容投影到矩形网格上，其中水平轴代表经度，垂直轴代表纬度。这种格式由于简单且与标准图像和视频格式兼容，是存储和传输 360 度图像和视频最常用的格式之一。尽管易于使用，但 equirectangular 表示存在显著畸变，尤其是在像素被拉伸的极点附近。

**Cube map** 表示将全景场景划分为立方体的六个正方形面，每个面代表 90 度视场。Cube map 的主要优势是其像素在整个视场上均匀分布，与球面表示相比，最小化了畸变。然而，它可能在立方体面相交的边缘处引入不连续性，可能需要额外处理以确保无缝过渡。在我们的工作中，我们采用 cube map 表示，因为它畸变最小且与预训练的 2D 扩散模型兼容。

### 3.2 多平面同步
直接将预训练在单视图图像上的 2D 扩散模型应用于 cube map 等多平面全景表示面临一个根本限制：它们独立生成每个面，没有内在相关性，这导致相邻立方体面的接缝处出现不连续性。为了解决这个问题，我们提出了多平面同步，无需微调或显式构建重叠区域 [21, 51] 即可实现无缝全景生成。

为了展示我们的多平面同步，我们在整个工作中使用基于 U-Net 的扩散模型 [41] 和六平面 cube map。然而，建立的原理与架构无关，可以适应其他扩散框架，如 DiT [37] 和替代的全景图表示，只需最小修改。

**空间算子分析。** 理想情况下，神经算子在 omnidirectional 表示中应保持平移等价，但 2D 扩散模型中的标准算子（例如，自注意力）破坏了这一特性。例如，在标准 2D 卷积中，每个立方体面的边界像素用零填充，而不是来自相邻面的信息，导致 cube map 接缝处的不连续性。因此，必须调整涉及空间域的所有 2D 扩散算子，以确保在 omnidirectional 域中的平移不变性。

**将空间算子同步到 cube map。** 对于基于 U-Net 的扩散模型，我们将三个关键算子从单视图 ($H \times W$) 适配到多平面域 ($M \times H \times W$，其中对于 cube map $M=6$): (1) 同步注意力 - 将 token 从 $(BM) \times (HW) \times C$ 重塑为 $B \times (MHW) \times C$，使注意力能够跨所有面同时操作；(2) 同步 2D 卷积 - 用来自相邻面的几何投影像素替换零填充；(3) 同步组归一化 - 跨所有平面全局计算统计量，而非独立地按视图计算。

**备注。** 虽然这些算子的个别适配存在于先前的工作中 - [46, 21] 中的展平注意力、[36] 中的投影重采样以及 [16, 21] 中的平铺组归一化，但没有一个提供全面的解决方案。我们提出的多平面同步为 2D 扩散模型提供了更完整和系统的适配，以支持 omnidirectional 图像域。如图 3 所示，我们的方法可以应用于各种预训练的 2D 扩散模型，如 Stable Diffusion [41] 和 Marigold [22]，以实现 omnidirectional 生成。这些结果证明了我们的方法在全景图生成和全景深度估计等 omnidirectional 视觉任务中的有效性和潜力。

## 4 方法
在本节中，我们介绍 **DreamCube**，一种用于联合全景外观和几何生成的带掩码 RGB-D cube map 扩散模型。

### 4.1 生成式公式化
我们将 RGB-D cube map 的生成概念化为生成六个彩色图像 $\bm{x}_c \in \mathbb{R}^{M \times H \times W \times 3}$ 及其对应的深度图 $\bm{x}_d \in \mathbb{R}^{M \times H \times W}$，其中 $M = 6$ 表示立方体视图的数量。这些视图中的每一个都与 cube map 的特定面相关联，即 _前_、_右_、_后_、_左_、_上_ 和 _下_。给定单视图 RGB-D 图像和多视图文本作为条件，我们的模型旨在通过同步扩散去噪过程生成其他立方体视图的 RGB-D 图像。

在训练时，我们首先使用预训练的 VAE [41] 将彩色 cube map $\bm{x}_c$ 和对应的深度 cube map $\bm{x}_d$ 编码为潜在变量 $z_c \in \mathbb{R}^{M \times H' \times W' \times 4}$ 和 $z_d \in \mathbb{R}^{M \times H' \times W' \times 4}$。特别是，深度输入 $\bm{x}_d$ 被广播到 3 个通道以匹配 VAE 的配置。然后，对带掩码的高斯噪声 $\bm{\epsilon}^{(t)}_c$ 和 $\bm{\epsilon}^{(t)}_d$ 进行采样并注入 $\bm{z}_c$ 和 $\bm{z}_d$，分别获得 $\bm{z}^{(t)}_c$ 和 $\bm{z}^{(t)}_d$。注意，条件图像潜在变量（不失一般性，我们选择前视图作为条件）在整个扩散过程中保持无噪声。最后，图像潜在变量 $\bm{z}^{(t)}_c$ 和深度潜在变量 $\bm{z}^{(t)}_d$ 与位置编码和掩码在通道轴上连接，并输入扩散 U-Net。我们使用 $v$-预测 [42] 作为学习目标，训练损失如下：

$$
\mathcal{L} = \mathbb{E}_{\bm{x}_c, \bm{\epsilon}_c \sim \mathcal{N}(0,I), t \sim \mathcal{U}(T)} \|\bm{v}^{(t)}_c - \hat{\bm{v}}^{(t)}_c\|^2_2 + \mathbb{E}_{\bm{x}_d, \bm{\epsilon}_d \sim \mathcal{N}(0,I), t \sim \mathcal{U}(T)} \|\bm{v}^{(t)}_d - \hat{\bm{v}}^{(t)}_d\|^2_2,
$$

其中 $\bm{v}^{(t)}_c$ 和 $\bm{v}^{(t)}_d$ 由扩散 U-Net 预测。

在推理时，将条件图像潜在变量 $\bm{c}_c \in \mathbb{R}^{1 \times H' \times W' \times 4}$ 和深度潜在变量 $\bm{c}_d \in \mathbb{R}^{1 \times H' \times W' \times 4}$ 与高斯噪声连接以获得初始噪声潜在变量 $\bm{z}^{(T)}_c$ 和 $\bm{z}^{(T)}_d$。这些噪声潜在变量将随着时间步从 $T$ 减小到 $1$ 而迭代地去噪，以获得无噪声 cube map 潜在变量 $\bm{z}^{(0)}_c$ 和 $\bm{z}^{(0)}_d$。最终结果可以通过 VAE 解码这些潜在变量得到。

### 4.2 DreamCube：RGB-D cube map 扩散
如图 4 所示，DreamCube 采用了几种设计，以实现从单视图生成 RGB-D cube map，其中包括深度数据处理、omnidirectional 位置编码和多平面同步。

**深度数据处理。** 全景深度数据通常使用欧几里得距离度量，其深度分布与 RGB 图像分布显著不同（例如，图 2 中平坦墙壁上的圆圈所示），这阻碍了 RGB 图像和深度图的联合建模。因此，与之前的工作 [49, 55] 不同，DreamCube 建模 Z 距离，这更符合扩散图像先验，而不是欧几里得距离。

此外，DreamCube 基于条件视图估计其他立方体视图的深度图。即使条件深度值位于扩散的域内范围 $[-1.0,+1.0]$ 内，其他视图的生成深度也可能超出此范围，导致性能下降。受最近深度修复工作 [35] 的启发，我们采用深度重新缩放策略。具体来说，在输入前，我们将条件深度重新缩放到 $[-s,+s]$ 的范围，其中实数 $s$ 小于 1。此策略为其他视图的深度生成创造了额外的余量，从而避免了域外深度值。

**Omnidirectional 位置编码。** 为确保几何一致性和生成的立方体面之间连贯的对象关系，我们通过集成从立方体 3D 几何派生的位置编码来提高 LDM [41] 的空间感知能力。具体来说，对于立方体面上的每个点，我们将其坐标投影到单位球面上，$(x,y,z)$ 值归一化到 $[-1,1]$。然后将这些归一化坐标作为三个附加通道附加到 LDM 的潜在表示中。这种编码策略对每个潜在补丁相对于其立方体面的空间信息进行编码，同时确保平滑的 omnidirectional 过渡 - 解决了 CubeDiff [21] 提出的基于 UV 的编码的局限性（见图 5 的比较）。

**多平面同步扩散。** 如第 3.2 节所述，所提出的多平面同步可以改进 2D 扩散模型以处理 omnidirectional 图像表示。具体来说，扩散 U-Net 和 VAE 中的所有自注意力、2D 卷积和组归一化都更改为多平面同步算子。此策略使 DreamCube 能够对多平面 omnidirectional 表示进行建模，显著缓解了 cube map 生成中棘手的接缝不连续和色调不一致问题。

### 4.3 从 RGB-D Cube Map 构建 3D 场景
生成的 RGB-D 全景图包含每个像素的方向和距离，因此可以通过将所有像素投影到 3D 空间中来获得彩色的 3D 点云。我们可以进一步将点云转换为不同的 3D 表示，例如 3D 网格和 3D 高斯 [23]。注意，这些转换可以通过可微分优化或手写算法实现。我们选择手写算法，以便在几秒钟内从 RGB-D 全景图中快速重建 3D 场景。具体来说，对于 3D 网格重建，我们使用获得的点云作为顶点，顶点颜色由对应像素的 RGB 值分配。顶点之间的连接可以根据图像像素的邻接关系提取。对于 3D 高斯，每个高斯点的位置和颜色可以直接从彩色点云分配，而其他属性使用类似于 WonderWorld [61] 的方法推断。

值得一提的是，不同的全景图投影会影响重建的 3D 场景的质量。对于基于 equirectangular 的 RGB-D 全景图，由于在两极存在显著的几何畸变，重建的 3D 点云将分布不均匀，并在顶部和底部极点特别密集。相比之下，来自 RGB-D cube map 的 3D 点分布更均匀和规则，如图 9 所示。

## 5 实验
### 5.1 实现细节
我们使用 PyTorch 实现多平面同步和 DreamCube。对于 DreamCube，我们使用 Stable Diffusion v2 [41] 作为预训练主干。训练时，我们采用具有 1000 个时间步的 DDPM 噪声调度器 [18]。我们使用批量大小为 4 进行训练，其中 RGB 图像和深度图的分辨率为 $512 \times 512$。使用随机旋转和翻转来扩展全景训练数据的数量和多样性。深度重新缩放参数 $s$ 在训练期间从 $[0.2,1.0]$ 的均匀分布中随机采样。我们冻结了 VAE 并对扩散 U-Net 进行了 10 个周期的微调。我们使用 AdamW 优化器，学习率为 $2 \cdot 10^{-5}$。整个训练过程在大约四块 Nvidia L40S GPU 上花费了两天时间。推理时，我们采用具有 50 个采样步长的 DDIM 噪声调度器 [48]。推理时深度重新缩放参数 $s$ 固定为 0.6。

### 5.2 数据集
我们在两种不同的数据设置下进行实验，以全面评估我们的方法在各种场景下的性能：

**室内设置。** 为了与先前工作进行公平比较，我们首先在 Structured3D 数据集 [64] 上评估我们的方法，该数据集提供分辨率为 $512 \times 1024$ 的 equirectangular 室内 RGB-D 全景图。遵循与 PanoDiffusion [55] 相同的实验协议，我们使用其精确的数据分割，包括 16,930 个训练实例、2,116 个验证实例和 2,117 个测试实例。此外，SUN360 数据集 [56] 也用于域外评估。

**通用设置。** 为了进一步评估我们的模型在不同环境中的泛化能力，我们通过组合多个公开可用的来源构建了一个更全面的数据集，包括 Structured3D [64]、Pano360 [25]、Polyhaven [40]、Humus [38]、HDRI-Skies [13] 和 iHDRI [14]。这个组合数据集涵盖了广泛的室内和室外环境，产生了超过 30,000 个全景实例。这种通用设置使我们能够评估我们的方法在更广泛场景中的鲁棒性。

**数据处理流程。** 所有全景数据都需要处理成统一格式，包括 RGB cube map、深度 cube map 以及每个立方体面的图像描述。对于最初不是 cube map 格式的数据集，我们应用标准透视投影来生成 cube map。接下来，我们采用 BLJP-2 [31] 获取所有立方体面的图像描述。虽然 Structured3D 数据集包含深度数据，但其他数据集仅包含 RGB 数据。为了注释这些全景图的深度，我们构建了一个高分辨率全景深度估计流程，连接现有的全景深度估计工作 Depth Anywhere [54] 和图像引导深度上采样工作 PromptDA [32]，后者支持 4K 分辨率全景深度估计。我们使用此流程对基于 equirectangular 的全景图进行深度估计，然后将获得的深度全景图投影到 cube map 中。

### 5.3 RGB-D 全景图生成
由于缺乏标准化基准，从单视图评估 RGB-D 全景图生成具有独特的挑战。我们按照另一个 RGB-D 全景图生成工作 PanoDiffusion [55] 的方法，在 Structured3D [64] 数据集的标准分割上训练和测试我们的方法。为了全面评估我们方法的能力，我们分别评估 RGB 全景图质量和深度全景图准确性，并针对每种模态的特点定制评估方法。

**RGB 全景图生成的评估协议。** 我们在域内 Structured3D [64] 和域外 SUN360 [56] 数据集上评估我们的方法。SUN360 包含大约 1000 张全景图像，包括室内和室外场景。我们使用弗雷歇初始距离 (FID) [17] 和初始分数 (IS) [43] 来评估生成的全景图像的视觉质量。

**深度全景图生成的评估协议。** 由于生成的全景图没有真实深度，我们提出了一种基于参考的评估协议。我们首先将生成的 RGB-D 全景图投影到随机采样视点的多个透视视图。对于每个投影的 RGB 图像，我们使用 Depth Anything v2 [59]（一种最先进的单目深度估计器）获得参考深度图。这为每个透视视图提供了伪真实深度。然后，我们使用标准指标比较投影深度图与这些参考深度：$\delta$-1.25、AbsREL、RMSE 和 MAE，遵循 [5] 中的实现。

**RGB 全景图生成的定量结果。** 我们将我们的方法与最先进的全景图生成方法进行比较，包括 OmniDreamer [1]、LDM3D-Pano [50]、Diffusion360 [9]、MVDiffusion [51]、PanoDiffusion [55] 和 PanFusion [62]。比较结果如表 2 所示。我们的方法在域内和域外数据集上都表现具有竞争力，总体排名最佳。注意对于 SUN360，我们仅将其用于域外评估，而 Diffusion360 和 OmniDreamer 将其用于训练。尽管如此，我们的方法在初始分数上显著优于这两种方法。

**深度全景图生成的定量结果。** 我们将我们的方法与 RGB-D 全景图生成方法：LDM3D-Pano [50]、PanoDiffusion [55]，以及全景深度估计方法：Depth Any Camera (DAC) [12] 进行比较，结果如表 3 所示。我们的方法在所有指标上始终优于竞争方法，证明了所提出的联合 RGB-D cube map 生成在获取准确几何结构方面优于基于 equirectangular 的 RGB-D 生成和深度估计方法。

**定性结果。** 我们提供了生成的 RGB-D 全景图的可视化结果，如图 6 所示。与基于 equirectangular 的 RGB-D 全景图生成方法：LDM3D-Pano [49] 和 PanoDiffusion [55] 相比，我们的方法能够获得更详细和准确的几何结构。此外，我们生成的 RGB 全景图比使用相同训练集的 PanoDiffusion 具有更少的伪影。我们将这些优势归因于 cube map 表示与几何畸变的 equirectangular 表示相比，能更好地利用 2D 扩散的图像先验。

### 5.4 全景深度估计
我们提出的多平面同步自然地扩展到单目深度估计，展示了其在 RGB 全景图生成之外的通用性。如图 7 所示，将我们的同步方法应用于 Marigold 有效消除了使用原始模型处理多平面输入时出现的接缝不连续。与最近的全景深度估计方法：Depth Any Camera (DAC) [12] 和 Depth Anywhere [54] 的定性比较表明，我们的方法捕获了更详细的几何结构，同时保持了左右接缝处深度值的连续性（而 Depth Anywhere 未能做到）。这些结果表明，所提出的多平面同步可以有效地将基于扩散的单目深度估计模型推广到多平面 omnidirectional 表示，且修改无痛且性能损失最小。

### 5.5 全景图到 3D 重建
DreamCube 的一个重要应用是快速 3D 场景生成。受益于联合 RGB-D 全景图生成模型和快速全景图到 3D 投影算法，我们的方法可以在大约十秒内从单视图实现 3D 场景生成。我们以 3D 网格和 3D 高斯表示形式展示了生成的 3D 场景的可视化结果，如图 8 所示。重建的 3D 场景的视觉质量与原始全景图相当。此外，我们分析了不同格式的 RGB-D 全景图对 3D 重建的影响，如图 9 所示。

### 5.6 消融研究与分析
我们对提出的多平面同步和 DreamCube 进行了一系列分析，以评估它们在各种条件下的有效性和鲁棒性。

**多平面同步的消融分析。** 为了分析不同同步算子的影响，我们进行了不同的同步配置，并在图 10 中提供了可视化结果。同步自注意力确保面间内容一致性，同步组归一化协调色调，同步卷积减少接缝不连续性。结合所有三个算子可产生具有无缝过渡、一致内容和统一风格的全景图。

**DreamCube 的消融分析。** 我们分析了 DreamCube 的不同组件，结果如表 4 所示。我们按照第 5.3 节的评估协议，在 Structured3D 测试分割 [64] 上评估 RGB 和深度全景图生成。XYZ 位置编码 ("XYZ Pos.") 和多平面同步 ("Sync.") 都提高了性能，其中 "Sync." 带来的增益最大，将 FID 降低了 8.77，并将 $\delta$-1.25 提高了 0.103。具体来说，与其他同步算子相比，同步自注意力 ("SyncSA") 贡献了最多的性能增益。此外，我们在图 11 中提供了 XYZ 位置编码的定性消融分析。与 UV 位置编码相比，我们的设计有效地缓解了线伪影和内容不一致问题。

**DreamCube 的泛化分析。** 为了评估 DreamCube 的泛化能力，我们在图 12 中展示了域外生成结果，其中输入 RGB 图像来自 Flux.1-dev [27]。我们使用 Depth Anything v2 [59] 获得相应的输入深度图。尽管这些输入与我们的训练分布之间存在显著的域差距，DreamCube 仍能成功生成连贯且视觉上合理的 RGB-D 全景图，展示了其强大的泛化能力。

**DreamCube 的鲁棒性分析。** DreamCube 将单视图 RGB-D 图像作为输入进行 cube map 生成。为了评估 DreamCube 的鲁棒性，我们测试了各种类型的 RGB-D 输入，并在图 13 中提供了生成结果。具体来说，我们测试了传感器捕获的真实世界输入 [3]。与合成训练数据不同，真实世界输入的深度图分辨率低且摄像机视图不标准。即便如此，我们的方法仍然能够生成具有高分辨率深度图的合理全景图，如图 13(a) 所示。此外，我们还测试了具有极端摄像机视图（例如，仰角和 FoV）的输入。DreamCube 在处理具有极端仰角的输入时难以生成正确的全景图，但对 FoV 的扰动表现出鲁棒性，如图 13(b) 所示。

**效率分析。** 我们在表 5 中提供了我们的方法与基线模型 Stable Diffusion v2 (SD2) [41] 的效率分析。在所有同步算子中，同步自注意力 ("+SyncSA") 带来了最多的计算成本，与不同步 ("No Sync.") 相比，TFLOPs 增加了 76.1%，延迟 (ms) 增加了 113.1%。这占我们方法带来的延迟成本的 86.0%，以及几乎 100% 的 TFLOPs 成本。

## 6 局限性
我们方法的局限性包括高计算成本和有限的输入条件。首先，DreamCube 一次采样六个图像潜在变量，这会产生额外的计算成本并阻碍训练批量的可扩展性。然而，与现有的全景图生成方法相比，我们的方法具有优越的计算利用率（在相同计算成本下获得的有效像素比），因为它使用畸变较小的 cube map 而不是 equirectangular，并且不需要冗余的 FoV 重叠来实现接缝连续性。其次，DreamCube 以 cube map 的前视图作为输入条件进行训练。当输入分布偏离训练域时，例如非正面视图或极端 FoV，生成结果可能会失败，如图 13 所示。

## 7 结论
在这项工作中，我们彻底分析了现有 2D 扩散模型应用于多平面全景图表示时的局限性，并提出了一种多平面同步策略，可以将预训练的 2D 扩散模型无痛地推广到 omnidirectional 图像域。该策略通过调整模型中的空间算子，确保在 omnidirectional 图像域中的平移等变性，而无需额外的微调或构建重叠视图。受益于多平面同步，我们进一步引入了 DreamCube，它通过利用预训练 2D 扩散模型的图像先验，联合建模 RGB 和深度 cube map。广泛的实验表明，所提出的方法优于先前基于 equirectangular 的 RGB-D 全景图生成方法，并在全景深度估计和 3D 场景生成方面具有潜力。

## 参考文献
[1] Naofumi Akimoto, Yuhi Matsuo, and Yoshimitsu Aoki. 用于高效 3DCG 背景创建的多样合理 360 度图像外扩. In _IEEE/CVF 计算机视觉与模式识别会议 (CVPR) 论文集_, 2022.

[2] Omer Bar-Tal, Lior Yariv, Yaron Lipman, and Tali Dekel. MultiDiffusion：融合扩散路径以进行受控图像生成. In _国际机器学习会议_, pages 1737-1752. PMLR, 2023.

[3] Gilad Baruch, Zhuoyuan Chen, Afshin Dehghan, Tal Dimry, Yuri Feigin, Peter Fu, Thomas Gebauer, Brandon Joffe, Daniel Kurz, Arik Schwartz, and Elad Shulman. ARK itScenes - 一个用于使用移动 RGB-D 数据进行 3D 室内场景理解的多样化真实世界数据集. In _神经信息处理系统_, 2021.

[4] Zhaoxi Chen, Guangcong Wang, and Ziwei Liu. Text2light：用于 HDR 全景图生成的零样本文本驱动. _ACM 图形学汇刊 (TOG)_, 41(6):1-16, 2022.

[5] Xinjing Cheng, Peng Wang, and Ruigang Yang. 通过卷积空间传播网络学习亲和力进行深度估计. In _欧洲计算机视觉会议 (ECCV) 论文集_, pages 103-119, 2018.

[6] Yiquan Duan, Xianda Guo, and Zheng Zhu. Diffusiondepth：用于单目深度估计的扩散去噪方法. In _欧洲计算机视觉会议_, pages 432-449. Springer, 2024.

[7] David Eigen and Rob Fergus. 使用通用多尺度卷积架构预测深度、表面法线和语义标签. In _IEEE 国际计算机视觉会议论文集_, pages 2650-2658, 2015.

[8] Patrick Esser, Sumith Kulal, Andreas Blattmann, Rahim Entezari, Jonas Muller, Harry Saini, Yam Levi, Dominik Lorenz, Axel Sauer, Frederic Boesel, et al. 扩展整流流变换器用于高分辨率图像合成. In _第四十一届国际机器学习会议_, 2024.

[9] Mengyang Feng, Jinlin Liu, Miaomiao Cui, and Xuansong Xie. Diffusion360：基于扩散模型的无缝 360 度全景图像生成. _arXiv 预印本 arXiv:2311.13141_, 2023.

[10] Xiao Fu, Wei Yin, Mu Hu, Kaixuan Wang, Yuexin Ma, Ping Tan, Shaojie Shen, Dahua Lin, and Xiaoxiao Long. Geowizard：释放扩散先验用于单图像的 3D 几何估计. In _欧洲计算机视觉会议_, pages 241-258. Springer, 2024.

[11] Ian Goodfellow, Jean Pouget-Abadie, Mehdi Mirza, Bing Xu, David Warde-Farley, Sherjil Ozair, Aaron Courville, and Yoshua Bengio. 生成对抗网络. _ACM 通讯_, 63(11):139-144, 2020.

[12] Yuliang Guo, Sparsh Garg, S Mahdi H Miangoleh, Xinyu Huang, and Liu Ren. Depth any camera：任意摄像机的零样本度量深度估计. _arXiv 预印本 arXiv:2501.02464_, 2025.

[13] hdri skies. HDRIs. _https://hdri-skies.com/_, 访问于 02/2025.

[14] hdri skies. HDRIs. _https://www.ihdri.com/hdri-skies-outdoor/_, 访问于 02/2025.

[15] Jing He, Haodong Li, Wei Yin, Yixun Liang, Leheng Li, Kaiqiang Zhou, Hongbo Zhang, Bingbing Liu, and Ying-Cong Chen. Lotus：用于高质量密集预测的基于扩散的视觉基础模型. _arXiv 预印本 arXiv:2409.18124_, 2024.

[16] Yingqing He, Shaoshu Yang, Haoxin Chen, Xiaodong Cun, Menghan Xia, Yong Zhang, Xintao Wang, Ran He, Qifeng Chen, and Ying Shan. ScaleCrafter：基于扩散模型的免调整更高分辨率视觉生成. In _国际学习表示会议_, 2024.

[17] Martin Heusel, Hubert Ramsauer, Thomas Unterthiner, Bernhard Nessler, and Sepp Hochreiter. 通过两时间尺度更新规则训练的 GAN 收敛到局部纳什均衡. _神经信息处理系统进展_, 30, 2017.

[18] Jonathan Ho, Ajay Jain, and Pieter Abbeel. 去噪扩散概率模型. _神经信息处理系统进展_, 33:6840-6851, 2020.

[19] Xinya Ji, Gaspard Zoss, Prashanth Chandran, Lingchen Yang, Xun Cao, Barbara Solenthaler, and Derek Bradley. 用于人像图像动画的深度和外观联合学习. _arXiv 预印本 arXiv:2501.08649_, 2025.

[20] Yuanfeng Ji, Zhe Chen, Enze Xie, Lanqing Hong, Xihui Liu, Zhaoqiang Liu, Tong Lu, Zhenguo Li, and Ping Luo. Ddp：用于密集视觉预测的扩散模型. In _IEEE/CVF 国际计算机视觉会议论文集_, pages 21741-21752, 2023.

[21] Nikolai Kalischek, Michael Oechsle, Fabian Manhardt, Philipp Henzler, Konrad Schindler, and Federico Tombari. Cubediff：重新利用基于扩散的图像模型进行全景图生成, 2025.

[22] Bingxin Ke, Anton Obukhov, Shengyu Huang, Nando Metzger, Rodrigo Caye Daudt, and Konrad Schindler. 重新利用基于扩散的图像生成器进行单目深度估计. In _IEEE/CVF 计算机视觉与模式识别会议 (CVPR) 论文集_, 2024.

[23] Bernhard Kerbl, Georgios Kopanas, Thomas Leimkuhler, and George Drettakis. 用于实时辐射场渲染的 3D 高斯溅射. _ACM 图形学汇刊_, 42(4), 2023.

[24] Rawal Khirodkar, Timur Bagautdinov, Julieta Martinez, Su Zhaoen, Austin James, Peter Selednik, Stuart Anderson, and Shunsuke Saito. Sapiens：人类视觉模型的基础. _arXiv 预印本 arXiv:2408.12569_, 2024.

[25] Muhammed Kocabas, Chun-Hao P Huang, Joachim Tesch, Lea Muller, Otmar Hilliges, and Michael J Black. SPEC：使用估计摄像机观察野外人物. In _IEEE/CVF 国际计算机视觉会议论文集_, pages 11035-11045, 2021.

[26] Akshay Krishnan, Xinchen Yan, Vincent Casser, and Abhijit Kundu. Orchid：用于联合外观和几何生成的图像潜在扩散. _arXiv 预印本 arXiv:2501.13087_, 2025.

[27] Black Forest Labs. Flux.1-dev. https://huggingface.co/black-forest-labs/Flux.1-dev, 2025. 访问于: 2025-01-19.

[28] Black Forest Labs. Flux. https://github.com/black-forest-labs/flux, 2025. 访问于: 2025-01-19.

[29] Bo Li, Chunhua Shen, Yuchao Dai, Anton Van Den Hengel, and Mingyi He. 使用深度特征回归和分层 crf 从单目图像估计深度和表面法线. In _IEEE 计算机视觉与模式识别会议论文集_, pages 1119-1127, 2015.

[30] Jialu Li and Mohit Bansal. PanoGen：用于视觉语言导航的文本条件全景环境生成. In _国际神经信息处理系统会议_, 2023.

[31] Junnan Li, Dongxu Li, Silvio Savarese, and Steven Hoi. Blip-2：使用冻结图像编码器和大型语言模型引导语言图像预训练. In _国际机器学习会议_, pages 19730-19742. PMLR, 2023.

[32] Haotong Lin, Sida Peng, Jingxiao Chen, Songyou Peng, Jiaming Sun, Minghuan Liu, Hujun Bao, Jiashi Feng, Xiaowei Zhou, and Bingyi Kang. 提示 Depth Anything 用于 4K 分辨率精确度量深度估计. _arXiv 预印本 arXiv:2412.14015_, 2024.

[33] Aoming Liu, Zhong Li, Zhang Chen, Nannan Li, Yi Xu, and Bryan A Plummer. PanoFree：免调整的整体多视图图像生成与跨视图自引导. In _欧洲计算机视觉会议_, pages 146-164. Springer, 2024.

[34] Xian Liu, Jian Ren, Aliaksandr Siarohin, Ivan Skorokhodov, Yanyu Li, Dahua Lin, Xihui Liu, Ziwei Liu, and Sergey Tulyakov. Hyperhuman：使用潜在结构扩散生成超写实人类. _arXiv 预印本 arXiv:2310.08579_, 2023.

[35] Zhiheng Liu, Ka Leong Cheng, Qiuyu Wang, Shuzhe Wang, Hao Ouyang, Bin Tan, Kai Zhu, Yujun Shen, Qifeng Chen, and Ping Luo. Depthlab：从部分到完整. _arXiv 预印本 arXiv:2412.18153_, 2024.

[36] Christopher May and Daniel Aliaga. CubeGAN：使用生成对抗网络的全向图像合成. In _计算机图形学论坛_, pages 213-224. Wiley Online Library, 2023.

[37] William Peebles and Saining Xie. 可扩展的基于变换器的扩散模型. In _IEEE/CVF 国际计算机视觉会议论文集_, pages 4195-4205, 2023.

[38] Emil Persson. Texture from Humus. _https://www.humus.name/index.php?page=Textures_, 访问于 02/2025.

[39] Dustin Podell, Zion English, Kyle Lacey, Andreas Blattmann, Tim Dockhorn, Jonas Muller, Joe Penna, and Robin Rombach. SDXL：改进用于高分辨率图像合成的潜在扩散模型. In _国际学习表示会议_, 2024.

[40] polyhaven.com. HDRIs. _https://polyhaven.com/hdris_, 访问于 02/2025.

[41] Robin Rombach, Andreas Blattmann, Dominik Lorenz, Patrick Esser, and Bjorn Ommer. 使用潜在扩散模型进行高分辨率图像合成. In _IEEE/CVF 计算机视觉与模式识别会议论文集_, pages 10684-10695, 2022.

[42] Tim Salimans and Jonathan Ho. 用于扩散模型快速采样的渐进式蒸馏. In _国际学习表示会议_, 2022.

[43] Tim Salimans, Ian Goodfellow, Wojciech Zaremba, Vicki Cheung, Alec Radford, and Xi Chen. 改进训练 GAN 的技术. _神经信息处理系统进展_, 29, 2016.

[44] Saurabh Saxena, Charles Herrmann, Junhwa Hur, Abhishek Kar, Mohammad Norouzi, Deqing Sun, and David J. Fleet. 扩散模型在光流和单目深度估计中的惊人有效性. In _第三十七届神经信息处理系统会议_, 2023.

[45] Saurabh Saxena, Abhishek Kar, Mohammad Norouzi, and David J Fleet. 使用扩散模型进行单目深度估计. _arXiv 预印本 arXiv:2302.14816_, 2023.

[46] Yichun Shi, Peng Wang, Jianglong Ye, Long Mai, Kejie Li, and Xiao Yang. MVDream：用于 3D 生成的多视图扩散. In _国际学习表示会议_, 2024.

[47] Gowri Somanath and Daniel Kurz. 用于实时增强现实的 HDR 环境图估计. In _IEEE/CVF 计算机视觉与模式识别会议论文集_, pages 11298-11306, 2021.

[48] Jiaming Song, Chenlin Meng, and Stefano Ermon. 去噪扩散隐式模型. In _国际学习表示会议_, 2021.

[49] Gabriela Ben Melech Stan, Diana Wofk, Estelle Aflalo, Shao-Yen Tseng, Zhipeng Cai, Michael Paulitsch, and Vasudev Lal. LDM3D-VR：用于 3D VR 的潜在扩散模型. _arXiv 预印本 arXiv:2311.03226_, 2023.

[50] Gabriela Ben Melech Stan, Diana Wofk, Scottie Fox, Alex Redden, Will Saxton, Jean Yu, Estelle Aflalo, Shao-Yen Tseng, Fabio Nonato, Matthias Müller, et al. LDM3D：用于 3D 的潜在扩散模型. _arXiv 预印本 arXiv:2305.10853_, 2023.

[51] Shitao Tang, Fuyang Zhang, Jiacheng Chen, Peng Wang, and Yasutaka Furukawa. MVDiffusion：通过对应感知扩散实现整体多视图图像生成. In _国际神经信息处理系统会议论文集_, 2023.

[52] Hai Wang, Xiaoyu Xiang, Yuchen Fan, and Jing-Hao Xue. 通过文本到图像扩散模型自定义 360 度全景图. In _IEEE/CVF 冬季计算机视觉应用会议论文集_, pages 4933-4943, 2024.

[53] Jionghao Wang, Ziyu Chen, Jun Ling, Rong Xie, and Li Song. 从少数未注册的 mfox 图像生成 360 度全景图. In _第 31 届 ACM 国际多媒体会议论文集_, pages 6811-6821, 2023.

[54] Ning-Hsu Albert Wang and Yu-Lun Liu. Depth Anywhere：通过透视蒸馏和未标记数据增强增强 360 单目深度估计. _神经信息处理系统进展_, 37:127739-127764, 2024.

[55] Tianhao Wu, Chuanxia Zheng, and Tat-Jen Cham. PanoDiffusion：通过扩散实现 360 度全景图外扩. In _国际学习表示会议_, 2024.

[56] Jianxiong Xiao, Krista A Ehinger, Aude Oliva, and Antonio Torralba. 使用全景位置表示识别场景视点. In _2012 IEEE 计算机视觉与模式识别会议_, pages 2695-2702. IEEE, 2012.

[57] Dan Xu, Wanli Ouyang, Xiaogang Wang, and Nicu Sebe. Pad-net：用于同时深度估计和场景解析的多任务引导预测与蒸馏网络. In _IEEE 计算机视觉与模式识别会议论文集_, pages 675-684, 2018.

[58] Bangbang Yang, Wenqi Dong, Lin Ma, Wenbo Hu, Xiao Liu, Zhaopeng Cui, and Yuewen Ma. Dreamspace：使用文本驱动的全景纹理传播梦想您的房间空间. In _2024 IEEE 虚拟现实和 3D 用户界面 (VR) 会议_, pages 650-660. IEEE, 2024.

[59] Lihe Yang, Bingyi Kang, Zilong Huang, Zhen Zhao, Xiaogang Xu, Jiashi Feng, and Hengshuang Zhao. Depth Anything V2. _神经信息处理系统进展_, 37:21875-21891, 2024.

[60] Weicai Ye, Chenhao Ji, Zheng Chen, Junyao Gao, Xiaoshui Huang, Song-Hai Zhang, Wanli Ouyang, Tong He, Cairong Zhao, and Guofeng Zhang. Diffpano：使用球面核线感知扩散的可扩展一致文本到全景图生成. _arXiv 预印本 arXiv:2410.24203_, 2024.

[61] Hong-Xing Yu, Haoyi Duan, Charles Herrmann, William T Freeman, and Jiajun Wu. Wonderworld：从单张图像进行交互式 3D 场景生成. _arXiv 预印本 arXiv:2406.09394_, 2024.

[62] Cheng Zhang, Qianyi Wu, Camilo Cruz Gambardella, Xiaoshui Huang, Dinh Phung, Wanli Ouyang, and Jianfei Cai. 驯服 Stable Diffusion 用于文本到 360 全景图像生成. In _IEEE/CVF 计算机视觉与模式识别会议论文集_, pages 6347-6357, 2024.

[63] Wenliang Zhao, Yongming Rao, Zuyan Liu, Benlin Liu, Jie Zhou, and Jiwen Lu. 释放文本到图像扩散模型用于视觉感知. In _IEEE/CVF 国际计算机视觉会议论文集_, pages 5729-5739, 2023.

[64] Jia Zheng, Junfei Zhang, Jing Li, Rui Tang, Shenghua Gao, and Zihan Zhou. Structured3D：用于结构化 3D 建模的大规模照片级真实数据集. In _计算机视觉-ECCV 2020：第 16 届欧洲计算机视觉会议，格拉斯哥，英国，2020 年 8 月 23-28 日，论文集，第 IX 部分 16_, pages 519-535. Springer, 2020.

[65] Haoyi Zhu, Yating Wang, Di Huang, Weicai Ye, Wanli Ouyang, and Tong He. 点云很重要：重新思考不同观察空间对机器人学习的影响. _神经信息处理系统进展_, 37:77799-77830, 2024.