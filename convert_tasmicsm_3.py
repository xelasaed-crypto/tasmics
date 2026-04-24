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

    # Helper: Find the first row that starts with a valid Energy value (1-100)
    def find_data_start(sheet_name):
        df_preview = pd.read_excel(xls, sheet_name=sheet_name, header=None)
        for i, row in df_preview.iterrows():
            try:
                val = float(row[0])
                if 1.0 <= val <= 100.0:
                    return i
            except (ValueError, TypeError):
                continue
        return 0

    # 1. RAW Spectra -> CSV
    if 'RAW' in xls.sheet_names:
        skip = find_data_start('RAW')
        df_raw = pd.read_excel(xls, sheet_name='RAW', header=0, skiprows=skip)
        if df_raw.columns[0] != 'Energy_keV':
            df_raw.rename(columns={df_raw.columns[0]: 'Energy_keV'}, inplace=True)
        df_raw.to_csv(os.path.join(output_dir, "raw_spectra.csv"), index=False)
        print("✅ Saved raw_spectra.csv")

    # 2. MU (Attenuation) -> CSV
    densities = {}
    if 'MU' in xls.sheet_names:
        skip = find_data_start('MU')
        # Skip header + density row
        df_mu = pd.read_excel(xls, sheet_name='MU', header=0, skiprows=skip+1)
        if df_mu.columns[0] != 'Energy_keV':
            df_mu.rename(columns={df_mu.columns[0]: 'Energy_keV'}, inplace=True)
        df_mu.to_csv(os.path.join(output_dir, "attenuation_mu.csv"), index=False)
        
        # Extract densities from the row right after headers
        density_row = pd.read_excel(xls, sheet_name='MU', header=None, skiprows=skip, nrows=1)
        densities = {str(col).strip(): float(val) 
                     for col, val in zip(df_mu.columns[1:], density_row.iloc[0][1:]) 
                     if not pd.isna(val)}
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

    # 4. HVL & E_eff -> JSON
    constants = {'densities_g_mm3': densities}

    def safe_extract(df, labels, col_idx):
        """Extracts values by matching labels in column 0"""
        res = {}
        for lbl in labels:
            mask = df.iloc[:, 0].astype(str).str.strip().str.lower() == lbl.lower()
            if mask.any():
                val = df.loc[mask].iloc[0, col_idx]
                try: res[lbl] = float(val)
                except: res[lbl] = str(val)
            else:
                res[lbl] = None
        return res

    # Extract HVL coefficients (Range 1 at col 1, Range 2 at col 5)
    if ' HVL (mm Al)' in xls.sheet_names:
        df_hvl = pd.read_excel(xls, sheet_name=' HVL (mm Al)', header=None)
        constants['hvl_poly'] = {
            "range_1": safe_extract(df_hvl, ['a', 'b', 'c'], col_idx=1),
            "range_2": safe_extract(df_hvl, ['a', 'b', 'c'], col_idx=5)
        }
        print("✅ Extracted HVL coefficients")

    # Extract E_eff coefficients
    if 'E_eff' in xls.sheet_names:
        df_eff = pd.read_excel(xls, sheet_name='E_eff', header=None)
        a_mask = df_eff.iloc[:, 0].astype(str).str.strip().str.lower() == 'a'
        r1_idx = df_eff[a_mask].index[0] if a_mask.any() else None
        r2_idx = df_eff[a_mask].index[1] if len(df_eff[a_mask]) > 1 else None
        
        def get_range(start_idx, coeffs):
            res, idx = {}, start_idx
            for c in coeffs:
                while idx < len(df_eff):
                    if str(df_eff.iloc[idx, 0]).strip().lower() == c.lower():
                        res[c] = float(df_eff.iloc[idx, 1])
                        idx += 1; break
                    idx += 1
            return res

        if r1_idx:
            constants['eff_energy_poly'] = {
                "range_1": get_range(r1_idx, ['a','b','c','d','e','f','g']),
                "range_2": get_range(r2_idx, ['a','b','c','d']) if r2_idx else {}
            }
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