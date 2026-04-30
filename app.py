import gradio as gr
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from tasmics_engine import TASMICSMEngine
import tempfile
import os

# Initialize engine once at startup
engine = TASMICSMEngine("tasmicsm_data")

# Filter materials matching Excel interface
MATERIALS = ["Al", "Cu", "Mo", "Rh", "Ag", "Ti", "Sn", "Polycarbonate", "Soft_Tissue"]
MATERIAL_LABELS = {
    "Al": "Aluminum", "Cu": "Copper", "Mo": "Molybdenum", 
    "Rh": "Rhodium", "Ag": "Silver", "Ti": "Titanium", 
    "Sn": "Tin", "Polycarbonate": "Polycarbonate", "Soft_Tissue": "17% Glandular"
}

def calculate_spectrum(kV, target_kerma, *filter_values):
    """
    Calculate spectrum and metrics based on user inputs.
    filter_values: 18 values (9 inherent + 9 added thicknesses)
    """
    # Parse filter inputs
    inherent = {MATERIALS[i]: filter_values[i] for i in range(9) if filter_values[i] > 0}
    added = {MATERIALS[i]: filter_values[i+9] for i in range(9) if filter_values[i+9] > 0}
    
    # Run engine calculation
    result = engine.run(kV=kV, inherent=inherent, added=added, target_kerma=target_kerma)
    
    # Create spectrum DataFrame for display
    spectrum_df = pd.DataFrame({
        "Mid-Bin Energy (keV)": result["energy_keV"],
        "Normalized Fluence (photons/mm2)": result["fluence"]
    })
    
    # Create interactive Plotly plot
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=result["energy_keV"], 
        y=result["fluence"],
        mode='lines',
        name='Spectrum',
        line=dict(color='#1f77b4', width=2),
        fill='tozeroy',
        fillcolor='rgba(31, 119, 180, 0.3)'
    ))
    fig.update_layout(
        title=f"TASMICSM-T Spectrum @ {kV} kV",
        xaxis_title="Energy (keV)",
        yaxis_title="Fluence (photons/mm² per 0.5 keV bin)",
        template='plotly_white',
        height=500,
        hovermode='x unified'
    )
    
    # Format outputs for display
    outputs = [
        f"{result['total_fluence']:.3e}",
        f"{result['air_kerma']:.6f}",
        f"{result['hvl_mm_Al']:.4f}",
        f"{result['avg_energy_keV']:.2f}",
        f"{result['eff_energy_keV']:.2f}",
        spectrum_df,
        fig
    ]
    
    return outputs

def prepare_download_spc(kV, target_kerma, *filter_values):
    """
    Prepare SPC file data for download in Siemens format.
    Returns a temporary file path for Gradio DownloadButton.
    """
    # Parse filter inputs
    inherent = {MATERIALS[i]: filter_values[i] for i in range(9) if filter_values[i] > 0}
    added = {MATERIALS[i]: filter_values[i+9] for i in range(9) if filter_values[i+9] > 0}
    
    # Run engine calculation
    result = engine.run(kV=kV, inherent=inherent, added=added, target_kerma=target_kerma)
    
    energies = result["energy_keV"]
    
    # Get normalized fluence (after inherent, before added)
    base = engine.get_spectrum(kV)
    base_inherent = engine.apply_filtration(base, inherent)
    kerma_inherent = engine.compute_air_kerma(base_inherent)
    scale = target_kerma / kerma_inherent if kerma_inherent > 0 else 0
    normalized_fluence = base_inherent * scale
    
    # Find index where energy >= 8.0 keV
    start_indices = np.where(energies >= 8.0)[0]
    start_idx = start_indices[0] if len(start_indices) > 0 else 0
    
    # Find where fluence becomes zero after the start
    fluence_from_start = normalized_fluence[start_idx:]
    nonzero_mask = fluence_from_start > 0
    
    if nonzero_mask.any():
        reversed_mask = nonzero_mask[::-1]
        last_nonzero_idx_reverse = np.argmax(reversed_mask)
        last_nonzero_idx = len(fluence_from_start) - 1 - last_nonzero_idx_reverse
        end_idx = start_idx + last_nonzero_idx + 1
    else:
        end_idx = start_idx + 1
    
    # Slice the data
    filtered_energies = energies[start_idx:end_idx]
    filtered_fluence = normalized_fluence[start_idx:end_idx]
    
    # Calculate metadata
    mean_energy = np.sum(filtered_energies * filtered_fluence) / np.sum(filtered_fluence)
    total_fluence_val = np.sum(filtered_fluence)
    
    # Build filename: W{kV}kVp_{filters}.spc
    filter_parts = []
    for mat in MATERIALS:
        inh_val = inherent.get(mat, 0)
        add_val = added.get(mat, 0)
        total = inh_val + add_val
        if total > 0:
            # Convert mm to um for display (multiply by 1000)
            um_val = int(total * 1000)
            filter_parts.append(f"{mat}{um_val}um")
    
    filter_str = "_".join(filter_parts) if filter_parts else "no_filter"
    filename = f"W{kV}kVp_{filter_str}.spc"
    
    # Build header
    header_lines = [
        "#",
        f"#  {kV} kVp Tungsten, {filter_str.replace('_', ' + ')} filtration",
        "#",
        f"#     Mean energy: {mean_energy:.1f} keV",
        f"#     photon fluence * mm^2: {total_fluence_val:.3e}",
        "#",
        "#  Spectrum generated using Siemens' online tool, based on data from:",
        "#  J. Boone, T. Fewell, R. Jennings, \"Molybdenum, rhodium, and tungsten anode spectral models using interpolating polynomials with application to mammography\", Med Phys 24, pp. 1883-1874 (1997)",
        "#  https://www.oem-xray-components.siemens.com/x-ray-spectra-simulation",
        "#",
        "#  Energy [eV]    Num. photons/(mm^2*keV)",
        "# ----------------------------------------------------"
    ]
    
    # Build data lines - convert keV to eV and apply formatting
    data_lines = []
    for i, (e, f) in enumerate(zip(filtered_energies, filtered_fluence)):
        energy_ev = e * 1000  # Convert keV to eV
        # For the last useful number, add a minus sign to the next value (negative terminator)
        if i == len(filtered_fluence) - 1:
            # Last useful entry: add negative terminator as next line
            next_energy_ev = (e + 0.5) * 1000  # Next bin
            data_lines.append(f"{energy_ev:.1e}   {f:.1f}")
            data_lines.append(f"{next_energy_ev:.1e}   {-f:.1f}")  # Negative terminator
        else:
            data_lines.append(f"{energy_ev:.1e}   {f:.1f}")
    
    content = "\n".join(header_lines + data_lines)
    
    # Write to temporary file
    temp_dir = tempfile.gettempdir()
    file_path = os.path.join(temp_dir, filename)
    with open(file_path, 'w') as f:
        f.write(content)
    
    return file_path

def prepare_download_csv(kV, target_kerma, *filter_values):
    """
    Prepare CSV data for download.
    Filters spectrum starting from 8.0 keV threshold (captures 8.25 keV as first bin)
    with 0.5 keV sampling intervals until fluence becomes zero.
    Returns normalized fluence (after inherent, before added filtration) matching Excel.
    Returns a temporary file path for Gradio DownloadButton.
    """
    # Parse filter inputs
    inherent = {MATERIALS[i]: filter_values[i] for i in range(9) if filter_values[i] > 0}
    added = {MATERIALS[i]: filter_values[i+9] for i in range(9) if filter_values[i+9] > 0}

    # Run engine calculation
    result = engine.run(kV=kV, inherent=inherent, added=added, target_kerma=target_kerma)

    energies = result["energy_keV"]

    # Get normalized fluence (after inherent, before added) - this matches Excel's "Normalized Fluence"
    base = engine.get_spectrum(kV)
    base_inherent = engine.apply_filtration(base, inherent)
    kerma_inherent = engine.compute_air_kerma(base_inherent)
    scale = target_kerma / kerma_inherent if kerma_inherent > 0 else 0
    normalized_fluence = base_inherent * scale

    # Find index where energy >= 8.0 keV (this captures 8.25 keV as first bin)
    start_indices = np.where(energies >= 8.0)[0]
    if len(start_indices) == 0:
        start_idx = 0
    else:
        start_idx = start_indices[0]

    # Find where fluence becomes zero after the start
    # Look for the last non-zero value in the normalized fluence array
    fluence_from_start = normalized_fluence[start_idx:]
    nonzero_mask = fluence_from_start > 0

    if nonzero_mask.any():
        # Find the last index where fluence is non-zero
        # Reverse the mask to find the last True value
        reversed_mask = nonzero_mask[::-1]
        last_nonzero_idx_reverse = np.argmax(reversed_mask)
        last_nonzero_idx = len(fluence_from_start) - 1 - last_nonzero_idx_reverse
        end_idx = start_idx + last_nonzero_idx + 1
    else:
        end_idx = start_idx + 1

    # Slice the data - this maintains the 0.5 keV sampling automatically
    filtered_energies = energies[start_idx:end_idx]
    filtered_fluence = normalized_fluence[start_idx:end_idx]

    # Create DataFrame with exact mid-bin energies (8.25, 8.75, 9.25, ...)
    download_df = pd.DataFrame({
        "Mid-Bin Energy (keV)": filtered_energies,
        "Normalized Fluence (photons/mm2)": filtered_fluence
    })

    # Build filename: W{kV}kVp_{filters}.csv
    filter_parts = []
    for mat in MATERIALS:
        inh_val = inherent.get(mat, 0)
        add_val = added.get(mat, 0)
        total = inh_val + add_val
        if total > 0:
            # Convert mm to um for display (multiply by 1000)
            um_val = int(total * 1000)
            filter_parts.append(f"{mat}{um_val}um")
    
    filter_str = "_".join(filter_parts) if filter_parts else "no_filter"
    filename = f"W{kV}kVp_{filter_str}.csv"

    # Write to temporary file
    temp_dir = tempfile.gettempdir()
    file_path = os.path.join(temp_dir, filename)
    download_df.to_csv(file_path, index=False)
    
    return file_path


def create_filter_section(section_name, prefix):
    """Create a row of filter material inputs"""
    inputs = []
    for mat in MATERIALS:
        inputs.append(gr.Number(
            label=MATERIAL_LABELS[mat],
            value=0.05 if (section_name == "Inherent" and mat == "Rh") else 0.0,
            minimum=0,
            maximum=10,
            step=0.01,
            precision=3
        ))
    return inputs

# Build Gradio Interface
with gr.Blocks(title="TASMICSM-T Spectral Model", theme=gr.themes.Soft()) as app:
    gr.Markdown("""
    # 🏥 TASMICSM-T: Tungsten Anode Spectral Model
    ### Mammography and Tomosynthesis X-Ray Spectrum Generator
    
    Based on Hernandez et al., Med Phys. Generates tungsten anode x-ray spectra 
    with 0.5 keV energy resolution from 20 kV to 49 kV.
    """)
    
    with gr.Row():
        with gr.Column(scale=1):
            gr.Markdown("### ⚙️ Input Parameters")
            
            kV_slider = gr.Slider(
                minimum=20, maximum=49, step=1, value=30,
                label="Tube Potential (kV)"
            )
            
            target_kerma = gr.Number(
                value=1.0, label="Target Air Kerma (mGy)",
                minimum=0.001, maximum=100, step=0.001
            )
            
            gr.Markdown("#### 🔵 Inherent Filtration (mm)")
            inherent_inputs = create_filter_section("Inherent", "inh_")
            
            gr.Markdown("#### 🔴 Added Filtration (mm)")
            added_inputs = create_filter_section("Added", "add_")
            
            calc_btn = gr.Button("🔄 Calculate Spectrum", variant="primary", size="lg")
        
        with gr.Column(scale=2):
            gr.Markdown("### 📊 Output Metrics")
            
            with gr.Row():
                total_fluence = gr.Textbox(label="Total Fluence (ph/mm²)", interactive=False)
                air_kerma_out = gr.Textbox(label="Air Kerma (mGy)", interactive=False)
            
            with gr.Row():
                hvl_out = gr.Textbox(label="HVL (mm Al)", interactive=False)
                avg_energy_out = gr.Textbox(label="Average Energy (keV)", interactive=False)
                eff_energy_out = gr.Textbox(label="Effective Energy (keV)", interactive=False)
            
            spectrum_plot = gr.Plot(label="X-Ray Spectrum")
            spectrum_table = gr.Dataframe(label="Spectrum Data (Energy vs Fluence)", interactive=False)
            
            # Download buttons
            download_csv_btn = gr.DownloadButton(
                label="📥 Download Spectrum Data (CSV)",
                value=None
            )
            
            download_spc_btn = gr.DownloadButton(
                label="📥 Download Spectrum Data (SPC)",
                value=None
            )
    
    # Connect inputs to calculation
    all_inputs = [kV_slider, target_kerma] + inherent_inputs + added_inputs
    all_outputs = [total_fluence, air_kerma_out, hvl_out, avg_energy_out, 
                   eff_energy_out, spectrum_table, spectrum_plot]
    
    calc_btn.click(
        fn=calculate_spectrum,
        inputs=all_inputs,
        outputs=all_outputs
    )

    # Connect CSV download button
    download_csv_btn.click(
        fn=prepare_download_csv,
        inputs=all_inputs,
        outputs=[download_csv_btn]
    )
    
    # Connect SPC download button
    download_spc_btn.click(
        fn=prepare_download_spc,
        inputs=all_inputs,
        outputs=[download_spc_btn]
    )
    
    # Enable real-time updates on slider change
    kV_slider.change(
        fn=calculate_spectrum,
        inputs=all_inputs,
        outputs=all_outputs
    )
    
    # Add examples matching Excel defaults
    gr.Examples(
        examples=[
            [30, 1.0, 0, 0, 0, 0.05, 0, 0, 0, 4, 0,  # Default: 30kV, Rh+Poly inherent
             0, 0, 0, 0, 0, 0, 0, 0, 0],
            [28, 1.0, 0, 0, 0.025, 0, 0, 0, 0, 0, 0,  # Mo target simulation
             0, 0, 0, 0, 0, 0, 0, 0, 0],
            [35, 1.0, 0.5, 0, 0, 0, 0, 0, 0, 0, 0,  # Al filtration
             0, 0, 0, 0, 0, 0, 0, 0, 0],
        ],
        inputs=all_inputs,
        outputs=all_outputs,
        fn=calculate_spectrum,
        cache_examples=True
    )
    
    gr.Markdown("""
    ---
    **References:**  
    [1] Hernandez et al., "Generation and analysis of clinically relevant breast imaging x-ray spectra using interpolating cubic splines" Med Phys.  
    [2] NIST XCOM: Photon Cross Section Database
    """)

if __name__ == "__main__":
    app.launch(server_name="0.0.0.0", server_port=8060, show_error=True)
