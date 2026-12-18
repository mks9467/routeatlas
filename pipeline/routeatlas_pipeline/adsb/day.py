"""Process one day's tar stream into leg records, in parallel, with bounded memory."""
from __future__ import annotations

import csv
import gzip
import io
import json
import re
import sys
import tarfile
from dataclasses import astuple, fields
from multiprocessing import Pool

from .airport_index import AirportIndex
from .legs import Leg, extract_legs

PREFILTER = re.compile(rb'"flight"\s*:\s*"[A-Z]{3}\d')
BATCH = 2000
_INDEX = None


def _init(rows) -> None:
    global _INDEX
    _INDEX = AirportIndex(rows)


def _work(raw: bytes) -> list[Leg]:
    try:
        data = gzip.decompress(raw)
    except OSError:
        data = raw
    if not PREFILTER.search(data):
        return []
    try:
        obj = json.loads(data)
    except ValueError:
        return []
    return extract_legs(obj, _INDEX)


def _members(fileobj):
    tf = tarfile.open(fileobj=fileobj, mode="r|")
    for m in tf:
        if m.isfile() and "/traces/" in m.name and "trace_full_" in m.name:
            yield tf.extractfile(m).read()


def _batches(it, n):
    batch = []
    for x in it:
        batch.append(x)
        if len(batch) >= n:
            yield batch
            batch = []
    if batch:
        yield batch


def process_tar(fileobj, index_rows, workers: int = 4) -> list[Leg]:
    legs: list[Leg] = []
    if workers <= 1:
        _init(index_rows)
        for raw in _members(fileobj):
            legs.extend(_work(raw))
    else:
        with Pool(workers, initializer=_init, initargs=(index_rows,)) as pool:
            for batch in _batches(_members(fileobj), BATCH):
                for out in pool.map(_work, batch, chunksize=32):
                    legs.extend(out)
    legs.sort(key=lambda leg: (leg.hex or "", leg.off_ts))
    return legs


FIELDS = [f.name for f in fields(Leg)]


def write_legs(path, legs: list[Leg]) -> None:
    with gzip.open(path, "wt", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        for leg in legs:
            w.writerow(["" if v is None else (int(v) if isinstance(v, bool) else v) for v in astuple(leg)])


def _parse(name: str, v: str):
    if name in ("off_ts", "on_ts"):
        return float(v)
    if name in ("partial_start", "partial_end"):
        return v == "1"
    return sys.intern(v) if v else None


def read_legs(path, keep_ops: set | None = None) -> list[Leg]:
    """Read a legs file; with keep_ops, only legs flown by those operators (saves memory)."""
    out = []
    with gzip.open(path, "rt", newline="", encoding="utf-8") as f:
        r = csv.reader(f)
        header = next(r)
        op = header.index("operator")
        for row in r:
            if keep_ops is None or row[op] in keep_ops:
                out.append(Leg(**{k: _parse(k, v) for k, v in zip(header, row)}))
    return out
