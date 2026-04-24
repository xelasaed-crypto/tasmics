# TASMICSM-T: Tungsten Anode Spectral Model for Mammography and Tomosynthesis

A web-based application for generating clinically relevant breast imaging x-ray spectra using the TASMICSM-T model.

## Overview

This project implements the **Tungsten Anode Spectral Model using Interpolating Cubic Splines: Mammography and Tomosynthesis (TASMICSM-T)**. It generates tungsten anode x-ray spectra with 0.5 keV energy resolution from 20 kV to 49 kV, based on cubic spline interpolation of MCNP6-simulated spectra.

The application provides an interactive Gradio interface for calculating x-ray spectra with customizable filtration and outputs key metrics including air kerma, half-value layer (HVL), and effective energy.

## Features

- **Interactive Web Interface**: User-friendly Gradio-based GUI for spectrum generation
- **Customizable Filtration**: Support for 9 different filter materials (Al, Cu, Mo, Rh, Ag, Ti, Sn, Polycarbonate, Soft Tissue)
- **Real-time Calculation**: Instant spectrum updates when parameters change
- **Comprehensive Output Metrics**:
  - Total fluence (photons/mm²)
  - Air kerma (mGy)
  - Half-value layer (HVL in mm Al)
  - Average energy (keV)
  - Effective energy (keV)
- **Spectrum Visualization**: Interactive Plotly plots with downloadable data
- **Physical Accuracy**: Based on peer-reviewed research and NIST XCOM database

## Technical Specifications

- **Target Composition**: Tungsten (100% by weight)
- **Effective Anode Angle**: 22.4 degrees
- **Inherent Filtration**: 0.77 mm Be equivalent
- **Source-to-Detector Distance**: 66.8 mm
- **Focal Spot**: 0.3 mm (IEC 60336)
- **Energy Range**: 20-49 kV in 1 kV steps
- **Energy Resolution**: 0.5 keV bins

## Installation

### Prerequisites

- Python 3.8 or higher
- pip package manager

### Install Dependencies

```bash
pip install gradio pandas numpy plotly scipy
```

## Usage

### Running the Application

Start the Gradio web interface:

```bash
python app.py
```

The application will launch at `http://localhost:7860` by default.

### Using the Engine Directly

You can also use the TASMICSM engine programmatically:

```python
from tasmics_engine import TASMICSMEngine

# Initialize the engine
engine = TASMICSMEngine("tasmicsm_data")

# Run a calculation
result = engine.run(
    kV=30,
    inherent={"Rh": 0.05, "Polycarbonate": 4.0},
    added={},
    target_kerma=1.0
)

# Access results
print(f"Air Kerma: {result['air_kerma']:.6f} mGy")
print(f"HVL: {result['hvl_mm_Al']:.4f} mm Al")
print(f"Average Energy: {result['avg_energy_keV']:.2f} keV")
print(f"Effective Energy: {result['eff_energy_keV']:.2f} keV")
```

### Input Parameters

| Parameter | Description | Range/Options |
|-----------|-------------|---------------|
| Tube Potential (kV) | X-ray tube voltage | 20-49 kV (1 kV steps) |
| Target Air Kerma | Desired air kerma value | 0.001-100 mGy |
| Inherent Filtration | Base filtration thickness | 0-10 mm per material |
| Added Filtration | Additional filtration | 0-10 mm per material |

### Supported Filter Materials

- **Al** - Aluminum
- **Cu** - Copper
- **Mo** - Molybdenum
- **Rh** - Rhodium
- **Ag** - Silver
- **Ti** - Titanium
- **Sn** - Tin
- **Polycarbonate** - Polycarbonate plastic
- **Soft_Tissue** - 17% Glandular tissue equivalent

## Project Structure

```
/workspace
├── app.py                  # Gradio web application
├── tasmics_engine.py       # Core spectral calculation engine
├── tasmicsm_data/          # Data directory
│   ├── raw_spectra.csv     # Unfiltered TASMICSM-T spectra
│   ├── attenuation_mu.csv  # Linear attenuation coefficients
│   ├── air_kerma.csv       # Air kerma conversion factors
│   ├── densities.json      # Material densities
│   └── constants.json      # Physical constants
├── convert_tasmicsm.py     # Data conversion scripts
├── introduction.md         # Original documentation
└── README.md              # This file
```

## Data Sources

All physical data is sourced from:

1. **TASMICSM-T Spectra**: Hernandez et al., Medical Physics
2. **Attenuation Coefficients**: NIST XCOM Photon Cross Section Database
3. **Air Kerma Factors**: NIST mass-energy absorption coefficients

## Example Calculations

### Default Mammography Setup (30 kV)
- Tube Potential: 30 kV
- Inherent: 0.05 mm Rh + 4.0 mm Polycarbonate
- Added: None
- Target Air Kerma: 1.0 mGy

### Mo Target Simulation (28 kV)
- Tube Potential: 28 kV
- Inherent: 0.025 mm Mo
- Added: None

### Aluminum Filtration (35 kV)
- Tube Potential: 35 kV
- Inherent: 0.5 mm Al
- Added: None

## Output Parameters

| Parameter | Description |
|-----------|-------------|
| Total Fluence | Total photon fluence after inherent filtration (photons/mm²) |
| Air Kerma | Calculated air kerma after all filtration (mGy) |
| HVL (mm Al) | Half-value layer in aluminum |
| Average Energy | Energy-weighted average of photon spectrum (keV) |
| Effective Energy | Monoenergetic energy with identical penetrability (keV) |

## References

1. Hernandez, A.M., et al. "Generation and analysis of clinically relevant breast imaging x-ray spectra using interpolating cubic splines." *Medical Physics* (2017).

2. Hubbell, J.H., Seltzer, S.M. "Tables of X-ray Mass Attenuation Coefficients and Mass Energy-Absorption Coefficients from 1 keV to 20 MeV for Elements Z=1 to 92 and 48 Additional Substances of Dosimetric Interest." NIST (1995). Available: http://www.nist.gov/pml/data/xcom/

## License

This software is provided as-is for research and educational purposes. Please cite the original TASMICSM-T publication when using this tool in academic work.

## Version

**Beta Version** - Initial release for testing and evaluation.

## Contributing

Contributions are welcome! Please feel free to submit issues and pull requests.

## Support

For questions or issues related to the TASMICSM-T model, please refer to the original publication in Medical Physics.
