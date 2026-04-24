import pandas as pd
import json
import numpy as np

def convert_excel_to_json(input_file, output_file):
    """
    Reads the TASMICSM-T Excel file and converts specific sheets 
    into a structured JSON format for the Gradio app.
    """
    
    # Load the workbook to see sheet names
    try:
        xls = pd.ExcelFile(input_file, engine='openpyxl')
        print(f"Successfully opened {input_file}")
        print(f"Sheets found: {xls.sheet_names}")
    except Exception as e:
        print(f"Error opening file: {e}")
        return

    data = {}
    
    # Helper to find the actual data row if the sheet has intro text
    # Based on the KB, data usually starts after a few header rows.
    # We look for the first row that starts with a number (Energy).
    
    def find_data_start(sheet_name):
        # Read just the first few rows to detect where data starts
        # The KB shows Energy (1.25) is usually in the first column (index 0)
        df_preview = pd.read_excel(xls, sheet_name=sheet_name, header=None)
        
        # Search for the first row where column 0 looks like a float (Energy)
        start_row = 0
        for i, row in df_preview.iterrows():
            try:
                val = float(row[0])
                if val > 0 and val < 100:  # Energy range for mammography is ~1-50
                    start_row = i
                    break
            except (ValueError, TypeError):
                continue
        return start_row

    # 1. Process RAW Sheet (Base Spectra)
    # Structure: Columns are kV (20-49), Rows are Energy (1.25-48.75)
    if 'RAW' in xls.sheet_names:
        try:
            skip = find_data_start('RAW')
            df_raw = pd.read_excel(xls, sheet_name='RAW', header=0, skiprows=skip)
            
            # Rename the first column to 'Energy' if it doesn't have a header
            if df_raw.columns[0] != 'Energy' and not isinstance(df_raw.columns[0], str):
                df_raw.rename(columns={df_raw.columns[0]: 'Energy'}, inplace=True)
                
            # Convert to nested dict: {kV: {Energy: Fluence}}
            raw_dict = df_raw.set_index('Energy').to_dict()
            data['RAW'] = {str(k): v for k, v in raw_dict.items()} # Ensure kV keys are strings
            print("✅ Processed RAW sheet")
        except Exception as e:
            print(f"❌ Error processing RAW sheet: {e}")

    # 2. Process MU Sheet (Attenuation Coefficients)
    # Structure: Columns are Materials, Rows are Energy
    if 'MU' in xls.sheet_names:
        try:
            skip = find_data_start('MU')
            df_mu = pd.read_excel(xls, sheet_name='MU', header=0, skiprows=skip)
            
            # Identify Energy column (usually the first one)
            energy_col = df_mu.columns[0]
            df_mu.rename(columns={energy_col: 'Energy'}, inplace=True)
            
            # Convert to nested dict: {Material: {Energy: Mu}}
            mu_dict = df_mu.set_index('Energy').to_dict()
            data['MU'] = mu_dict
            print("✅ Processed MU sheet")
        except Exception as e:
            print(f"❌ Error processing MU sheet: {e}")

    # 3. Process AIR KERMA Sheet
    # Structure: Columns are Energy, Factors
    if 'AIR KERMA' in xls.sheet_names:
        try:
            # This sheet usually has headers in row 0 or 1
            df_kerma = pd.read_excel(xls, sheet_name='AIR KERMA')
            
            # Identify the columns. Usually 'Energy (Mev)' and 'Air Kerma/Fluence'
            # We'll just grab the conversion factor column assuming it's the 3rd one (index 2)
            # or find the one with 'Kerma' in the name
            kerma_col = None
            for col in df_kerma.columns:
                if 'Kerma' in str(col) or 'μen' in str(col):
                    kerma_col = col
                    break
            
            if kerma_col:
                # Create a list of factors indexed by energy
                # Assuming the first column is Energy
                energy_col = df_kerma.columns[0]
                factors = {float(row[energy_col]): row[kerma_col] for _, row in df_kerma.iterrows()}
                data['AIR_KERMA_FACTORS'] = factors
                print("✅ Processed AIR KERMA sheet")
            else:
                print("⚠️ Could not identify Kerma factor column")
        except Exception as e:
            print(f"❌ Error processing AIR KERMA sheet: {e}")

    # 4. Process HVL and Eeff (Polynomial Coefficients)
    # These are usually small tables. We'll dump them as raw dicts for manual check.
    for sheet in ['HVL (mm Al)', 'Eeff']:
        if sheet in xls.sheet_names:
            try:
                # Skip intro text logic applies here too
                skip = find_data_start(sheet)
                df_meta = pd.read_excel(xls, sheet_name=sheet, header=None, skiprows=skip)
                
                # Convert small tables to a list of dicts for flexibility
                data[sheet.replace(' ', '_').replace('(', '').replace(')', '')] = df_meta.to_dict(orient='records')
                print(f"✅ Processed {sheet}")
            except Exception as e:
                print(f"❌ Error processing {sheet}: {e}")

    # Save to JSON
    try:
        with open(output_file, 'w') as f:
            # Use a custom encoder for numpy types (float32/64) to prevent JSON errors
            class NumpyEncoder(json.JSONEncoder):
                def default(self, obj):
                    if isinstance(obj, np.integer):
                        return int(obj)
                    elif isinstance(obj, np.floating):
                        return float(obj)
                    elif isinstance(obj, np.ndarray):
                        return obj.tolist()
                    return super(NumpyEncoder, self).default(obj)
            
            json.dump(data, f, indent=2, cls=NumpyEncoder)
        print(f"\n🎉 Success! Data saved to {output_file}")
        
    except Exception as e:
        print(f"❌ Error saving JSON: {e}")

if __name__ == "__main__":
    # CONFIGURATION
    INPUT_FILE = "MP-44-2148-s001.xlsx"  # <-- Replace with your file name if different
    OUTPUT_FILE = "tasmicsm_data.json"   # <-- Output file name
    
    convert_excel_to_json(INPUT_FILE, OUTPUT_FILE)