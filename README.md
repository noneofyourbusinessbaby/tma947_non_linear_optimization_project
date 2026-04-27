# TMA947 Nonlinear Optimization Project
## Planning of Electricity Production and Transmission

This project implements a **nonlinear optimization model** for planning electricity production and transmission in a power grid. It solves the optimal power flow (OPF) problem to minimize generation costs while satisfying electrical physics constraints and consumer demands.


## 🚀 Prerequisites

### Required Software
1. **Julia** (latest version recommended)
   - Download from [https://julialang.org/downloads/](https://julialang.org/downloads/)

2. **Julia Packages**:
   ```julia
   using Pkg
   Pkg.add("JuMP")
   Pkg.add("Ipopt")
   Pkg.add("JSON")
   ```

3. **Python** (for visualization, optional):
   ```bash
   pip install matplotlib networkx numpy scipy
   ```
   Or use the provided `pyproject.toml` and uv cmd:
   ```bash
   uv sync
   ```

## 🏃‍♂️ Running the Project

### Main Optimization
```bash
julia main.jl
```

This will:
1. Set up the optimization model with all constraints
2. Solve using the Ipopt nonlinear solver
3. Display detailed results in the terminal
4. Export results to `optimization_results.json`

### Network Visualization (Optional)
```bash
python create_network_plot.py
```

This generates:
- `power_flow_network_v2.png`: Network diagram showing power flows
- `power_flow_network_v2.pdf`: High-quality PDF version

