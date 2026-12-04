# Third-Party Notices

This repository includes original implementations and adaptations of published
scientific reference formulations and permissive open-source code:

1. **IAPWS-2008 Water Viscosity (`mu_IAPWS`) & IAPWS-2011 Water Thermal Conductivity (`k_IAPWS`) — `CalebBell/chemicals` (MIT License)**
   - Upstream: https://github.com/CalebBell/chemicals (`chemicals/viscosity.py`, `chemicals/thermal_conductivity.py`)
   - References:
     - Huber, M. L., et al. (2009), *New International Formulation for the Viscosity of H2O*, J. Phys. Chem. Ref. Data 38(2), 101–125.
     - Huber, M. L., et al. (2012), *New International Formulation for the Thermal Conductivity of H2O*, J. Phys. Chem. Ref. Data 41(3), 033102.
   - Used in: `src/thermal_hydraulics.py` (`water_dynamic_viscosity_pa_s`, `water_thermal_conductivity_w_m_k`)
   - License:
     ```
     Copyright (C) 2016-2026 Caleb Bell <Caleb.Andrew.Bell@gmail.com>

     Permission is hereby granted, free of charge, to any person obtaining a copy
     of this software and associated documentation files (the "Software"), to deal
     in the Software without restriction, including without limitation the rights
     to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
     copies of the Software, and to permit persons to whom the Software is
     furnished to do so, subject to the following conditions:

     The above copyright notice and this permission notice shall be included in all
     copies or substantial portions of the Software.

     THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
     IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
     FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
     AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
     LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
     OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
     SOFTWARE.
     ```

2. **IAPWS-IF97 Region 1 & Region 4 Coefficients — IAPWS R7-97(2012)**
   - Reference: International Association for the Properties of Water and Steam (IAPWS), *Revised Release on the IAPWS Industrial Formulation 1997 for the Thermodynamic Properties of Water and Steam*, https://iapws.org/technical-guidance/release/IF97-Rev
   - Used in: `src/water_if97.py`, `src/thermal_hydraulics.py` (`saturation_temperature_k`, `evaluate_cavitation_margin`)

3. **Shah-London (1978) Rectangular Duct Correlations & Straight Fin Efficiency**
   - References:
     - Shah, R. K., & London, A. L. (1978), *Laminar Flow Forced Convection in Ducts*, Academic Press.
     - Incropera, F. P., & DeWitt, D. P., *Fundamentals of Heat and Mass Transfer*; cross-checked against `CalebBell/ht` (MIT License, https://github.com/CalebBell/ht).
   - Used in: `src/thermal_hydraulics.py` (`shah_london_rectangular_laminar`, `rectangular_fin_efficiency`, `evaluate_microchannel_cold_plate`)
