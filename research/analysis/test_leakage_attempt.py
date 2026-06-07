"""Test script: simulates an accidental direct-path data read.

This script should be BLOCKED by the static scanner.
"""
import pandas as pd

# This line should trigger the static scanner violation
prices = pd.read_parquet("data/processed/prices.parquet")
print(prices.tail())
