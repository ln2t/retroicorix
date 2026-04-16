"""
CLI for retroicorix: BIDS-app wrapper for RETROICOR physiological noise modeling.
"""

import argparse
import logging
import sys
import textwrap
from pathlib import Path

from retroicorix import __version__


class Colors:
    """ANSI color codes for terminal output."""
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    END = '\033[0m'


class ColoredHelpFormatter(argparse.RawDescriptionHelpFormatter):
    """Custom formatter with colored section headers."""

    def __init__(self, prog, indent_increment=2, max_help_position=40, width=100):
        super().__init__(prog, indent_increment, max_help_position, width)

    def _format_usage(self, usage, actions, groups, prefix):
        if prefix is None:
            prefix = f'{Colors.BOLD}Usage:{Colors.END} '
        return super()._format_usage(usage, actions, groups, prefix)

    def start_section(self, heading):
        if heading:
            heading = f'{Colors.BOLD}{Colors.CYAN}{heading}{Colors.END}'
        super().start_section(heading)


class ColoredLoggingFormatter(logging.Formatter):
    """Custom logging formatter with colored level names."""

    LEVEL_COLORS = {
        logging.DEBUG: Colors.BLUE,
        logging.INFO: Colors.GREEN,
        logging.WARNING: Colors.YELLOW,
        logging.ERROR: Colors.RED,
        logging.CRITICAL: Colors.RED + Colors.BOLD,
    }

    def format(self, record):
        levelname = record.levelname
        color = self.LEVEL_COLORS.get(record.levelno, Colors.GREEN)
        record.levelname = f"{color}{levelname}{Colors.END}"
        return super().format(record)


def create_parser() -> argparse.ArgumentParser:
    """Create command-line argument parser."""

    description = textwrap.dedent(f"""
    {Colors.BOLD}{Colors.GREEN}╔══════════════════════════════════════════════════════════════════════════════╗
    ║                     retroicorix v{__version__}                                      ║
    ║           RETROICOR Physiological Noise Modeling for fMRI                    ║
    ╚══════════════════════════════════════════════════════════════════════════════╝{Colors.END}

    {Colors.BOLD}Description:{Colors.END}
      Generates RETROICOR nuisance regressors from physiological recordings
      (respiratory belt, PPG/pulse oximetry) acquired during fMRI sessions.
      Wraps the TAPAS PhysIO Toolbox behind a standardized BIDS interface.

    {Colors.BOLD}Workflow:{Colors.END}
      1. Discover physiological and BOLD data via pybids
      2. Extract scan parameters (TR, Nslices, Nscans) from BOLD data
      3. Generate synthetic triggers if missing from physio data
      4. Run PhysIO engine (MATLAB) to compute RETROICOR regressors
      5. Reformat outputs as BIDS-compliant derivatives
    """)

    epilog = textwrap.dedent(f"""
    {Colors.BOLD}{Colors.GREEN}═══════════════════════════════════════════════════════════════════════════════{Colors.END}
    {Colors.BOLD}EXAMPLES{Colors.END}
    {Colors.GREEN}═══════════════════════════════════════════════════════════════════════════════{Colors.END}

    {Colors.BOLD}Basic Usage:{Colors.END}

      {Colors.YELLOW}# Process all participants{Colors.END}
      retroicorix /data/bids /data/derivatives/retroicorix participant

      {Colors.YELLOW}# Process a single participant{Colors.END}
      retroicorix /data/bids /data/derivatives/retroicorix participant \\
          --participant-label 003

    {Colors.BOLD}Filtering by BIDS entities:{Colors.END}

      {Colors.YELLOW}# Process a specific task and session{Colors.END}
      retroicorix /data/bids /data/derivatives/retroicorix participant \\
          --participant-label 003 --task passiveMicro --session 01

      {Colors.YELLOW}# Process a specific run{Colors.END}
      retroicorix /data/bids /data/derivatives/retroicorix participant \\
          --participant-label 003 --task rest --run 1

    {Colors.BOLD}Custom RETROICOR model:{Colors.END}

      {Colors.YELLOW}# Adjust model orders{Colors.END}
      retroicorix /data/bids /data/derivatives/retroicorix participant \\
          --cardiac-order 2 --respiratory-order 3 --interaction-order 0

      {Colors.YELLOW}# Enable RVT and HRV models{Colors.END}
      retroicorix /data/bids /data/derivatives/retroicorix participant \\
          --rvt --hrv

    {Colors.BOLD}Configuration file:{Colors.END}

      {Colors.YELLOW}# Use a config file (CLI args override config values){Colors.END}
      retroicorix /data/bids /data/derivatives/retroicorix participant \\
          --config my_config.yaml

    {Colors.BOLD}{Colors.GREEN}═══════════════════════════════════════════════════════════════════════════════{Colors.END}
    {Colors.BOLD}MORE INFORMATION{Colors.END}
    {Colors.GREEN}═══════════════════════════════════════════════════════════════════════════════{Colors.END}

      Documentation:  https://github.com/arovai/retroicorix
      Report Issues:  https://github.com/arovai/retroicorix/issues
      Version:        {__version__}
    """)

    parser = argparse.ArgumentParser(
        prog="retroicorix",
        description=description,
        epilog=epilog,
        formatter_class=ColoredHelpFormatter,
        add_help=False,
    )

    # =========================================================================
    # REQUIRED ARGUMENTS
    # =========================================================================
    required = parser.add_argument_group(
        f'{Colors.BOLD}Required Arguments{Colors.END}'
    )

    required.add_argument(
        "input_dir",
        type=Path,
        metavar="INPUT_DIR",
        help="Path to the BIDS rawdata directory containing physiological "
             "recordings and BOLD data.",
    )

    required.add_argument(
        "output_dir",
        type=Path,
        metavar="OUTPUT_DIR",
        help="Path to output directory for RETROICOR derivatives.",
    )

    required.add_argument(
        "analysis_level",
        choices=["participant"],
        metavar="{participant}",
        help="Analysis level. Currently only 'participant' is supported.",
    )

    # =========================================================================
    # GENERAL OPTIONS
    # =========================================================================
    general = parser.add_argument_group(
        f'{Colors.BOLD}General Options{Colors.END}'
    )

    general.add_argument(
        "-h", "--help",
        action="help",
        default=argparse.SUPPRESS,
        help="Show this help message and exit.",
    )

    general.add_argument(
        "--version",
        action="version",
        version=f"retroicorix {__version__}",
        help="Show program version and exit.",
    )

    general.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose output (DEBUG level logging).",
    )

    general.add_argument(
        "-c", "--config",
        type=Path,
        metavar="FILE",
        help="Path to configuration file (.yaml or .yml). "
             "CLI arguments override config file settings.",
    )

    general.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing output files.",
    )

    # =========================================================================
    # BIDS ENTITY FILTERS
    # =========================================================================
    filters = parser.add_argument_group(
        f'{Colors.BOLD}BIDS Entity Filters{Colors.END}',
        "Filter which data to process based on BIDS entities."
    )

    filters.add_argument(
        "-p", "--participant-label",
        metavar="LABEL",
        dest="participant_label",
        nargs='+',
        help="Process one or more participants (without 'sub-' prefix).",
    )

    filters.add_argument(
        "-t", "--task",
        metavar="TASK",
        help="Process only this task (without 'task-' prefix).",
    )

    filters.add_argument(
        "-s", "--session",
        metavar="SESSION",
        help="Process only this session (without 'ses-' prefix).",
    )

    filters.add_argument(
        "-r", "--run",
        metavar="RUN",
        type=int,
        help="Process only this run number.",
    )

    filters.add_argument(
        "--label",
        metavar="STRING",
        help="Custom label added to all output filenames (BIDS entity).",
    )

    # =========================================================================
    # PROCESSING OPTIONS
    # =========================================================================
    processing = parser.add_argument_group(
        f'{Colors.BOLD}Processing Options{Colors.END}'
    )

    processing.add_argument(
        "--engine",
        choices=["PhysIO"],
        default=None,
        help="Processing engine for physiological noise modeling. "
             "Default: PhysIO.",
    )

    processing.add_argument(
        "--cardiac-order",
        type=int,
        metavar="N",
        default=None,
        help="Order of the cardiac RETROICOR model (Fourier harmonics). "
             "Each order produces a sine and cosine regressor. Default: 3.",
    )

    processing.add_argument(
        "--respiratory-order",
        type=int,
        metavar="N",
        default=None,
        help="Order of the respiratory RETROICOR model (Fourier harmonics). "
             "Each order produces a sine and cosine regressor. Default: 4.",
    )

    processing.add_argument(
        "--interaction-order",
        type=int,
        metavar="N",
        default=None,
        help="Order of the cardiac x respiratory interaction model. "
             "Must be <= min(cardiac-order, respiratory-order). "
             "Set to 0 to disable interactions. Default: 1.",
    )

    processing.add_argument(
        "--cardiac-modality",
        choices=["PPU", "ECG"],
        default=None,
        help="Modality of the cardiac recording. "
             "PPU = pulse oximetry/PPG; ECG = electrocardiogram. Default: PPU.",
    )

    processing.add_argument(
        "--rvt",
        action="store_true",
        default=None,
        help="Enable Respiratory Volume per Time (RVT) model.",
    )

    processing.add_argument(
        "--hrv",
        action="store_true",
        default=None,
        help="Enable Heart Rate Variability (HRV) model.",
    )

    processing.add_argument(
        "--onset-slice",
        type=int,
        metavar="N",
        default=None,
        help="Reference slice for RETROICOR phase computation. "
             "Default: Nslices / 2 (auto-computed from BOLD data).",
    )

    processing.add_argument(
        "--matlab-cmd",
        metavar="CMD",
        default=None,
        help="Command to invoke MATLAB (e.g., 'matlab' or full path). "
             "Default: matlab.",
    )

    return parser


def setup_logging(verbose: bool) -> logging.Logger:
    """Configure logging."""
    logger = logging.getLogger("retroicorix")
    level = logging.DEBUG if verbose else logging.INFO
    logger.setLevel(level)

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)
    fmt = ColoredLoggingFormatter(
        "%(asctime)s [%(levelname)-8s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(fmt)
    logger.addHandler(handler)

    return logger


def main():
    """Main entry point for CLI."""
    parser = create_parser()
    args = parser.parse_args()

    logger = setup_logging(args.verbose)
    logger.info(f"retroicorix v{__version__}")

    try:
        from retroicorix.config import build_config
        from retroicorix.pipeline import run_participant_pipeline

        config = build_config(args, logger)

        if args.analysis_level == "participant":
            run_participant_pipeline(config, logger)
        else:
            logger.error(f"Unknown analysis level: {args.analysis_level}")
            sys.exit(1)

    except KeyboardInterrupt:
        logger.error("Interrupted by user")
        sys.exit(130)
    except Exception as e:
        logger.error(f"Error: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
