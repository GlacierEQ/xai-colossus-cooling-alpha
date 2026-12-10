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


def test_saturation_temperature_and_cavitation_margin_match_nist() -> None:
    from thermal_hydraulics import evaluate_cavitation_margin, saturation_temperature_k

    assert saturation_temperature_k(0.101325) == pytest.approx(373.124, abs=0.05)
    assert saturation_temperature_k(1.0) == pytest.approx(453.035, abs=0.05)

    cav = evaluate_cavitation_margin(temperature_c=40.0, pressure_mpa=0.25)
    assert cav.is_subcooled is True
    assert cav.subcooling_k > 80.0
    assert cav.npsh_available_m > 20.0

    cav_boil = evaluate_cavitation_margin(temperature_c=110.0, pressure_mpa=0.101325)
    assert cav_boil.is_subcooled is False
    assert cav_boil.npsh_available_m == 0.0


def test_shah_london_and_fin_efficiency_limits() -> None:
    from thermal_hydraulics import (
        rectangular_fin_efficiency,
        shah_london_rectangular_laminar,
    )

    po_pp, nu_pp = shah_london_rectangular_laminar(0.0)
    assert po_pp == pytest.approx(96.0, rel=1e-9)
    assert nu_pp == pytest.approx(8.235, rel=1e-9)

    po_sq, nu_sq = shah_london_rectangular_laminar(1.0)
    assert po_sq == pytest.approx(56.91, rel=1e-2)
    assert nu_sq == pytest.approx(3.608, rel=1e-2)

    assert rectangular_fin_efficiency(0.0, 401.0, 2.5e-4, 1.5e-3) == pytest.approx(1.0, rel=1e-12)
    eta = rectangular_fin_efficiency(20_000.0, 401.0, 2.5e-4, 1.5e-3)
    assert 0.5 < eta < 1.0


def test_microchannel_cold_plate_realistic_gpu_load() -> None:
    from thermal_hydraulics import evaluate_microchannel_cold_plate

    cp = evaluate_microchannel_cold_plate(
        heat_load_w=700.0,
        inlet_c=30.0,
        pressure_mpa=0.25,
        flow_lpm=2.0,
    )
    assert cp.channel_count == 100
    assert cp.coolant_outlet_c > 30.0
    assert cp.base_temperature_c > cp.coolant_outlet_c
    assert cp.base_temperature_c < 70.0
    assert cp.r_total_k_w == pytest.approx(
        cp.r_conduction_k_w + cp.r_convection_k_w + 0.5 * cp.r_caloric_k_w, rel=1e-12
    )
    assert cp.pressure_drop_pa > 0.0
    assert cp.outlet_subcooling_k > 80.0
    assert cp.outlet_npsh_m > 15.0

    with pytest.raises(ValueError, match="cold_plate_parameters"):
        evaluate_microchannel_cold_plate(0.0, 30.0, 0.25, 2.0)


def test_counterflow_small_conductance_preserves_positive_heat_transfer() -> None:
    from thermal_hydraulics import evaluate_counterflow_hx

    result = evaluate_counterflow_hx(45.0, 20.0, 40_000.0, 50_000.0, 1e-14)
    assert result.heat_transfer_w == pytest.approx(2.5e-13, rel=1e-12, abs=0.0)


@pytest.mark.parametrize("cold_capacity", [40_000.0, 40_000.000001, 50_000.0])
def test_counterflow_sizes_conductance_for_requested_duty(cold_capacity: float) -> None:
    from thermal_hydraulics import evaluate_counterflow_hx, size_counterflow_hx

    ua = size_counterflow_hx(45.0, 20.0, 40_000.0, cold_capacity, 750_000.0)
    result = evaluate_counterflow_hx(45.0, 20.0, 40_000.0, cold_capacity, ua)
    assert result.heat_transfer_w == pytest.approx(750_000.0, rel=1e-12)
    if cold_capacity == 40_000.0:
        assert ua == pytest.approx(120_000.0)


@pytest.mark.parametrize("duty", [-1.0, 1_000_000.0, 1_000_001.0, float("nan")])
def test_counterflow_rejects_unattainable_duty(duty: float) -> None:
    from thermal_hydraulics import size_counterflow_hx

    with pytest.raises(ValueError):
        size_counterflow_hx(45.0, 20.0, 40_000.0, 50_000.0, duty)


def test_counterflow_sizing_cli_reports_required_ua(
    capsys: pytest.CaptureFixture[str],
) -> None:
    import json

    from cooling_alpha_cli import main

    assert main([
        "size-counterflow", "--hot-in-c", "45", "--cold-in-c", "20",
        "--hot-capacity-w-k", "40000", "--cold-capacity-w-k", "40000",
        "--duty-w", "750000", "--compact",
    ]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["required_ua_w_k"] == pytest.approx(120_000.0)
    assert result["heat_transfer_w"] == pytest.approx(750_000.0)
    assert result["t_hot_out_c"] == pytest.approx(26.25)
    assert result["t_cold_out_c"] == pytest.approx(38.75)
    assert result["hardware_actuation"] is False


def test_counterflow_sizing_cli_rejects_infinite_conductance_duty(
    capsys: pytest.CaptureFixture[str],
) -> None:
    from cooling_alpha_cli import main

    with pytest.raises(SystemExit) as exc:
        main([
            "size-counterflow", "--hot-in-c", "45", "--cold-in-c", "20",
            "--hot-capacity-w-k", "40000", "--cold-capacity-w-k", "40000",
            "--duty-w", "1000000",
        ])
    assert exc.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "heat_transfer_w_must_be_between_zero_and_maximum" in captured.err


@pytest.mark.parametrize(
    ("c_hot", "c_cold", "duty"),
    [(40_000.0, 40_000.0, 750_000.0), (40_000.0, 50_000.0, 999_000.0),
     (60_000.0, 40_000.0, 100_000.0)],
)
def test_counterflow_sizing_matches_log_mean_temperature_difference(
    c_hot: float, c_cold: float, duty: float,
) -> None:
    from thermal_hydraulics import size_counterflow_hx

    # Independent sizing from the terminal temperature differences.
    hot_in, cold_in = 45.0, 20.0
    delta_hot = hot_in - (cold_in + duty / c_cold)
    delta_cold = (hot_in - duty / c_hot) - cold_in
    if delta_hot == delta_cold:
        lmtd = delta_hot
    else:
        lmtd = (delta_hot - delta_cold) / math.log(delta_hot / delta_cold)
    assert size_counterflow_hx(hot_in, cold_in, c_hot, c_cold, duty) == pytest.approx(
        duty / lmtd, rel=1e-12
    )
