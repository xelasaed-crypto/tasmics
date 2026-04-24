#  Tungsten Anode Spectral Model using Interpolating Cubic Splines: Mammography and Tomosynthesis                                (TASMICSM-T)
### Beta Version

This spreadsheet is a tool used to produce tungsten anode x-ray spectra with 0.5 keV energy resolution from 20 kV to 49 kV. The database of x-ray spectra are based on cubic spline interpolation of tungsten anode x-ray spectra simulated in MCNP6. The exact methods use to produce these spectra are published in Medical Physics.1

--- 
## Technical Specifcations

- target composition:	tungsten (100% by weight)	
- effective anode angle (degrees):	22.4 degrees	
- inherent filtration (mm Be):	0,77		
- source-to-detector distance (mm):	66,8
- Focal spot (mm IEC 60336):	0,3

---
## Worksheets

| INTRODUCTION | Provides an introduction to the spreadsheet and directions for use	|	
|--------------|--------------------------------------------------------------------|
| TASMICSM-T   | Simple-interface which contains cells for user defined inputs	    |	
|RAW	       | Contains the raw TASMICSM-T data for 30 unfiltered x-ray spectra from 20 kV to 49 kV	|	
|MU	| Contains linear attenuation coefficients and densities obtained from NIST XCOM: Photon Cross Section Database2		|
|AIR KERMA	| Contains conversion factor using mass-energy absorption coefficient of air	|	
|HVL (mm Al) |	Contains polynomial fitting method for determining first half value layer of a TASMICSM-T spectrum defined by user in the "TASMICSM-T" worksheet	|	
| Eeff |	Contains data used to calculate effective energy of a TASMICSM-T spectrum defined by user in the "TASMICSM-T" worksheet	|

---
## Instructions

**The "TASMICSM-T" worksheet contains user defined cells  (highlighted in yellow):**

| **Cell(s) Location** | **Input Parameter** |	**Description** |
|----------------------|---------------------|------------------|	
|C2 |	Tube Potential (20 kV - 49 kV)|	Select any tube potential in 1 kV |intervals from 20 kV to 49 kV	
|C4-13 |	Inherent Filter Thickness (mm)	|Select inherent filtration thickness(es) for a variety of filtration materials	|
|D4-13 |	Added Filter Thickness (mm)	| Select added filtration thickness(es) for a variety of filtration materials |	
|C14 |	Specific Air Kerma	| Select an air kerma value (mGy) to match TASMICSM-T spectrum to absolute fluence values as measured for a given x-ray tube system.	|

---
## Output Parameters

| **Cell Location** |	**Output Parameter** |	**Description**| 	
| ------------------|------------------------|-----------------|
|B24-119 |	Normalized Fluence (photons/mm2) |	Output fluence values per 0.5 keV energy bin, normalized to the air kerma specified in cell B13 |	
|C24-119 |	Fluence (photons/mm2) |	Output fluence values per 0.5 keV energy bin at the calculated air kerma shown in cell C18 |	
| C17 |	Total Fluence (photons/mm2) |	total fluence (after any inherent filtration) normalized to specified air kerma (cell B13) |	
|C18  | Air Kerma (mGy) |	air kerma after any added filtration relative to specified air kerma (cell B13) | 	
|C19 |HVL (mm Al) |	half-value layer in aluminum |	
| C20 |	Average Energy (keV) | energy weighted average of photon spectrum |	
|C21 |	Effective Energy (keV) | monoenergetic energy that exhibits identical penetrability as polyenergetic spectrum |	

---

## References				
- [1]	Hernandez et al., "Generation and analysis of clinically relevant breast imaging x-ray spectra using interpolating cubic splines" Med Phys.		
- [2]	J.H. Hubbell, S.M. Seltzer, "1995 Tables of X-ray Mass Attenuation Coefficients and Mass Energy-Absorption Coefficients from 1 keV to 20 MeV for Elements Z=1 to 92 and 48 Additional Substances of Dosimetric Interest," NIST.	http://www.nist.gov/pml/data/xcom/		

### Versions			
	
- BETA:	beta version for initial testing and debugging