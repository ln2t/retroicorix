"""
Output BIDSification for retroicorix.

Reformats raw PhysIO outputs into BIDS-compliant TSV + JSON derivatives.
"""

import json
import logging
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import scipy.io

from retroicorix.bids_utils import RunData


def build_bids_filename(
    run_data: RunData,
    custom_label: Optional[str] = None,
) -> str:
    """
    Build a BIDS-compatible filename stem for output files.

    Returns something like:
      sub-003_task-passiveMicro_desc-retroicor_regressors
    """
    parts = [f"sub-{run_data.subject}"]
    if run_data.session:
        parts.append(f"ses-{run_data.session}")
    parts.append(f"task-{run_data.task}")
    if run_data.run is not None:
        parts.append(f"run-{run_data.run}")
    if custom_label:
        parts.append(f"label-{custom_label}")
    parts.append("desc-retroicor_regressors")
    return "_".join(parts)


def build_output_dir(
    base_output_dir: Path,
    run_data: RunData,
) -> Path:
    """Build the BIDS derivative output directory for a run."""
    parts = [f"sub-{run_data.subject}"]
    if run_data.session:
        parts.append(f"ses-{run_data.session}")
    parts.append("func")
    return base_output_dir / Path(*parts)


def extract_column_names(physio_mat_path: Path, logger: logging.Logger) -> list:
    """
    Extract regressor column names from physio.mat.

    PhysIO stores column names in physio.model.R_column_names.
    """
    logger.debug(f"Reading column names from {physio_mat_path}")

    mat = scipy.io.loadmat(str(physio_mat_path), squeeze_me=True)

    # Navigate the nested structure
    # The structure is: mat['physio']['model']['R_column_names']
    # With squeeze_me=True, we get a numpy void/structured array
    try:
        physio_struct = mat["physio"]
        model = physio_struct["model"].item()
        col_names_raw = model["R_column_names"].item()

        # col_names_raw may be a numpy array of strings
        if isinstance(col_names_raw, np.ndarray):
            col_names = [str(c).strip() for c in col_names_raw]
        elif isinstance(col_names_raw, str):
            col_names = [col_names_raw]
        else:
            col_names = list(col_names_raw)

        logger.debug(f"Found {len(col_names)} column names: {col_names[:5]}...")
        return col_names

    except (KeyError, ValueError, IndexError) as e:
        logger.warning(
            f"Could not extract column names from physio.mat: {e}. "
            "Using generic names."
        )
        return []


def reformat_regressors(
    matlab_dir: Path,
    run_data: RunData,
    config,
    output_dir: Path,
    logger: logging.Logger,
) -> Path:
    """
    Read raw PhysIO outputs and create BIDS-compliant TSV + JSON files.

    Parameters
    ----------
    matlab_dir : Path
        Directory containing raw PhysIO outputs.
    run_data : RunData
        BIDS metadata for this run.
    config : Config
        Full configuration.
    output_dir : Path
        Base output directory for BIDS derivatives.
    logger : logging.Logger
        Logger instance.

    Returns
    -------
    Path
        Path to the created TSV file.
    """
    regressors_txt = matlab_dir / "multiple_regressors.txt"
    physio_mat = matlab_dir / "physio.mat"

    # Read the raw regressors file (whitespace-separated, no header)
    logger.debug(f"Reading raw regressors from {regressors_txt}")
    data = np.loadtxt(str(regressors_txt))

    # Get column names from physio.mat
    col_names = extract_column_names(physio_mat, logger)

    # Fallback to generic column names
    n_cols = data.shape[1] if data.ndim == 2 else 1
    if not col_names or len(col_names) != n_cols:
        logger.warning(
            f"Column name count mismatch (expected {n_cols}, "
            f"got {len(col_names)}). Using generic names."
        )
        col_names = [f"regressor_{i:02d}" for i in range(n_cols)]

    # Create DataFrame with proper headers
    if data.ndim == 1:
        data = data.reshape(-1, 1)
    df = pd.DataFrame(data, columns=col_names)

    # Build output paths
    func_dir = build_output_dir(output_dir, run_data)
    func_dir.mkdir(parents=True, exist_ok=True)

    filename_stem = build_bids_filename(run_data, config.label)
    tsv_path = func_dir / f"{filename_stem}.tsv"
    json_path = func_dir / f"{filename_stem}.json"

    # Write TSV
    df.to_csv(tsv_path, sep="\t", index=False)
    logger.info(f"Wrote regressors TSV: {tsv_path}")

    # Compute expected number of regressors
    cardiac_order = config.cardiac_order
    respiratory_order = config.respiratory_order
    interaction_order = config.interaction_order

    # Adjust for single-modality
    if run_data.cardiac_file is None:
        cardiac_order = 0
        interaction_order = 0
    if run_data.respiratory_file is None:
        respiratory_order = 0
        interaction_order = 0

    n_expected = 2 * cardiac_order + 2 * respiratory_order + 4 * interaction_order
    if config.rvt:
        n_expected += 1  # RVT adds regressors (exact count depends on PhysIO)
    if config.hrv:
        n_expected += 1  # HRV adds regressors

    # Build JSON sidecar
    sidecar = {
        "Description": "RETROICOR physiological noise regressors generated by retroicorix",
        "Engine": config.engine,
        "TaskName": run_data.task,
        "RepetitionTime": run_data.bold_params.tr,
        "NumberOfVolumes": run_data.bold_params.nscans,
        "NumberOfSlices": run_data.bold_params.nslices,
        "OnsetSlice": config.onset_slice
            if config.onset_slice
            else run_data.bold_params.nslices // 2,
        "CardiacOrder": cardiac_order,
        "RespiratoryOrder": respiratory_order,
        "InteractionOrder": interaction_order,
        "CardiacModality": config.cardiac_modality,
        "RVT": config.rvt,
        "HRV": config.hrv,
        "NumberOfRegressors": n_cols,
        "Columns": {name: "" for name in col_names},
    }

    # Add sampling frequency info if available
    if run_data.cardiac_file:
        sidecar["CardiacSamplingFrequency"] = (
            run_data.cardiac_file.sampling_frequency
        )
    if run_data.respiratory_file:
        sidecar["RespiratorySamplingFrequency"] = (
            run_data.respiratory_file.sampling_frequency
        )

    with open(json_path, "w") as f:
        json.dump(sidecar, f, indent=2)
    logger.info(f"Wrote regressors JSON: {json_path}")

    # Validate row count
    if len(df) != run_data.bold_params.nscans:
        logger.warning(
            f"Regressor row count ({len(df)}) does not match Nscans "
            f"({run_data.bold_params.nscans})"
        )

    return tsv_path


def write_dataset_description(output_dir: Path, logger: logging.Logger) -> None:
    """Write a BIDS dataset_description.json to the output directory."""
    desc_path = output_dir / "dataset_description.json"
    if desc_path.exists():
        logger.debug("dataset_description.json already exists, skipping.")
        return

    from retroicorix import __version__

    desc = {
        "Name": "retroicorix",
        "BIDSVersion": "1.8.0",
        "GeneratedBy": [
            {
                "Name": "retroicorix",
                "Version": __version__,
                "Description": "RETROICOR physiological noise regressors",
            }
        ],
    }

    with open(desc_path, "w") as f:
        json.dump(desc, f, indent=2)
    logger.info(f"Wrote {desc_path}")
