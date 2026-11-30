# rthook-rsa-cli.py
# PyInstaller runtime hook - loaded before any user code in the frozen exe.
#
# rsa/cli.py creates CryptoOperation instances at module level, which calls
# parse_args(sys.argv) at import time.  In the frozen environment sys.argv[0]
# is the exe path and there are no valid CLI args, so argparse prints an error
# and exits before the real application code ever runs.
#
# This hook inserts a dummy "rsa.cli" module into sys.modules BEFORE rsa.cli
# is imported so the real module's module-level code never executes.

import sys
import types

_dummy = types.ModuleType("rsa.cli")
_dummy.encrypt = None
_dummy.decrypt = None
_dummy.sign = None
_dummy.verify = None
sys.modules.setdefault("rsa.cli", _dummy)
