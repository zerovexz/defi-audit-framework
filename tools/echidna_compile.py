#!/bin/python3.12 -ISB
"""Invoke the existing pinned Crytic Compile package inside the worker jail."""
import sys

sys.path.insert(0, "/packages")
from crytic_compile.__main__ import main

main()
