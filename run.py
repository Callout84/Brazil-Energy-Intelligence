"""Electric Aurora v1.1: rebuild the static UI only; data/model checkpoint is immutable."""
import argparse
from scripts.build_frontend import build
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--skip-excel",action="store_true",help="Backward compatible: Excel is always preserved.")
    p.parse_args();build()
