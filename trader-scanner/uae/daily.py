"""Read oldest-first, unadjusted daily closes. Research only."""
import json
import math
import re
import runpy
import sys
from pathlib import Path

setups = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scan.py'))['find_setups']


def review(symbol, prices):
    if not re.fullmatch(r'(ADX|DFM):[A-Z0-9_.-]{1,24}', symbol):
        raise ValueError('Use ADX: or DFM: and ticker')
    if len(prices) < 30 or any(type(x) not in (float, int) or
                              not math.isfinite(x) or x <= 0 for x in prices):
        raise ValueError('Need at least 30 positive daily closes')
    tags, stats = setups(prices)
    return dict(symbol=symbol, close=prices[-1], tags=tags, **stats)


if __name__ == '__main__':
    with open(sys.argv[1], encoding='utf8') as src:
        print(json.dumps([review(k, v) for k, v in json.load(src).items()], indent=2))
