# tasmics_engine.py
import pandas as pd
import numpy as np
import json
from scipy.interpolate import CubicSpline, interp1d
import warnings
warnings.filterwarnings('ignore')

class TASMICSMEngine:
    def __init__(self, data_dir="tasmicsm_data"):
        self._load_data(data_dir)

    def _load_data(self, data_dir):
        # 1. Raw Spectra
        self.raw_df = pd.read_csv(f"{data_dir}/raw_spectra.csv")
        self.energy_keV = self.raw_df.iloc[:, 0].values
        self.bin_width = 0.5  # keV
        
        valid_kvs = []
        for c in self.raw_df.columns[1:]:
            try:
                k_val = int(float(str(c)))
                if 20 <= k_val <= 49: valid_kvs.append(str(k_val))
            except (ValueError, TypeError): pass
        self.kV_cols = sorted(valid_kvs, key=lambda x: int(x))

        # 2. Attenuation Coefficients
        self.mu_df = pd.read_csv(f"{data_dir}/attenuation_mu.csv")
        self.mu_df.columns = self.mu_df.columns.str.strip()
        self.mu_energies = self.mu_df.iloc[:, 0].values
        
        self.mu_map = {
            'Al': 'μAl (mm-1)', 'Cu': 'μCu (mm-1)', 'Mo': 'μMo (mm-1)',
            'Rh': 'μRh (mm-1)', 'Ag': 'μAg (mm-1)', 'Ti': 'μTi (mm-1)',
            'Sn': 'μSn (mm-1)', 'Polycarbonate': 'μPolycarbonate (mm-1)',
            'Soft_Tissue': 'μ17% glandular (mm-1)'
        }
        self.mu_interp = {}
        for mat, col in self.mu_map.items():
            if col in self.mu_df.columns:
                self.mu_interp[mat] = interp1d(self.mu_energies, self.mu_df[col].values, 
                                               kind='cubic', bounds_error=False, fill_value='extrapolate')

        # 3. Air Kerma Factors
        self.kerma_df = pd.read_csv(f"{data_dir}/air_kerma.csv")
        self.kerma_interp = interp1d(self.kerma_df['Energy_MeV'], 
                                     self.kerma_df['Kerma_per_Fluence_mGy_per_ph_mm2'],
                                     kind='cubic', bounds_error=False, fill_value='extrapolate')

        # 4. Constants
        with open(f"{data_dir}/densities.json") as f: self.densities = json.load(f)
        with open(f"{data_dir}/constants.json") as f: self.constants = json.load(f)

    def get_spectrum(self, kV):
        kV_int = [int(x) for x in self.kV_cols]
        spectra_matrix = self.raw_df[self.kV_cols].values.T
        return CubicSpline(kV_int, spectra_matrix, bc_type='natural')(kV)

    def apply_filtration(self, spectrum, filters):
        filtered = spectrum.copy()
        for mat, thickness_mm in filters.items():
            if thickness_mm > 0 and mat in self.mu_interp:
                mu_vals = self.mu_interp[mat](self.energy_keV)
                filtered *= np.exp(-mu_vals * thickness_mm)
        return filtered

    def compute_air_kerma(self, spectrum):
        factors = self.kerma_interp(self.energy_keV / 1000.0)
        # Match Excel's discrete bin summation exactly
        return np.sum(spectrum * factors)

    def calculate_hvl_iterative(self, spectrum, max_thickness_mm=10.0, tolerance=1e-6):
        initial_kerma = self.compute_air_kerma(spectrum)
        if initial_kerma <= 0: return 0.0
        target_kerma = initial_kerma * 0.5
        low, high = 0.0, max_thickness_mm
        for _ in range(100):
            mid = (low + high) / 2.0
            filtered = self.apply_filtration(spectrum, {'Al': mid})
            kerma = self.compute_air_kerma(filtered)
            if abs(kerma - target_kerma) < tolerance * initial_kerma:
                return mid
            if kerma > target_kerma: low = mid
            else: high = mid
        return (low + high) / 2.0

    # def calculate_eff_energy(self, hvl_mm_al):
    #     """
    #     Calculate Effective Energy using empirical polynomial fits from Excel E_eff sheet.
    #     NOTE: Polynomials expect HVL in cm, but range selection uses mm.
    #     """
    #     if hvl_mm_al <= 0:
    #         return 0.0
        
    #     # Convert mm to cm for polynomial evaluation (CRITICAL FIX)
    #     hvl_cm = hvl_mm_al / 10.0
        
    #     if hvl_mm_al <= 0.2:  # Range 1: HVL ≤ 0.2 mm (7-coeff polynomial)
    #         p = self.constants['eff_energy_poly']['range_1']
    #         return (p['a']*hvl_cm**6 + p['b']*hvl_cm**5 + p['c']*hvl_cm**4 + 
    #                 p['d']*hvl_cm**3 + p['e']*hvl_cm**2 + p['f']*hvl_cm + p['g'])
    #     else:  # Range 2: HVL > 0.2 mm (4-coeff polynomial)
    #         p = self.constants['eff_energy_poly']['range_2']
    #         return p['a']*hvl_cm**3 + p['b']*hvl_cm**2 + p['c']*hvl_cm + p['d']
    def calculate_eff_energy_physical(self, hvl_mm_al):
        """
        Calculate Effective Energy using physical definition:
        E_eff is the monoenergetic energy where μ_Al(E_eff) = ln(2) / HVL
        
        This matches Excel's behavior exactly.
        """
        if hvl_mm_al <= 0:
            return 0.0
        
        # Target attenuation coefficient for Aluminum
        target_mu = np.log(2) / hvl_mm_al  # mm⁻¹
        
        # Get μ_Al vs Energy data from MU table
        mu_al_vals = self.mu_df['μAl (mm-1)'].values
        energy_keV_vals = self.mu_df.iloc[:, 0].values  # First column = Energy
        
        # Interpolate: find Energy where μ_Al = target_mu
        from scipy.interpolate import interp1d
        mu_to_energy = interp1d(
            mu_al_vals, 
            energy_keV_vals, 
            kind='cubic', 
            bounds_error=False, 
            fill_value='extrapolate'
        )
    
        return float(mu_to_energy(target_mu))

    def run(self, kV, inherent, added, target_kerma):
        # 1. Base spectrum at chosen kV
        base = self.get_spectrum(kV)
        
        # 2. Apply inherent filtration
        base_inherent = self.apply_filtration(base, inherent)
        kerma_inherent = self.compute_air_kerma(base_inherent)
        
        # 3. Normalize to target Air Kerma (this is "Normalized Fluence" in Excel)
        scale = target_kerma / kerma_inherent if kerma_inherent > 0 else 0
        normalized = base_inherent * scale
        
        # ✅ Total Fluence: from normalized spectrum (BEFORE added filtration)
        total_fluence = np.sum(normalized)
        
        # 4. Apply added filtration for final beam
        final = self.apply_filtration(normalized, added)
        final_kerma = self.compute_air_kerma(final)
        
        # 5. Calculate metrics from FINAL spectrum (after all filtration)
        avg_energy = np.sum(final * self.energy_keV) / np.sum(final) if np.sum(final) > 0 else 0
        hvl = self.calculate_hvl_iterative(final)  # ← final, not normalized
        eff_energy = self.calculate_eff_energy_physical(hvl)  # ← converts mm→cm internally
        
        return {
            "energy_keV": self.energy_keV,
            "fluence": final,  # Final spectrum for plotting
            "total_fluence": total_fluence,  # From normalized (inherent-only)
            "air_kerma": final_kerma,
            "hvl_mm_Al": hvl,
            "avg_energy_keV": avg_energy,
            "eff_energy_keV": eff_energy
        }

if __name__ == "__main__":
    print("🚀 Initializing TASMICSM-T Engine (Physical E_eff)...")
    engine = TASMICSMEngine("tasmicsm_data")
    res = engine.run(kV=30, inherent={"Rh": 0.05, "Polycarbonate": 4.0}, added={}, target_kerma=1.0)
    print("\n📊 HIGH PRECISION RESULTS:")
    print(f"   Air Kerma:       {res['air_kerma']:.6f} mGy (Target: 1.000000)")
    print(f"   Total Fluence:   {res['total_fluence']:.2e} ph/mm²")
    print(f"   HVL (Al):        {res['hvl_mm_Al']:.6f} mm (Excel: 0.520100)")
    print(f"   Avg Energy:      {res['avg_energy_keV']:.2f} keV (Excel: 19.20)")
    print(f"   Effective Energy:{res['eff_energy_keV']:.2f} keV (Excel: 17.63)")