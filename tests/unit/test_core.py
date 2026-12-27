from pathlib import Path
from engine.parser import analyze
import pytest
from pglast.parser import ParseError


@pytest.mark.parametrize(
    "name,expected",
    [
        ["index", "1"],
        ["transaction", "2"],
        ["null", "37"],
        ["check", "47"],
        ["foreign", "4"],
        ["type", "57"],
        ["volatile", "67"],
        ["timeout", "7"],
        ["drop", "78"],
        ["explicit", "10"],
        ["repeat", "79"],
        ["fresh", ""],
        ["concurrent", ""],
        ["validated", ""],
        ["quoted", "1"],
        ["newerror", "2"],
        ["reset", "7"],
        ["zero", "7"],
        ["boundary", ""],
        ["over", "7"],
        ["rollback", "7"],
        ["local", "7"],
        ["constant", ""],
        ["stable", ""],
        ["clock", "67"],
        ["suppress", ""],
        ["multi", "378"],
        ["remove", "78"],
        ["notvalid", ""],
        ["bad", "!"],
    ],
)
def test_sql(name, expected):
    sql = (Path("tests/fixtures") / (name + ".sql")).read_text()
    if expected == "!":
        with pytest.raises(ParseError):
            analyze(sql)
        return
    actual = sorted(set(int(f.rule[2:]) for f in analyze(sql).findings))
    assert "".join(map(str, actual)) == expected


def test_width():
    assert not analyze(
        "set lock_timeout=1; alter table t alter x type text",
        {("public", "t"): {"types": {"x": "character varying(10)"}}},
    ).findings
