import gradio as gr
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from tasmics_engine import TASMICSMEngine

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
        "Energy (keV)": result["energy_keV"],
        "Fluence (ph/mm²)": result["fluence"]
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
            
            # Download button
            download_btn = gr.DownloadButton(label="📥 Download Spectrum Data (CSV)")
    
    # Connect inputs to calculation
    all_inputs = [kV_slider, target_kerma] + inherent_inputs + added_inputs
    all_outputs = [total_fluence, air_kerma_out, hvl_out, avg_energy_out, 
                   eff_energy_out, spectrum_table, spectrum_plot]
    
    calc_btn.click(
        fn=calculate_spectrum,
        inputs=all_inputs,
        outputs=all_outputs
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
