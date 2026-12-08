"""Published verification values and physical/software boundary tests."""

import json

import pytest


# IAPWS R7-97(2012), Tables 5 and 35: independent reference values.
@pytest.mark.parametrize('t,p,v,h,cp,s', [
    (300, 3, .00100215168, 115331.273, 4173.01218, 392.294792),
    (300, 80, .000971180894, 184142.828, 4010.08987, 368.563852),
    (500, 3, .00120241800, 975542.239, 4655.80682, 2580.41912),
])
def test_region1_reference(t, p, v, h, cp, s):
    from water_if97 import liquid_water
    state = liquid_water(t, p)
    assert state.density_kg_m3 == pytest.approx(1/v, rel=1e-8)
    assert state.enthalpy_j_kg == pytest.approx(h, rel=1e-8)
    assert state.cp_j_kg_k == pytest.approx(cp, rel=1e-8)
    assert state.entropy_j_kg_k == pytest.approx(s, rel=1e-8)

@pytest.mark.parametrize('t,p', [(300,.00353658941),(500,2.63889776),(600,12.3443146)])
def test_saturation_reference(t,p):
    from water_if97 import saturation_pressure_mpa
    assert saturation_pressure_mpa(t) == pytest.approx(p,rel=1e-8)

@pytest.mark.parametrize('t,p', [(300,0.001),(500,1),(270,1),(624,20),(300,101),(float('nan'),1),(300,float('inf')),(True,1)])
def test_invalid_liquid_state_rejected(t,p):
    from water_if97 import liquid_water
    with pytest.raises(ValueError):
        liquid_water(t,p)

@pytest.mark.parametrize('t', [270,650,float('nan'),True])
def test_invalid_saturation_state_rejected(t):
    from water_if97 import saturation_pressure_mpa
    with pytest.raises(ValueError):
        saturation_pressure_mpa(t)


def test_cooling_balance_and_inverse():
    from water_if97 import evaluate_water
    result=evaluate_water(25,15,1,40,1000,0.2)
    assert result['required_flow_lpm'] == pytest.approx(960, rel=.025)
    assert result['modeled_heat_removal_mw'] == pytest.approx(1.04, rel=.025)
    assert result['predicted_outlet_c'] == pytest.approx(39.4, abs=.3)
    assert abs(result['prediction_energy_residual_w']) < .01
    assert result['ok'] is True
    assert result['hardware_actuation'] is False
    assert len(result['digest'])==64
    assert result==evaluate_water(25,15,1,40,1000,0.2)


def test_underflow_reports_capacity_shortfall():
    from water_if97 import evaluate_water
    result=evaluate_water(25,15,1,40,400,0.2)
    assert result['ok'] is False
    assert 'MODELED_HEAT_REMOVAL_SHORTFALL' in result['reasons']
    assert result['predicted_outlet_c'] is None
    assert result['prediction_status']=='ABOVE_SCENARIO_LIMIT'


def test_zero_flow_and_negative_temperature_rise():
    from water_if97 import evaluate_water
    result=evaluate_water(25,15,1,20,0,0.2)
    assert result['ok'] is False
    assert result['prediction_status']=='NO_FLOW'
    assert 'OUTLET_BELOW_INLET' in result['reasons']
    r=evaluate_water(25,15,1,20,1000,.2)
    assert r['modeled_heat_removal_mw']<0


@pytest.mark.parametrize('inlet,rise,load,measured,flow,p,tol', [
    (25,0,1,40,1000,.2,5),(25,15,0,40,1000,.2,5),
    (25,15,1,40,-1,.2,5),(25,15,1,40,float('nan'),.2,5),
    (25,15,1,40,1000,.2,-1),(90,15,1,105,1000,.1,5),
    (25,15,1,100,1000,.1,5),(25,15,True,40,1000,.2,5),
])
def test_bad_scenarios_rejected(inlet,rise,load,measured,flow,p,tol):
    from water_if97 import evaluate_water
    with pytest.raises(ValueError):
        evaluate_water(inlet,rise,load,measured,flow,p,tol)


def test_flow_is_optional():
    from water_if97 import evaluate_water
    r=evaluate_water(25,15,1,40,None,.2)
    assert r['predicted_outlet_c'] is None
    assert r['prediction_status']=='NO_FLOW_MEASUREMENT'
    assert r['modeled_heat_removal_mw'] is None


def test_cli_if97_mode(capsys):
    from cooling_alpha_cli import main
    assert main(['--water-if97','--pressure-mpa','0.2','--design-mw','1',
                 '--inlet-c','25','--max-delta-t','15','--measured-outlet-c','40','--observed-flow-lpm','1000','--compact']) == 0
    result = json.loads(capsys.readouterr().out)
    assert result['required_flow_lpm'] == pytest.approx(959.8645984, rel=1e-8)
    assert result['predicted_outlet_c'] == pytest.approx(39.39781175, abs=1e-7)
    assert abs(result['prediction_energy_residual_w']) < .01
    assert result['hardware_actuation'] is False


def test_cli_does_not_silently_ignore_pressure():
    from cooling_alpha_cli import main
    with pytest.raises(SystemExit) as exc:
        main(['--pressure-mpa','0.2'])
    assert exc.value.code==2


def test_near_zero_flow_cannot_enter_root_solver():
    from water_if97 import evaluate_water
    result = evaluate_water(25, 15, 1, 40, 1e-200, .2)
    assert result['prediction_status'] == 'ABOVE_SCENARIO_LIMIT'
    assert result['predicted_outlet_c'] is None
    assert result['ok'] is False


def test_saturation_boundary_is_rejected():
    from water_if97 import liquid_water, saturation_pressure_mpa
    with pytest.raises(ValueError, match='not_single_phase_liquid'):
        liquid_water(373.15, saturation_pressure_mpa(373.15))


def test_thermal_only_invalid_phase_is_rejected():
    from water_if97 import evaluate_water
    with pytest.raises(ValueError, match='not_single_phase_liquid'):
        evaluate_water(25, 15, 1, 110, None, .1)


def test_cli_invalid_phase_is_an_input_error(capsys):
    from cooling_alpha_cli import main
    with pytest.raises(SystemExit) as exc:
        main(['--water-if97', '--pressure-mpa', '0.1', '--measured-outlet-c', '110'])
    assert exc.value.code == 2
    assert 'not_single_phase_liquid' in capsys.readouterr().err


def test_cp_matches_independent_enthalpy_derivative():
    from water_if97 import liquid_water
    state = liquid_water(320, 0.5)
    h_low = liquid_water(319.99, 0.5).enthalpy_j_kg
    h_high = liquid_water(320.01, 0.5).enthalpy_j_kg
    assert (h_high - h_low) / .02 == pytest.approx(state.cp_j_kg_k, rel=1e-8)


def test_if97_cli_no_flow_does_not_invent_measurement(capsys):
    from cooling_alpha_cli import main
    assert main(['--water-if97', '--pressure-mpa', '0.2', '--design-mw', '1']) == 0
    result = json.loads(capsys.readouterr().out)
    assert result['observed_flow_lpm'] is None
    assert result['predicted_outlet_c'] is None
    assert result['prediction_status'] == 'NO_FLOW_MEASUREMENT'


def test_no_flow_api_default():
    from water_if97 import evaluate_water
    assert evaluate_water(25, 15, 1, 40, pressure_mpa=.2)['observed_flow_lpm'] is None


def test_existing_scenario_limit_is_preserved():
    from water_if97 import evaluate_water
    result = evaluate_water(65, 15, 1, 84, 1200, .2)
    assert result['outlet_limit_c'] == 83
    assert not result['ok']
    assert 'OUTLET_LIMIT_EXCEEDED' in result['reasons']


def test_design_outside_existing_scenario_limit_rejected():
    from water_if97 import evaluate_water
    with pytest.raises(ValueError, match='design_outlet_exceeds_scenario_cap'):
        evaluate_water(75, 15, 1, 82, None, .2)


def test_if97_formulation_lower_temperature_boundary():
    from water_if97 import liquid_water
    assert liquid_water(273.15, .2).density_kg_m3 == pytest.approx(1000, rel=.001)


def test_enthalpy_balance_distinguishes_constant_cp():
    from water_if97 import evaluate_water, liquid_water
    p, inlet, rise = 3, 10, 65
    a = liquid_water(inlet+273.15,p)
    b = liquid_water(inlet+rise+273.15,p)
    expected_flow = 1e6/(b.enthalpy_j_kg-a.enthalpy_j_kg)/a.density_kg_m3*60000
    result = evaluate_water(inlet,rise,1,inlet+rise,expected_flow,p)
    assert result['required_flow_lpm'] == pytest.approx(expected_flow, rel=1e-12)
    assert result['modeled_heat_removal_mw'] == pytest.approx(1, rel=1e-12)
    assert result['predicted_outlet_c'] == pytest.approx(75, abs=1e-7)


def test_api_pressure_is_required():
    from water_if97 import evaluate_water
    with pytest.raises(ValueError, match='pressure_mpa_required'):
        evaluate_water(25, 15, 1, 40)


def test_legacy_cli_preserves_demo_flow(capsys):
    from cooling_alpha_cli import main
    assert main(['--compact']) == 0
    assert json.loads(capsys.readouterr().out)['observed_flow_lpm'] == 60000
