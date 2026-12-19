import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from parcel_sla_guard import Parcel, SlaConfig, analyze_parcels, analyze_csv, normalize_status
from parcel_sla_guard.core import escalation_messages, customer_update, render_report, parse_moment
import pytest

AS_OF="2026-12-19"
def one(**kw):
    base=dict(parcel_id="P1",courier="DemoCourier",zone="inside_dhaka",
              dispatched_at="2026-12-17",status="in transit",last_update_at="2026-12-19")
    base.update(kw); return analyze_parcels([Parcel(**base)],as_of=AS_OF)["parcels"][0]

def test_delivered_on_time():
    r=one(status="delivered",delivered_at="2026-12-18"); assert r["category"]=="delivered_on_time"
def test_delivered_late():
    r=one(status="delivered",delivered_at="2026-12-19",dispatched_at="2026-12-14")
    assert r["category"]=="delivered_late" and r["days_overdue"]==3
def test_overdue():
    r=one(dispatched_at="2026-12-14"); assert r["category"]=="overdue" and r["days_overdue"]==3
def test_at_risk():
    assert one(dispatched_at="2026-12-17")["category"]=="at_risk"
def test_on_track():
    assert one(zone="remote",dispatched_at="2026-12-18")["category"]=="on_track"
def test_stuck_no_update():
    r=one(zone="remote",dispatched_at="2026-12-17",last_update_at="2026-12-16")
    assert r["category"]=="stuck"
def test_return_overdue():
    r=one(status="returning",dispatched_at="2026-12-01"); assert r["category"]=="return_overdue"
def test_returning_ok():
    assert one(status="partial return",dispatched_at="2026-12-16")["category"]=="returning"
def test_bangla_status():
    assert normalize_status("ডেলিভারি হয়েছে")=="delivered"
    assert normalize_status("Out_For_Delivery")=="out_for_delivery"
def test_explicit_promised_days():
    assert one(promised_days=1,dispatched_at="2026-12-16")["category"]=="overdue"
def test_zone_default_remote():
    assert one(zone="remote")["promised_days"]==7
def test_unknown_zone_falls_back():
    assert one(zone="mars")["promised_days"]==5
def test_lost_flagged():
    r=one(status="lost"); assert r["category"]=="lost" and r["reasons"]
def test_cod_at_risk_and_courier_summary():
    rep=analyze_parcels([Parcel("A","C1","inside_dhaka","2026-12-10","in transit","2026-12-19",cod_amount=1000),
                         Parcel("B","C1","inside_dhaka","2026-12-17","delivered","2026-12-18","2026-12-18",cod_amount=500)],as_of=AS_OF)
    assert rep["cod_at_risk_total"]==1000
    assert rep["by_courier"]["C1"]["on_time_rate"]==1.0
    assert rep["by_courier"]["C1"]["avg_delivery_days"]==1.0
def test_csv_aliases():
    rep=analyze_csv("tracking_id,courier,area,booked_at,status,cod\nX1,C,outside_dhaka,2026-12-10,in transit,700\n",as_of=AS_OF)
    assert rep["parcels"][0]["category"]=="overdue"
def test_csv_missing_rows():
    with pytest.raises(ValueError): analyze_csv("a,b\n1,2\n",as_of=AS_OF)
def test_bad_date():
    with pytest.raises(ValueError): parse_moment("not-a-date")
def test_escalation_and_customer_messages():
    rep=analyze_parcels([Parcel("A","C1","inside_dhaka","2026-12-10","in transit","2026-12-19")],as_of=AS_OF)
    msgs=escalation_messages(rep); assert "A" in msgs["C1"]["en"] and "A" in msgs["C1"]["bn"]
    assert "A" in customer_update(rep["parcels"][0],"bn")
def test_render_bn():
    rep=analyze_parcels([Parcel("A","C1","inside_dhaka","2026-12-10","in transit","2026-12-19",cod_amount=900)],as_of=AS_OF)
    assert "পার্সেল" in render_report(rep,"bn")
def test_custom_config():
    cfg=SlaConfig(zone_days={"inside_dhaka":10,"default":10})
    r=analyze_parcels([Parcel("A","C","inside_dhaka","2026-12-14","in transit","2026-12-19")],as_of=AS_OF,config=cfg)
    assert r["parcels"][0]["category"]=="on_track"
