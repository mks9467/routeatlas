from pathlib import Path

from routeatlas_pipeline.wikitables import DestRow, parse_destinations

FIX = Path(__file__).parent / "fixtures"


def rows(name):
    return parse_destinations((FIX / f"wiki_{name}.txt").read_text(encoding="utf-8"))


def find(rs, airline_text=None, dest_link=None, airline_link=None):
    return [r for r in rs
            if (airline_text is None or r.airline_text == airline_text)
            and (airline_link is None or r.airline_link == airline_link)
            and (dest_link is None or r.dest_link == dest_link)]


def test_template_basic():
    rs = rows("juneau")
    assert DestRow("Alaska Airlines", "Alaska Airlines", "Ted Stevens Anchorage International Airport",
                   "Anchorage", False, False, None, None, None) in rs
    gustavus = find(rs, airline_link="Alaska Airlines", dest_link="Gustavus Airport")
    assert len(gustavus) == 1 and gustavus[0].seasonal is True


def test_nowrap_airline():
    rs = rows("juneau")
    sea = find(rs, airline_text="Alaska Seaplanes")
    assert sea and all(r.airline_link is None for r in sea)
    assert any(r.dest_link == "Haines Airport" for r in sea)
    # Gustavus is year-round for Alaska Seaplanes even though it is seasonal for Alaska Airlines
    assert find(sea, dest_link="Gustavus Airport")[0].seasonal is False


def test_refs_stripped():
    rs = rows("heathrow")
    assert find(rs, airline_link="Aegean Airlines", dest_link="Athens International Airport")
    for r in rs:
        for text in (r.airline_text, r.dest_text, r.dest_link or "", r.airline_link or ""):
            assert "<ref" not in text and "cite" not in text.lower() and "{{" not in text


def test_heathrow_is_big_and_has_ba_jfk():
    rs = rows("heathrow")
    assert len(rs) > 200
    assert find(rs, airline_link="British Airways", dest_link="John F. Kennedy International Airport")


def test_cargo_section_excluded():
    rs = rows("heathrow")
    assert not find(rs, airline_text="Korean Air Cargo")
    assert not find(rs, airline_text="Cathay Cargo")


def test_seasonal_label_scope():
    rs = rows("faro")
    cdg = find(rs, airline_link="Air France", dest_link="Charles de Gaulle Airport")
    assert cdg and cdg[0].seasonal is True
    cork = find(rs, airline_link="Aer Lingus", dest_link="Cork Airport")
    assert cork and cork[0].seasonal is False


SYNTH = """==Airlines and destinations==
===Passenger===
{{Airport destination list
| [[Example Air]] | [[Alpha Airport|Alpha]], [[Bravo Airport|Bravo]] (begins 29 March 2027)<br />{{small|[[Echo Airport|Echo]] (ends 10 January 2027)}}<br />'''Seasonal:''' [[Charlie Airport|Charlie]] (resumes June 2027)<br />'''Seasonal charter:''' [[Delta Airport|Delta]]
| [[Other Air|Other]] | '''Charter:''' [[Foxtrot Airport|Foxtrot]], [[Golf Airport|Golf]]
}}
===Cargo===
{{Airport destination list
| [[Freight Air]] | [[Alpha Airport|Alpha]]
}}
==Statistics==
"""


def test_dated_annotations():
    rs = parse_destinations(SYNTH)
    assert find(rs, dest_link="Bravo Airport")[0].begins == "2027-03-29"
    assert find(rs, dest_link="Alpha Airport", airline_link="Example Air")[0].begins is None
    assert find(rs, dest_link="Echo Airport")[0].ends == "2027-01-10"
    charlie = find(rs, dest_link="Charlie Airport")[0]
    assert charlie.resumes == "2027-06-01" and charlie.seasonal and not charlie.charter


def test_seasonal_charter_label():
    rs = parse_destinations(SYNTH)
    d = find(rs, dest_link="Delta Airport")[0]
    assert d.seasonal and d.charter
    f = find(rs, airline_text="Other")
    assert len(f) == 2 and all(r.charter and not r.seasonal for r in f)
    assert f[0].airline_link == "Other Air"


def test_cargo_excluded_synthetic():
    assert not find(parse_destinations(SYNTH), airline_link="Freight Air")


WIKITABLE = """== Airlines and destinations ==
=== Passenger ===
{| class="wikitable sortable"
! Airlines !! Destinations !! Refs
|-
| [[Example Air]] || [[Alpha Airport|Alpha]], [[Bravo Airport|Bravo]]<br>'''Seasonal:''' [[Charlie Airport|Charlie]] || <ref>x</ref>
|-
| [[Other Air]]
| [[Golf Airport|Golf]]
|
|}
== History ==
"""


def test_wikitable_form():
    rs = parse_destinations(WIKITABLE)
    assert {(r.airline_link, r.dest_link, r.seasonal) for r in rs} == {
        ("Example Air", "Alpha Airport", False), ("Example Air", "Bravo Airport", False),
        ("Example Air", "Charlie Airport", True), ("Other Air", "Golf Airport", False)}


def test_third_column_refs_ignored():
    text = """==Airlines and destinations==
{{Airport destination list
|3rdcoltitle = Refs
| [[Example Air]] | [[Alpha Airport|Alpha]] | <ref>r</ref>
| [[Other Air]] | [[Golf Airport|Golf]] | [[Some Ref Page]]
}}
"""
    rs = parse_destinations(text)
    assert {(r.airline_link, r.dest_link) for r in rs} == {("Example Air", "Alpha Airport"), ("Other Air", "Golf Airport")}


def test_no_section_gives_empty():
    assert parse_destinations("Just an article with no destinations.") == []
