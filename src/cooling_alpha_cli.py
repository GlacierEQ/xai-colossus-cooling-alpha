"""Installed CLI for Cooling Alpha's bounded requirement evaluator."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from thermal_hydraulics import evaluate_counterflow_hx, size_counterflow_hx
from thermal_spec import EVIDENCE_STATE, Envelope, within_spec


def _size_counterflow(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="cooling-alpha-evaluate size-counterflow",
        description="Size steady-state counterflow conductance for a specified heat duty",
    )
    parser.add_argument("--hot-in-c", type=float, required=True)
    parser.add_argument("--cold-in-c", type=float, required=True)
    parser.add_argument("--hot-capacity-w-k", type=float, required=True)
    parser.add_argument("--cold-capacity-w-k", type=float, required=True)
    parser.add_argument("--duty-w", type=float, required=True)
    parser.add_argument("--compact", action="store_true")
    args = parser.parse_args(argv)
    inputs = (args.hot_in_c, args.cold_in_c, args.hot_capacity_w_k, args.cold_capacity_w_k)
    try:
        ua = size_counterflow_hx(*inputs, args.duty_w)
        evaluation = evaluate_counterflow_hx(*inputs, ua)
    except ValueError as exc:
        parser.error(str(exc))
    result = {
        "schema": "glaciereq.cooling-alpha.counterflow-sizing.v1",
        "evidence_state": EVIDENCE_STATE,
        "hardware_actuation": False,
        "required_ua_w_k": ua,
        "requested_heat_transfer_w": args.duty_w,
        **asdict(evaluation),
    }
    print(json.dumps(result, sort_keys=True, indent=None if args.compact else 2, allow_nan=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "size-counterflow":
        return _size_counterflow(argv[1:])
    parser = argparse.ArgumentParser(
        description="Evaluate a local steady-state cooling requirement",
        epilog="Run %(prog)s size-counterflow --help to size a heat exchanger.",
    )
    parser.add_argument("--inlet-c", type=float, default=25.0)
    parser.add_argument("--max-delta-t", type=float, default=15.0)
    parser.add_argument("--design-mw", type=float, default=50.0)
    parser.add_argument("--measured-outlet-c", type=float, default=38.0)
    parser.add_argument("--observed-flow-lpm", type=float, help="Inlet flow in L/min; legacy demo defaults to 60000")
    parser.add_argument("--water-if97", action="store_true", help="Use pure-liquid water IAPWS-IF97 properties")
    parser.add_argument("--pressure-mpa", type=float, help="Absolute pressure in MPa (required for --water-if97)")
    parser.add_argument("--compact", action="store_true")
    args = parser.parse_args(argv)
    if args.water_if97:
        if args.pressure_mpa is None:
            parser.error("--water-if97 requires --pressure-mpa")
        from water_if97 import evaluate_water

        try:
            result = evaluate_water(args.inlet_c, args.max_delta_t, args.design_mw,
                                    args.measured_outlet_c, args.observed_flow_lpm,
                                    args.pressure_mpa)
        except (ValueError, ImportError) as exc:
            parser.error(str(exc) if isinstance(exc, ValueError) else
                         "Install the physics extra: pip install '.[physics]'")
    else:
        if args.pressure_mpa is not None:
            parser.error("--pressure-mpa requires --water-if97")
        result = within_spec(
            Envelope(args.inlet_c, args.max_delta_t, args.design_mw),
            args.measured_outlet_c,
            60_000.0 if args.observed_flow_lpm is None else args.observed_flow_lpm,
        )
    print(json.dumps(result, sort_keys=True, indent=None if args.compact else 2))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
