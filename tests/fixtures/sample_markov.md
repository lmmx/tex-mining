---
title: "Notes on Finite Markov Chains"
date: 2026-01-01
---

# Introduction

Suppose a textbook costs $5 to $10 (or \$20 in hardcover), while a shell variable
like `$HOME` or `$x + 1$` inside inline code is never TeX.

```bash
export PRICE=$10
echo "$x + $y = $$"
```

Let $\mathcal{X}$ denote a finite state space of size $n$, and let $P$ be the
stochastic transition matrix whose entries $P_{ij}$ give the probability of moving
from state $i$ to state $j$. We define the one-step transition operator $T$ acting
on probability distributions $\mu$ over $\mathcal{X}$ by

$$
(T\mu)_j := \sum_{i=1}^{n} \mu_i P_{ij}
$$

Here $i$ and $j$ are summation and coordinate indices, while $\mu$ represents an
arbitrary initial distribution on $\mathcal{X}$.

# Stationary Distributions

A distribution $\pi$ is called stationary whenever it is invariant under $T$:

$$
\begin{align}
\pi T &= \pi \\
\sum_{i=1}^{n} \pi_i &= 1
\end{align}
$$

In practical simulations we check convergence numerically by tracking the total
variation distance between successive iterates.

Notice that even a small two-state chain illustrates mixing behavior clearly.

When all transition probabilities are strictly positive, convergence is geometric.

The spectral gap controls how rapidly transients decay toward equilibrium.

In contrast, periodic chains oscillate indefinitely without pointwise convergence.

Reducible chains split into communicating classes that evolve independently.

A careful practitioner verifies irreducibility and aperiodicity before assuming uniqueness.

Long-run time averages nevertheless stabilize along ergodic trajectories.

# Thermal Relaxation and Entropy

Now let $T$ denote an effective temperature parameter controlling Gibbs weights
over energies $E_k$ and inverse temperature $\beta = 1 / T$.

Theorem: For every $x \in \mathcal{X}$, the stationary Gibbs weight $\pi_x$ and
Shannon entropy $\hat{H}$ satisfy

$$
\hat{H}(\pi) = -\sum_{k=1}^{n} \pi_k \log \pi_k
$$

Therefore $\mathcal{X}$ and $P$ from the opening section jointly determine the
asymptotic entropy production rate when coupled to $\beta$.
