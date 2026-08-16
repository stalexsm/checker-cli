"""Точка входа для запуска: python main.py --workdir /path/to/project"""

import sys

from src.cli import main

if __name__ == "__main__":
    sys.exit(main())
