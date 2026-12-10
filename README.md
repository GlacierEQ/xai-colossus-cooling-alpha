# Cooling Alpha — Thermal Requirement Evaluator

**Installable, deterministic steady-state cooling-requirement and thermal-envelope software for local compute-infrastructure scenarios.**

> **Independent portfolio project.** This repository is not affiliated with, endorsed by, employed by, or deployed at xAI. It does not establish proprietary Colossus data, facility access, live telemetry, pump/valve/chiller actuation, or physical-system safety authority.

Evidence state: `LOCAL_STEADY_STATE_COOLING_REQUIREMENT_MODEL_NOT_XAI_FACILITY_CONTROL`

## What the product does

The canonical product is `src/thermal_spec.py`. It turns a modeled heat load and coolant temperature-rise envelope into a transparent steady-state requirement:

- validates finite, positive design inputs and fails closed on malformed scenarios;
- computes design outlet temperature from inlet plus allowed temperature rise;
- uses the steady-state sensible-heat relation `Q = m_dot * cp * delta_T` to derive required coolant mass flow;
- converts mass flow to volumetric flow using an explicit reference coolant density;
- evaluates measured/scenario outlet temperature against the bounded envelope;
- when an observed/scenario flow is supplied, estimates modeled heat removal and reports capacity margin/shortfall;
- emits deterministic machine-readable receipts and performs zero external queries or actions.

The default `water_reference` properties are **illustrative engineering reference constants**, not facility-fluid certification. A different coolant requires explicit properties rather than a silent fallback.

## Install and run

```bash
python -m pip install .
cooling-alpha-evaluate
cooling-alpha-evaluate --inlet-c 25 --max-delta-t 15 --design-mw 50 --measured-outlet-c 38 --observed-flow-lpm 60000
python scripts/operate.py
```

## Core API

```python
from thermal_spec import Envelope, within_spec, required_volume_flow_lpm

env = Envelope(inlet_c=25.0, max_delta_t=15.0, design_mw=50.0)
print(required_volume_flow_lpm(env))
print(within_spec(env, measured_outlet_c=38.0, observed_flow_lpm=60000.0))
```

The result separates thermal-envelope status from optional modeled flow/capacity status. It does not issue hardware commands.

## Alpha / Omega boundary

Cooling Alpha owns the **requirement/envelope calculation**. `xai-colossus-cooling-omega` may consume such a requirement as an architectural peer, but this repository does not claim a live cross-repository runtime, actuator path, or shared production control loop.

## Historical material

Older root-level `physics_model.py`, `pinn_digital_twin.py`, integrity/watchdog files, and prior promotion receipts are preserved for lineage. They are **not canonical runtime authority** and are not imported by the installed product. Old PID, emergency-mitigation, fleet-scale, PUE, fixed flow-range, APEX/MCP, and neural-controller language is not evidence for this repository.

The previous local HMAC `PROMOTED` mechanism used a repository-known reference secret and is retired. Cryptographic ceremony with a public secret is not independent promotion authority. Terminal status now comes only from exact-head repository behavior and a source-bound completion receipt.

## Verify

```bash
python -m pytest -q
python scripts/verify_public_core.py
```

CI additionally builds/installs the wheel, executes the installed CLI and direct operator, rejects merge-conflict markers and legacy unsupported public claims, and requires every crystallization capability to be `WORKING` with an empty material gap matrix.

## Evidence boundary

This repository does **not** establish:

- xAI affiliation, employment, endorsement, proprietary access, or facility data;
- a live datacenter cooling controller or any particular fleet, rack, or MW deployment scale;
- measured PUE, production efficiency, or validated facility flow ranges;
- live telemetry, sensor fusion, PID control, pump/valve/chiller control, emergency cooling, or hardware actuation;
- CFD/digital-twin validation, calibrated transient behavior, or physical-system safety certification;
- live MCP, APEX, AKOS, Mastermind, or agent-mesh connectivity;
- production deployment or production-scale reliability.

The target is a complete, inspectable local **thermal requirement evaluator**, not a fictional datacenter control system.

## Scientific water-property mode (IAPWS-IF97)

Install the optional scientific dependency with `python -m pip install '.[physics]'`.

```bash
cooling-alpha-evaluate --water-if97 --pressure-mpa 0.2 --inlet-c 25 --max-delta-t 15 --design-mw 1 --measured-outlet-c 40 --observed-flow-lpm 1000
```

The independent implementation of [IAPWS R7-97(2012)](https://iapws.org/technical-guidance/release/IF97-Rev) computes liquid-water enthalpy, density, specific heat and entropy from Region 1, with Region 4 phase-boundary checks. Flow is converted using inlet density, heat balance uses enthalpy differences, and [SciPy Brent root finding](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.brentq.html) solves for outlet temperature within the validated scenario. Pressure is absolute MPa and must be supplied. Omit observed flow for a thermal-envelope-only result; no observed flow or prediction is invented. This mode retains the evaluator’s illustrative 83 °C outlet cap and rejects incompatible design targets; the cap is a software scenario policy, not a facility or equipment rating. Inputs outside single-phase Region 1 are rejected. Tests compare against published IAPWS Tables 5 and 35. This mode models steady-state pure-water scenarios only; it does not establish facility-fluid composition, transient behavior, equipment temperature or hardware safety. The default constant-property evaluator remains unchanged.

## Size a counterflow heat exchanger

Use the constant-capacity-rate counterflow model to estimate the overall
conductance UA in W/K for a specified heat duty. Temperatures are in °C,
capacity rates are in W/K, and heat duty is in W.

```sh
cooling-alpha-evaluate size-counterflow --hot-in-c 45 --cold-in-c 20 \
  --hot-capacity-w-k 40000 --cold-capacity-w-k 40000 --duty-w 750000
```

The same calculation is available as a Python API.

```python
from thermal_hydraulics import evaluate_counterflow_hx, size_counterflow_hx

ua = size_counterflow_hx(45.0, 20.0, 40_000.0, 40_000.0, 750_000.0)
result = evaluate_counterflow_hx(45.0, 20.0, 40_000.0, 40_000.0, ua)
print(ua, result.heat_transfer_w)  # 120000.0 750000.0
```

The sizing function requires a duty below the thermodynamic maximum
`min(C_hot, C_cold) * (T_hot_in - T_cold_in)`. At that limit the model
requires infinite UA. Use the result as a steady-state model estimate.
