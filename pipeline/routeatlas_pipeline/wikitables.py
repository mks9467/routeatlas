"""Parse the "Airlines and destinations" passenger tables of Wikipedia airport articles.

Handles the {{Airport destination list}} template (2 or 3 columns) and plain wikitables.
Rows under a "Cargo" subsection are skipped. Labels such as '''Seasonal:''' apply to the
destinations that follow them in the same cell; parenthesised notes such as
"(begins 29 March 2027)" apply to the destination right before them.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class DestRow:
    airline_link: str | None
    airline_text: str
    dest_link: str | None
    dest_text: str
    seasonal: bool
    charter: bool
    begins: str | None
    ends: str | None
    resumes: str | None


HEADING = re.compile(r"^(=+)\s*(.*?)\s*\1\s*$", re.M)
SECTION_NAMES = ("airlines and destinations", "airlines & destinations")
TPL = re.compile(r"\{\{([^{}]*)\}\}")
LINK = re.compile(r"\[\[([^\[\]|]+)(?:\|([^\[\]]*))?\]\]")
LABEL = re.compile(r"(seasonal\s+charter|charter|seasonal)\s*:", re.I)
ANNOT = re.compile(r"^\s*\(([^()]*)\)")
KEEP_CONTENT = {"nowrap", "nobr", "small", "smaller", "resize", "nobold", "no wrap", "nowrap begin"}
DEST_LIST = ("airport destination list", "airport-dest-list", "airport dest list")
OPEN, CLOSE = "\x01", "\x02"

MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"], 1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})
MONTHS["sept"] = 9
SEASON_WORDS = {"early": 1, "spring": 3, "mid": 6, "summer": 6, "autumn": 9, "fall": 9, "late": 10, "winter": 12}
DATE_KEYS = {"begins": "begins", "starts": "begins", "commences": "begins", "launches": "begins",
             "resumes": "resumes", "ends": "ends", "terminates": "ends", "ceases": "ends"}


def parse_date(s: str) -> str | None:
    """'29 March 2027', 'March 29, 2027', 'March 2027', 'summer 2027', '2027' -> ISO date."""
    s = s.strip().lower()
    m = re.search(r"(\d{1,2})\s+([a-z]+)\.?,?\s+(\d{4})", s)
    if m and m.group(2) in MONTHS:
        return f"{int(m.group(3)):04d}-{MONTHS[m.group(2)]:02d}-{int(m.group(1)):02d}"
    m = re.search(r"([a-z]+)\.?\s+(\d{1,2}),?\s+(\d{4})", s)
    if m and m.group(1) in MONTHS:
        return f"{int(m.group(3)):04d}-{MONTHS[m.group(1)]:02d}-{int(m.group(2)):02d}"
    m = re.search(r"([a-z]+)\s+(\d{4})", s)
    if m and (m.group(1) in MONTHS or m.group(1) in SEASON_WORDS):
        month = MONTHS.get(m.group(1)) or SEASON_WORDS[m.group(1)]
        return f"{int(m.group(2)):04d}-{month:02d}-01"
    m = re.search(r"\b(20\d{2})\b", s)
    if m:
        return f"{m.group(1)}-01-01"
    return None


def norm_title(t: str) -> str:
    t = t.split("#", 1)[0].replace("_", " ")
    t = re.sub(r"\s+", " ", t).strip()
    return t[:1].upper() + t[1:] if t else t


def _plain(s: str) -> str:
    s = LINK.sub(lambda m: m.group(2) if m.group(2) is not None else m.group(1), s)
    s = s.replace("'''", "").replace("''", "")
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", s).strip(" ,;\n\t")


def _section(text: str) -> str | None:
    heads = list(HEADING.finditer(text))
    for i, h in enumerate(heads):
        if h.group(2).strip().lower() not in SECTION_NAMES:
            continue
        level = len(h.group(1))
        end = next((h2.start() for h2 in heads[i + 1:] if len(h2.group(1)) <= level), len(text))
        pieces, pos = [], h.end()
        subs = [h2 for h2 in heads[i + 1:] if h2.start() < end]
        skip_until = None
        for j, h2 in enumerate(subs):
            if skip_until is not None and h2.start() < skip_until:
                continue
            if "cargo" in h2.group(2).lower():
                pieces.append(text[pos:h2.start()])
                lvl = len(h2.group(1))
                nxt = next((h3.start() for h3 in subs[j + 1:] if len(h3.group(1)) <= lvl), end)
                pos = skip_until = nxt
        pieces.append(text[pos:end])
        return "".join(pieces)
    return None


def _clean(s: str) -> str:
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<ref\b[^>]*?/\s*>", "", s, flags=re.I)
    s = re.sub(r"<ref\b[^>]*>.*?</ref\s*>", "", s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?\s*>", "\n", s, flags=re.I)
    s = re.sub(r"</?(small|span|abbr|sup|sub|div|nowiki|center|b|i)\b[^>]*>", "", s, flags=re.I)
    return s


def _tpl_repl(m: re.Match) -> str:
    inner = m.group(1)
    name, _, rest = inner.partition("|")
    n = name.strip().lower().replace("_", " ")
    if n.startswith(DEST_LIST):
        return OPEN + inner + CLOSE
    if n in KEEP_CONTENT:
        return rest
    if n == "pipe":
        return "/"
    return ""


def _unwrap_templates(s: str) -> str:
    while True:
        new = TPL.sub(_tpl_repl, s)
        if new == s:
            return new
        s = new


def _split_top(s: str, sep: str = "|") -> list[str]:
    """Split on sep outside [[...]] links."""
    out, depth, cur, i = [], 0, [], 0
    while i < len(s):
        if s.startswith("[[", i):
            depth += 1
            cur.append("[[")
            i += 2
            continue
        if s.startswith("]]", i) and depth:
            depth -= 1
            cur.append("]]")
            i += 2
            continue
        if depth == 0 and s.startswith(sep, i):
            out.append("".join(cur))
            cur = []
            i += len(sep)
            continue
        cur.append(s[i])
        i += 1
    out.append("".join(cur))
    return out


def _airline(cell: str) -> tuple[str | None, str]:
    for m in LINK.finditer(cell):
        title = norm_title(m.group(1))
        if ":" in title:
            continue
        text = _plain(m.group(2)) if m.group(2) is not None else title
        return title, text or title
    return None, _plain(cell)


def _apply_annotation(note: str, row: dict) -> None:
    low = note.lower()
    if re.search(r"\bseasonal\b", low):
        row["seasonal"] = True
    if re.search(r"\bcharter\b", low):
        row["charter"] = True
    for word, field in DATE_KEYS.items():
        m = re.search(rf"\b{word}\b(.*)", low)
        if m:
            date = parse_date(m.group(1))
            if date and row[field] is None:
                row[field] = date


def _destinations(cell: str) -> list[dict]:
    rows: list[dict] = []
    label = ""
    pos = 0
    links = list(LINK.finditer(cell))
    for k, m in enumerate(links):
        before = cell[pos:m.start()]
        labels = LABEL.findall(before)
        if labels:
            label = labels[-1].lower()
        pos = m.end()
        title = norm_title(m.group(1))
        if ":" in title or not title:
            continue
        text = _plain(m.group(2)) if m.group(2) is not None else title
        row = {"dest_link": title, "dest_text": text or title, "seasonal": "seasonal" in label,
               "charter": "charter" in label, "begins": None, "ends": None, "resumes": None}
        after_end = links[k + 1].start() if k + 1 < len(links) else len(cell)
        after = cell[m.end():after_end]
        while True:
            a = ANNOT.match(after)
            if not a:
                break
            _apply_annotation(a.group(1), row)
            after = after[a.end():]
        rows.append(row)
    return rows


def _rows_from_cells(airline_cell: str, dest_cell: str) -> list[DestRow]:
    a_link, a_text = _airline(airline_cell)
    if not a_text and not a_link:
        return []
    return [DestRow(a_link, a_text, d["dest_link"], d["dest_text"], d["seasonal"], d["charter"],
                    d["begins"], d["ends"], d["resumes"]) for d in _destinations(dest_cell)]


def _template_rows(inner: str) -> list[DestRow]:
    parts = _split_top(inner)[1:]
    named, positional = {}, []
    for p in parts:
        m = re.match(r"^\s*([A-Za-z0-9_ ]+?)\s*=(.*)$", p, re.S)
        if m and "[[" not in m.group(1):
            named[m.group(1).strip().lower()] = m.group(2)
        else:
            positional.append(p)
    ncol = 3 if any(k.startswith("3rdcol") for k in named) else 2
    out = []
    for i in range(0, len(positional) - ncol + 1, ncol):
        out.extend(_rows_from_cells(positional[i], positional[i + 1]))
    return out


def _wikitable_rows(table: str) -> list[DestRow]:
    out = []
    for raw_row in re.split(r"^\s*\|-.*$", table, flags=re.M):
        cells: list[str] = []
        header = False
        for line in raw_row.splitlines():
            line = line.strip()
            if not line or line.startswith(("{|", "|}", "|+")):
                continue
            if line.startswith("!"):
                header = True
                continue
            if line.startswith("|"):
                for cell in _split_top(line[1:], "||"):
                    pieces = _split_top(cell, "|")
                    cells.append(pieces[-1] if len(pieces) > 1 and "=" in pieces[0] else cell)
            elif cells:
                cells[-1] += "\n" + line
        if header or len(cells) < 2:
            continue
        out.extend(_rows_from_cells(cells[0], cells[1]))
    return out


def parse_destinations(wikitext: str) -> list[DestRow]:
    section = _section(wikitext)
    if section is None:
        return []
    s = _unwrap_templates(_clean(section))
    rows: list[DestRow] = []
    for m in re.finditer(re.escape(OPEN) + r"(.*?)" + re.escape(CLOSE), s, re.S):
        rows.extend(_template_rows(m.group(1)))
    rest = re.sub(re.escape(OPEN) + r".*?" + re.escape(CLOSE), "", s, flags=re.S)
    for m in re.finditer(r"^\{\|.*?^\|\}", rest, re.S | re.M):
        rows.extend(_wikitable_rows(m.group(0)))
    return rows
