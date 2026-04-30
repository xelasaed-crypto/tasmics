#!/usr/bin/env python3
"""
TASMICSM-T CLI Tool

A command-line interface for the TASMICSM-T spectral model.
Usage:
    python tasmics_cli.py config.yaml
    python tasmics_cli.py config.yaml --output spectrum.csv
    python tasmics_cli.py config.yaml --output spectrum.csv --verbose
"""

import argparse
import yaml
import sys
import os
from pathlib import Path

from tasmics_engine import TASMICSMEngine


def load_config(config_path):
    """Load configuration from YAML file."""
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    return config


def validate_config(config):
    """Validate required configuration fields."""
    required_fields = ['kV', 'target_kerma']
    for field in required_fields:
        if field not in config:
            raise ValueError(f"Missing required field: {field}")
    
    # Validate kV range
    kV = config['kV']
    if not (20 <= kV <= 49):
        raise ValueError(f"kV must be between 20 and 49, got {kV}")
    
    # Validate target_kerma
    target_kerma = config['target_kerma']
    if target_kerma <= 0:
        raise ValueError(f"target_kerma must be positive, got {target_kerma}")
    
    return True


def parse_filters(config):
    """Parse filter configurations from config."""
    inherent = {}
    added = {}
    
    # Parse inherent filtration
    if 'inherent' in config and config['inherent']:
        for material, thickness in config['inherent'].items():
            if thickness > 0:
                inherent[material] = thickness
    
    # Parse added filtration
    if 'added' in config and config['added']:
        for material, thickness in config['added'].items():
            if thickness > 0:
                added[material] = thickness
    
    return inherent, added


def generate_csv_data(engine, kV, inherent, added, target_kerma):
    """
    Generate CSV data matching the Gradio app's download functionality.
    Filters spectrum starting from 8.0 keV threshold with 0.5 keV sampling.
    Returns normalized fluence (after inherent, before added filtration).
    """
    import numpy as np
    import pandas as pd
    
    # Run engine calculation
    result = engine.run(kV=kV, inherent=inherent, added=added, target_kerma=target_kerma)
    
    energies = result["energy_keV"]
    
    # Get normalized fluence (after inherent, before added) - matches Excel's "Normalized Fluence"
    base = engine.get_spectrum(kV)
    base_inherent = engine.apply_filtration(base, inherent)
    kerma_inherent = engine.compute_air_kerma(base_inherent)
    scale = target_kerma / kerma_inherent if kerma_inherent > 0 else 0
    normalized_fluence = base_inherent * scale
    
    # Find index where energy >= 8.0 keV (captures 8.25 keV as first bin)
    start_indices = np.where(energies >= 8.0)[0]
    if len(start_indices) == 0:
        start_idx = 0
    else:
        start_idx = start_indices[0]
    
    # Find where fluence becomes zero after the start
    fluence_from_start = normalized_fluence[start_idx:]
    nonzero_mask = fluence_from_start > 0
    
    if nonzero_mask.any():
        # Find the last index where fluence is non-zero
        reversed_mask = nonzero_mask[::-1]
        last_nonzero_idx_reverse = np.argmax(reversed_mask)
        last_nonzero_idx = len(fluence_from_start) - 1 - last_nonzero_idx_reverse
        end_idx = start_idx + last_nonzero_idx + 1
    else:
        end_idx = start_idx + 1
    
    # Slice the data - maintains 0.5 keV sampling
    filtered_energies = energies[start_idx:end_idx]
    filtered_fluence = normalized_fluence[start_idx:end_idx]
    
    # Create DataFrame with exact mid-bin energies
    df = pd.DataFrame({
        "Mid-Bin Energy (keV)": filtered_energies,
        "Normalized Fluence (photons/mm2)": filtered_fluence
    })
    
    return df


def main():
    parser = argparse.ArgumentParser(
        description='TASMICSM-T: Tungsten Anode Spectral Model CLI',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Example usage:
    python tasmics_cli.py config.yaml
    python tasmics_cli.py config.yaml --output spectrum.csv
    python tasmics_cli.py config.yaml --output spectrum.csv --verbose

Config file format (YAML):
    kV: 30
    target_kerma: 1.0
    inherent:
        Rh: 0.05
        Polycarbonate: 4.0
    added:
        Al: 0.5
        Cu: 0.1
        """
    )
    
    parser.add_argument('config', type=str, help='Path to YAML configuration file')
    parser.add_argument('--output', '-o', type=str, default=None,
                        help='Output CSV file path for spectrum data')
    parser.add_argument('--data-dir', '-d', type=str, default='tasmicsm_data',
                        help='Directory containing TASMICSM data files (default: tasmicsm_data)')
    parser.add_argument('--verbose', '-v', action='store_true',
                        help='Enable verbose output')
    
    args = parser.parse_args()
    
    # Load and validate configuration
    try:
        config = load_config(args.config)
        validate_config(config)
    except FileNotFoundError:
        print(f"Error: Configuration file '{args.config}' not found.", file=sys.stderr)
        sys.exit(1)
    except yaml.YAMLError as e:
        print(f"Error: Invalid YAML in configuration file: {e}", file=sys.stderr)
        sys.exit(1)
    except ValueError as e:
        print(f"Error: Configuration validation failed: {e}", file=sys.stderr)
        sys.exit(1)
    
    # Extract parameters
    kV = config['kV']
    target_kerma = config['target_kerma']
    inherent, added = parse_filters(config)
    
    # Initialize engine
    if args.verbose:
        print(f"🚀 Initializing TASMICSM-T Engine...")
        print(f"   Data directory: {args.data_dir}")
    
    try:
        engine = TASMICSMEngine(args.data_dir)
    except Exception as e:
        print(f"Error: Failed to initialize engine: {e}", file=sys.stderr)
        sys.exit(1)
    
    # Run calculation
    if args.verbose:
        print(f"\n⚙️  Running calculation...")
        print(f"   kV: {kV}")
        print(f"   Target Air Kerma: {target_kerma} mGy")
        if inherent:
            print(f"   Inherent filtration: {inherent}")
        if added:
            print(f"   Added filtration: {added}")
    
    result = engine.run(kV=kV, inherent=inherent, added=added, target_kerma=target_kerma)
    
    # Display results
    print("\n" + "="*60)
    print("📊 TASMICSM-T Results")
    print("="*60)
    print(f"   Tube Potential:      {kV} kV")
    print(f"   Target Air Kerma:    {target_kerma} mGy")
    print("-"*60)
    print(f"   Total Fluence:       {result['total_fluence']:.3e} ph/mm²")
    print(f"   Air Kerma:           {result['air_kerma']:.6f} mGy")
    print(f"   HVL (Al):            {result['hvl_mm_Al']:.4f} mm")
    print(f"   Average Energy:      {result['avg_energy_keV']:.2f} keV")
    print(f"   Effective Energy:    {result['eff_energy_keV']:.2f} keV")
    print("="*60)
    
    # Handle CSV output
    if args.output:
        try:
            df = generate_csv_data(engine, kV, inherent, added, target_kerma)
            df.to_csv(args.output, index=False)
            print(f"\n✅ Spectrum data saved to: {args.output}")
            print(f"   Rows: {len(df)} (Energy range: {df['Mid-Bin Energy (keV)'].min():.2f} - {df['Mid-Bin Energy (keV)'].max():.2f} keV)")
        except Exception as e:
            print(f"Error: Failed to write CSV file: {e}", file=sys.stderr)
            sys.exit(1)
    
    if args.verbose:
        print("\n✅ Calculation completed successfully.")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
