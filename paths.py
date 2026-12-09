"""Where each pipeline step reads and writes."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "csv"
CLEAN_DIR = ROOT / "data" / "clean"
TABLE_DIR = ROOT / "data" / "analysis"
EVIDENCE_FILE = ROOT / "data" / "evidence.json"
HYPOTHESES_FILE = ROOT / "hypotheses.csv"
