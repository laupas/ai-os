from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("aios-runner")
except PackageNotFoundError:  # run from a checkout
    __version__ = "dev"
