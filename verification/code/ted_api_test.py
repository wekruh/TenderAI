#!/usr/bin/env python3
"""TED Search API bağlantı denemesi; çevrim içi başarı henüz doğrulanmamıştır."""
import argparse, json, pathlib, sys, urllib.request, urllib.error, ssl
try:
    import certifi
except ImportError:
    certifi = None

URL = 'https://api.ted.europa.eu/v3/notices/search'

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--query', default='classification-cpv IN (72000000, 72200000, 72210000, 48000000)')
    p.add_argument('--limit', type=int, default=100, choices=range(1,251))
    p.add_argument('--output-dir', default='api_output')
    args = p.parse_args()
    out = pathlib.Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
    payload = {'query': args.query, 'fields': ['publication-number', 'publication-date', 'notice-title', 'classification-cpv'], 'page': 1, 'limit': args.limit, 'scope': 'ALL', 'paginationMode': 'PAGE_NUMBER'}
    (out/'request.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    request = urllib.request.Request(URL, data=json.dumps(payload).encode(), headers={'Content-Type':'application/json','Accept':'application/json'}, method='POST')
    try:
        with urllib.request.urlopen(request, timeout=30, context=ssl.create_default_context(cafile=certifi.where()) if certifi else ssl.create_default_context()) as resp:
            data=resp.read(); (out/'response.json').write_bytes(data)
            print('HTTP',resp.status,'bytes',len(data),'response:',out/'response.json')
            json.loads(data)
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        if isinstance(exc, urllib.error.HTTPError):
            details = exc.read().decode('utf-8', errors='replace')
        else: details = str(exc)
        (out/'error.txt').write_text(details+'\n', encoding='utf-8')
        print('İstek başarısız:', details, file=sys.stderr); return 1
    return 0
if __name__ == '__main__': raise SystemExit(main())
