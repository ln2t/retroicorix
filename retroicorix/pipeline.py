"""
Main processing pipeline for retroicorix.

Orchestrates data discovery, engine execution, and output BIDSification.
"""

import logging
from pathlib import Path

from retroicorix.bids_utils import create_layout, discover_runs, RunData
from retroicorix.config import Config
from retroicorix.engines.physio import PhysIOEngine
from retroicorix.outputs import (
    build_bids_filename,
    build_output_dir,
    reformat_regressors,
    write_dataset_description,
)


def get_engine(config: Config):
    """Return the appropriate engine instance."""
    if config.engine == "PhysIO":
        return PhysIOEngine()
    else:
        raise ValueError(f"Unsupported engine: {config.engine}")


def setup_logging_file(
    log_dir: Path,
    run_data: RunData,
    logger: logging.Logger,
) -> logging.FileHandler:
    """Set up a file handler for per-run logging."""
    log_dir.mkdir(parents=True, exist_ok=True)

    parts = [f"sub-{run_data.subject}"]
    if run_data.session:
        parts.append(f"ses-{run_data.session}")
    parts.append(f"task-{run_data.task}")
    if run_data.run is not None:
        parts.append(f"run-{run_data.run}")
    parts.append("processing.log")
    log_name = "_".join(parts)

    log_path = log_dir / log_name
    file_handler = logging.FileHandler(str(log_path), mode="w")
    file_handler.setLevel(logging.DEBUG)
    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)-8s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)
    return file_handler


def run_participant_pipeline(config: Config, logger: logging.Logger) -> None:
    """
    Run the participant-level pipeline.

    1. Validate engine environment
    2. Discover BIDS data
    3. Process each run through the engine
    4. Reformat outputs to BIDS
    """
    output_dir = config.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    log_dir = output_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    # Get and validate engine
    engine = get_engine(config)
    if isinstance(engine, PhysIOEngine):
        engine.validate_matlab(config.matlab_cmd, logger)

    # Write dataset_description.json
    write_dataset_description(output_dir, logger)

    # Discover data
    layout = create_layout(config.input_dir, logger)
    runs = discover_runs(layout, config, logger)

    if not runs:
        logger.error("No runs to process. Exiting.")
        return

    # Process each run
    successes = 0
    failures = 0

    for run_data in runs:
        run_label = _run_label(run_data)
        logger.info(f"{'='*60}")
        logger.info(f"Processing {run_label}")
        logger.info(f"{'='*60}")

        # Set up per-run file log
        file_handler = setup_logging_file(log_dir, run_data, logger)

        try:
            # Check if output already exists
            func_dir = build_output_dir(output_dir, run_data)
            filename_stem = build_bids_filename(run_data, config.label)
            tsv_path = func_dir / f"{filename_stem}.tsv"

            if tsv_path.exists() and not config.overwrite:
                logger.info(
                    f"Output already exists: {tsv_path.name}. "
                    f"Use --overwrite to reprocess. Skipping."
                )
                successes += 1
                continue

            # Prepare engine output directory
            # Note: matlab folder is now created with task/run prefix by the engine
            # to avoid cross-contamination between tasks

            # Run engine
            engine_output_dir = engine.run(
                run_data=run_data,
                config=config,
                output_dir=func_dir,
                logger=logger,
            )

            # Reformat outputs to BIDS
            reformat_regressors(
                matlab_dir=engine_output_dir,
                run_data=run_data,
                config=config,
                output_dir=output_dir,
                logger=logger,
            )

            successes += 1
            logger.info(f"Successfully processed {run_label}")

        except Exception as e:
            failures += 1
            logger.error(f"Failed to process {run_label}: {e}")
            if config.verbose:
                import traceback
                logger.debug(traceback.format_exc())

        finally:
            logger.removeHandler(file_handler)
            file_handler.close()

    # Summary
    logger.info(f"{'='*60}")
    logger.info(f"PROCESSING SUMMARY")
    logger.info(f"{'='*60}")
    logger.info(f"Total runs:  {len(runs)}")
    logger.info(f"Successes:   {successes}")
    logger.info(f"Failures:    {failures}")

    if failures > 0:
        logger.warning(
            f"{failures} run(s) failed. Check logs in {log_dir} for details."
        )


def _run_label(run_data: RunData) -> str:
    """Build a human-readable label for a run."""
    label = f"sub-{run_data.subject} task-{run_data.task}"
    if run_data.session:
        label += f" ses-{run_data.session}"
    if run_data.run is not None:
        label += f" run-{run_data.run}"
    return label
