# SPDX-License-Identifier: MIT
# Author: Abu Samet Ibna Haque
"""Core logic: classify parcels against a seller-configured delivery promise.

No courier API is called and no courier rate or promise is hard-coded as fact:
zone defaults are starting points the seller overrides to match the promise
they made to their own customers.
"""
from __future__ import annotations
import csv, io, json
from dataclasses import dataclass, field, asdict
from datetime import date, datetime, timedelta
from pathlib import Path

STATUS_ALIASES = {
    "delivered":"delivered","delivery done":"delivered","ডেলিভারি হয়েছে":"delivered","delivered successfully":"delivered",
    "returned":"returned","return received":"returned","ফেরত এসেছে":"returned",
    "returning":"returning","return in transit":"returning","partial return":"returning","ফেরত আসছে":"returning",
    "cancelled":"cancelled","canceled":"cancelled","বাতিল":"cancelled",
    "pending":"pending","booked":"pending","created":"pending","pickup pending":"pending",
    "picked up":"in_transit","in transit":"in_transit","on the way":"in_transit","at hub":"in_transit",
    "out for delivery":"out_for_delivery","assigned to rider":"out_for_delivery",
    "hold":"on_hold","on hold":"on_hold","held":"on_hold",
    "lost":"lost","damaged":"damaged",
}
TERMINAL={"delivered","returned","cancelled","lost","damaged"}
DEFAULT_ZONE_DAYS={"inside_dhaka":2,"suburban":3,"outside_dhaka":5,"remote":7,"default":5}

@dataclass(frozen=True)
class SlaConfig:
    zone_days: dict = field(default_factory=lambda: dict(DEFAULT_ZONE_DAYS))
    at_risk_within_days: int = 1
    stuck_after_hours: float = 48.0
    return_max_days: int = 7
    def promised_for(self, zone:str, explicit=None)->int:
        if explicit not in (None,""):
            v=int(float(explicit))
            if v<0: raise ValueError("promised_days must be >= 0")
            return v
        key=(zone or "default").strip().lower().replace(" ","_").replace("-","_")
        return int(self.zone_days.get(key, self.zone_days.get("default",5)))

@dataclass
class Parcel:
    parcel_id:str; courier:str=""; zone:str=""; dispatched_at:str=""
    status:str=""; last_update_at:str=""; delivered_at:str=""
    promised_days:object=None; cod_amount:float=0.0

@dataclass
class ParcelResult:
    parcel_id:str; courier:str; zone:str; status:str; category:str
    age_days:int; promised_days:int; days_overdue:int
    hours_since_update:float|None; cod_amount:float; reasons:list

def normalize_status(raw:str)->str:
    key=" ".join((raw or "").strip().lower().replace("_"," ").split())
    return STATUS_ALIASES.get(key, key.replace(" ","_") or "unknown")

def parse_moment(value:str)->datetime|None:
    v=(value or "").strip()
    if not v: return None
    for fmt in ("%Y-%m-%dT%H:%M:%S","%Y-%m-%d %H:%M:%S","%Y-%m-%d %H:%M","%Y-%m-%d","%d/%m/%Y","%d-%m-%Y"):
        try: return datetime.strptime(v,fmt)
        except ValueError: pass
    try: return datetime.fromisoformat(v.replace("Z","+00:00")).replace(tzinfo=None)
    except ValueError: raise ValueError(f"Unrecognised date/time: {value!r} (use YYYY-MM-DD)")

def _money(v)->float:
    if v in (None,""): return 0.0
    return float(str(v).replace(",","").replace("Tk","").strip())

def classify(parcel:Parcel, as_of:datetime, config:SlaConfig|None=None)->ParcelResult:
    cfg=config or SlaConfig()
    status=normalize_status(parcel.status)
    dispatched=parse_moment(parcel.dispatched_at)
    if dispatched is None: raise ValueError(f"Parcel {parcel.parcel_id}: dispatched_at is required")
    delivered=parse_moment(parcel.delivered_at)
    last=parse_moment(parcel.last_update_at)
    promised=cfg.promised_for(parcel.zone, parcel.promised_days)
    end=delivered or as_of
    age=max(0,(end.date()-dispatched.date()).days)
    overdue=max(0,age-promised)
    hours=None if last is None else round(max(0.0,(as_of-last).total_seconds()/3600),1)
    reasons=[]
    if status=="delivered":
        category="delivered_late" if overdue else "delivered_on_time"
        if overdue: reasons.append(f"delivered {overdue} day(s) after the {promised}-day promise")
    elif status in ("returned","cancelled","lost","damaged"):
        category=status
        if status in ("lost","damaged"): reasons.append(f"marked {status} — claim/evidence follow-up needed")
    elif status=="returning":
        category="return_overdue" if age>cfg.return_max_days else "returning"
        if category=="return_overdue": reasons.append(f"return in transit {age} days (limit {cfg.return_max_days})")
    elif overdue>0:
        category="overdue"; reasons.append(f"{overdue} day(s) past the {promised}-day promise")
    elif promised-age<=cfg.at_risk_within_days:
        category="at_risk"; reasons.append(f"due within {promised-age} day(s)")
    else:
        category="on_track"
    stuck = status not in TERMINAL and hours is not None and hours>cfg.stuck_after_hours
    if stuck:
        reasons.append(f"no status update for {hours:.0f} hours")
        if category in ("on_track","at_risk"): category="stuck"
    if status=="on_hold" and category=="on_track": category="on_hold"
    if status=="unknown": reasons.append("unrecognised status — check the courier panel wording")
    return ParcelResult(parcel.parcel_id, parcel.courier or "unknown", parcel.zone, status,
                        category, age, promised, overdue, hours, _money(parcel.cod_amount), reasons)

def analyze_parcels(parcels, as_of=None, config=None)->dict:
    cfg=config or SlaConfig()
    moment=as_of or datetime.now()
    if isinstance(moment,(str,date)) and not isinstance(moment,datetime):
        moment=parse_moment(str(moment))
    results=[classify(p,moment,cfg) for p in parcels]
    by_category={}
    for r in results: by_category[r.category]=by_category.get(r.category,0)+1
    couriers={}
    for r in results:
        c=couriers.setdefault(r.courier,{"total":0,"overdue":0,"stuck":0,"delivered":0,
            "delivered_on_time":0,"cod_at_risk":0.0,"delivery_days":[]})
        c["total"]+=1
        if r.category in ("overdue","return_overdue"): c["overdue"]+=1; c["cod_at_risk"]+=r.cod_amount
        if r.category=="stuck": c["stuck"]+=1
        if r.status=="delivered":
            c["delivered"]+=1; c["delivery_days"].append(r.age_days)
            if r.category=="delivered_on_time": c["delivered_on_time"]+=1
    for c in couriers.values():
        days=c.pop("delivery_days")
        c["on_time_rate"]=round(c["delivered_on_time"]/c["delivered"],3) if c["delivered"] else None
        c["avg_delivery_days"]=round(sum(days)/len(days),2) if days else None
        c["cod_at_risk"]=round(c["cod_at_risk"],2)
    attention=[r for r in results if r.category in
               ("overdue","return_overdue","stuck","at_risk","on_hold","lost","damaged")]
    attention.sort(key=lambda r:(-r.days_overdue, -(r.hours_since_update or 0)))
    return {"as_of":moment.date().isoformat(),"total":len(results),"by_category":by_category,
            "by_courier":couriers,"needs_attention":[asdict(r) for r in attention],
            "parcels":[asdict(r) for r in results],
            "cod_at_risk_total":round(sum(c["cod_at_risk"] for c in couriers.values()),2)}

def parcels_from_csv(text:str)->list:
    reader=csv.DictReader(io.StringIO(text))
    if not reader.fieldnames: raise ValueError("CSV has no header row")
    fields={f.strip().lower():f for f in reader.fieldnames if f}
    def get(row,*names):
        for n in names:
            if n in fields: return (row.get(fields[n]) or "").strip()
        return ""
    parcels=[]
    for i,row in enumerate(reader,2):
        pid=get(row,"parcel_id","tracking_id","consignment_id","invoice","order_id")
        if not pid: continue
        parcels.append(Parcel(parcel_id=pid,courier=get(row,"courier"),
            zone=get(row,"zone","area"),dispatched_at=get(row,"dispatched_at","dispatch_date","booked_at","created_at"),
            status=get(row,"status"),last_update_at=get(row,"last_update_at","updated_at"),
            delivered_at=get(row,"delivered_at","delivery_date"),
            promised_days=get(row,"promised_days") or None,
            cod_amount=_money(get(row,"cod_amount","cod","amount"))))
    if not parcels: raise ValueError("No parcel rows found (need a parcel_id/tracking_id column)")
    return parcels

def analyze_csv(path_or_text, as_of=None, config=None)->dict:
    p=Path(str(path_or_text))
    text=p.read_text(encoding="utf-8-sig") if p.exists() else str(path_or_text)
    return analyze_parcels(parcels_from_csv(text),as_of=as_of,config=config)

def escalation_messages(report:dict)->dict:
    """One ready-to-send message per courier, EN + BN, listing overdue/stuck parcels."""
    groups={}
    for r in report["needs_attention"]:
        if r["category"] in ("overdue","return_overdue","stuck","lost","damaged"):
            groups.setdefault(r["courier"],[]).append(r)
    out={}
    for courier,items in groups.items():
        lines=", ".join(f"{r['parcel_id']} ({r['category']}, {r['age_days']}d)" for r in items)
        out[courier]={
          "en":f"Hello {courier} support, please urgently update these parcels: {lines}. "
               f"They are past our promised delivery time or have had no update. Please confirm the current hub and expected delivery date today.",
          "bn":f"আসসালামু আলাইকুম {courier} সাপোর্ট, অনুগ্রহ করে এই পার্সেলগুলোর জরুরি আপডেট দিন: {lines}। "
               f"এগুলো প্রতিশ্রুত ডেলিভারি সময় পার করেছে অথবা অনেকক্ষণ কোনো আপডেট নেই। আজই বর্তমান হাব ও সম্ভাব্য ডেলিভারির তারিখ জানান।"}
    return out

def customer_update(result:dict, lang="en")->str:
    if lang=="bn":
        return (f"আসসালামু আলাইকুম, আপনার পার্সেল ({result['parcel_id']}) এখনো পথে আছে। "
                f"আমরা কুরিয়ারের কাছে জরুরি আপডেট চেয়েছি এবং খবর পেলেই জানাব। দেরির জন্য দুঃখিত।")
    return (f"Hello, your parcel ({result['parcel_id']}) is still on its way. "
            f"We have asked the courier for an urgent update and will inform you as soon as we hear back. Sorry for the delay.")

def render_report(report:dict, lang="en")->str:
    bn=lang=="bn"
    title="পার্সেল SLA রিপোর্ট" if bn else "Parcel SLA report"
    lines=[f"{title} — {report['as_of']}", f"{'মোট পার্সেল' if bn else 'Total parcels'}: {report['total']}"]
    for cat,count in sorted(report["by_category"].items()):
        lines.append(f"  {cat}: {count}")
    lines.append(f"{'ঝুঁকিতে থাকা COD' if bn else 'COD at risk (overdue)'}: Tk {report['cod_at_risk_total']:,.0f}")
    if report["needs_attention"]:
        lines.append("Needs attention:" if not bn else "মনোযোগ দরকার:")
        for r in report["needs_attention"]:
            why="; ".join(r["reasons"]) or r["category"]
            lines.append(f"  [{r['category']}] {r['parcel_id']} · {r['courier']} · {r['age_days']}d — {why}")
    msgs=escalation_messages(report)
    for courier,m in msgs.items():
        lines.append(f"\nEscalation → {courier}:\n{m['bn' if bn else 'en']}")
    return "\n".join(lines)

def to_json(report:dict)->str:
    return json.dumps(report,ensure_ascii=False,indent=2)
