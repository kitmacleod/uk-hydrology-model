# 0006. Python, JAX, PyTorch and Julia; write our own conceptual models

**Status:** Proposed, 24 December 2026

## Context
- The conceptual models must run over many catchments and members at once, and have gradients so that parameters can be learned from attributes.
- [mhpi/dhbv2](https://pypi.org/project/dhbv2/) already does this for HBV, but its licence is non-commercial.
- Wflow.jl (MIT) is written in Julia. NeuralHydrology (BSD-3) uses PyTorch.
- In a quick test, a simplified conceptual model stepped 244,000 cells for 24 members in 0.14 seconds with NumPy. Language speed is not the bottleneck.

## Decision
- Python for data handling, evaluation and jobs.
- HBV-type and TOPMODEL-type models written here in JAX, from the published equations and not from the dhbv2 code.
- NeuralHydrology for LSTM training.
- Wflow used as released, in its own Julia container.

## Consequences
- Models exchange files (Zarr or NetCDF), not in-memory objects. JAX, PyTorch and Julia never share a process.
- We own the correctness of the conceptual models, so they need water-balance tests and a check against an independent HBV.
- If non-commercial use is settled for good, dhbv2 becomes a useful extra benchmark.
