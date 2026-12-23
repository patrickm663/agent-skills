# SciML Dynamical Archetypes & Cross-Domain Sparks

Use this catalog to break out of textbook clichés and map unusual topics onto clean, Termux-viable SciML formulations.

## 8 SciML Dynamical Archetypes

| Archetype | Core Math Sketch | Best Creative Spark | Lean Termux Stack |
| :--- | :--- | :--- | :--- |
| **1. Conservation-Law UDE** | $\dot{x} = f_{\text{mech}}(x) + g_{\text{inv}}(x)\,\mathcal{N}_\theta(x)$ | A domain has strict budgets (mass, population, money, attention) that black-box NNs violate. | `OrdinaryDiffEqTsit5`, `Lux`, `ForwardDiff` |
| **2. Stochastic Tipping-Point SDE** | $dX_t = (f_{\text{mech}} + \mathcal{N}_\theta)dt + \sigma_\phi(X_t)dW_t$ | Volatility, fatigue, or noise triggers sudden regime switches or bimodal lock-in. | `StochasticDiffEq`, `Lux`, `OptimizationOptimisers` |
| **3. Coupled Oscillators (Kuramoto)** | $\dot{\theta}_i = \omega_i + \sum_j K_{ij}\,\mathcal{N}_\theta(\theta_j - \theta_i)$ | Rhythms, turn-taking, crowd alignment, circadian cycles, or viral echo chambers sync/desync. | `OrdinaryDiffEqTsit5`, `Lux`, `ComponentArrays` |
| **4. Graph Reaction-Diffusion** | $\dot{u}_i = R_\theta(u_i) - \sum_j L_{ij} D(u_j)$ | Ideas, dialects, congestion, or diseases hop across real transit, citation, or social networks. | `OrdinaryDiffEqTsit5`, `LinearAlgebra`, `Lux` |
| **5. Latent-Field Inverse Problem** | $\min_{\theta} \| \mathcal{O}(u_\theta) - y_{\text{sparse}} \|^2 + \mathcal{R}(\text{PDE/ODE})$ | You only observe coarse proxies (e.g., aggregate counts) and want the hidden spatially/temporally varying rate. | `OrdinaryDiffEqRosenbrock`, `Lux`, `Optimization` |
| **6. Hybrid Continuous-Discrete Events** | $\dot{x} = f_\theta(x)$ with `ContinuousCallback` jumps | Policies, habits, injuries, or algorithm updates create sharp resets inside smooth drift. | `OrdinaryDiffEqTsit5`, `Lux`, `ForwardDiff` |
| **7. Dogma-Falsification SINDy** | $\mathcal{N}_{\theta^*}(x) \approx \Phi(x)\,\xi$ (sparse regression) | Two competing theories predict different functional forms (e.g., linear vs. saturating vs. power-law). | `OrdinaryDiffEqTsit5`, `LinearAlgebra` (ridge/STLSQ) |
| **8. Differentiable Policy Control** | $\min_\psi \int \mathcal{L}(x(t), u_\psi(t))\,dt$ | Ask *"what minimal intervention $u(t)$ steers the system?"* instead of just forecasting. | `OrdinaryDiffEqTsit5`, `Lux`, `OptimizationOptimJL` |

---

## Domain-to-Dynamics Translation Sparks

- **Humanities / Culture / Language**: Speaker/genre competition on a simplex; citation-network reaction-diffusion; style-drift random walks with prestige attractors.
- **Cities / Mobility / Ecology**: Couplings between transit nodes (graph Laplacian); coupled predator-prey / gentrification-affordability UDEs; rush-hour bottleneck callbacks.
- **Music / Acoustics / Speech**: Nonlinearly damped articulatory or string oscillators; rhythm synchronization (Kuramoto) across ensemble performers.
- **Health / Habits / Sports**: Fatigue–recovery two-compartment ODEs with unknown nonlinear overtraining terms; pacing-strategy differentiable optimal control.
- **Economics / Platforms / Games**: Creator-audience attention conservation; order-book or meta-game rock-paper-scissors replicator UDEs; jump-diffusion sentiment shocks.

---

## Anti-Cliché Filter (Reject & Rewrite If...)

1. **No physics/structure**: Could a plain LSTM or ARIMA do the exact same thing? *Fix*: Bake in conservation, symmetry, positivity, or a known mechanistic prior.
2. **Data fantasy**: Does the pitch assume 100,000 noiseless measurements when the field only has 12 annual surveys? *Fix*: Shrink the NN (`< 50` params), use `AutoForwardDiff()`, and lean on mechanistic structure.
3. **Reskinning**: Are Pitch 1, Pitch 2, and Pitch 3 all just "UDE with a different dataset"? *Fix*: Enforce 3 distinct archetypes from the table above.
4. **Unverifiable claim**: Is the learned neural term impossible to interpret or test? *Fix*: Add a held-out temporal split, synthetic ground-truth recovery, or sparse basis projection.
5. **Mobile-hostile scope**: Would the minimal prototype require 3D FEM meshes or multi-GPU training? *Fix*: Propose a 1D/ODE/small-graph Termux reduction first and flag full-scale limits honestly.
