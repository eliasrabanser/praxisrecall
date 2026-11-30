"""
Entry point of PraxisRecall.

Allows starting the application with ``python -m praxisrecall`` and
serves as entry script of the Windows program package (AE-06).
"""

from praxisrecall.launcher import main

if __name__ == "__main__":
    raise SystemExit(main())
