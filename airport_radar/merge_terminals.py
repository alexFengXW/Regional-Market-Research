"""把 terminals-*.json 合并进 country_profiles.payload.major_airports[].terminals。

    python merge_terminals.py ../.scratch/terminals/terminals-*.json
"""
import argparse, json, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'radar.sqlite3'


def load(paths):
    out = {}
    for p in paths:
        p = Path(p)
        if not p.exists():
            print(f'! 缺文件 {p}')
            continue
        data = json.loads(p.read_text(encoding='utf-8'))
        for k, v in data.items():
            out[(k or '').upper()] = v
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='+')
    args = ap.parse_args()
    terms = load(args.files)
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    hit = miss = 0
    for row in con.execute('select iso,payload from country_profiles').fetchall():
        data = json.loads(row['payload'])
        changed = False
        for a in data.get('major_airports') or []:
            if not isinstance(a, dict):
                continue
            for key in (a.get('iata'), a.get('icao')):
                k = (key or '').upper()
                if k and k in terms:
                    a['terminals'] = terms[k].get('terminals') or []
                    if terms[k].get('note'):
                        a['terminals_note'] = terms[k]['note']
                    changed = True
                    hit += 1
                    break
            else:
                miss += 1
        if changed:
            con.execute('update country_profiles set payload=?, updated_at=datetime("now") where iso=?',
                        (json.dumps(data, ensure_ascii=False), row['iso']))
    con.commit()
    print(f'匹配机场 {hit} 座，未匹配 {miss} 座')
    total = sum(len(v.get('terminals') or []) for v in terms.values())
    print(f'并入航站楼条目 {total} 条，来自 {len(terms)} 个机场键')


if __name__ == '__main__':
    raise SystemExit(main())
