"""How every command reads an issue number and reports a refusal."""

import argparse
import sys

from .common import Refusal


def issue(text):
    """An issue number, or None for `-`, a worker with no ticket."""
    if text == "-":
        return None
    if not text.isdigit():
        raise argparse.ArgumentTypeError(f"'{text}' is not an issue number or -")
    return int(text)


def main(command):
    try:
        sys.exit(command())
    except Refusal as refusal:
        print(refusal, file=sys.stderr)
        sys.exit(refusal.code)
