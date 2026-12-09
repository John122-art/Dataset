"""Verify, extract and relocate the training and NAVTEST PDM caches."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import tarfile


def checksum(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024**2), b''):
            h.update(block)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--split', choices=('all', 'navtrain', 'navtest'), default='all')
    parser.add_argument('--destination', type=Path, help='Parent folder for navtrain/ and navtest/')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / 'metadata/pdm_metric_cache_manifest.json').read_text())
    assert manifest['complete'], 'Cache packaging is incomplete'
    destination = (args.destination or root / 'data/pdm_metric_cache').resolve()
    selected = [c for c in manifest['caches'] if args.split in ('all', c['split'])]
    for cache in selected:
        folder = destination / cache['split']
        if folder.exists():
            raise SystemExit(f'Refusing to overwrite an existing cache directory: {folder}')
        records = root / cache['file_manifest']
        assert checksum(records) == cache['file_manifest_sha256'], records
        with gzip.open(records, 'rt') as stream:
            expected = {r['path']: r for r in map(json.loads, stream)}
        assert len(expected) == cache['files'] == cache['scenes']
        for shard in cache['shards']:
            archive = root / shard['path']
            assert archive.stat().st_size == shard['bytes'] and checksum(archive) == shard['sha256'], archive
        folder.mkdir(parents=True)
        written = set()
        prefix = f'pdm_metric_cache/{cache["split"]}/'
        metadata_names = {'metadata/' + m['name'] for m in cache['metadata']}
        for shard in cache['shards']:
            with tarfile.open(root / shard['path'], 'r|') as tar:
                for member in tar:
                    if not member.isfile() or not member.name.startswith(prefix):
                        raise ValueError(f'Unexpected archive member: {member.name}')
                    relative = member.name[len(prefix):]
                    target = (folder / relative).resolve()
                    if not target.is_relative_to(folder):
                        raise ValueError(f'Unsafe archive member: {member.name}')
                    if relative not in expected and relative not in metadata_names:
                        raise ValueError(f'Unlisted file: {relative}')
                    target.parent.mkdir(parents=True, exist_ok=True)
                    h = hashlib.sha256()
                    size = 0
                    with tar.extractfile(member) as source, target.open('xb') as dest:
                        for block in iter(lambda: source.read(1024**2), b''):
                            dest.write(block)
                            h.update(block)
                            size += len(block)
                    if relative in expected:
                        record = expected[relative]
                        assert size == record['bytes'] and h.hexdigest() == record['sha256'], target
                        assert relative not in written, relative
                        written.add(relative)
            print(f'{cache["split"]}: extracted {len(written)}/{len(expected)} cache files', flush=True)
        assert written == set(expected)
        indexed = set()
        for metadata in cache['metadata']:
            filename = folder / 'metadata' / metadata['name']
            temporary = filename.with_suffix('.csv.local.tmp')
            with filename.open() as source, temporary.open('x', newline='') as dest:
                reader = csv.DictReader(source)
                writer = csv.DictWriter(dest, fieldnames=reader.fieldnames, lineterminator='\n')
                writer.writeheader()
                for row in reader:
                    relative = row['file_name']
                    assert relative in expected and relative not in indexed, relative
                    indexed.add(relative)
                    row['file_name'] = str(folder / relative)
                    writer.writerow(row)
            temporary.replace(filename)
        assert indexed == written
        print(f'{cache["split"]}: PASS, {len(written)} files, metadata relocated to {folder}', flush=True)


if __name__ == '__main__':
    main()
