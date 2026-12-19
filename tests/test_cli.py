import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from parcel_sla_guard.cli import main
ROOT=Path(__file__).resolve().parents[1]
def test_cli_text(capsys):
    assert main([str(ROOT/"examples/parcels.csv"),"--as-of","2026-12-19"])==0
    out=capsys.readouterr().out; assert "DEMO-002" in out and "overdue" in out
def test_cli_strict(capsys):
    assert main([str(ROOT/"examples/parcels.csv"),"--as-of","2026-12-19","--strict"])==2
def test_cli_json(capsys):
    import json; assert main([str(ROOT/"examples/parcels.csv"),"--as-of","2026-12-19","--format","json"])==0
    assert json.loads(capsys.readouterr().out)["total"]==5
def test_cli_missing_file():
    assert main(["nope.csv"])==1
