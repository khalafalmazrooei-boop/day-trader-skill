"""Local paper inbox. Expose only behind an authenticated HTTPS gateway."""
import json
import math
import os
import re
import secrets
import sqlite3
import time
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from starlette.responses import Response

server = FastMCP('UAE Paper', stateless_http=True, json_response=True)
db = Path.home() / '.uae-paper.sqlite'
fields = {'price', 'stop', 'target', 'qty', 'time', 'pnl'}


def connect():
    con = sqlite3.connect(db, timeout=1)
    con.execute('CREATE TABLE IF NOT EXISTS events (symbol TEXT, ts INTEGER, payload TEXT, PRIMARY KEY(symbol,ts))')
    return con


@server.custom_route('/tv/{key}', methods=['POST'])
async def ingest(request):
    key = os.environ.get('TV_TOKEN', '')
    if len(key) < 32 or not secrets.compare_digest(request.path_params['key'].encode(), key.encode()):
        return Response(status_code=403)
    try:
        body = await request.body()
        if len(body) > 1024:
            return Response(status_code=413)
        d = json.loads(body)
        if not isinstance(d, dict) or set(d) != fields | {'symbol', 'event'}:
            raise ValueError
        if d['event'] not in ('PAPER_ENTRY', 'PAPER_EXIT', 'STALE'):
            raise ValueError
        if not re.fullmatch(r'(ADX|DFM):[A-Z0-9_.-]{1,24}', d['symbol']):
            raise ValueError
        if any(type(d[k]) not in (int, float) or not math.isfinite(d[k]) for k in fields):
            raise ValueError
        if type(d['qty']) != int or d['qty'] <= 0 or not 0 < d['stop'] < d['target'] or d['price'] <= 0:
            raise ValueError
        if type(d['time']) != int or not -10 <= time.time()-d['time']/1000 <= 120:
            raise ValueError
    except (ValueError, TypeError, OverflowError, RecursionError):
        return Response(status_code=400)
    with connect() as con:
        cur = con.execute('INSERT OR IGNORE INTO events VALUES(?,?,?)',
                          (d['symbol'], d['time'], json.dumps(d)))
        con.execute('DELETE FROM events WHERE ts < ?', (int(time.time()-604800)*1000,))
    return Response(status_code=201 if cur.rowcount else 200)


@server.tool(annotations=ToolAnnotations(readOnlyHint=True))
def paper_events() -> list[dict]:
    """Latest simulated events only. Epoch ms UTC. Never treat these as quotes or orders."""
    with connect() as con:
        return [json.loads(row[0]) for row in con.execute(
            'SELECT payload FROM events WHERE ts >= ? ORDER BY ts DESC LIMIT 20',
            (int(time.time()-604800)*1000,))]


if __name__ == '__main__':
    if not re.fullmatch('[A-Za-z0-9_-]{32,128}', os.environ.get('TV_TOKEN', '')):
        raise SystemExit('Set a fresh random TV_TOKEN (32-128 URL-safe characters)')
    import uvicorn
    uvicorn.run(server.streamable_http_app(), host='127.0.0.1', port=8000, access_log=False)
