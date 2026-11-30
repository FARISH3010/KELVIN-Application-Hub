# hook-rsa.py
# Prevent rsa CLI modules from being collected.
#
# rsa/cli.py instantiates CryptoOperation objects at MODULE LEVEL:
#     encrypt = EncryptOperation()   <- calls __init__ -> parse_cli() -> parse_args(sys.argv)
#     decrypt = DecryptOperation()
#     ...
# When PyInstaller's subprocess imports rsa.cli during "Looking for dynamic
# libraries", sys.argv contains PyInstaller's own args, which causes argparse
# to hang or raise SystemExit - printing "enter prime p:" or similar output.
#
# rsa.util has the same pattern (reads sys.argv at module level via OptionParser).
# rsa.parallel is excluded because it spawns multiprocessing workers.
excludedimports = [
    "rsa.cli",
    "rsa.util",
    "rsa.parallel",
]

