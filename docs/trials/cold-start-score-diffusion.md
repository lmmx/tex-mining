# Denoising is score estimation

A short note on why training a denoiser teaches you the gradient of a log-density, and how that
gradient drives a sampler.

## 1. Setup

Let $p$ be a density on $\mathbb{R}^d$ that we can sample from but not evaluate. The **score** of
$p$ is the vector field
$$
s(x) = \nabla_x \log p(x).
$$
It ignores the normalising constant: if $p = \tilde p / Z$ then $\nabla_x \log p = \nabla_x \log \tilde p$,
which is the whole point.

Fix a noise level $\sigma > 0$ and write $p_\sigma = p * \mathcal{N}(0, \sigma^2 I)$ for the density
of $\tilde x = x + \sigma \varepsilon$ with $x \sim p$ and $\varepsilon \sim \mathcal{N}(0, I)$.

## 2. Tweedie's formula

The posterior mean of the clean point given the noisy one is
$$
\mathbb{E}[x \mid \tilde x] = \tilde x + \sigma^2 \nabla_{\tilde x} \log p_\sigma(\tilde x).
$$
So a perfect denoiser $D_\sigma(\tilde x) = \mathbb{E}[x \mid \tilde x]$ gives the score of the
*smoothed* density for free: $s_\sigma(\tilde x) = (D_\sigma(\tilde x) - \tilde x)/\sigma^2$.

## 3. The training objective

Parametrise $s_\theta(\tilde x, \sigma)$ by a network with weights $\theta$ and minimise
$$
\mathcal{L}(\theta) = \mathbb{E}_{\sigma \sim \pi}\, \lambda(\sigma)\,
\mathbb{E}_{x, \varepsilon} \big\| s_\theta(x + \sigma\varepsilon, \sigma) + \varepsilon/\sigma \big\|^2,
$$
where $\pi$ is a distribution over noise levels and $\lambda(\sigma) = \sigma^2$ balances their
contributions. The target $-\varepsilon/\sigma$ is the conditional score
$\nabla_{\tilde x} \log p(\tilde x \mid x)$, and its regression onto $\tilde x$ is the marginal score.

Note $\mathcal{L}$ is a loss and has nothing to do with the generator $L$ below.

## 4. Langevin dynamics

The overdamped Langevin SDE
$$
dX_t = \nabla \log p(X_t)\, dt + \sqrt{2}\, dW_t
$$
has generator $L f = \Delta f + \nabla \log p \cdot \nabla f$ and stationary density $p$. Its
Euler–Maruyama step with step size $\eta$ is
$$
x_{k+1} = x_k + \eta\, s_\theta(x_k, \sigma) + \sqrt{2\eta}\, z_k, \qquad z_k \sim \mathcal{N}(0, I).
$$
Annealed Langevin runs $K$ steps at each of $\sigma_1 > \sigma_2 > \dots > \sigma_N$, using the last
iterate at $\sigma_i$ to start the chain at $\sigma_{i+1}$.

Here $\pi$ reappears with a different meaning: let $\pi$ also denote the *permutation* that orders a
batch of chains by their final log-density, used only for the diagnostic plot.

## 5. Why annealing

At small $\sigma$, $p_\sigma$ is close to $p$ but its score is unreliable in low-density regions,
where training saw no data. At large $\sigma$ the score is accurate everywhere but describes a
blurred target. The schedule trades these off, and the mixing time of the chain at level $i$
scales like $\sigma_i^2 / \eta$.
