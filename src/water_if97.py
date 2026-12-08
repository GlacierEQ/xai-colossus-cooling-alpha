"""Single-phase water thermodynamics and steady-state cooling assessment.

Independent implementation of IAPWS R7-97(2012), Eq. 7, Tables 2-4,
Eq. 30, Table 34. Numerical coefficients reproduced with attribution to
International Association for the Properties of Water and Steam (IAPWS).
https://iapws.org/technical-guidance/release/IF97-Rev
Temperature inversion uses scipy.optimize.brentq, not an unbounded iteration.
No hardware control, proprietary telemetry, phase-change or mixture model.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from thermal_spec import EVIDENCE_STATE, THROTTLE_C, _digest, _finite

# IF97 dimensionless Gibbs-energy terms (I, J, n), Table 2.
_TERMS = (
    (0,-2,0.14632971213167), (0,-1,-0.84548187169114),
    (0,0,-3.756360367204), (0,1,3.3855169168385),
    (0,2,-0.95791963387872), (0,3,0.15772038513228),
    (0,4,-0.016616417199501), (0,5,0.00081214629983568),
    (1,-9,0.00028319080123804), (1,-7,-0.00060706301565874),
    (1,-1,-0.018990068218419), (1,0,-0.032529748770505),
    (1,1,-0.021841717175414), (1,3,-0.00005283835796993),
    (2,-3,-0.00047184321073267), (2,0,-0.00030001780793026),
    (2,1,0.000047661393906987), (2,3,-4.4141845330846e-6),
    (2,17,-7.2694996297594e-16), (3,-4,-3.1679644845054e-5),
    (3,0,-2.8270797985312e-6), (3,6,-8.5205128120103e-10),
    (4,-5,-2.2425281908e-6), (4,-2,-6.5171222895601e-7),
    (4,10,-1.4341729937924e-13), (5,-8,-4.0516996860117e-7),
    (8,-11,-1.2734301741641e-9), (8,-6,-1.7424871230634e-10),
    (21,-29,-6.8762131295531e-19), (23,-31,1.4478307828521e-20),
    (29,-38,2.6335781662795e-23), (30,-39,-1.1947622640071e-23),
    (31,-40,1.8228094581404e-24), (32,-41,-9.3537087292458e-26),
)
# Region 4 saturation coefficients, Table 34 (indices 1 through 10).
_SAT = (1167.0521452767,-724213.16703206,-17.073846940092,
        12020.824702470,-3232555.0322333,14.915108613530,
        -4823.2657361591,405113.40542057,-0.23855557567849,650.17534844798)
_R = 461.526  # J/(kg K), Eq. 1
_P_STAR_MPA = 16.53
_T_STAR_K = 1386.0
_C_TO_K = 273.15


@dataclass(frozen=True)
class LiquidWaterState:
    temperature_k: float
    pressure_mpa: float
    density_kg_m3: float
    enthalpy_j_kg: float
    cp_j_kg_k: float
    entropy_j_kg_k: float


def saturation_pressure_mpa(temperature_k: float) -> float:
    """Vapor-liquid equilibrium pressure (MPa absolute), IF97 Eq. 30."""
    t = _finite("temperature_k", temperature_k)
    if not 273.15 <= t <= 647.096:
        raise ValueError("temperature_outside_if97_saturation_range")
    n1,n2,n3,n4,n5,n6,n7,n8,n9,n10 = _SAT
    theta = t + n9 / (t - n10)
    a = theta*theta + n1*theta + n2
    b = n3*theta*theta + n4*theta + n5
    c = n6*theta*theta + n7*theta + n8
    return (2*c / (-b + math.sqrt(b*b - 4*a*c)))**4


def liquid_water(temperature_k: float, pressure_mpa: float) -> LiquidWaterState:
    """Stable Region 1 pure liquid water, not steam or two-phase mixtures."""
    t = _finite("temperature_k", temperature_k)
    p = _finite("pressure_mpa", pressure_mpa)
    if not 273.15 <= t <= 623.15 or not 0 < p <= 100:
        raise ValueError("state_outside_if97_region1_range")
    if p <= saturation_pressure_mpa(t):
        raise ValueError("state_not_single_phase_liquid")
    tau = _T_STAR_K/t
    x, y = 7.1 - p/_P_STAR_MPA, tau - 1.222
    g = math.fsum(n*x**i*y**j for i,j,n in _TERMS)
    gp = math.fsum(-n*i*x**(i-1)*y**j for i,j,n in _TERMS if i)
    gt = math.fsum(n*j*x**i*y**(j-1) for i,j,n in _TERMS if j)
    gtt = math.fsum(n*j*(j-1)*x**i*y**(j-2) for i,j,n in _TERMS if j not in (0,1))
    v = _R*t*gp/(_P_STAR_MPA*1e6)
    h = _R*t*tau*gt
    cp = -_R*tau*tau*gtt
    s = _R*(tau*gt-g)
    if not all(math.isfinite(q) for q in (v,h,cp,s)) or v <= 0 or cp <= 0:
        raise ValueError("invalid_thermodynamic_result")
    return LiquidWaterState(t,p,1/v,h,cp,s)


def _validate_water_inputs(
    inlet_c: float,
    max_delta_t: float,
    design_mw: float,
    measured_outlet_c: float,
    pressure_mpa: float | None,
    outlet_tolerance_c: float,
) -> tuple[float, float, float, float, float, float, float]:
    inlet = _finite("inlet_c", inlet_c)
    rise = _finite("max_delta_t", max_delta_t)
    load = _finite("design_mw", design_mw)
    observed = _finite("measured_outlet_c", measured_outlet_c)
    if pressure_mpa is None:
        raise ValueError("pressure_mpa_required")
    pressure = _finite("pressure_mpa", pressure_mpa)
    tolerance = _finite("outlet_tolerance_c", outlet_tolerance_c)
    if rise <= 0 or load <= 0 or tolerance < 0:
        raise ValueError("positive_rise_and_load_nonnegative_tolerance_required")
    design_outlet = inlet + rise
    if design_outlet > THROTTLE_C:
        raise ValueError("design_outlet_exceeds_scenario_cap")
    limit = min(THROTTLE_C, design_outlet + tolerance)
    return inlet, load, observed, pressure, design_outlet, limit, _finite("heat_w", load * 1e6)


def _bisect_root(fn: Any, a: float, b: float, xtol: float = 1e-10) -> float:
    fa = fn(a)
    fb = fn(b)
    if fa == 0.0:
        return a
    if fb == 0.0:
        return b
    if fa * fb > 0.0:
        raise ValueError("root_not_bracketed")
    lo, hi = a, b
    for _ in range(120):
        mid = 0.5 * (lo + hi)
        fm = fn(mid)
        if abs(hi - lo) <= xtol or fm == 0.0:
            return mid
        if fa * fm <= 0.0:
            hi, fb = mid, fm
        else:
            lo, fa = mid, fm
    return 0.5 * (lo + hi)


def _solve_outlet_prediction(
    mass: float,
    heat_w: float,
    inlet: float,
    limit: float,
    pressure: float,
    initial: LiquidWaterState,
    ceiling: LiquidWaterState,
    reasons: list[str],
) -> tuple[float | None, float | None, str]:
    if mass == 0:
        return None, None, "NO_FLOW"
    max_heat = _finite("ceiling_heat_w", mass * (ceiling.enthalpy_j_kg - initial.enthalpy_j_kg))
    if max_heat < heat_w:
        reasons.append("DESIGN_LOAD_EXCEEDS_OUTLET_LIMIT")
        return None, None, "ABOVE_SCENARIO_LIMIT"
    try:
        from scipy.optimize import brentq
    except ModuleNotFoundError:
        brentq = _bisect_root

    def balance(temp_c: float) -> float:
        return mass * (liquid_water(temp_c + _C_TO_K, pressure).enthalpy_j_kg - initial.enthalpy_j_kg) - heat_w

    predicted = float(brentq(balance, inlet, limit, xtol=1e-10))
    residual = balance(predicted)
    if not math.isclose(residual, 0.0, abs_tol=max(1e-5, heat_w * 1e-9)):
        raise ValueError("energy_balance_solver_residual_exceeded")
    return predicted, residual, "SOLVED"


def _evaluate_observed_flow(
    observed_flow_lpm: float,
    load: float,
    heat_w: float,
    required_lpm: float,
    inlet: float,
    limit: float,
    pressure: float,
    initial: LiquidWaterState,
    end: LiquidWaterState,
    ceiling: LiquidWaterState,
    reasons: list[str],
) -> tuple[float, float, float, float, float | None, float | None, str]:
    flow = _finite("observed_flow_lpm", observed_flow_lpm)
    if flow < 0:
        raise ValueError("observed_flow_lpm_must_be_nonnegative")
    mass = _finite("observed_mass_kg_s", flow / 60_000 * initial.density_kg_m3)
    removal = _finite("modeled_heat_removal_mw", mass * (end.enthalpy_j_kg - initial.enthalpy_j_kg) / 1e6)
    margin = removal - load
    if flow < required_lpm and not math.isclose(flow, required_lpm, rel_tol=1e-10):
        reasons.append("FLOW_BELOW_DESIGN_REQUIREMENT")
    if removal < load and not math.isclose(removal, load, rel_tol=1e-10):
        reasons.append("MODELED_HEAT_REMOVAL_SHORTFALL")
    predicted, residual, status = _solve_outlet_prediction(
        mass, heat_w, inlet, limit, pressure, initial, ceiling, reasons
    )
    return flow, mass, removal, margin, predicted, residual, status


def evaluate_water(inlet_c: float, max_delta_t: float, design_mw: float,
                   measured_outlet_c: float, observed_flow_lpm: float | None = None,
                   pressure_mpa: float | None = None, outlet_tolerance_c: float = 5.0) -> dict[str, Any]:
    """Calculate coolant-side heat balance at constant absolute pressure.

    Observed volumetric flow is at the inlet. The prediction solves a steady
    energy balance; it is not a prediction of GPU junction temperature.
    The outlet limit is the caller's scenario envelope, not a hardware rating.
    """
    inlet, load, observed, pressure, design_outlet, limit, heat_w = _validate_water_inputs(
        inlet_c, max_delta_t, design_mw, measured_outlet_c, pressure_mpa, outlet_tolerance_c
    )
    initial = liquid_water(inlet + _C_TO_K, pressure)
    design = liquid_water(design_outlet + _C_TO_K, pressure)
    end = liquid_water(observed + _C_TO_K, pressure)
    ceiling = liquid_water(limit + _C_TO_K, pressure)
    delta_h = design.enthalpy_j_kg - initial.enthalpy_j_kg
    if delta_h <= 0:
        raise ValueError("nonpositive_design_enthalpy_rise")
    required_mass = _finite("required_mass_kg_s", heat_w / delta_h)
    required_lpm = _finite("required_flow_lpm", required_mass / initial.density_kg_m3 * 60_000)
    if required_mass <= 0 or required_lpm <= 0:
        raise ValueError("unrepresentable_flow_requirement")
    reasons: list[str] = []
    if observed < inlet:
        reasons.append("OUTLET_BELOW_INLET")
    if observed > limit:
        reasons.append("OUTLET_LIMIT_EXCEEDED")
    flow = mass = removal = margin = predicted = residual = None
    prediction_status = "NO_FLOW_MEASUREMENT"
    if observed_flow_lpm is not None:
        flow, mass, removal, margin, predicted, residual, prediction_status = _evaluate_observed_flow(
            observed_flow_lpm,
            load,
            heat_w,
            required_lpm,
            inlet,
            limit,
            pressure,
            initial,
            end,
            ceiling,
            reasons,
        )
    result = {
        "schema": "glaciereq.cooling-alpha.if97-evaluation.v1",
        "evidence_state": EVIDENCE_STATE,
        "property_model": "IAPWS-IF97 R7-97(2012) Region 1",
        "coolant": "pure_water", "pressure_mpa_absolute": pressure,
        "inlet_c": inlet, "design_outlet_c": design_outlet,
        "outlet_limit_c": limit, "measured_outlet_c": observed,
        "inlet_density_kg_m3": initial.density_kg_m3,
        "inlet_cp_j_kg_k": initial.cp_j_kg_k,
        "design_enthalpy_rise_j_kg": delta_h,
        "design_heat_load_mw": load, "required_mass_flow_kg_s": required_mass,
        "required_flow_lpm": required_lpm, "observed_flow_lpm": flow,
        "observed_mass_flow_kg_s": mass, "modeled_heat_removal_mw": removal,
        "capacity_margin_mw": margin, "predicted_outlet_c": predicted,
        "prediction_status": prediction_status, "prediction_energy_residual_w": residual,
        "scope": "thermal_and_capacity" if flow is not None else "thermal_only",
        "ok": not reasons, "reasons": reasons, "external_queries": 0,
        "external_actions": 0, "hardware_actuation": False,
    }
    result["digest"] = _digest(result)
    return result
