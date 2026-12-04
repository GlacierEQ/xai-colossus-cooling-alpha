from __future__ import annotations

import math

import pytest


def test_water_viscosity_and_conductivity_match_nist_reference() -> None:
    from thermal_hydraulics import (
        water_dynamic_viscosity_pa_s,
        water_thermal_conductivity_w_m_k,
    )

    assert water_dynamic_viscosity_pa_s(293.15) == pytest.approx(1.0016e-3, rel=0.002)
    assert water_dynamic_viscosity_pa_s(298.15) == pytest.approx(8.900e-4, rel=0.002)
    assert water_dynamic_viscosity_pa_s(313.15) == pytest.approx(6.530e-4, rel=0.002)
    assert water_dynamic_viscosity_pa_s(353.15) == pytest.approx(3.544e-4, rel=0.002)
    assert water_dynamic_viscosity_pa_s(298.15, density_kg_m3=998.0) == pytest.approx(
        0.000889735100149808, rel=1e-6
    )

    assert water_thermal_conductivity_w_m_k(298.15) == pytest.approx(0.6065, rel=0.001)
    assert water_thermal_conductivity_w_m_k(313.15) == pytest.approx(0.6306, rel=0.006)
    assert water_thermal_conductivity_w_m_k(353.15) == pytest.approx(0.6700, rel=0.006)
    assert water_thermal_conductivity_w_m_k(298.15, density_kg_m3=997.047) == pytest.approx(
        0.606515, rel=1e-4
    )


def test_darcy_friction_laminar_and_colebrook_turbulent() -> None:
    from thermal_hydraulics import darcy_friction_factor

    assert darcy_friction_factor(1000.0, 0.0) == pytest.approx(0.064, rel=1e-12)

    f_smooth = darcy_friction_factor(1e5, 0.0)
    assert f_smooth == pytest.approx(0.01799, rel=1e-3)
    res_smooth = 1.0 / math.sqrt(f_smooth) + 2.0 * math.log10(
        2.51 / (1e5 * math.sqrt(f_smooth))
    )
    assert abs(res_smooth) < 1e-10

    f_rough = darcy_friction_factor(1e5, 0.001)
    assert f_rough == pytest.approx(0.02217, rel=1e-3)
    res_rough = 1.0 / math.sqrt(f_rough) + 2.0 * math.log10(
        0.001 / 3.7 + 2.51 / (1e5 * math.sqrt(f_rough))
    )
    assert abs(res_rough) < 1e-10


def test_gnielinski_and_laminar_nusselt() -> None:
    from thermal_hydraulics import nusselt_internal_pipe

    assert nusselt_internal_pipe(1500.0, 6.0, 64.0 / 1500.0) == pytest.approx(4.364, rel=1e-6)
    nu_turb = nusselt_internal_pipe(50_000.0, 5.0, 0.0209)
    assert 270.0 < nu_turb < 320.0
    with pytest.raises(ValueError, match="gnielinski_denominator_nonpositive"):
        nusselt_internal_pipe(1e5, 0.5, 0.5)


def test_pipe_hydraulics_end_to_end_with_if97() -> None:
    from thermal_hydraulics import evaluate_pipe_hydraulics

    res = evaluate_pipe_hydraulics(
        temperature_c=30.0,
        pressure_mpa=0.3,
        flow_lpm=600.0,
        diameter_m=0.08,
        length_m=25.0,
        roughness_m=1.5e-5,
        pump_efficiency=0.75,
    )
    assert res.reynolds > 150_000.0
    assert 4.5 < res.prandtl < 6.5
    assert 0.014 < res.friction_factor < 0.022
    assert res.pressure_drop_pa > 5_000.0
    assert res.pumping_power_w == pytest.approx(
        (600.0 / 60_000.0) * res.pressure_drop_pa / 0.75, rel=1e-12
    )
    assert res.convective_h_w_m2_k > 5_000.0


def test_counterflow_heat_exchanger_ntu_and_energy_balance() -> None:
    from thermal_hydraulics import counterflow_hx_effectiveness, evaluate_counterflow_hx

    assert counterflow_hx_effectiveness(2.0, 0.0) == pytest.approx(
        1.0 - math.exp(-2.0), rel=1e-12
    )
    assert counterflow_hx_effectiveness(3.0, 1.0) == pytest.approx(0.75, rel=1e-12)
    assert counterflow_hx_effectiveness(2.0, 0.5) == pytest.approx(
        (1.0 - math.exp(-1.0)) / (1.0 - 0.5 * math.exp(-1.0)), rel=1e-12
    )

    hx = evaluate_counterflow_hx(
        t_hot_in_c=45.0,
        t_cold_in_c=20.0,
        c_hot_w_k=40_000.0,
        c_cold_w_k=50_000.0,
        ua_w_k=80_000.0,
    )
    q_hot = 40_000.0 * (45.0 - hx.t_hot_out_c)
    q_cold = 50_000.0 * (hx.t_cold_out_c - 20.0)
    assert hx.heat_transfer_w == pytest.approx(q_hot, rel=1e-12)
    assert hx.heat_transfer_w == pytest.approx(q_cold, rel=1e-12)
    assert hx.t_hot_out_c > 20.0
    assert hx.t_cold_out_c < 45.0


@pytest.mark.parametrize(
    "kwargs",
    [
        {"temperature_c": 150.0, "pressure_mpa": 0.1},
        {"flow_lpm": 0.0},
        {"diameter_m": -0.05},
        {"length_m": 0.0},
        {"roughness_m": -1e-6},
        {"pump_efficiency": 1.2},
        {"temperature_c": float("nan")},
    ],
)
def test_pipe_hydraulics_rejects_invalid_inputs(kwargs: dict[str, float]) -> None:
    from thermal_hydraulics import evaluate_pipe_hydraulics

    base: dict[str, float] = {
        "temperature_c": 30.0,
        "pressure_mpa": 0.3,
        "flow_lpm": 600.0,
        "diameter_m": 0.08,
        "length_m": 25.0,
        "roughness_m": 1.5e-5,
        "pump_efficiency": 0.75,
    }
    base.update(kwargs)
    with pytest.raises(ValueError):
        evaluate_pipe_hydraulics(**base)
