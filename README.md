<div align="center">

# retroicorix

**BIDS-app wrapper for RETROICOR physiological noise modeling in fMRI data.**

[Overview](#overview) | [Installation](#installation) | [Workflow](#workflow) | [CLI](#cli-reference) | [Data Requirements](#data-requirements) | [Output](#output-description) | [Troubleshooting](#troubleshooting) | [References](#references)

</div>

## Overview

**retroicorix** processes physiological recordings (respiratory belt, PPG/pulse oximetry) acquired during fMRI sessions and generates RETROICOR nuisance regressors. These regressors model periodic cardiac and respiratory signal fluctuations and can be included in fMRI GLM analyses to reduce non-neuronal noise.

The tool wraps the TAPAS PhysIO Toolbox behind a standardized BIDS-compatible interface, handling data discovery, parameter extraction from BIDS metadata, MATLAB execution, and output BIDSification automatically.

## Installation

```bash
# Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate

# Install retroicorix
pip install -e .
```

### External Dependencies

- **MATLAB** (R2023b or later recommended) — must be on the system PATH or specified via `--matlab-cmd`
- **TAPAS PhysIO Toolbox** (R2025a-v9.1.0 or later) — must be installed and on the MATLAB path
  - Install via MATLAB Add-Ons or manually into SPM's toolbox directory

## Workflow

1. **Data Discovery**: Uses pybids to find physiological recordings and BOLD data
2. **Parameter Extraction**: Reads TR, Nslices, Nscans from BOLD NIfTI/JSON; SamplingFrequency from physio JSON
3. **Trigger Handling**: If no trigger column exists in physio data, generates synthetic triggers from scan timing
4. **Engine Execution**: Generates a MATLAB script and runs PhysIO in headless mode
5. **Output BIDSification**: Reformats raw PhysIO outputs into BIDS-compliant TSV + JSON derivatives

## Sample Command Lines

```bash
# Process all participants
retroicorix /data/bids /data/derivatives/retroicorix participant

# Process a single participant
retroicorix /data/bids /data/derivatives/retroicorix participant \
    --participant-label 003

# Process a specific task and session
retroicorix /data/bids /data/derivatives/retroicorix participant \
    --participant-label 003 --task passiveMicro --session 01

# Custom RETROICOR model orders
retroicorix /data/bids /data/derivatives/retroicorix participant \
    --cardiac-order 2 --respiratory-order 3 --interaction-order 0

# Enable RVT and HRV models
retroicorix /data/bids /data/derivatives/retroicorix participant \
    --rvt --hrv

# Use a configuration file
retroicorix /data/bids /data/derivatives/retroicorix participant \
    --config config.yaml

# Verbose output with overwrite
retroicorix /data/bids /data/derivatives/retroicorix participant \
    --verbose --overwrite
```

## Configuration File

The tool supports a YAML configuration file. CLI arguments override config file values. See `config_example.yaml` for all available options:

```yaml
engine: PhysIO
cardiac_order: 3
respiratory_order: 4
interaction_order: 1
cardiac_modality: PPU
onset_slice: null          # auto-compute as Nslices/2
matlab_cmd: matlab
rvt: false
hrv: false

physio:
  respiratory_filter_passband: [0.01, 2]
  respiratory_despike: false
  cardiac_filter: false
  cardiac_initial_cpulse_select_min: 0.4
  cardiac_max_heart_rate_bpm: 90
  align_scan: last
  verbose_level: 2
```

## CLI Reference

Run `retroicorix --help` for the full CLI documentation.

### Required Arguments

| Argument | Description |
|---|---|
| `INPUT_DIR` | Path to BIDS rawdata directory |
| `OUTPUT_DIR` | Path to output derivatives directory |
| `{participant}` | Analysis level (only "participant" supported) |

### BIDS Entity Filters

| Option | Description |
|---|---|
| `-p, --participant-label` | One or more participants (without `sub-` prefix) |
| `-t, --task` | Task name (without `task-` prefix) |
| `-s, --session` | Session label (without `ses-` prefix) |
| `-r, --run` | Run number |
| `--label` | Custom label for output filenames |

### Processing Options

| Option | Default | Description |
|---|---|---|
| `--engine` | PhysIO | Processing engine |
| `--cardiac-order` | 3 | Cardiac RETROICOR model order |
| `--respiratory-order` | 4 | Respiratory RETROICOR model order |
| `--interaction-order` | 1 | Cardiac × respiratory interaction order |
| `--cardiac-modality` | PPU | Cardiac recording modality (PPU or ECG) |
| `--rvt` | disabled | Enable RVT model |
| `--hrv` | disabled | Enable HRV model |
| `--onset-slice` | auto | Reference slice for RETROICOR phase |
| `--matlab-cmd` | matlab | MATLAB executable command |

## Data Requirements

### Input Data

- BIDS rawdata directory with physiological recordings in `func/` folders
- Physiological data as `_recording-{ppg|resp}_physio.tsv.gz` with `.json` sidecars
- Corresponding BOLD data (`_bold.nii.gz` + `_bold.json`) for scan parameter extraction

### Expected Input Structure

```
rawdata/
├── sub-003/
│   └── func/
│       ├── sub-003_task-passiveMicro_recording-ppg_physio.tsv.gz
│       ├── sub-003_task-passiveMicro_recording-ppg_physio.json
│       ├── sub-003_task-passiveMicro_recording-resp_physio.tsv.gz
│       ├── sub-003_task-passiveMicro_recording-resp_physio.json
│       ├── sub-003_task-passiveMicro_bold.nii.gz
│       └── sub-003_task-passiveMicro_bold.json
```

## Output Description

```
OUTPUT_DIR/
├── dataset_description.json
├── logs/
│   └── sub-003_task-passiveMicro_processing.log
└── sub-003/
    └── func/
        ├── sub-003_task-passiveMicro_desc-retroicor_regressors.tsv
        ├── sub-003_task-passiveMicro_desc-retroicor_regressors.json
        └── matlab/
            ├── multiple_regressors.txt
            ├── physio.mat
            ├── run_physio.m
            ├── matlab_stdout.log
            └── matlab_stderr.log
```

- **`_desc-retroicor_regressors.tsv`**: RETROICOR regressors, one row per fMRI volume, tab-separated with header
- **`_desc-retroicor_regressors.json`**: BIDS sidecar with model parameters and column descriptions
- **`matlab/`**: Raw PhysIO outputs preserved for debugging and quality control

## Troubleshooting

| Issue | Solution |
|---|---|
| "MATLAB executable not found" | Set `--matlab-cmd` to the full path of your MATLAB binary |
| "TAPAS PhysIO Toolbox not found" | Ensure PhysIO is installed and on the MATLAB path |
| "No physiological recordings found" | Check that physio files follow BIDS naming with `recording-ppg`/`recording-resp` |
| "No BOLD data found" | Ensure `_bold.nii.gz` and `_bold.json` exist alongside physio files |
| PhysIO crashes with trigger errors | The tool auto-generates synthetic triggers; check logs for warnings |
| Output has wrong number of regressors | Expected: `2*cardiac_order + 2*respiratory_order + 4*interaction_order` |

## References

- Glover GH, Li TQ, Ress D. Image-based method for retrospective correction of physiological motion effects in fMRI: RETROICOR. *Magn Reson Med*. 2000;44(1):162-7.
- Kasper L, et al. The PhysIO Toolbox for Modeling Physiological Noise in fMRI Data. *J Neurosci Methods*. 2017;276:56-72.
- [TAPAS PhysIO GitHub](https://github.com/ComputationalPsychiatry/PhysIO)
- [BIDS Specification](https://bids-specification.readthedocs.io/)
