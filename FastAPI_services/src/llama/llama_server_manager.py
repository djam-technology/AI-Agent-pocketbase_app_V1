"""Process management for local ``llama-server``."""

from __future__ import annotations

import logging
import os
import subprocess
import time
from typing import Optional

import requests

from .exceptions import LlamaServerError
from .llama_config import LlamaConfig

logger = logging.getLogger(__name__)


class LlamaServerManager:
    """Start, stop, and health-check a local llama-server process."""

    def __init__(self, config: LlamaConfig) -> None:
        self.config = config
        self._process: Optional[subprocess.Popen[str]] = None

    @property
    def is_process_running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def is_reachable(self, timeout: float = 2.0) -> bool:
        try:
            response = requests.get(self.config.health_url, timeout=timeout)
            return response.status_code == 200
        except requests.RequestException:
            return False

    @staticmethod
    def stop_on_port(port: int) -> None:
        """Stop any llama-server process bound to ``port`` (no-op if none)."""
        subprocess.run(
            ["pkill", "-f", f"llama-server.*--port {port}"],
            check=False,
        )
        time.sleep(0.5)

    def _server_env(self) -> dict[str, str]:
        env = os.environ.copy()
        bin_dir = str(self.config.bin_dir)
        existing = env.get("LD_LIBRARY_PATH", "")
        env["LD_LIBRARY_PATH"] = f"{bin_dir}:{existing}" if existing else bin_dir
        return env

    def start(self, *, replace_existing: bool = True) -> str:
        """Launch llama-server with ``config.model_path`` and wait until healthy.

        Args:
            replace_existing: If True, stop any server already on ``config.port``.

        Returns:
            A short status message.

        Raises:
            LlamaServerError: If launch fails or health check times out.
        """
        if replace_existing and self.is_reachable():
            logger.info("Stopping existing llama-server on port %s", self.config.port)
            self.stop_on_port(self.config.port)

        if self.is_process_running:
            self.stop(also_by_port=False)

        cfg = self.config
        argv = [
            str(cfg.server_bin),
            "-m",
            str(cfg.model_path),
            "--host",
            cfg.host,
            "--port",
            str(cfg.port),
        ]
        if cfg.mmproj_path is not None:
            argv.extend(["--mmproj", str(cfg.mmproj_path)])
        # DEVNULL avoids pipe-buffer deadlocks when llama-server is chatty.
        try:
            self._process = subprocess.Popen(
                argv,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                text=True,
                env=self._server_env(),
                cwd=str(cfg.bin_dir),
            )
        except OSError as exc:
            raise LlamaServerError(f"Failed to launch llama-server: {exc}") from exc

        deadline = time.monotonic() + cfg.start_timeout_sec
        while time.monotonic() < deadline:
            if not self.is_process_running:
                raise LlamaServerError(
                    "llama-server exited before becoming healthy. "
                    "Check LLAMA_SERVER_BIN, model path, and shared libraries."
                )
            if self.is_reachable():
                msg = (
                    f"llama-server ready at {cfg.base_url} "
                    f"(model={cfg.model_path.name}, pid={self._process.pid})"
                )
                logger.info(msg)
                return msg
            time.sleep(0.5)

        raise LlamaServerError(
            f"Timed out waiting for {cfg.health_url} after {cfg.start_timeout_sec}s. "
            "Large quants (Q8_0) are slow on CPU — increase start_timeout_sec or use Q4_K_M."
        )

    def stop(self, *, also_by_port: bool = True) -> str:
        """Stop the process started by this manager (and optionally by port)."""
        if self.is_process_running:
            assert self._process is not None
            self._process.terminate()
            try:
                self._process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self._process.kill()
                self._process.wait(timeout=5)
            self._process = None

        if also_by_port:
            self.stop_on_port(self.config.port)

        if self.is_reachable():
            return f"Warning: something still responds at {self.config.health_url}"

        return f"Stopped llama-server on port {self.config.port}."
