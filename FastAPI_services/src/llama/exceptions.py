"""Custom exceptions for the local llama.cpp integration."""


class LlamaServerError(Exception):
    """Raised when llama-server fails to start, stop, or become healthy."""


class LlamaClientError(Exception):
    """Raised when a call to llama-server's HTTP API fails or returns bad data."""
