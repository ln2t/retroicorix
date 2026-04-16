"""
Configuration handling for retroicorix.

Merges CLI arguments with YAML configuration file, with CLI taking precedence.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import yaml


# Defaults for all configuration values
DEFAULTS = {
    "engine": "PhysIO",
    "cardiac_order": 3,
    "respiratory_order": 4,
    "interaction_order": 1,
    "cardiac_modality": "PPU",
    "rvt": False,
    "hrv": False,
    "onset_slice": None,
    "matlab_cmd": "matlab",
    "overwrite": False,
    "verbose": False,
    # PhysIO advanced options
    "physio": {
        "respiratory_filter_passband": [0.01, 2],
        "respiratory_despike": False,
        "cardiac_filter": False,
        "cardiac_initial_cpulse_select_min": 0.4,
        "cardiac_max_heart_rate_bpm": 90,
        "align_scan": "last",
        "verbose_level": 2,
    },
}


@dataclass
class PhysIOConfig:
    """PhysIO-specific advanced configuration."""
    respiratory_filter_passband: list = field(default_factory=lambda: [0.01, 2])
    respiratory_despike: bool = False
    cardiac_filter: bool = False
    cardiac_initial_cpulse_select_min: float = 0.4
    cardiac_max_heart_rate_bpm: int = 90
    align_scan: str = "last"
    verbose_level: int = 2


@dataclass
class Config:
    """Complete retroicorix configuration."""
    input_dir: Path = Path(".")
    output_dir: Path = Path(".")
    analysis_level: str = "participant"

    # BIDS filters
    participant_label: Optional[list] = None
    task: Optional[str] = None
    session: Optional[str] = None
    run: Optional[int] = None
    label: Optional[str] = None

    # Processing options
    engine: str = "PhysIO"
    cardiac_order: int = 3
    respiratory_order: int = 4
    interaction_order: int = 1
    cardiac_modality: str = "PPU"
    rvt: bool = False
    hrv: bool = False
    onset_slice: Optional[int] = None
    matlab_cmd: str = "matlab"
    overwrite: bool = False
    verbose: bool = False

    # PhysIO advanced options
    physio: PhysIOConfig = field(default_factory=PhysIOConfig)


def load_config_file(config_path: Path) -> dict:
    """Load and return configuration from a YAML file."""
    with open(config_path, "r") as f:
        data = yaml.safe_load(f)
    return data if data else {}


def validate_config(config: Config, logger):
    """Validate configuration values and raise errors for invalid combinations."""
    if config.cardiac_order < 1:
        raise ValueError(
            f"--cardiac-order must be >= 1, got {config.cardiac_order}"
        )
    if config.respiratory_order < 1:
        raise ValueError(
            f"--respiratory-order must be >= 1, got {config.respiratory_order}"
        )
    if config.interaction_order < 0:
        raise ValueError(
            f"--interaction-order must be >= 0, got {config.interaction_order}"
        )
    max_interaction = min(config.cardiac_order, config.respiratory_order)
    if config.interaction_order > max_interaction:
        raise ValueError(
            f"--interaction-order ({config.interaction_order}) must not exceed "
            f"min(cardiac_order, respiratory_order) = {max_interaction}"
        )
    if config.onset_slice is not None and config.onset_slice < 1:
        raise ValueError(
            f"--onset-slice must be >= 1, got {config.onset_slice}"
        )
    if config.engine not in ("PhysIO",):
        raise ValueError(
            f"Unsupported engine: {config.engine}. Supported: PhysIO"
        )
    if config.cardiac_modality not in ("PPU", "ECG"):
        raise ValueError(
            f"--cardiac-modality must be 'PPU' or 'ECG', got {config.cardiac_modality}"
        )
    if not config.input_dir.is_dir():
        raise FileNotFoundError(
            f"Input directory does not exist: {config.input_dir}"
        )

    logger.debug("Configuration validated successfully")


def build_config(args, logger) -> Config:
    """
    Build a Config object by merging defaults, config file, and CLI arguments.

    Priority: CLI arguments > config file > defaults.
    """
    # Start with defaults
    file_config = {}

    # Load config file if provided
    if args.config:
        if not args.config.is_file():
            raise FileNotFoundError(
                f"Configuration file not found: {args.config}"
            )
        logger.info(f"Loading configuration from {args.config}")
        file_config = load_config_file(args.config)

    # Build PhysIO sub-config
    physio_file = file_config.get("physio", {})
    physio_defaults = DEFAULTS["physio"]
    physio_config = PhysIOConfig(
        respiratory_filter_passband=physio_file.get(
            "respiratory_filter_passband",
            physio_defaults["respiratory_filter_passband"],
        ),
        respiratory_despike=physio_file.get(
            "respiratory_despike", physio_defaults["respiratory_despike"]
        ),
        cardiac_filter=physio_file.get(
            "cardiac_filter", physio_defaults["cardiac_filter"]
        ),
        cardiac_initial_cpulse_select_min=physio_file.get(
            "cardiac_initial_cpulse_select_min",
            physio_defaults["cardiac_initial_cpulse_select_min"],
        ),
        cardiac_max_heart_rate_bpm=physio_file.get(
            "cardiac_max_heart_rate_bpm",
            physio_defaults["cardiac_max_heart_rate_bpm"],
        ),
        align_scan=physio_file.get(
            "align_scan", physio_defaults["align_scan"]
        ),
        verbose_level=physio_file.get(
            "verbose_level", physio_defaults["verbose_level"]
        ),
    )

    def _resolve(cli_val, file_key, default_key=None):
        """Return CLI value if set, else file config value, else default."""
        if cli_val is not None:
            return cli_val
        if file_key in file_config:
            return file_config[file_key]
        if default_key and default_key in DEFAULTS:
            return DEFAULTS[default_key]
        return DEFAULTS.get(file_key)

    config = Config(
        input_dir=args.input_dir.resolve(),
        output_dir=args.output_dir.resolve(),
        analysis_level=args.analysis_level,
        participant_label=args.participant_label
            if args.participant_label
            else file_config.get("participant_label"),
        task=_resolve(args.task, "task"),
        session=_resolve(args.session, "session"),
        run=_resolve(args.run, "run"),
        label=_resolve(args.label, "label"),
        engine=_resolve(args.engine, "engine"),
        cardiac_order=_resolve(args.cardiac_order, "cardiac_order"),
        respiratory_order=_resolve(args.respiratory_order, "respiratory_order"),
        interaction_order=_resolve(args.interaction_order, "interaction_order"),
        cardiac_modality=_resolve(args.cardiac_modality, "cardiac_modality"),
        rvt=_resolve(args.rvt, "rvt"),
        hrv=_resolve(args.hrv, "hrv"),
        onset_slice=_resolve(args.onset_slice, "onset_slice"),
        matlab_cmd=_resolve(args.matlab_cmd, "matlab_cmd"),
        overwrite=args.overwrite or file_config.get("overwrite", False),
        verbose=args.verbose or file_config.get("verbose", False),
        physio=physio_config,
    )

    validate_config(config, logger)

    logger.debug(f"Engine: {config.engine}")
    logger.debug(f"Cardiac order: {config.cardiac_order}")
    logger.debug(f"Respiratory order: {config.respiratory_order}")
    logger.debug(f"Interaction order: {config.interaction_order}")
    logger.debug(f"RVT: {config.rvt}, HRV: {config.hrv}")

    return config
