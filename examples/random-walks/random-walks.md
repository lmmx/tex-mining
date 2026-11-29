---
title: How fast does a random walk forget where it started?
---

A random walk on a network is the simplest model of something diffusing through it: a
rumour, a packet, a particle. This note asks one question: how many steps until the walk's
position no longer depends on where it began? The answer turns out to be governed by a
single number attached to the network, its spectral gap.

## 1. Walks on graphs

Let $G = (V, E)$ be a finite connected graph, with $n = |V|$ vertices. For a vertex $v$
we write $d(v)$ for its degree, the number of edges incident to $v$. The graph G is
*undirected*, so every edge can be traversed both ways.

A simple random walk starts at some vertex $X_0$ and, at every step, moves to a neighbour
chosen uniformly at random. Its transition matrix $P$ has entries

$$
P_{uv} = \begin{cases} \dfrac{1}{d(u)} & \text{if } \{u, v\} \in E, \\ 0 & \text{otherwise,} \end{cases}
$$

so that $P_{uv}$ is the probability of stepping from $u$ to $v$. Iterating, we denote by
$p^{(t)}_{uv}$ the probability that the walk started at $u$ is at $v$ after $t$ steps; in
matrix terms $p^{(t)}_{uv} = (P^t)_{uv}$.

## 2. The stationary distribution

A probability vector $\pi$ on $V$ is *stationary* if one step of the walk leaves it
unchanged:

$$
\pi P = \pi .
$$

For simple random walk the stationary distribution is proportional to degree, where
$\pi_v$ is the long-run fraction of time spent at $v$:

$$
\pi_v = \frac{d(v)}{2|E|}.
$$

Since $\sum_{v \in V} d(v) = 2|E|$, this is indeed a probability vector. We write
$\pi_{\min} = \min_{v} \pi_v$ for the smallest stationary mass.

## 3. Distance to stationarity

To measure how far the walk is from equilibrium we use total variation distance,

$$
\| \mu - \nu \|_{\mathrm{TV}} = \frac{1}{2} \sum_{v \in V} | \mu(v) - \nu(v) |,
$$

where $\mu$ and $\nu$ are probability distributions on $V$. The *mixing time* is the first
time at which every starting point is within $\varepsilon$ of $\pi$:

$$
t_{\mathrm{mix}}(\varepsilon) = \min \{ t : \max_{u} \| p^{(t)}_{u \cdot} - \pi \|_{\mathrm{TV}} \le \varepsilon \}.
$$

## 4. The spectral gap

The matrix $P$ is reversible with respect to $\pi$, so its eigenvalues are real and can be
ordered $1 = \lambda_1 > \lambda_2 \ge \cdots \ge \lambda_n \ge -1$. Here the index runs up
to $n$ because there is one eigenvalue per vertex. The *spectral gap* is $\gamma = 1 - \lambda_2$.

The Dirichlet energy of a function $f : V \to \mathbb{R}$ is

$$
\mathcal{E}(f) = \frac{1}{2} \sum_{u, v} \pi_u P_{uv} \bigl( f(u) - f(v) \bigr)^2 ,
$$

and the gap has the variational characterisation $\gamma = \min_f \mathcal{E}(f) / \operatorname{Var}_\pi(f)$
over non-constant $f$. Small energy means $f$ varies little across edges: a *bottleneck*.

## 5. The bound

Combining the spectral decomposition of $P$ with Cauchy–Schwarz gives the standard estimate

$$
\begin{aligned}
t_{\mathrm{mix}}(\varepsilon) &\le \frac{1}{\gamma} \log \frac{1}{\varepsilon \, \pi_{\min}} \\
&= \frac{1}{1 - \lambda_2} \left( \log \frac{1}{\varepsilon} + \log \frac{1}{\pi_{\min}} \right).
\end{aligned}
$$

Now let $n$ denote the number of steps taken so far. After $n \ge t_{\mathrm{mix}}(\varepsilon)$
steps, the law of $X_n$ is within $\varepsilon$ of $\pi$ no matter where the walk started.
A large gap $\gamma$ means fast forgetting; a bottleneck forces $\gamma$ to be small.
