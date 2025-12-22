

# Automatic Panoramic Image Stitching using Invariant Features

**MATTHEW BROWN\* AND DAVID G. LOWE**  
Department of Computer Science, University of British Columbia, Vancouver, Canada  
mbrown@cs.ubc.ca  
lowe@cs.ubc.ca

Received July 28, 2005; Accepted August 3, 2006  
First online version published in December, 2006

## Abstract

This paper concerns the problem of fully automated panoramic image stitching. Though the 1D problem (single axis of rotation) is well studied, 2D or multi-row stitching is more difficult. Previous approaches have used human input or restrictions on the image sequence in order to establish matching images. In this work, we formulate stitching as a multi-image matching problem, and use invariant local features to find matches between all of the images. Because of this our method is insensitive to the ordering, orientation, scale and illumination of the input images. It is also insensitive to noise images that are not part of a panorama, and can recognise multiple panoramas in an unordered image dataset. In addition to providing more detail, this paper extends our previous work in the area (Brown and Lowe, 2003) by introducing gain compensation and automatic straightening steps.

**Keywords:** multi-image matching, stitching, recognition

## 1. Introduction

Panoramic image stitching has an extensive research literature (Szeliski, 2004; Milgram, 1975; Brown and Lowe, 2003) and several commercial applications (Chen, 1995; Realviz, http://www.realviz.com; http://www.microsoft.com/products/imaging). The basic geometry of the problem is well understood, and consists of estimating a \( 3 \times 3 \) camera matrix or homography for each image (Hartley and Zisserman, 2004; Szeliski and Shum, 1997). This estimation process needs an initialisation, which is typically provided by user input to approximately align the images, or a fixed image ordering. For example, the PhotoStitch software bundled with Canon digital cameras requires a horizontal or vertical sweep, or a square matrix of images. REALVIZ Stitcher version 4 (http://www.realviz.com) has a user interface to roughly position the images with a mouse, before automatic registration proceeds. Our work is novel in that we require no such initialisation to be provided.

In the research literature methods for automatic image alignment and stitching fall broadly into two categories—direct (Szeliski and Kang, 1995; Irani and Anandan, 1999; Sawhney and Kumar, 1999; Shum and Szeliski, 2000) and feature based (Zoghlami et al., 1997; Capel and Zisserman, 1998; McLauchlan and Jaenicke, 2002). Direct methods have the advantage that they use all of the available image data and hence can provide very accurate registration, but they require a close initialisation. Feature based registration does not require initialisation, but traditional feature matching methods (e.g., correlation of image patches around Harris corners (Harris, 1992; Shi and Tomasi, 1994)) lack the invariance properties needed to enable reliable matching of arbitrary panoramic image sequences.

In this paper we describe an invariant feature based approach to fully automatic panoramic image stitching. This has several advantages over previous approaches. Firstly, our use of invariant features enables reliable matching of panoramic image sequences despite rotation, zoom and illumination change in the input images. Secondly, by viewing image stitching as a multi-image matching problem, we can automatically discover the matching relationships between the images, and recognise panoramas in unordered datasets. Thirdly, we generate high-quality results using multi-band blending to render seamless output panoramas. This paper extends our earlier work in the area (Brown and Lowe, 2003) by introducing gain compensation and automatic straightening steps. We also describe an efficient bundle adjustment implementation and show how to perform multi-band blending for multiple overlapping images with any number of bands.

The remainder of the paper is structured as follows. Section 2 develops the geometry of the problem and motivates our choice of invariant features. Section 3 describes our image matching methodology (RANSAC) and a probabilistic model for image match verification. In Section 4 we describe our image alignment algorithm (bundle adjustment) which jointly optimises the parameters of each camera. Sections 5-7 describe the rendering pipeline including automatic straightening, gain compensation and multi-band blending. In Section 9 we present conclusions and ideas for future work.

## 2 Feature Matching

The first step in the panoramic recognition algorithm is to extract and match SIFT (Lowe, 2004) features between all of the images. SIFT features are located at scale-space maxima/minima of a difference of Gaussian function. At each feature location, a characteristic scale and orientation is established. This gives a similarity-invariant frame in which to make measurements. Although simply sampling intensity values in this frame would be similarity invariant, the invariant descriptor is actually computed by accumulating local gradients in orientation histograms. This allows edges to shift slightly without altering the descriptor vector, giving some robustness to affine change. This spatial accumulation is also important for shift invariance, since the interest point locations are typically only accurate in the 0-3 pixel range (Brown et al., 2005; Sivic and Zisserman, 2003). Illumination invariance is achieved by using gradients (which eliminates bias) and normalising the descriptor vector (which eliminates gain).

Since SIFT features are invariant under rotation and scale changes, our system can handle images with varying orientation and zoom (see Fig. 8). Note that this would not be possible using traditional feature matching techniques such as correlation of image patches around Harris corners. Ordinary (translational) correlation is not invariant under rotation, and Harris corners are not invariant to changes in scale.

Assuming that the camera rotates about its optical centre, the group of transformations the images may undergo is a special group of homographies. We parameterise each camera by a rotation vector \(\bm{\theta}=[\theta_{1},\theta_{2},\theta_{3}]\) and focal length \(f\). This gives pairwise homographies \(\tilde{\mathbf{u}}_{i}=\mathbf{H}_{ij}\tilde{\mathbf{u}}_{j}\) where

\[
\mathbf{H}_{ij}=\mathbf{K}_{i}\mathbf{R}_{i}\mathbf{R}_{j}^{T}\mathbf{K}_{j}^{-1}
\]

and \(\tilde{\mathbf{u}}_{i}\), \(\tilde{\mathbf{u}}_{j}\) are the homogeneous image positions (\(\tilde{\mathbf{u}}_{i}=s_{i}[\mathbf{u}_{i},1]\), where \(\mathbf{u}_{i}\) is the 2-dimensional image position). The 4 parameter camera model is defined by

\[
\mathbf{K}_{i}=\begin{bmatrix}f_{i}&0&0\\0&f_{i}&0\\0&0&1\end{bmatrix}
\]

and (using the exponential representation for rotations)

\[
\mathbf{R}_{i}=e^{[\bm{\theta}_{i}]_{x}},\ \ [\bm{\theta}_{i}]_{x}=\begin{bmatrix}0&-\theta_{13}&\theta_{12}\\\theta_{13}&0&-\theta_{11}\\-\theta_{12}&\theta_{11}&0\end{bmatrix}.
\]

Ideally one would use image features that are invariant under this group of transformations. However, for small changes in image position

\[
\mathbf{u}_{i}=\mathbf{u}_{i0}+\left.\frac{\partial\mathbf{u}_{i}}{\partial\mathbf{u}_{j}}\right|_{\mathbf{u}_{i0}}\Delta\mathbf{u}_{j}
\]

or equivalently \(\tilde{\mathbf{u}}_{i}=\mathbf{A}_{ij}\tilde{\mathbf{u}}_{j}\), where

\[
\mathbf{A}_{ij}=\begin{bmatrix}a_{11}&a_{12}&a_{13}\\a_{21}&a_{22}&a_{23}\\0&0&1\end{bmatrix}
\]

is an affine transformation obtained by linearising the homography about \(\mathbf{u}_{i0}\). This implies that each small image patch undergoes an affine transformation, and justifies the use of SIFT features which are partially invariant under affine change.

Once features have been extracted from all \(n\) images (linear time), they must be matched. Since multiple images may overlap a single ray, each feature is matched to its \(k\) nearest neighbours in feature space (we use \(k=4\)). This can be done in \(O(n\log n)\) time by using a k-d tree to find approximate nearest neighbours (Beis and Lowe, 1997). A k-d tree is an axis aligned binary space partition, which recursively partitions the feature space at the mean in the dimension with highest variance.

## 3 Image Matching

At this stage the objective is to find all matching (i.e. overlapping) images. Connected sets of image matches will later become panoramas. Since each image could potentially match every other one, this problem appears at first to be quadratic in the number of images. However, it is only necessary to match each image to a small number of overlapping images in order to get a good solution for the image geometry.

From the feature matching step, we have identified images that have a large number of matches between them. We consider a constant number \(m\) images, that have the greatest number of feature matches to the current image, as potential image matches (we use \(m=6\)). First, we use RANSAC to select a set of inliers that are compatible with a homography between the images. Next we apply a probabilistic model to verify the match.

### 3.1 Robust Homography Estimation using RANSAC

RANSAC (random sample consensus) (Fischler and Bolles, 1981) is a robust estimation procedure that uses a minimal set of randomly sampled correspondences to estimate image transformation parameters, and finds a solution that has the best consensus with the data. In the case of panoramas we select sets of \(r=4\) feature correspondences and compute the homography \(\mathbf{H}\) between them using the direct linear transformation (DLT) method (Hartley and Zisserman, 2004). We repeat this with \(n=500\) trials and select the solution that has the maximum number of inliers (whose projections are consistent with \(\mathbf{H}\) within a tolerance \(\epsilon\) pixels) see Fig. 1. Given the probability that a feature match is correct between a pair of matching images (the inlier probability) is \(p_{i}\), the probability of finding the correct transformation after \(n\) trials is

\[
p(\mathbf{H}\textit{ is correct})=1-(1-(p_{i})^{r})^{n}.
\]

After a large number of trials the probability of finding the correct homography is very high. For example, for an inlier probability \(p_{i}=0.5\), the probability that the correct homography is _not_ found after 500 trials is approximately \(1\times 10^{-14}\).

RANSAC is essentially a sampling approach to estimating \(\mathbf{H}\). If instead of maximising the number of inliers one maximises the sum of the log likelihoods, the result is maximum likelihood estimation (MLE). Furthermore, if priors on the transformation parameters are available, one can compute a maximum a posteriori estimate (MAP). These algorithms are known as MLESAC and MAPSAC respectively (Torr, 2002).

### 3.2 Probabilistic Model for Image Match Verification

For each pair of potentially matching images we have a set of feature matches that are geometrically consistent (RANSAC inliers) and a set of features that are inside the area of overlap but not consistent (RANSAC outliers). The idea of our verification model is to compare the probabilities that this set of inliers/outliers was generated by a correct image match or by a false image match.

For a given image we denote the total number of features in the area of overlap \(n_{f}\) and the number of inliers \(n_{i}\). The event that this image matches correctly/incorrectly is represented by the binary variable \(m\in\{0,\,1\}\). The event that the \(i\)th feature match \(f^{(i)}\in\{0,\,1\}\) is an inlier/outlier is assumed to be independent Bernoulli, so that the total number of inliers is Binomial

\[
p\big{(}f^{(1:n_{f})}\,\big{|}\,m=1\big{)} =B(n_{i};n_{f},\,p_{1})
\]
\[
p\big{(}f^{(1:n_{f})}\,\big{|}\,m=0\big{)} =B(n_{i};n_{f},\,p_{0})
\]

where \(p_{1}\) is the probability a feature is an inlier given a correct image match, and \(p_{0}\) is the probability a feature is an inlier given a false image match. The set of feature match variables \(\{f^{(i)},i=1,2,\ldots,\,n_{f}\}\) is denoted \(f^{(1:n_{f})}\). The number of inliers \(n_{i}=\sum_{l=1}^{n_{f}}f^{(i)}\) and \(B(\cdot)\) is the Binomial distribution

\[
B(x;n,\,\mbox{\boldmath$p$})=\frac{n!}{x!(n-x)!}p^{x}(1-\mbox{\boldmath$p$})^{n-x}.
\]

We choose values \(p_{1}=0.6\) and \(p_{0}=0.1\). We can now evaluate the posterior probability that an image match is correct using Bayes' Rule

\[
p\big{(}m=1|f^{(1:n_{f})}\big{)} =\frac{p\big{(}f^{(1:n_{f})}|m=1\big{)}p(m=1)}{p\big{(}f^{(1:n_{f})}\big{)}}
\]
\[
=\frac{1}{1+\frac{p(f^{(1:n_{f})}|m=0)p(m=0)}{p(f^{(1:n_{f})}|m=1)p(m=1)}}.
\]

We accept an image match if \(p(m=1|f^{(1:n_{f})})>P_{min}\)

\[
\frac{B(n_{i};n_{f},\,p_{1})p(m=1)}{B(n_{i};n_{f},\,p_{0})p(m=0)}\overset{\textit{accept}}{\underset{\textit{reject}}{\gtrless}}\frac{1}{\frac{1}{P_{min}}-1}.
\]

Choosing values \(p(m=1)=10^{-6}\) and \(p_{min}=0.999\) gives the condition

\[
n_{i}>\alpha+\beta n_{f}
\]

for a correct image match, where \(\alpha=8.0\) and \(\beta=0.3\). Though in practice we have chosen values for \(p_{0}\), \(p_{1}\), \(p(m=0)\), \(p(m=1)\) and \(p_{min}\), they could in principle be learnt from the data. For example, \(p_{1}\) could be estimated by computing the fraction of matches consistent with correct homographies over a large dataset.

Once pairwise matches have been established between images, we can find panoramic sequences as connected sets of matching images. This allows us to recognise multiple panoramas in a set of images, and reject noise images which match to no other images (see Fig. (2)).

[图1]
[图2]

## 4 Bundle Adjustment

Given a set of geometrically consistent matches between the images, we use bundle adjustment (Triggs et al., 1999) to solve for all of the camera parameters jointly. This is an essential step as concatenation of pairwise homographies would cause accumulated errors and disregard multiple constraints between images, e.g., that the ends of a panorama should join up. Images are added to the bundle adjuster one by one, with the best matching image (maximum number of consistent matches) being added at each step. The new image is initialised with the same rotation and focal length as the image to which it best matches. Then the parameters are updated using Levenberg-Marquardt.

The objective function we use is a robustified sum squared projection error. That is, each feature is projected into all the images in which it matches, and the sum of squared image distances is minimised with respect to the camera parameters. (Note that it would also be possible (and in fact statistically optimal) to represent the unknown ray directions \(X\) explicitly, and to estimate them jointly with the camera parameters. This would not increase the complexity of the algorithm if a sparse bundle adjustment method was used (Triggs et al., 1999).) Given a correspondence \(\mathbf{u}_{i}^{k}\leftrightarrow\mathbf{u}_{j}^{l}\) (\(\mathbf{u}_{i}^{k}\) denotes the position of the \(k\)th feature in image \(i\)), the residual is

\[
\mathbf{r}_{ij}^{k}=\mathbf{u}_{i}^{k}-\mathbf{p}_{ij}^{k}
\]

where \(\mathbf{p}_{ij}^{k}\) is the projection from image \(j\) to image \(i\) of the point corresponding to \(\mathbf{u}_{i}^{k}\)

\[
\hat{\mathbf{p}}_{ij}^{k}=\mathbf{K}_{i}\mathbf{R}_{i}\mathbf{R}_{j}^{T}\mathbf{K}_{j}^{-1}\tilde{\mathbf{u}}_{j}^{l}.
\]

The error function is the sum over all images of the robustified residual errors

\[
e=\sum_{i=1}^{n}\sum_{f\in\mathcal{I}(i)}\sum_{k\in\mathcal{F}(i,j)}h\big{(}\mathbf{r}_{ij}^{k}\big{)}
\]

where \(n\) is the number of images, \(\mathcal{I}(i)\) is the set of images matching to image \(i\), \(\mathcal{F}(i,\,j)\) is the set of feature matches between images \(i\) and \(j\). We use a Huber robust error function (Huber, 1981)

\[
h(\mathbf{x})=\begin{cases}|\mathbf{x}|^{2},&\text{if }|\mathbf{x}|<\sigma\\2\sigma\,|\mathbf{x}|-\sigma^{2},&\text{if }|\mathbf{x}|\geq\sigma\end{cases}.
\]

This error function combines the fast convergence properties of an \(L_{2}\) norm optimisation scheme for inliers (distance less than \(\sigma\)), with the robustness of an \(L_{1}\) norm scheme for outliers (distance greater than \(\sigma\)). We use an outlier distance \(\sigma=\infty\) during initialisation and \(\sigma=2\) pixels for the final solution.

This is a non-linear least squares problem which we solve using the Levenberg-Marquardt algorithm. Each iteration step is of the form

\[
\mathbf{\Phi}=\big{(}\mathbf{J}^{T}\mathbf{J}+\lambda\mathbf{C}_{p}^{-1}\big{)}^{-1}\mathbf{J}^{T}\mathbf{r}
\]

where \(\mathbf{\Phi}\) are all the parameters, \(\mathbf{r}\) the residuals and \(\mathbf{J}=\partial\mathbf{r}/\partial\mathbf{\Phi}\). We encode our prior belief about the parameter changes in the (diagonal) covariance matrix \(\mathbf{C}_{p}\)

\[
\mathbf{C}_{p}=\begin{bmatrix}\sigma_{\theta}^{2}&0&0&0&0&\ldots\\0&\sigma_{\theta}^{2}&0&0&0&\ldots\\0&0&\sigma_{\theta}^{2}&0&0&\ldots\\0&0&0&\sigma_{\hat{f}}^{2}&0&\ldots\\0&0&0&0&\sigma_{\theta}^{2}&\ldots\\\vdots&\vdots&\vdots&\vdots&\ddots\end{bmatrix}.
\]

This is set such that the standard deviation of angles is \(\sigma_{\theta}=\pi/16\) and focal lengths \(\sigma_{f}=\bar{f}/10\) (where \(\bar{f}\) is the mean of the focal lengths estimated so far). This helps in choosing suitable step sizes, and hence speeding up convergence. For example, if a spherical covariance matrix were used, a change of \(1\) radian in rotation would be equally penalised as a change of \(1\) pixel in the focal length parameter. Finally, the \(\lambda\) parameter is varied at each iteration to ensure that the objective function of equation 16 does in fact decrease.

The derivatives are computed analytically via the chain rule, for example

\[
\frac{\partial\mathbf{p}_{ij}^{k}}{\partial\theta_{11}}=\frac{\partial\mathbf{p}_{ij}^{k}}{\partial\hat{\mathbf{p}}_{ij}^{k}}\frac{\partial\hat{\mathbf{p}}_{ij}^{k}}{\partial\theta_{11}}
\]

where

\[
\frac{\partial\mathbf{p}_{ij}^{k}}{\partial\hat{\mathbf{p}}_{ij}^{k}}=\frac{\partial\left[x/z\;y/z\right]}{\partial\left[x\;y\;z\right]}=\begin{bmatrix}1/z&0&-x/z^{2}\\0&1/z&-y/z^{2}\end{bmatrix}
\]

and

\[
\frac{\partial\hat{\mathbf{p}}_{ij}^{k}}{\partial\theta_{11}}=\mathbf{K}_{i}\frac{\partial\mathbf{R}_{i}}{\partial\theta_{11}}\mathbf{R}_{j}\mathbf{K}_{j}^{-1}\tilde{\mathbf{u}}_{j}^{l}
\]
\[
\frac{\partial\mathbf{R}_{i}}{\partial\theta_{11}}=\frac{\partial}{\partial\theta_{11}}e^{\mathbf{j}\boldsymbol{\theta}_{i1k}}=e^{\mathbf{j}\boldsymbol{\theta}_{i1k}}\begin{bmatrix}0&0&0\\0&0&-1\\0&1&0\end{bmatrix}.
\]

### 4.1 Fast Solution by Direct Computation of the Linear System

Since the matrix \(\mathbf{J}\) is sparse, forming \(\mathbf{J}^{T}\mathbf{J}\) by explicitly multiplying \(\mathbf{J}\) by its transpose is inefficient. In fact, this would be the most expensive step in bundle adjustment, costing \(O(MN^{2})\) for an \(M\times N\) matrix \(\mathbf{J}\) (\(M\) is twice the number of measurements and \(N\) is the number of parameters). The sparseness arises because each image typically only matches to a small subset of the other images. This means that in practice each element of \(\mathbf{J}^{T}\mathbf{J}\) can be computed in much fewer than \(M\) multiplications

\[
(\mathbf{J}^{T}\mathbf{J})_{ij}=\sum_{k\in\mathcal{F}(i,j)}\frac{\partial\mathbf{r}_{ij}^{k}}{\partial\Phi_{i}}\overset{T}{\underset{\partial}{\longrightarrow}}\frac{\partial\mathbf{r}_{ij}^{k}}{\partial\Phi_{j}}=\mathbf{C}_{\Phi}^{-1}
\]

i.e., the inverse covariance between cameras \(i\) and \(j\) depends only on the residuals of feature matches between \(i\) and \(j\).

Similarly, \(\mathbf{J}^{T}\mathbf{r}\) need not be computed explicitly, but can be computed via

\[
(\mathbf{J}^{T}\mathbf{r})_{i}=\sum_{i=1}^{n}\sum_{j\in\mathcal{I}(i)}\sum_{k\in\mathcal{F}(i,j)}\frac{\partial\mathbf{r}_{ij}^{k}}{\partial\Phi_{i}}\overset{T}{\underset{\mathbf{r}_{ij}^{k}}{\longrightarrow}}.
\]

In both cases each summation would require \(M\) multiplications if each feature matched to every single image, but in practice the number of feature matches for a given image is much less than this. Hence each iteration of bundle adjustment is \(O(N^{3})\), which is the cost of solving the \(N\times N\) linear system. The number of parameters \(N\) is 4 times the number of images, and typically \(M\) is around 100 times larger than \(N\).

## 5 Automatic Panorama Straightening

Image registration using the steps of Sections 2-4 gives the relative rotations between the cameras, but there remains an unknown 3D rotation to a chosen world coordinate frame. If we simply assume that \(\mathbf{R}=\mathbf{I}\) for one of the images, we typically find a wavy effect in the output panorama. This is because the real camera was unlikely to be perfectly level and un-tilted. We can correct this wavy output and automatically straighten the panorama by making use of a heuristic about the way people typically shoot panoramic images. The idea is that it is rare for people to _twist_ the camera relative to the horizon, so the camera \(\mathbf{X}\) vectors (horizontal axis) typically lie in a plane (see Fig. 3). By finding the null vector of the covariance matrix of the camera \(\mathbf{X}\) vectors, we can find the "up-vector" \(\mathbf{u}\) (normal to the plane containing the camera centre and the horizon)

\[
\left(\sum_{i=1}^{n}\mathbf{X}_{i}\mathbf{X}_{i}^{T}\right)\mathbf{u}=\mathbf{0}.
\]

Applying a global rotation such that up-vector \(\mathbf{u}\) is vertical (in the rendering frame) effectively removes the wavy effect from output panoramas as shown in Fig. 4.

[图3]
[图4]

## 6 Gain Compensation

In previous sections, we described a method for computing the geometric parameters (orientation and focal length) of each camera. In this section, we show how to solve for a photometric parameter, namely the overall gain between images. This is set up in a similar manner, with an error function defined over all images. The error function is the sum of gain normalised intensity errors for all overlapping pixels

\[
e = \frac{1}{2}\,\sum_{i=1}^{n}\,\sum_{j=1}^{n}\sum_{\mathbf{u}_{i}\in\mathcal{R}(i,\ j)}\,(g_{i}\,I_{i}(\mathbf{u}_{i})-g_{j}\,I_{j}(\mathbf{u}_{j}))^{2}
\qquad\qquad\qquad\bar{\mathbf{u}}_{i}=\mathbf{H}_{ij}\bar{\mathbf{u}}_{j}
\]

where \(g_{i}\), \(g_{j}\) are the gains, and \(\mathcal{R}(i,\ j)\) is the region of overlap between images \(i\) and \(j\). In practice we approximate \(I(\mathbf{u}_{i})\) by the mean in each overlapping region \(\bar{I}_{ij}\)

\[
\bar{I}_{ij}=\frac{\sum_{\mathbf{u}_{i}\in\mathcal{R}(i,j)}I_{i}(\mathbf{u}_{i})}{\sum_{\mathbf{u}_{i}\in\mathcal{R}(i,j)}1}.
\]

This simplifies the computation and gives some robustness to outliers, which might arise due to small misregistrations between the images. Also, since \(\mathbf{g}=0\) is an optimal solution to the problem, we add a prior term to keep the gains close to unity. Hence the error function becomes

\[
e=\frac{1}{2}\sum_{l=1}^{n}\sum_{j=1}^{n}N_{\dot{y}}\left((g_{i}\bar{I}_{\dot{y}}-g_{j}\bar{I}_{ji})^{2}/\sigma_{N}^{2}+(1-g_{i})^{2}/\sigma_{g}^{2}\right)
\]

where \(N_{\dot{y}}=|\mathcal{R}(i,j)|\) equals the number of pixels in image \(i\) that overlap in image \(j\). The parameters \(\sigma_{N}\) and \(\sigma_{g}\) are the standard deviations of the normalised intensity error and gain respectively. We choose values \(\sigma_{N}=10.0\), (\(I\in\{0..255\}\)) and \(\sigma_{g}=0.1\). This is a quadratic objective function in the gain parameters \(\mathbf{g}\) which can be solved in closed form by setting the derivative to 0 (see Fig. 5).

[图5]

## 7 Multi-Band Blending

Ideally each sample (pixel) along a ray would have the same intensity in every image that it intersects, but in reality this is not the case. Even after gain compensation some image edges are still visible due to a number of unmodelled effects, such as vignetting (intensity decreases towards the edge of the image), parallax effects due to unwanted motion of the optical centre, mis-registration errors due to mis-modelling of the camera, radial distortion and so on. Because of this a good blending strategy is important.

From the previous steps we have \(n\) images \(I^{i}(x,y)\) (\(i\in\{1..n\}\)) which, given the known registration, may be expressed in a common (spherical) coordinate system as \(I^{i}(\theta,\phi)\). In order to combine information from multiple images we assign a weight function to each image \(W(x,y)=w(x)w(y)\) where \(w(x)\) varies linearly from 1 at the centre of the image to 0 at the edge. The weight functions are also resampled in spherical coordinates \(W^{i}(\theta,\phi)\). A simple approach to blending is to perform a weighted sum of the image intensities along each ray using these weight functions

\[
I^{linear}(\theta,\phi)=\frac{\sum_{i=1}^{n}I^{i}(\theta,\phi)W^{i}(\theta,\phi)}{\sum_{i=1}^{n}W^{i}(\theta,\phi)}
\]

where \(I^{linear}(\theta,\phi)\) is a composite spherical image formed using linear blending. However, this approach can cause blurring of high frequency detail if there are small registration errors (see Fig. 7). To prevent this we use the multi-band blending algorithm of Burt and Adelson (1983). The idea behind multi-band blending is to blend low frequencies over a large spatial range, and high frequencies over a short range.

We initialise blending weights for each image by finding the set of points for which image \(i\) is most responsible

\[
W^{i}_{max}(\theta,\phi)=\begin{cases}1&\text{if }W^{i}(\theta,\phi)=\arg\max_{j}W^{j}(\theta,\phi)\\0&\text{otherwise}\end{cases}
\]

i.e. \(W^{i}_{max}(\theta,\phi)\) is 1 for (\(\theta,\phi\)) values where image \(i\) has maximum weight, and 0 where some other image has a higher weight. These max-weight maps are successively blurred to form the blending weights for each band.

[图6]

A high pass version of the rendered image is formed

\[
B^{i}_{\sigma}(\theta,\phi) = I^{i}(\theta,\phi)-I^{i}_{\sigma}(\theta,\phi)
\]
\[
I^{i}_{\sigma}(\theta,\phi) = I^{i}(\theta,\phi)*g_{\sigma}(\theta,\phi)
\]

where \(g_{\sigma}(\theta,\phi)\) is a Gaussian of standard deviation \(\sigma\), and the \(*\) operator denotes convolution. \(B_{\sigma}(\theta,\phi)\) represents spatial frequencies in the range of wavelengths \(\lambda\in[0,\sigma]\). We blend this band between images using a blending weight formed by blurring the max-weight map for this image

\[
W^{i}_{\sigma}(\theta,\phi)=W^{i}_{max}(\theta,\phi)*g_{\sigma}(\theta,\phi)
\]

where \(W^{i}_{\sigma}(\theta,\phi)\) is the blend weight for the wavelength \(\lambda\in[0,\sigma]\) band. Subsequent frequency bands are blended using lower frequency bandpass images and further blurring the blend weights, i.e. for \(k\geq 1\)

\[
B^{i}_{(k+1)\sigma} = I^{i}_{k\sigma}-I^{i}_{(k+1)\sigma}
\]
\[
I^{i}_{(k+1)\sigma} = I^{i}_{k\sigma}*g_{\sigma^{\prime}}
\]
\[
W^{i}_{(k+1)\sigma} = W^{i}_{k\sigma}*g_{\sigma^{\prime}}
\]

where the standard deviation of the Gaussian blurring kernel \(\sigma^{\prime}=\sqrt{(2k+1)}\sigma\) is set such that subsequent bands have the same range of wavelengths.

For each band, overlapping images are linearly combined using the corresponding blend weights

\[
I^{multi}_{k\sigma}(\theta,\phi)=\frac{\sum_{i=1}^{n}B^{i}_{k\sigma}(\theta,\phi)W^{i}_{k\sigma}(\theta,\phi)}{\sum_{i=1}^{n}W^{i}_{k\sigma}(\theta,\phi)}.
\]

This causes high frequency bands (small \(k\sigma\)) to be blended over short ranges whilst low frequency bands (large \(k\sigma\)) are blended over larger ranges (see Fig. (6)).

Note that we have chosen to render the panorama in spherical coordinates \(\theta,\phi\). In principle one could choose any 2-dimensional parameterisation of a surface around the viewpoint for rendering. One good choice would be to render to a triangulated sphere, constructing the blending weights in the image plane. This would have the advantage of uniform treatment of all images, and it would also allow easy resampling to other surfaces (in graphics hardware). Note that the \(\theta\), \(\phi\) parameterisation suffers from singularities at the poles.

[图7]
[图8]
[图9]
[图10]

## 8 Results

Figure 2 shows typical operation of the panoramic recognition algorithm. A set of images containing 4 panoramas and 4 noise images was input. The algorithm detected connected components of image matches and unmatched images, and output 4 blended panoramas.

Figure 5 shows a larger example. This sequence was shot using the camera's automatic mode, which allowed the aperture and exposure time to vary, and the flash to fire on some images. Despite these changes in illumination, the SIFT features match robustly and the multi-band blending strategy yields a seamless panorama. The output is \(360^{\circ}\times 100^{\circ}\) degrees and has been rendered in spherical coordinates (\(\theta\), \(\phi\)). All 57 images were matched fully automatically with no user input, and a \(4\times 57=228\) parameter optimisation problem was solved for the final registration. The \(2272\times 1704\) pixel input images were matched and registered in 60 seconds, and a further 15 minutes were taken to render the \(8908\times 2552\) (\(23\) megapixel) output panorama. A \(2000\times 573\) preview was rendered in 57 seconds. Tests were conducted on a 1.6 GHz Pentium M.

## 9 Conclusions

This paper has presented a novel system for fully automatic panorama stitching. Our use of invariant local features and a probabilistic model to verify image matches allows us recognise multiple panoramas in unordered image sets, and stitch them fully automatically without user input. The system is robust to camera zoom, orientation of the input images, and changes in illumination due to flash and exposure/aperture settings. A multi-band blending scheme ensures smooth transitions between images despite illumination differences, whilst preserving high frequency details.

### Future Work

Possible areas for future work include compensation for motion in the camera and scene, and more advanced modelling of the geometric and photometric properties of the camera:

#### Camera motion.
Panoramas often suffer from parallax errors due to small motions of the optical centre. These could be removed by solving for camera translations and depths in the scene, before re-rendering from a central point. A good representation to use might be plane at infinity plus parallax (Rother and Carlsson, 2002). Whilst gross camera motions cause parallax artifacts, small motions during shooting result in motion blur. Motion blurred images could be deblurred using nearby in-focus images as in Bascle1996. Similar techniques can also be used to generate super-resolution images (Capel and Zisserman, 1998).

#### Scene motion.
Though our multi-band blending strategy works well in many cases, large motions of objects in the scene cause visible artifacts when blending between multiple images (see Fig. 10). Another approach would be to automatically find optimal seam lines based on regions of difference between the images (Davis, 1998; Uyttendaele et al., 2001; Agarwala et al., 2004).

#### Advanced camera modelling.
An important characteristic of most cameras that is not included in the projective camera model (which preserves straight lines) is radial distortion (Brown, 1971). Whilst this is not explicitly modelled by our algorithm, we have tested the performance under moderate amounts of radial distortion (see Fig. 9). Although panorama recognition and approximate alignment is robust to radial distortion in our experiments, there are noticable artifacts in the rendered results. Hence high quality image stitching applications would need to include radial distortion parameters at least in the bundle adjustment and rendering stages. An ideal image stitcher would also support multiple motion models, for example, rotation about a point (e.g. panoramas), viewing a plane (e.g. whiteboards) and Euclidean transforms (e.g. aligning scanned images). One could also render to multiple surface types, e.g., spherical, cylindrical, planar.

#### Photometric modelling.
In principle it should also be possible to estimate many of the photometric parameters of the camera. Vignetting (decrease in intensity towards image edges) is a common source of artifacts, particularly in uniform colour regions such as sky Goldman and Chen (2005). One could also acquire high-dynamic range Debevec and Malik (1997); Seetzen et al. (2004) information from the overlapping image regions, and render tone mapped or synthetic exposure images.

We have developed a C++ implementation of the algorithm described in this paper, called Autostitch. A demo of this program can be downloaded from http://www.autostitch.net.

## References

Agarwala, A., Dontcheva, M., Agarwala, M., Drucker, S., Colburn, A., Curless, B., Salesin, D., and Cohen, M. 2004. Interactive digital photomontage. In _ACM Transactions on Graphics (SIGGRAPH'04)_.

Burt, P. and Adelson, E. 1983. A multiresolution spline with application to image mosaics. _ACM Transactions on Graphics_, 2(4):217–236.

Bascle, B., Blake, A., and Zisserman, A. 1996. Motion deblurring and super-resolution from and image sequence. In _Proceedings of the 4th European Conference on Computer Vision (ECCV96)_. Springer-Verlag, pp. 312–320.

Beis, J. and Lowe, D. 1997. Shape indexing using approximate nearest-neighbor search in high-dimensional spaces. In _Proceedings of the International Conference on Computer Vision and Pattern Recognition (CVPR97)_, pp. 1000–1006.

Brown, M. and Lowe, D. 2003. Recognising panoramas. In _Proceedings of the 9th International Conference on Computer Vision (ICCV03)_. Nice, vol. 2, pp. 1218–1225.

Brown, D. 1971. Close-range camera calibration. _Photogrammetric Engineering_, 37(8):855–866.

Brown, M., Szeliski, R., and Winder, S. 2005. Multi-image matching using multi-scale oriented patches. In _Proceedings of the International Conference on Computer Vision and Pattern Recognition (CVPR05)_. San Diego.

Chen, S. 1995. Quick Time VR—An image-based approach to virtual environment navigation. In _SIGGRAPH'95_, vol. 29, pp. 29–38.

Capel, D. and Zisserman, A. 1998. Automated mosaicing with super-resolution zoom. In _Proceedings of the International Conference on Computer Vision and Pattern Recognition (CVPR98)_, pp. 885–891.

Davis, J. 1998. Mosaics of scenes with moving objects. In _Proceedings of the International Conference on Computer Vision and Pattern Recognition (CVPR98)_, pp. 354–360.

Debevec, P. and Malik, J. 1997. Recovering high dynamic range radiance maps from photographs. _Computer Graphics_, 31:369–378.

Fischler, M. and Bolles, R. 1981. Random sample consensus: A paradigm for model fitting with application to image analysis and automated cartography. _Communications of the ACM_, 24:381–395.

Goldman, D.B. and Chen, J.H. 2005 Vignette and exposure calibration and compensation. In _Proceedings of the 10th International Conference on Computer Vision (ICCV05)_, pp. I.899–906.

Harris, C. 1992. Geometry from visual motion. In Blake, A. and Yuille, A., (eds.), _Active Vision_. MIT Press, pp. 263–284.

Huber PJ. 1981. _Robust Statistics_. Wiley.

Hartley, R. and Zisserman, A. 2004. _Multiple View Geometry in Computer Vision_, 2nd edn. Cambridge University Press, ISBN: 0521540518.

Irani, M. and Anandan, P. 1999. About direct methods. In Triggs, B., Zisserman, A., and Szeliski, R. (eds.), _Vision Algorithms: Theory and Practice_, number 1883 in LNCS. Springer-Verlag, Corfu, Greece, pp. 267–277.

Lowe, D. 2004. Distinctive image features from scale-invariant keypoints. _International Journal of Computer Vision_, 60(2):91–110.

Meehan, J. 1990. _Panoramic Photography_. Amphoto Books.

Milgram, D. 1975. Computer methods for creating photomosaics. _IEEE Transactions on Computers_, C-24 (11):1113–1119.

McLauchlan, P. and Jaenicke, A. 2002. Image mosaicing using sequential bundle adjustment. _Image and Vision Computing_, 20(9–10):751–759.

Microsoft Digital Image Pro (http://www.microsoft.com/products/imaging).

Rother, C. and Carlsson, S. 2002. Linear multi view reconstruction and camera recovery using a reference plane. _International Journal of Computer Vision_, 49(2/3):117–141.

Realviz (http://www.realviz.com).

Seetzen, H., Heidrich, W., Stuerzlinger, W., Ward, G., Whitehead, L., Trentacoste, M., Ghosh, A., and Vorozcovs, A. 2004. High dynamic range display systems. In _ACM Transactions on Graphics (SIGGRAPH'04)_.

Szeliski, R. and Kang, S. 1995. Direct methods for visual scene reconstruction. In _IEEE Workshop on Representations of Visual Scenes_. Cambridge, MA, pp. 26–33.

Sawhney, H. and Kumar, R. 1999. True multi-image alignment and its application to mosaicing and lens distortion correction. _IEEE Transactions on Pattern Analysis and Machine Intelligence_, 21(3):235–243.

Szeliski, R. and Shum, H. 1997. Creating full view panoramic image mosaics and environment maps. _Computer Graphics (SIGGRAPH'97)_, 31(Annual Conference Series):251–258.

Shum, H. and Szeliski, R. 2000. Construction of panoramic mosaics with global and local alignment. _International Journal of Computer Vision_, 36(2):101–130.

Shi, J. and Tomasi, C. 1994. Good features to track. In _Proceedings of the International Conference on Computer Vision and Pattern Recognition (CVPR94)_. Seattle.

Sivic, J. and Zisserman, A. 2003. Video Google: A text retrieval approach to object matching in videos. In _Proceedings of the 9th International Conference on Computer Vision (ICCV03)_.

Szeliski, R. 2004. Image alignment and stitching: A tutorial. Technical Report MSR-TR-2004-92, Microsoft Research.

Triggs, W., McLauchlan, P., Hartley, R., and Fitzgibbon, A. 1999. Bundle adjustment: A modern synthesis. In _Vision Algorithms: Theory and Practice_, number 1883 in LNCS. Springer-Verlag. Corfu, Greece, pp. 298–373.

Torr, P. 2002. Bayesian model estimation and selection for epipolar geometry and generic manifold fitting. _International Journal of Computer Vision_, 50(1):35–61.

Uyttendaele, M., Eden, A., and Szeliski, R. 2001. Eliminating ghosting and exposure artifacts in image mosaics. In _Proceedings of the International Conference on Computer Vision and Pattern Recognition (CVPR01)_. Kauai, Hawaii, vol. 2, pp. 509–516.

Zoghlami, I., Faugeras, O., and Deriche, R. 1997. Using geometric corners to build a 2D mosaic from a set of images. In _Proceedings of the International Conference on Computer Vision and Pattern Recognition, Puerto Rico_. IEEE.

