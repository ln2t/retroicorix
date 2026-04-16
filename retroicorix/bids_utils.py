"""
BIDS dataset handling and file discovery for retroicorix.
"""

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import nibabel as nib
from bids import BIDSLayout


@dataclass
class BoldParams:
    """Parameters extracted from BOLD data."""
    nifti_path: Path = Path(".")
    json_path: Path = Path(".")
    tr: float = 0.0
    nslices: int = 0
    nscans: int = 0


@dataclass
class PhysioFile:
    """A single physiological recording file."""
    tsv_path: Path = Path(".")
    json_path: Path = Path(".")
    recording: str = ""
    sampling_frequency: float = 0.0
    start_time: float = 0.0
    columns: list = field(default_factory=list)
    has_trigger: bool = False


@dataclass
class RunData:
    """All data for a single fMRI run."""
    subject: str = ""
    task: str = ""
    session: Optional[str] = None
    run: Optional[int] = None
    bold_params: Optional[BoldParams] = None
    cardiac_file: Optional[PhysioFile] = None
    respiratory_file: Optional[PhysioFile] = None


def create_layout(input_dir: Path, logger: logging.Logger) -> BIDSLayout:
    """Create a pybids BIDSLayout for the input directory."""
    logger.info(f"Indexing BIDS dataset: {input_dir}")
    layout = BIDSLayout(str(input_dir), validate=False)
    logger.info(
        f"Found {len(layout.get_subjects())} subject(s), "
        f"{len(layout.get_tasks())} task(s)"
    )
    return layout


def get_bold_params(
    layout: BIDSLayout,
    subject: str,
    task: str,
    session: Optional[str],
    run: Optional[int],
    logger: logging.Logger,
) -> Optional[BoldParams]:
    """Extract scan parameters from BOLD NIfTI and JSON sidecar."""
    filters = {
        "subject": subject,
        "task": task,
        "suffix": "bold",
        "extension": ".nii.gz",
    }
    if session:
        filters["session"] = session
    if run is not None:
        filters["run"] = run

    bold_files = layout.get(**filters)
    if not bold_files:
        logger.warning(
            f"No BOLD data found for sub-{subject} task-{task}"
            f"{f' ses-{session}' if session else ''}"
            f"{f' run-{run}' if run is not None else ''}. Skipping."
        )
        return None

    bold_file = bold_files[0]
    nifti_path = Path(bold_file.path)
    logger.debug(f"BOLD file: {nifti_path}")

    # Read NIfTI header
    img = nib.load(str(nifti_path))
    shape = img.shape
    if len(shape) < 4:
        logger.warning(
            f"BOLD data {nifti_path.name} has fewer than 4 dimensions. Skipping."
        )
        return None

    nslices = shape[2]
    nscans = shape[3]

    if nscans < 2:
        logger.warning(
            f"BOLD data {nifti_path.name} has only {nscans} volume(s). Skipping."
        )
        return None

    if nscans < 30:
        logger.warning(
            f"BOLD data {nifti_path.name} has only {nscans} volumes. "
            "PhysIO may produce unreliable results with very short scans."
        )

    # Read JSON sidecar for TR
    json_filters = dict(filters)
    json_filters["extension"] = ".json"
    json_files = layout.get(**json_filters)
    if not json_files:
        logger.warning(
            f"No BOLD JSON sidecar found for {nifti_path.name}. Skipping."
        )
        return None

    json_path = Path(json_files[0].path)
    with open(json_path, "r") as f:
        bold_meta = json.load(f)

    tr = bold_meta.get("RepetitionTime")
    if tr is None or tr <= 0:
        logger.warning(
            f"Invalid or missing RepetitionTime in {json_path.name}. Skipping."
        )
        return None

    logger.debug(f"BOLD params: TR={tr}, Nslices={nslices}, Nscans={nscans}")

    return BoldParams(
        nifti_path=nifti_path,
        json_path=json_path,
        tr=tr,
        nslices=nslices,
        nscans=nscans,
    )


def get_physio_file(
    layout: BIDSLayout,
    subject: str,
    task: str,
    session: Optional[str],
    run: Optional[int],
    recording: str,
    logger: logging.Logger,
) -> Optional[PhysioFile]:
    """Discover and read metadata for a physiological recording file."""
    filters = {
        "subject": subject,
        "task": task,
        "suffix": "physio",
        "extension": ".tsv.gz",
        "recording": recording,
    }
    if session:
        filters["session"] = session
    if run is not None:
        filters["run"] = run

    physio_files = layout.get(**filters)
    if not physio_files:
        return None

    tsv_path = Path(physio_files[0].path)
    logger.debug(f"Physio file ({recording}): {tsv_path}")

    # Find JSON sidecar
    json_filters = dict(filters)
    json_filters["extension"] = ".json"
    json_files = layout.get(**json_filters)
    if not json_files:
        logger.warning(
            f"No JSON sidecar found for {tsv_path.name}. Skipping this recording."
        )
        return None

    json_path = Path(json_files[0].path)
    with open(json_path, "r") as f:
        meta = json.load(f)

    sampling_freq = meta.get("SamplingFrequency")
    if sampling_freq is None or sampling_freq <= 0:
        logger.warning(
            f"Invalid or missing SamplingFrequency in {json_path.name}. "
            "Skipping this recording."
        )
        return None

    columns = meta.get("Columns", [])
    start_time = meta.get("StartTime", 0.0)
    has_trigger = "trigger" in columns

    return PhysioFile(
        tsv_path=tsv_path,
        json_path=json_path,
        recording=recording,
        sampling_frequency=sampling_freq,
        start_time=start_time,
        columns=columns,
        has_trigger=has_trigger,
    )


def discover_runs(
    layout: BIDSLayout,
    config,
    logger: logging.Logger,
) -> list:
    """
    Discover all subject/session/task/run combinations to process.

    Returns a list of RunData objects.
    """
    subjects = config.participant_label or layout.get_subjects()
    if not subjects:
        logger.error("No subjects found in the dataset.")
        return []

    # Validate requested subjects exist
    available_subjects = layout.get_subjects()
    for sub in subjects:
        if sub not in available_subjects:
            logger.warning(f"Subject sub-{sub} not found in dataset.")

    subjects = [s for s in subjects if s in available_subjects]

    tasks = [config.task] if config.task else layout.get_tasks()
    if not tasks:
        logger.error("No tasks found in the dataset.")
        return []

    # Validate requested task exists
    if config.task and config.task not in layout.get_tasks():
        logger.error(f"Task '{config.task}' not found in dataset.")
        return []

    runs_to_process = []

    for subject in subjects:
        # Determine sessions
        if config.session:
            sessions = [config.session]
        else:
            sessions = layout.get_sessions(subject=subject) or [None]

        for session in sessions:
            for task in tasks:
                # Determine runs
                run_filters = {"subject": subject, "task": task, "suffix": "physio"}
                if session:
                    run_filters["session"] = session
                available_runs = layout.get_runs(**run_filters) or [None]

                if config.run is not None:
                    if config.run in available_runs:
                        available_runs = [config.run]
                    else:
                        logger.warning(
                            f"Run {config.run} not found for sub-{subject} "
                            f"task-{task}"
                            f"{f' ses-{session}' if session else ''}. Skipping."
                        )
                        continue

                for run in available_runs:
                    # Get BOLD parameters
                    bold_params = get_bold_params(
                        layout, subject, task, session, run, logger
                    )
                    if bold_params is None:
                        continue

                    # Get physiological recordings
                    cardiac = get_physio_file(
                        layout, subject, task, session, run, "ppg", logger
                    )
                    respiratory = get_physio_file(
                        layout, subject, task, session, run, "resp", logger
                    )

                    if cardiac is None and respiratory is None:
                        logger.warning(
                            f"No physiological recordings found for "
                            f"sub-{subject} task-{task}"
                            f"{f' ses-{session}' if session else ''}"
                            f"{f' run-{run}' if run is not None else ''}. "
                            f"Skipping."
                        )
                        continue

                    if cardiac is None:
                        logger.warning(
                            f"Only respiratory recording found for "
                            f"sub-{subject} task-{task}. "
                            f"Processing with single modality."
                        )
                    elif respiratory is None:
                        logger.warning(
                            f"Only cardiac recording found for "
                            f"sub-{subject} task-{task}. "
                            f"Processing with single modality."
                        )

                    run_data = RunData(
                        subject=subject,
                        task=task,
                        session=session,
                        run=run,
                        bold_params=bold_params,
                        cardiac_file=cardiac,
                        respiratory_file=respiratory,
                    )
                    runs_to_process.append(run_data)

    logger.info(f"Discovered {len(runs_to_process)} run(s) to process")
    for rd in runs_to_process:
        label = f"sub-{rd.subject} task-{rd.task}"
        if rd.session:
            label += f" ses-{rd.session}"
        if rd.run is not None:
            label += f" run-{rd.run}"
        modalities = []
        if rd.cardiac_file:
            modalities.append("cardiac")
        if rd.respiratory_file:
            modalities.append("respiratory")
        logger.info(f"  {label} [{', '.join(modalities)}]")

    return runs_to_process
