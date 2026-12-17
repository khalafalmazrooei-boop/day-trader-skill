import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import bridge
from daily import review
from starlette.testclient import TestClient


class Paper(unittest.TestCase):
    def test_markets(self):
        for ticker in ('ADX:ADIB', 'DFM:EMAAR'):
            assert 'breakout_20d' in review(ticker, [4]*30+[5])['tags']
        self.assertRaises(ValueError, review, 'NYSE:X', [4]*31)
        self.assertRaises(ValueError, review, 'DFM:X', [0]*31)

    def test_route(self):
        key = 'x'*40
        url = '/tv/'+key
        d = dict(symbol='ADX:TEST', event='PAPER_ENTRY', price=4, qty=10,
                 stop=3.9, target=4.3, pnl=0, time=int(time.time()*1000))
        with tempfile.TemporaryDirectory() as tmp, patch.object(bridge, 'db', Path(tmp)/'db'), patch.dict(os.environ, TV_TOKEN=key), TestClient(bridge.server.streamable_http_app(),base_url='http://127.0.0.1:8000') as c:
            self.assertEqual(c.post('/tv/no',json=d).status_code,403)
            for bad in [dict(time=0),dict(qty=-1),dict(event='BUY'),dict(symbol='NASDAQ:X')]:
                self.assertEqual(c.post(url,json={**d,**bad}).status_code,400)
            for expected in (201,200):
                self.assertEqual(c.post(url,json=d).status_code,expected)
            self.assertEqual(bridge.paper_events(),[d])
            r = c.post('/mcp',headers={'Accept':'application/json, text/event-stream'},
                       json=dict(jsonrpc='2.0',id=1,method='tools/call',params=dict(name='paper_events',arguments={})))
            self.assertIn('ADX:TEST',r.text)
