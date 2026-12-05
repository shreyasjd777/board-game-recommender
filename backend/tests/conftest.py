import os
import sys
from pathlib import Path

# Tests run from anywhere: put backend/ on the import path, use the sample
# data, and never let a test reach a real retailer.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("ENABLE_SCRAPERS", "false")
os.environ["DATABASE_URL"] = ""
