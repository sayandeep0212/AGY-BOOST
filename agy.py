#!/usr/bin/env python3
"""AGY BOOST CLI entrypoint (`python agy.py <command>`)."""
import sys
from core.agy_boost.cli import main

if __name__ == "__main__":
    sys.exit(main())
