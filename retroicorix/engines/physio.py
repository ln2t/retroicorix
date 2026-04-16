"""
PhysIO engine: MATLAB script generation, execution, and output parsing.

Wraps the TAPAS PhysIO Toolbox for RETROICOR regressor computation.
"""

import logging
import subprocess
import tempfile
from pathlib import Path
from textwrap import dedent

from retroicorix.bids_utils import RunData
from retroicorix.engines.base import BaseEngine
from retroicorix.utils import ensure_trigger_column


class PhysIOEngine(BaseEngine):
    """TAPAS PhysIO Toolbox engine via MATLAB."""

    def validate_environment(self, logger: logging.Logger) -> None:
        """Verify MATLAB is accessible and PhysIO is installed."""
        # This will be called with the actual matlab_cmd from config
        pass

    def validate_matlab(self, matlab_cmd: str, logger: logging.Logger) -> None:
        """Check that MATLAB is on PATH and PhysIO is available."""
        logger.info(f"Checking MATLAB availability: {matlab_cmd}")

        try:
            result = subprocess.run(
                [matlab_cmd, "-batch", "disp('MATLAB_OK')"],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if "MATLAB_OK" not in result.stdout:
                raise RuntimeError(
                    f"MATLAB executable not responding correctly. "
                    f"stdout: {result.stdout[:500]}, stderr: {result.stderr[:500]}"
                )
        except FileNotFoundError:
            raise RuntimeError(
                f"MATLAB executable not found: '{matlab_cmd}'. "
                f"Set --matlab-cmd or ensure MATLAB is on PATH."
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError(
                "MATLAB startup timed out (120s). Check your MATLAB installation."
            )

        logger.info("MATLAB is available")

        # Check PhysIO
        logger.info("Checking TAPAS PhysIO Toolbox availability...")
        try:
            result = subprocess.run(
                [
                    matlab_cmd, "-batch",
                    "try; tapas_physio_new(); disp('PHYSIO_OK'); "
                    "catch e; disp('PHYSIO_FAIL'); disp(e.message); end",
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if "PHYSIO_OK" not in result.stdout:
                raise RuntimeError(
                    "TAPAS PhysIO Toolbox not found. "
                    "Ensure it is installed and on the MATLAB path. "
                    f"MATLAB output: {result.stdout[:500]}"
                )
        except subprocess.TimeoutExpired:
            raise RuntimeError(
                "MATLAB timed out checking PhysIO. "
                "Check your MATLAB and TAPAS installation."
            )

        logger.info("TAPAS PhysIO Toolbox is available")

    def run(
        self,
        run_data: RunData,
        config,
        output_dir: Path,
        logger: logging.Logger,
    ) -> Path:
        """Run PhysIO on a single fMRI run."""
        # Build matlab directory with task/run to avoid cross-contamination
        matlab_dir = output_dir / f"matlab_task-{run_data.task}"
        if run_data.run is not None:
            matlab_dir = output_dir / f"matlab_task-{run_data.task}_run-{run_data.run}"
        
        # Clean up if overwrite is requested
        if matlab_dir.exists() and config.overwrite:
            import shutil
            logger.debug(f"Removing existing matlab outputs: {matlab_dir}")
            shutil.rmtree(matlab_dir)
        
        matlab_dir.mkdir(parents=True, exist_ok=True)

        # Resolve trigger columns and get (possibly modified) file paths
        cardiac_path, resp_path, temp_files = self._prepare_physio_files(
            run_data, config, matlab_dir, logger
        )

        try:
            # Determine effective model orders
            cardiac_order, respiratory_order, interaction_order = (
                self._effective_orders(run_data, config, logger)
            )

            # Compute onset_slice
            onset_slice = config.onset_slice
            if onset_slice is None:
                onset_slice = run_data.bold_params.nslices // 2
                logger.debug(
                    f"Auto-computed onset_slice: {onset_slice} "
                    f"(Nslices={run_data.bold_params.nslices})"
                )
            elif onset_slice > run_data.bold_params.nslices:
                raise ValueError(
                    f"onset_slice ({onset_slice}) exceeds Nslices "
                    f"({run_data.bold_params.nslices})"
                )

            # Generate MATLAB script
            script_path = self._generate_script(
                cardiac_path=cardiac_path,
                resp_path=resp_path,
                save_dir=matlab_dir,
                bold_params=run_data.bold_params,
                onset_slice=onset_slice,
                cardiac_order=cardiac_order,
                respiratory_order=respiratory_order,
                interaction_order=interaction_order,
                config=config,
                logger=logger,
            )

            # Run MATLAB
            self._run_matlab(script_path, config.matlab_cmd, matlab_dir, logger)

            # Verify outputs exist (check matlab/ first, then matlab/physio_out/)
            output_verify_dir = matlab_dir
            regressors_path = output_verify_dir / "multiple_regressors.txt"
            physio_mat_path = output_verify_dir / "physio.mat"

            # If not found in matlab/, check physio_out/ subdirectory
            if not regressors_path.is_file():
                output_verify_dir = matlab_dir / "physio_out"
                regressors_path = output_verify_dir / "multiple_regressors.txt"
                physio_mat_path = output_verify_dir / "physio.mat"

            if not regressors_path.is_file():
                raise RuntimeError(
                    f"PhysIO did not produce multiple_regressors.txt in {matlab_dir} "
                    f"or {matlab_dir / 'physio_out'}"
                )
            if not physio_mat_path.is_file():
                raise RuntimeError(
                    f"PhysIO did not produce physio.mat in {matlab_dir} "
                    f"or {matlab_dir / 'physio_out'}"
                )

            logger.info(f"PhysIO outputs found in {output_verify_dir}")
            return output_verify_dir

        finally:
            # Clean up temporary files
            for tmp in temp_files:
                try:
                    tmp.unlink()
                except OSError:
                    pass

    def _prepare_physio_files(self, run_data, config, matlab_dir, logger):
        """
        Prepare physiological files for PhysIO.

        If trigger columns are missing, create temporary copies with
        synthetic triggers appended.

        Returns (cardiac_path, resp_path, temp_files_to_cleanup).
        """
        temp_files = []
        cardiac_path = ""
        resp_path = ""

        if run_data.cardiac_file:
            if run_data.cardiac_file.has_trigger:
                cardiac_path = str(run_data.cardiac_file.tsv_path)
            else:
                logger.warning(
                    "No trigger column in cardiac physio data. "
                    "Generating synthetic triggers."
                )
                tmp_tsv, tmp_json = ensure_trigger_column(
                    run_data.cardiac_file,
                    run_data.bold_params,
                    matlab_dir,
                    logger,
                )
                cardiac_path = str(tmp_tsv)
                temp_files.extend([tmp_tsv, tmp_json])

        if run_data.respiratory_file:
            if run_data.respiratory_file.has_trigger:
                resp_path = str(run_data.respiratory_file.tsv_path)
            else:
                logger.warning(
                    "No trigger column in respiratory physio data. "
                    "Generating synthetic triggers."
                )
                tmp_tsv, tmp_json = ensure_trigger_column(
                    run_data.respiratory_file,
                    run_data.bold_params,
                    matlab_dir,
                    logger,
                )
                resp_path = str(tmp_tsv)
                temp_files.extend([tmp_tsv, tmp_json])

        return cardiac_path, resp_path, temp_files

    def _effective_orders(self, run_data, config, logger):
        """
        Compute effective RETROICOR orders based on available modalities.

        If only one modality is present, set the missing one to 0 and
        disable interactions.
        """
        cardiac_order = config.cardiac_order
        respiratory_order = config.respiratory_order
        interaction_order = config.interaction_order

        if run_data.cardiac_file is None:
            logger.info(
                "No cardiac recording. Setting cardiac_order=0, "
                "interaction_order=0."
            )
            cardiac_order = 0
            interaction_order = 0

        if run_data.respiratory_file is None:
            logger.info(
                "No respiratory recording. Setting respiratory_order=0, "
                "interaction_order=0."
            )
            respiratory_order = 0
            interaction_order = 0

        return cardiac_order, respiratory_order, interaction_order

    def _generate_script(
        self,
        cardiac_path,
        resp_path,
        save_dir,
        bold_params,
        onset_slice,
        cardiac_order,
        respiratory_order,
        interaction_order,
        config,
        logger,
    ):
        """Generate the MATLAB .m script for PhysIO."""
        physio_cfg = config.physio

        # Handle RVT/HRV toggles
        rvt_line = (
            "physio.model.rvt.yes = struct([]);"
            if config.rvt
            else "physio.model.rvt.no = struct([]);"
        )
        hrv_line = (
            "physio.model.hrv.yes = struct([]);"
            if config.hrv
            else "physio.model.hrv.no = struct([]);"
        )

        # Handle cardiac filter
        if physio_cfg.cardiac_filter:
            cardiac_filter_line = (
                "physio.preproc.cardiac.filter.default = struct([]);"
            )
        else:
            cardiac_filter_line = "physio.preproc.cardiac.filter.no = struct([]);"

        # Handle respiratory despike
        resp_despike = "true" if physio_cfg.respiratory_despike else "false"

        # Figure output file
        fig_output = str(save_dir / "physio_diagnostic")

        # Escape backslashes for MATLAB string literals (Windows paths)
        def _esc(p):
            return str(p).replace("\\", "/")

        script = dedent(f"""\
            %% retroicorix: auto-generated PhysIO script
            physio = tapas_physio_new();

            physio.save_dir = {{'{_esc(save_dir)}'}};
            physio.log_files.vendor = 'BIDS';
            physio.log_files.cardiac = {{'{_esc(cardiac_path)}'}};
            physio.log_files.respiration = {{'{_esc(resp_path)}'}};
            physio.log_files.scan_timing = {{''}};
            physio.log_files.sampling_interval = [];
            physio.log_files.relative_start_acquisition = 0;
            physio.log_files.align_scan = '{physio_cfg.align_scan}';
            physio.scan_timing.sqpar.Nslices = {bold_params.nslices};
            physio.scan_timing.sqpar.NslicesPerBeat = [];
            physio.scan_timing.sqpar.TR = {bold_params.tr};
            physio.scan_timing.sqpar.Ndummies = 0;
            physio.scan_timing.sqpar.Nscans = {bold_params.nscans};
            physio.scan_timing.sqpar.onset_slice = {onset_slice};
            physio.scan_timing.sqpar.time_slice_to_slice = [];
            physio.scan_timing.sqpar.Nprep = [];
            physio.scan_timing.sync.method = 'scan_timing_log';
            physio.preproc.cardiac.modality = '{config.cardiac_modality}';
            {cardiac_filter_line}
            physio.preproc.cardiac.initial_cpulse_select.auto_matched.min = {physio_cfg.cardiac_initial_cpulse_select_min};
            physio.preproc.cardiac.initial_cpulse_select.auto_matched.file = 'initial_cpulse_kRpeakfile.mat';
            physio.preproc.cardiac.initial_cpulse_select.auto_matched.max_heart_rate_bpm = {physio_cfg.cardiac_max_heart_rate_bpm};
            physio.preproc.cardiac.posthoc_cpulse_select.off = struct([]);
            physio.preproc.respiratory.filter.passband = [{physio_cfg.respiratory_filter_passband[0]} {physio_cfg.respiratory_filter_passband[1]}];
            physio.preproc.respiratory.despike = {resp_despike};
            physio.model.output_multiple_regressors = 'multiple_regressors.txt';
            physio.model.output_physio = 'physio.mat';
            physio.model.orthogonalise = 'none';
            physio.model.censor_unreliable_recording_intervals = false;
            physio.model.retroicor.yes.order.c = {cardiac_order};
            physio.model.retroicor.yes.order.r = {respiratory_order};
            physio.model.retroicor.yes.order.cr = {interaction_order};
            {rvt_line}
            {hrv_line}
            physio.model.noise_rois.no = struct([]);
            physio.model.movement.no = struct([]);
            physio.model.other.no = struct([]);
            physio.verbose.level = {physio_cfg.verbose_level};
            physio.verbose.fig_output_file = '{_esc(fig_output)}';
            physio.verbose.use_tabs = false;

            %% Run
            physio = tapas_physio_main_create_regressors(physio);
        """)

        script_path = save_dir / "run_physio.m"
        script_path.write_text(script)
        logger.debug(f"Generated MATLAB script: {script_path}")
        return script_path

    def _run_matlab(self, script_path, matlab_cmd, working_dir, logger):
        """Execute the MATLAB script in headless mode."""
        cmd = [
            matlab_cmd,
            "-batch",
            f"run('{script_path}')",
        ]

        logger.info(f"Running MATLAB: {' '.join(cmd)}")

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=str(working_dir),
            timeout=600,
        )

        # Save MATLAB output to log files
        stdout_log = working_dir / "matlab_stdout.log"
        stderr_log = working_dir / "matlab_stderr.log"
        stdout_log.write_text(result.stdout)
        stderr_log.write_text(result.stderr)

        if result.returncode != 0:
            logger.error(f"MATLAB failed with exit code {result.returncode}")
            logger.error(f"MATLAB stderr: {result.stderr[:2000]}")
            raise RuntimeError(
                f"MATLAB execution failed (exit code {result.returncode}). "
                f"Check {stderr_log} for details."
            )

        logger.info("MATLAB execution completed successfully")
