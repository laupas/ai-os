from pydantic import BaseModel, ConfigDict, Field


class PythonConfig(BaseModel):
    """`run_python`: Python scripts an agent writes, run in ai-os's WebAssembly
    sandbox (`PythonSandbox`). Only agents granted the tool use it."""

    model_config = ConfigDict(use_attribute_docstrings=True)

    seconds: int = Field(default=120, ge=5, le=900)
    """How long one script may run before it is stopped."""
    memory_mb: int = Field(default=512, ge=64, le=4096)
    """The memory one script may use."""
    disk_mb: int = Field(default=200, ge=1, le=4096)
    """What one script may write: its output files and temporary files together."""
    input_mb: int = Field(default=50, ge=1, le=1024)
    """What the connector data handed to one script may add up to."""
    runs: int = Field(default=2, ge=1, le=16)
    """Scripts that run at the same time; a further one waits for a free place."""
