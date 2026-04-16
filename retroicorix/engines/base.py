"""
Abstract base class for processing engines.
"""

import logging
from abc import ABC, abstractmethod
from pathlib import Path

from retroicorix.bids_utils import RunData


class BaseEngine(ABC):
    """Abstract base class for physiological noise modeling engines."""

    @abstractmethod
    def validate_environment(self, logger: logging.Logger) -> None:
        """
        Check that all required external tools are available.

        Raises RuntimeError if the environment is not ready.
        """

    @abstractmethod
    def run(
        self,
        run_data: RunData,
        config,
        output_dir: Path,
        logger: logging.Logger,
    ) -> Path:
        """
        Run the engine on a single fMRI run.

        Parameters
        ----------
        run_data : RunData
            Discovered BIDS data for this run.
        config : Config
            Full retroicorix configuration.
        output_dir : Path
            Directory where raw engine outputs should be written.
        logger : logging.Logger
            Logger instance.

        Returns
        -------
        Path
            Path to the directory containing raw engine outputs.
        """
