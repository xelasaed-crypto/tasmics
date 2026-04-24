import pandas as pd
import json
import os
import numpy as np

def extract_tasmicsm_data(input_file, output_dir="tasmicsm_data"):
    os.makedirs(output_dir, exist_ok=True)
    print(f"📂 Creating output directory: {output_dir}/")
    
    try:
        xls = pd.ExcelFile(input_file, engine='openpyxl')
    except Exception as e:
        print(f"❌ Error opening file: {e}")
        return

    # Helper to find where numeric data starts
    def find_data_start(sheet_name):
        df_preview = pd.read_excel(xls, sheet_name=sheet_name, header=None)
        for i, row in df_preview.iterrows():
            try:
                val = float(row[0])
                if 1.0 <= val <= 100.0:  # Energy range
                    return i
            except (ValueError, TypeError):
                continue
        return 0

    # 1. RAW Spectra -> CSV
    if 'RAW' in xls.sheet_names:
        skip = find_data_start('RAW')
        df_raw = pd.read_excel(xls, sheet_name='RAW', header=0, skiprows=skip)
        df_raw.rename(columns={df_raw.columns[0]: 'Energy_keV'}, inplace=True)
        df_raw.to_csv(os.path.join(output_dir, "raw_spectra.csv"), index=False)
        print("✅ Saved raw_spectra.csv")

    # 2. MU (Attenuation) -> CSV
    if 'MU' in xls.sheet_names:
        skip = find_data_start('MU')
        # Skip header + density row, keep only numeric mu data
        df_mu = pd.read_excel(xls, sheet_name='MU', header=0, skiprows=skip+1)
        df_mu.rename(columns={df_mu.columns[0]: 'Energy_keV'}, inplace=True)
        df_mu.to_csv(os.path.join(output_dir, "attenuation_mu.csv"), index=False)
        
        # Save density metadata separately
        density_row = pd.read_excel(xls, sheet_name='MU', header=None, skiprows=skip, nrows=1)
        densities = {col: float(val) for col, val in zip(df_mu.columns[1:], density_row.iloc[0][1:]) if not pd.isna(val)}
        print("✅ Saved attenuation_mu.csv")

    # 3. AIR KERMA -> CSV
    if 'AIR KERMA' in xls.sheet_names:
        skip = find_data_start('AIR KERMA')
        df_kerma = pd.read_excel(xls, sheet_name='AIR KERMA', header=0, skiprows=skip)
        df_kerma.rename(columns={
            df_kerma.columns[0]: 'Energy_MeV',
            df_kerma.columns[1]: 'mu_en_rho_air_cm2_g',
            df_kerma.columns[2]: 'Kerma_per_Fluence_mGy_per_ph_mm2'
        }, inplace=True)
        df_kerma.to_csv(os.path.join(output_dir, "air_kerma.csv"), index=False)
        print("✅ Saved air_kerma.csv")

    # 4. HVL & E_eff -> JSON (Small config/coefficients)
    constants = {}
    
    # Densities (from MU sheet row 2)
    if 'MU' in xls.sheet_names:
        constants['densities_g_mm3'] = densities

    # HVL Polynomial Coefficients
    if ' HVL (mm Al)' in xls.sheet_names:
        skip = find_data_start(' HVL (mm Al)')
        df_hvl = pd.read_excel(xls, sheet_name=' HVL (mm Al)', header=None, skiprows=skip)
        # Extract the polynomial coefficients (usually found in specific cells)
        # Based on KB: a, b, c for Range 1 & 2
        constants['hvl_poly'] = {
            "range_1": {"a": float(df_hvl.iloc[0, 1]), "b": float(df_hvl.iloc[1, 1]), "c": float(df_hvl.iloc[2, 1])},
            "range_2": {"a": float(df_hvl.iloc[0, 5]), "b": float(df_hvl.iloc[1, 5]), "c": float(df_hvl.iloc[2, 5])}
        }
        print("✅ Extracted HVL coefficients")

    # E_eff Polynomial Coefficients
    if 'E_eff' in xls.sheet_names:
        skip = find_data_start('E_eff')
        df_eff = pd.read_excel(xls, sheet_name='E_eff', header=None, skiprows=skip)
        # Extract coefficients (a-g for Range 1, a-d for Range 2)
        range1 = {row[0]: float(row[1]) for _, row in df_eff.iloc[0:7].iterrows() if not pd.isna(row[0])}
        range2 = {row[0]: float(row[1]) for _, row in df_eff.iloc[11:15].iterrows() if not pd.isna(row[0])}
        constants['eff_energy_poly'] = {"range_1": range1, "range_2": range2}
        print("✅ Extracted E_eff coefficients")

    # Save JSON
    json_path = os.path.join(output_dir, "constants.json")
    with open(json_path, 'w') as f:
        json.dump(constants, f, indent=2, cls=NumpyEncoder)
    print(f"✅ Saved constants.json\n🎉 All data extracted successfully!")

class NumpyEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, np.integer): return int(obj)
        if isinstance(obj, np.floating): return float(obj)
        if isinstance(obj, np.ndarray): return obj.tolist()
        return super().default(obj)

if __name__ == "__main__":
    extract_tasmicsm_data("MP-44-2148-s001.xlsx")