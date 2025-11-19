"""CLI wrapper for pdf_section_remover
"""
from __future__ import annotations

from pdf_section_remover import main


def run_cli():
    import sys

    return main(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(run_cli())
