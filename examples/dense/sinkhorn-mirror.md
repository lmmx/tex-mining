---
title: Sinkhorn is mirror descent in disguise
---

Entropic optimal transport is usually presented as a numerical trick: add a little entropy, and
a hard linear program becomes a pair of alternating rescalings. This note argues that the trick
is really a statement about geometry. Read in the right coordinates, Sinkhorn's algorithm is
mirror descent for the Kullback–Leibler divergence, and its speed is controlled by how curved the
problem looks in the Fisher–Rao metric. The notation gets dense; every symbol is introduced
before it carries weight.

## 1. Couplings and costs

Let $\mathcal{X} = \{x_1, \dots, x_m\}$ and $\mathcal{Y} = \{y_1, \dots, y_k\}$ be finite sets of
points, the sources and the targets. We write $\mathcal{P}(\mathcal{X})$ for the set of
probability vectors on $\mathcal{X}$, that is, the simplex of dimension $m - 1$. Fix two
marginals $\mu \in \mathcal{P}(\mathcal{X})$ and $\nu \in \mathcal{P}(\mathcal{Y})$, and abbreviate
their weights as $a_i = \mu(x_i)$ and $b_j = \nu(y_j)$.

A ground cost $c : \mathcal{X} \times \mathcal{Y} \to [0, \infty)$ prices moving one unit of mass
from $x_i$ to $y_j$. Collecting these prices gives the cost matrix $C \in \mathbb{R}^{m \times k}$
with entries $C_{ij} = c(x_i, y_j)$. Let $M = \max_{i,j} C_{ij}$ denote the largest single price.

A transport plan is a nonnegative matrix whose rows sum to $a$ and whose columns sum to $b$. The
set of all of them is the transport polytope

$$
\Pi(\mu, \nu) = \{ P \in \mathbb{R}_{\ge 0}^{m \times k} : P \mathbf{1}_k = a, \; P^{\top} \mathbf{1}_m = b \},
$$

where $\mathbf{1}_k$ is the all-ones vector of length $k$. Here $P_{ij}$ is the mass sent from
$x_i$ to $y_j$. The Kantorovich problem asks for the cheapest plan:

$$
W_c(\mu, \nu) = \min_{P \in \Pi(\mu, \nu)} \langle C, P \rangle, \qquad \langle C, P \rangle = \sum_{i,j} C_{ij} P_{ij} .
$$

This is a linear program with $mk$ unknowns. Interior-point methods solve it, but slowly, and
the optimal plan is a vertex of the polytope: sparse, brittle, and discontinuous in $C$.

## 2. Adding entropy

The fix is to reward spread-out plans. Let $H(P) = -\sum_{i,j} P_{ij} (\log P_{ij} - 1)$ be the
entropy of a plan, and fix a regularisation strength $\varepsilon > 0$. The entropic problem is

$$
W_{\varepsilon}(\mu, \nu) = \min_{P \in \Pi(\mu, \nu)} \langle C, P \rangle - \varepsilon H(P) .
$$

It is convenient to work with the inverse temperature instead: let $\lambda = 1 / \varepsilon$
denote the inverse temperature, so that large $\lambda$ means weak regularisation and the
entropic cost approaches $W_c$ as $\lambda \to \infty$.

To solve it, attach multipliers to the two marginal constraints. With dual potentials
$f \in \mathbb{R}^m$ and $g \in \mathbb{R}^k$, the Lagrangian is

$$
\mathcal{L}(P, f, g) = \langle C, P \rangle - \varepsilon H(P) + \langle f, a - P \mathbf{1}_k \rangle + \langle g, b - P^{\top} \mathbf{1}_m \rangle .
$$

Setting its derivative in $P_{ij}$ to zero gives $\varepsilon \log P_{ij} = f_i + g_j - C_{ij}$. Define
the Gibbs kernel $K = e^{-C / \varepsilon}$, applied entrywise, so that $K_{ij} = e^{-\lambda C_{ij}}$,
and the scalings $u = e^{f / \varepsilon}$ and $v = e^{g / \varepsilon}$. Then the optimal plan factors as

$$
P^{\star} = \operatorname{diag}(u) \, K \, \operatorname{diag}(v), \qquad P^{\star}_{ij} = u_i K_{ij} v_j .
$$

So the whole problem reduces to finding two positive vectors, $m + k$ numbers instead of $mk$.

## 3. Sinkhorn's iteration

The marginal constraints say $u \odot (K v) = a$ and $v \odot (K^{\top} u) = b$, where $\odot$ is the
entrywise product. Solve them alternately. Starting from $v^{(0)} = \mathbf{1}_k$, the iterates
$u^{(\ell)}$ and $v^{(\ell)}$ are

$$
u^{(\ell + 1)} = a \oslash \bigl( K v^{(\ell)} \bigr), \qquad v^{(\ell + 1)} = b \oslash \bigl( K^{\top} u^{(\ell + 1)} \bigr),
$$

where $\oslash$ is entrywise division and $\ell$ counts half-sweeps. Each step costs one
matrix–vector product. Write $P^{(\ell)} = \operatorname{diag}(u^{(\ell)}) K \operatorname{diag}(v^{(\ell)})$ for the current plan; after a $v$-update
its columns are exact and only the rows are off. We measure that with the marginal error

$$
\delta_{\ell} = \bigl\| P^{(\ell)} \mathbf{1}_k - a \bigr\|_1 .
$$

Fix a tolerance $\tau > 0$; we stop at the first $\ell$ with $\delta_{\ell} \le \tau$, and let $L$
denote the number of half-sweeps this takes. One standard analysis bounds it by

$$
L \le 2 + \frac{4 R}{\tau}, \qquad R = \lambda M - \log \min_{i,j} \, a_i b_j ,
$$

where $R$ bounds the spread of the dual potentials. Note the trade-off: small $\varepsilon$ gives a
plan close to the unregularised one but makes $\lambda M$, and hence $L$, large.

## 4. A detour through information geometry

Why would alternating rescalings be a good optimiser? The answer comes from viewing plans as
members of an exponential family. Let $p_{\theta}(z) = \exp\bigl( \langle \theta, T(z) \rangle - \psi(\theta) \bigr)$
for outcomes $z$, where $T$ is the sufficient statistic, $\theta \in \Theta$ is the natural parameter,
and $\psi$ is the log-partition function. The family $\mathcal{M} = \{ p_{\theta} : \theta \in \Theta \}$
is a statistical manifold.

Two coordinate systems live on $\mathcal{M}$. The natural parameters $\theta$ are one. For the other,
we write $\eta$ for the expectation parameters, $\eta = \nabla \psi(\theta) = \mathbb{E}_{p_{\theta}}[T]$.
The map $\theta \mapsto \eta$ is a bijection because $\psi$ is strictly convex, and its inverse is
$\nabla \psi^{*}$, where $\psi^{*}$ is the convex conjugate of $\psi$.

Here we let $g$ denote the Fisher metric on $\mathcal{M}$, the Riemannian metric whose matrix in
natural coordinates is the Hessian of the log-partition function:

$$
g_{\theta}(\xi, \zeta) = \xi^{\top} \nabla^{2} \psi(\theta) \, \zeta ,
$$

for tangent vectors $\xi$ and $\zeta$. The divergence that matches this geometry is the Bregman
divergence of $\psi$,

$$
D_{\psi}(\theta', \theta) = \psi(\theta') - \psi(\theta) - \langle \nabla \psi(\theta), \theta' - \theta \rangle ,
$$

and for an exponential family it equals a Kullback–Leibler divergence with the arguments swapped:
$D_{\psi}(\theta', \theta) = \mathrm{KL}(p_{\theta} \,\|\, p_{\theta'})$. To second order, $D_{\psi}$ is half the squared
length measured by $g$.

The plans $P^{\star}$ of §2 form exactly such a family. Take $z = (i, j)$, let the sufficient
statistic be the pair of indicator vectors of $i$ and of $j$, and use $K$ as the base measure;
then the natural parameter is $(f, g) / \varepsilon$, the expectation parameters are the two marginals of
the plan, and $\psi$ is the logarithm of the total mass of $\operatorname{diag}(u) K \operatorname{diag}(v)$.

## 5. Sinkhorn as mirror descent

Mirror descent minimises a convex function $F$ over a convex set by taking gradient steps in
dual coordinates. Given a mirror map $\phi$, which here is the negative entropy
$\phi(P) = \sum_{i,j} P_{ij} \log P_{ij}$, and a step size, one step reads

$$
\nabla \phi \bigl( P^{(\ell + 1)} \bigr) = \nabla \phi \bigl( P^{(\ell)} \bigr) - \eta \, \nabla F \bigl( P^{(\ell)} \bigr),
$$

where now we let $\eta$ denote the step size, not the expectation parameters of §4. The Bregman
divergence of $\phi$ is the KL divergence between plans, so mirror descent with $\phi$ is the
natural method for objectives built out of KL.

Let $\mathcal{C}_1 = \{ P : P \mathbf{1}_k = a \}$ and $\mathcal{C}_2 = \{ P : P^{\top} \mathbf{1}_m = b \}$ be
the two affine constraint sets. The $u$-update of §3 is exactly the KL projection

$$
P^{(\ell + 1)} = \operatorname*{arg\,min}_{P \in \mathcal{C}_1} \mathrm{KL}\bigl( P \,\|\, P^{(\ell)} \bigr),
$$

and the $v$-update is the same projection onto $\mathcal{C}_2$. Alternating Bregman projections onto
two sets is mirror descent on $F(P) = \mathrm{KL}(P \,\|\, K)$ restricted to their intersection,
with step size $\eta = 1$. In the coordinates of §4, each projection fixes one block of
expectation parameters and moves the natural parameters along a straight line: Sinkhorn walks
along geodesics of the dual flat connection.

How fast? Let $d_H$ be the Hilbert projective metric on positive vectors,
$d_H(x, x') = \log \max_i (x_i / x'_i) - \log \min_i (x_i / x'_i)$, here applied to vectors
$x$ and $x'$ rather than to points of $\mathcal{X}$. Multiplication by $K$ contracts it: with
$\Delta = \max_{i, i', j, j'} \log \bigl( K_{ij} K_{i'j'} / (K_{ij'} K_{i'j}) \bigr)$ the projective diameter of
$K$, Birkhoff's theorem gives the factor $\kappa = \tanh(\Delta / 4) < 1$. Since $\Delta \le 2 \lambda M$,
the iteration converges linearly at rate $\kappa^2$ per sweep.

A sharper, spectral view: let $\lambda$ denote the second-largest singular value of the
normalised kernel $\operatorname{diag}(a)^{-1/2} P^{\star} \operatorname{diag}(b)^{-1/2}$. Near the
fixed point, $d_H$ shrinks by roughly $\lambda^2$ per sweep, so the gap $1 - \lambda^2$ plays the role
that the spectral gap plays for a Markov chain.

## 6. Two geometries on the same simplex

The dual flat picture is not the only geometry on $\mathcal{P}(\mathcal{X})$. Consider a curve
of densities $\rho_t$ and an energy $F$. Its Wasserstein gradient flow moves mass through space,

$$
\partial_t \rho_t = \nabla \cdot \Bigl( \rho_t \nabla \frac{\delta F}{\delta \rho}(\rho_t) \Bigr),
$$

while its Fisher–Rao gradient flow creates and destroys mass in place,

$$
\partial_t \rho_t = - \rho_t \Bigl( \frac{\delta F}{\delta \rho}(\rho_t) - \int \frac{\delta F}{\delta \rho}(\rho_t) \, d\rho_t \Bigr),
$$

where $\frac{\delta F}{\delta \rho}$ is the first variation of $F$ and $t \ge 0$ is flow time. Let $\tau$ denote
the time step of a discretisation of either flow; one implicit step of size $\tau$ of the
Fisher–Rao flow for $F = \mathrm{KL}(\cdot \,\|\, K)$ is a Sinkhorn half-sweep, while one step of the
Wasserstein flow is itself an entropic transport problem with $\varepsilon$ proportional to $\tau$.

## 7. What to take away

Sinkhorn needs only $u$, $v$ and $K$; the plan $P^{(\ell)}$ is never stored. It converges because
each half-sweep is a Bregman projection in the geometry where KL is the natural distance, and the
rate degrades as $\lambda M$ grows, which is the precise price of asking for a sharp plan. The two
meanings of $\lambda$ meet here: a large inverse temperature makes the kernel nearly singular,
which pushes the singular value $\lambda$ towards one.
