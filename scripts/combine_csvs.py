"""Combine all CSV files in the project's `data/` folder into a single CSV.

Writes `data/combined_data.csv`. It aligns columns (union of all columns),
preserves rows, and adds a `source_file` column indicating origin.
"""
from pathlib import Path
import pandas as pd


def find_csv_files(data_dir: Path):
    for p in sorted(data_dir.glob('*.csv')):
        if p.name == 'combined_data.csv':
            continue
        yield p


def combine_csvs(data_dir: str = None, out_name: str = 'combined_data.csv') -> Path:
    data_dir = Path(data_dir or Path(__file__).resolve().parents[1] / 'data')
    files = list(find_csv_files(data_dir))
    if not files:
        raise RuntimeError(f'No CSV files found in {data_dir}')

    dfs = []
    for f in files:
        try:
            df = pd.read_csv(f)
        except Exception as e:
            print(f'Warning: failed to read {f}: {e}')
            continue
        df['source_file'] = f.name
        dfs.append(df)

    if not dfs:
        raise RuntimeError('No readable CSV files found')

    combined = pd.concat(dfs, ignore_index=True, sort=False)
    out_path = data_dir / out_name
    combined.to_csv(out_path, index=False)
    return out_path


if __name__ == '__main__':
    out = combine_csvs()
    print(f'Wrote combined CSV to: {out}')
