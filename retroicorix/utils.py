"""
Utility functions for retroicorix.

Trigger generation, MATLAB helpers, and other shared utilities.
"""

import gzip
import json
import logging
from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd

from retroicorix.bids_utils import BoldParams, PhysioFile


def ensure_trigger_column(
    physio_file: PhysioFile,
    bold_params: BoldParams,
    output_dir: Path,
    logger: logging.Logger,
) -> Tuple[Path, Path]:
    """
    Create a copy of a physio TSV with a synthetic trigger column appended.

    PhysIO requires a trigger column in the physiological data. If one is
    not present, we generate synthetic triggers based on TR and sampling
    frequency.

    Parameters
    ----------
    physio_file : PhysioFile
        The physiological recording metadata.
    bold_params : BoldParams
        BOLD scan parameters (TR, Nscans).
    output_dir : Path
        Directory to write the temporary files.
    logger : logging.Logger
        Logger instance.

    Returns
    -------
    Tuple[Path, Path]
        Paths to the new TSV.gz and JSON files with trigger column added.
    """
    logger.debug(
        f"Generating synthetic triggers for {physio_file.tsv_path.name} "
        f"(SR={physio_file.sampling_frequency} Hz, TR={bold_params.tr} s, "
        f"Nscans={bold_params.nscans})"
    )

    # Read the compressed TSV
    df = pd.read_csv(
        physio_file.tsv_path,
        sep="\t",
        header=None,
        compression="gzip",
    )

    n_samples = len(df)
    sr = physio_file.sampling_frequency
    tr = bold_params.tr
    nscans = bold_params.nscans
    start_time = physio_file.start_time

    # Generate trigger column: one pulse per volume acquisition
    trigger = np.zeros(n_samples, dtype=int)
    for i in range(nscans):
        # Time of the i-th volume relative to recording start
        vol_time = i * tr - start_time
        sample_idx = int(round(vol_time * sr))
        if 0 <= sample_idx < n_samples:
            trigger[sample_idx] = 1

    n_triggers = int(trigger.sum())
    logger.debug(f"Generated {n_triggers} synthetic trigger pulses")

    if n_triggers == 0:
        logger.warning(
            "No synthetic triggers could be placed within the recording. "
            "This may cause PhysIO to fail."
        )

    # Append trigger column
    df[len(df.columns)] = trigger

    # Write new compressed TSV
    stem = physio_file.tsv_path.name.replace(".tsv.gz", "")
    new_tsv_path = output_dir / f"{stem}_withtrigger.tsv.gz"
    with gzip.open(new_tsv_path, "wt") as f:
        df.to_csv(f, sep="\t", header=False, index=False)

    # Write updated JSON sidecar
    new_json_path = output_dir / f"{stem}_withtrigger.json"
    with open(physio_file.json_path, "r") as f:
        meta = json.load(f)

    meta["Columns"] = physio_file.columns + ["trigger"]
    with open(new_json_path, "w") as f:
        json.dump(meta, f, indent=2)

    logger.debug(f"Wrote modified physio files: {new_tsv_path.name}")
    return new_tsv_path, new_json_path
