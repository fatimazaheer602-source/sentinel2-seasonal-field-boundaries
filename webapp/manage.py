#!/usr/bin/env python
"""Django entry point. Run as `.venv/bin/python -I webapp/manage.py <command>`; it adds its own directory
(and nothing else) to sys.path, because -I removes the script directory."""
import os
import sys
from pathlib import Path


def main() -> None:
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "fieldsite.settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
