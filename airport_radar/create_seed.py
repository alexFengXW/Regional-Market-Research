"""Refresh the first-install seed from the current reviewed SQLite ledger.

This exports data; it never replaces the live database. Run only when publishing
an intentional baseline. New installations import the seed through storage.init().
"""
import json

import storage


def main():
    storage.init()
    with storage.db() as con:
        rows = [dict(row) for row in con.execute('SELECT * FROM resources ORDER BY id')]
    target = storage.ROOT / 'seed.json'
    target.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Exported {len(rows)} resources to {target.name}; the live database was not replaced.')


if __name__ == '__main__':
    main()
