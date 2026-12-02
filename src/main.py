#!/usr/bin/env python3
"""Entry point for Universal App Runner."""

import sys
import os

# Ensure project root is on path when run as script
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def main():
    from src.ui.app import UniversalAppRunner
    app = UniversalAppRunner()
    return app.run(sys.argv)

if __name__ == "__main__":
    sys.exit(main() or 0)
