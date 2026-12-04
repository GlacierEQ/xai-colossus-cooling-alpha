from __future__ import annotations

import math
from dataclasses import dataclass

from thermal_spec import _finite
from water_if97 import liquid_water, saturation_pressure_mpa

_C_TO_K = 273.15
_IAPWS_TC_K = 647.096
_IAPWS_RHOC_KG_M3 = 322.0
_IAPWS_MU_H0 = (1.67752, 2.20462, 0.6366564, -0.241605)
_IAPWS_MU_HIJ = (
    (0, 0, 0.520094),
    (0, 1, 0.0850895),
    (0, 2, -1.08374),
    (0, 3, -0.289555),
    (1, 0, 0.222531),
    (1, 1, 0.999115),
    (1, 2, 1.88797),
    (1, 3, 1.26613),
    (1, 5, 0.120573),
    (2, 0, -0.281378),
    (2, 1, -0.906851),
    (2, 2, -0.772479),
    (2, 3, -0.489837),
    (2, 4, -0.257040),
    (3, 0, 0.161913),
    (3, 1, 0.257399),
    (4, 0, -0.0325372),
    (4, 3, 0.0698452),
    (5, 4, 0.00872102),
    (6, 3, -0.00435673),
    (6, 5, -0.000593264),
)
_IAPWS_K_L0 = (2.443221e-3, 1.323095e-2, 6.770357e-3, -3.454586e-3, 4.096266e-4)
_IAPWS_K_LIJ = (
    (1.60397357, -0.646013523, 0.111443906, 0.102997357, -0.0504123634, 0.00609859258),
    (2.33771842, -2.78843778, 1.53616167, -0.463045512, 0.0832827019, -0.00719201245),
    (2.19650529, -4.54580785, 3.55777244, -1.40944978, 0.275418278, -0.0205938816),
    (-1.21051378, 1.60812989, -0.621178141, 0.0716373224, 0.0, 0.0),
    (-2.7203370, 4.57586331, -3.18369245, 1.1168348, -0.19268305, 0.012913842),
)


@dataclass(frozen=True)
class PipeHydraulicsResult:
    temperature_c: float
    pressure_mpa: float
    density_kg_m3: float
    cp_j_kg_k: float
    viscosity_pa_s: float
    conductivity_w_m_k: float
    velocity_m_s: float
    reynolds: float
    prandtl: float
    friction_factor: float
    pressure_drop_pa: float
    pumping_power_w: float
    nusselt: float
    convective_h_w_m2_k: float
    regime: str


@dataclass(frozen=True)
class CounterflowHXResult:
    ntu: float
    capacity_ratio: float
    effectiveness: float
    heat_transfer_w: float
    t_hot_out_c: float
    t_cold_out_c: float


def water_dynamic_viscosity_pa_s(
    temperature_k: float,
    density_kg_m3: float | None = None,
) -> float:
    """Liquid water dynamic viscosity (Pa*s) via IAPWS-2008 (Huber et al. 2009).

    Adapted from CalebBell/chemicals ``mu_IAPWS`` (MIT License) using dilute-gas
    ``mu0`` and finite-density ``mu1`` factors coupled to IF97 Region 1 density.
    """
    t = _finite("temperature_k", temperature_k)
    if not 273.15 <= t <= 373.15:
        raise ValueError("temperature_outside_liquid_transport_range")
    if density_kg_m3 is None:
        p_liq = max(0.101325, saturation_pressure_mpa(t) + 0.05)
        rho = liquid_water(t, p_liq).density_kg_m3
    else:
        rho = _finite("density_kg_m3", density_kg_m3)
        if rho <= 0.0:
            raise ValueError("density_must_be_positive")
    tr = t / _IAPWS_TC_K
    tr_inv = 1.0 / tr
    rhor = rho / _IAPWS_RHOC_KG_M3
    denom = sum(coef * (tr_inv**idx) for idx, coef in enumerate(_IAPWS_MU_H0))
    mu0 = 100.0 * math.sqrt(tr) / denom
    dr = rhor - 1.0
    dt = tr_inv - 1.0
    tot = sum(coef * (dr**i) * (dt**j) for i, j, coef in _IAPWS_MU_HIJ)
    mu1 = math.exp(rhor * tot)
    return float(mu0 * mu1 * 1e-6)


def water_thermal_conductivity_w_m_k(
    temperature_k: float,
    density_kg_m3: float | None = None,
) -> float:
    """Liquid water thermal conductivity (W/(m*K)) via IAPWS-2011 (Huber et al. 2012).

    Adapted from CalebBell/chemicals ``k_IAPWS`` (MIT License) using dilute-gas
    ``lambda0`` and finite-density ``lambda1`` factors coupled to IF97 density.
    """
    t = _finite("temperature_k", temperature_k)
    if not 273.15 <= t <= 373.15:
        raise ValueError("temperature_outside_liquid_transport_range")
    if density_kg_m3 is None:
        p_liq = max(0.101325, saturation_pressure_mpa(t) + 0.05)
        rho = liquid_water(t, p_liq).density_kg_m3
    else:
        rho = _finite("density_kg_m3", density_kg_m3)
        if rho <= 0.0:
            raise ValueError("density_must_be_positive")
    tr = t / _IAPWS_TC_K
    tr_inv = 1.0 / tr
    rhor = rho / _IAPWS_RHOC_KG_M3
    denom = sum(coef * (tr_inv**idx) for idx, coef in enumerate(_IAPWS_K_L0))
    lambda0 = math.sqrt(tr) / denom
    dt = tr_inv - 1.0
    dr = rhor - 1.0
    tot1 = 0.0
    for i, row in enumerate(_IAPWS_K_LIJ):
        inner = sum(coef * (dr**j) for j, coef in enumerate(row))
        tot1 += (dt**i) * inner
    lambda1 = math.exp(rhor * tot1)
    return float(lambda0 * lambda1 * 1e-3)


def _solve_colebrook_bisection(reynolds: float, rel_roughness: float) -> float:
    def residual(inv_sqrt_f: float) -> float:
        return inv_sqrt_f + 2.0 * math.log10(
            rel_roughness / 3.7 + 2.51 * inv_sqrt_f / reynolds
        )

    a = 1.0
    b = 50.0
    fa = residual(a)
    fb = residual(b)
    if fa * fb > 0.0:
        raise ValueError("colebrook_bracket_failed")
    for _ in range(120):
        mid = 0.5 * (a + b)
        fm = residual(mid)
        if abs(fm) < 1e-13 or 0.5 * (b - a) < 1e-13:
            return 1.0 / (mid * mid)
        if fa * fm <= 0.0:
            b = mid
        else:
            a = mid
            fa = fm
    mid = 0.5 * (a + b)
    return 1.0 / (mid * mid)


def darcy_friction_factor(reynolds: float, rel_roughness: float = 0.0) -> float:
    """Darcy-Weisbach friction factor: laminar 64/Re, Colebrook-White turbulent."""
    re = _finite("reynolds", reynolds)
    eps_d = _finite("rel_roughness", rel_roughness)
    if re <= 0.0 or eps_d < 0.0:
        raise ValueError("invalid_friction_factor_inputs")
    if re < 2300.0:
        return 64.0 / re
    if re >= 3000.0:
        return _solve_colebrook_bisection(re, eps_d)
    f_lam = 64.0 / 2300.0
    f_turb = _solve_colebrook_bisection(3000.0, eps_d)
    alpha = (re - 2300.0) / 700.0
    return f_lam + alpha * (f_turb - f_lam)


def nusselt_internal_pipe(
    reynolds: float,
    prandtl: float,
    friction_factor: float,
) -> float:
    """Internal pipe Nusselt number: laminar 4.364 (const q'') or Gnielinski turbulent."""
    re = _finite("reynolds", reynolds)
    pr = _finite("prandtl", prandtl)
    f = _finite("friction_factor", friction_factor)
    if re <= 0.0 or pr <= 0.0 or f <= 0.0:
        raise ValueError("invalid_nusselt_inputs")
    if re < 2300.0:
        return 4.364
    if not 0.5 <= pr <= 2000.0:
        raise ValueError("prandtl_outside_gnielinski_range")
    re_eff = max(re, 3000.0)
    f_eight = f / 8.0
    denom = 1.0 + 12.7 * math.sqrt(f_eight) * (math.pow(pr, 2.0 / 3.0) - 1.0)
    if denom <= 0.0:
        raise ValueError("gnielinski_denominator_nonpositive")
    nu_turb = f_eight * (re_eff - 1000.0) * pr / denom
    if re >= 3000.0:
        return nu_turb
    alpha = (re - 2300.0) / 700.0
    return 4.364 + alpha * (nu_turb - 4.364)


def evaluate_pipe_hydraulics(
    temperature_c: float,
    pressure_mpa: float,
    flow_lpm: float,
    diameter_m: float,
    length_m: float,
    roughness_m: float = 1.5e-5,
    pump_efficiency: float = 0.75,
) -> PipeHydraulicsResult:
    """Coupled IAPWS-IF97 + Darcy-Weisbach + Gnielinski pipe hydraulics evaluation."""
    t_c = _finite("temperature_c", temperature_c)
    p_mpa = _finite("pressure_mpa", pressure_mpa)
    q_lpm = _finite("flow_lpm", flow_lpm)
    d = _finite("diameter_m", diameter_m)
    length = _finite("length_m", length_m)
    rough = _finite("roughness_m", roughness_m)
    eta = _finite("pump_efficiency", pump_efficiency)

    if q_lpm <= 0.0 or d <= 0.0 or length <= 0.0 or rough < 0.0:
        raise ValueError("pipe_geometry_and_flow_must_be_positive")
    if not 0.0 < eta <= 1.0:
        raise ValueError("pump_efficiency_must_be_in_0_1")

    t_k = t_c + _C_TO_K
    water = liquid_water(t_k, p_mpa)
    mu = water_dynamic_viscosity_pa_s(t_k, density_kg_m3=water.density_kg_m3)
    k_w = water_thermal_conductivity_w_m_k(t_k, density_kg_m3=water.density_kg_m3)

    vol_flow_m3_s = q_lpm / 60_000.0
    area_m2 = 0.25 * math.pi * d * d
    velocity = vol_flow_m3_s / area_m2
    re = water.density_kg_m3 * velocity * d / mu
    pr = water.cp_j_kg_k * mu / k_w
    f = darcy_friction_factor(re, rough / d)
    delta_p = f * (length / d) * 0.5 * water.density_kg_m3 * velocity * velocity
    pump_power = vol_flow_m3_s * delta_p / eta
    nu = nusselt_internal_pipe(re, pr, f)
    h_conv = nu * k_w / d
    regime = "laminar" if re < 2300.0 else ("transitional" if re < 3000.0 else "turbulent")

    return PipeHydraulicsResult(
        temperature_c=t_c,
        pressure_mpa=p_mpa,
        density_kg_m3=water.density_kg_m3,
        cp_j_kg_k=water.cp_j_kg_k,
        viscosity_pa_s=mu,
        conductivity_w_m_k=k_w,
        velocity_m_s=velocity,
        reynolds=re,
        prandtl=pr,
        friction_factor=f,
        pressure_drop_pa=delta_p,
        pumping_power_w=pump_power,
        nusselt=nu,
        convective_h_w_m2_k=h_conv,
        regime=regime,
    )


def counterflow_hx_effectiveness(ntu: float, capacity_ratio: float) -> float:
    """Counterflow heat exchanger effectiveness epsilon(NTU, Cr)."""
    n_val = _finite("ntu", ntu)
    c_r = _finite("capacity_ratio", capacity_ratio)
    if n_val < 0.0 or not 0.0 <= c_r <= 1.0:
        raise ValueError("invalid_ntu_or_capacity_ratio")
    if n_val == 0.0:
        return 0.0
    if abs(1.0 - c_r) < 1e-12:
        return n_val / (1.0 + n_val)
    exp_term = math.exp(-n_val * (1.0 - c_r))
    return (1.0 - exp_term) / (1.0 - c_r * exp_term)


def evaluate_counterflow_hx(
    t_hot_in_c: float,
    t_cold_in_c: float,
    c_hot_w_k: float,
    c_cold_w_k: float,
    ua_w_k: float,
) -> CounterflowHXResult:
    """Steady-state counterflow CDU heat exchanger energy balance via epsilon-NTU."""
    th_in = _finite("t_hot_in_c", t_hot_in_c)
    tc_in = _finite("t_cold_in_c", t_cold_in_c)
    c_hot = _finite("c_hot_w_k", c_hot_w_k)
    c_cold = _finite("c_cold_w_k", c_cold_w_k)
    ua = _finite("ua_w_k", ua_w_k)

    if c_hot <= 0.0 or c_cold <= 0.0 or ua <= 0.0:
        raise ValueError("heat_capacity_rates_and_ua_must_be_positive")
    if th_in < tc_in:
        raise ValueError("hot_inlet_must_be_at_least_cold_inlet")

    c_min = min(c_hot, c_cold)
    c_max = max(c_hot, c_cold)
    c_ratio = c_min / c_max
    ntu = ua / c_min
    eps = counterflow_hx_effectiveness(ntu, c_ratio)
    q_w = eps * c_min * (th_in - tc_in)
    return CounterflowHXResult(
        ntu=ntu,
        capacity_ratio=c_ratio,
        effectiveness=eps,
        heat_transfer_w=q_w,
        t_hot_out_c=th_in - q_w / c_hot,
        t_cold_out_c=tc_in + q_w / c_cold,
    )
