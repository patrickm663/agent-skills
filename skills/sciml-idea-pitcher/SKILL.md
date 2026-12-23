---
name: sciml-idea-pitcher
description: >-
  Generate 3 creative, scientifically grounded SciML research ideas and elevator
  pitches from any domain, phenomenon, or curiosity—complete with mechanistic-vs-neural
  hooks, public dataset angles, and Termux-viable prototype paths. Use when the user
  names a topic or field and asks for SciML ideas, project pitches, or creative
  UDE, Neural ODE/SDE, PINN, or SINDy angles.
---

# SciML Idea Pitcher

Turn any domain, hobby, or academic curiosity into **3 distinct, high-signal SciML elevator pitches**. Read [references/sciml-archetypes.md](./references/sciml-archetypes.md) before drafting pitches when the topic is non-physical or needs fresh dynamical metaphors.

## Core Creative Mandate

- **No generic Neural ODE clones**: Never output three variations of "fit a Neural ODE to time series $X$."
- **Dual-Anchor Rule**: Every pitch MUST explicitly state:
  1. **What stays mechanistic** (the known conservation law, symmetry, balance equation, or baseline ODE/SDE).
  2. **What stays neural / learned** (the specific missing force, interaction, or policy response).
  3. **Why black-box ML fails here** (e.g., 10–30 sparse observations, positivity/mass conservation, out-of-sample regime shift, or unobserved latent states).

## The 3-Pitch Portfolio Rule

Every response MUST span **3 genuinely different dynamical lenses**:

1. **Pitch 1 — The Missing-Mechanism UDE ("Crack Open a Classic Law")**:
   Take a known textbook equation in the field whose idealized assumption breaks in real life; embed a compact neural residual in the mystery term plus sparse symbolic recovery to test a concrete hypothesis.
2. **Pitch 2 — The Cross-Disciplinary / Stochastic Twist ("Borrow an Unexpected Physics Lens")**:
   Reframe the topic through a surprising dynamical paradigm (e.g., Neural SDE / jump-diffusion for tipping points, Kuramoto oscillators for synchronization, graph reaction-diffusion for spread, or an inverse PINN for unobserved fields).
3. **Pitch 3 — The Wildcard Bet ("Contrarian, Control, or Toy-to-Paper")**:
   A bold or contrarian angle—differentiable policy/control counterfactuals through a simulator, hybrid event-driven callbacks, or using sparse equation discovery to falsify a textbook assumption.

## Output Card Format

Keep brainstorming **read-only by default** (do not write files unless the user asks). Format each of the 3 pitches cleanly for mobile reading:

- **Title & 1-Sentence Elevator Pitch**: Vivid, jargon-light hallway hook.
- **SciML Formulation**: Model class, mechanistic core vs. learned term, and a 1–2 line equation sketch.
- **Data & Termux Toy Testbed**: A real public dataset hook plus a `< 60s` synthetic sanity test (`OrdinaryDiffEqTsit5` / `StochasticDiffEq` + `Lux`, avoiding heavy GPU-only stacks unless explicitly flagged).
- **Payoff & Reality Check**: Tag scope honestly (*Weekend Pluto Toy*, *Blog / Demo*, *Workshop Paper*, or *Short Journal Paper*) and name the #1 identifiability or data-sparsity trap.

## Closing Handoff

End with:
- **Best Starter Pick**: Which of the 3 pitches gives the fastest, cleanest win on Termux.
- **Next Actions**: Offer to (1) scaffold a lean Pluto.jl prototype (`pluto-mobile-lab` + `sciml-termux-workbench`), (2) ELI12 or pressure-test publishability of a chosen pitch, or (3) save the pitches to `~/research/ideas/<topic-slug>.md`.

## Quality Self-Check

Before replying, verify:
- [ ] All 3 pitches use **distinct** SciML paradigms (not three UDEs or three PINNs).
- [ ] Every pitch enforces a named invariant, conservation law, or domain mechanism.
- [ ] All suggested Julia packages respect Termux mobile budgets (flagging any heavy PDE/GPU requirement upfront).
