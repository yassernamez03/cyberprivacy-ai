# Load Arrow before Torch on Windows to avoid a native DLL initialization conflict.
import sys

if sys.platform == "win32":
    import pyarrow

    assert pyarrow.__version__
