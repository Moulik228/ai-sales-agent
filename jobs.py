import os, json, urllib.request
from collections import Counter
import db

def followups(force=False):
    """In-app follow-ups. Two attempts at most, then the lead is marked Lost."""
    sent = 0
    for L in db.q("SELECT * FROM leads WHERE opted_out=0 AND follow_at IS NOT NULL"):
        if not force and L["follow_at"] > db.now():
            continue
        if L["attempts"] >= 2:
            db.update(L["id"], status="Lost", follow_at=None)
            continue
        from agent import later
        need = f"a {L['use']} laptop" if L["use"] else "a laptop"
        db.say(L["id"], "assistant", f"Following up on your search for {need}. Any questions? Say 'stop' to opt out.")
        db.update(L["id"], attempts=L["attempts"] + 1, follow_at=later(3))
        sent += 1
    return sent

def report():
    leads, m = db.q("SELECT * FROM leads"), db.q("SELECT * FROM metrics")
    status = Counter(L["status"] for L in leads)
    obj = Counter(o for L in leads for o in L["objections"].split())
    demand = Counter(L["product"] for L in leads if L["product"])
    rate = status["Converted"] / len(leads) if leads else 0
    cost = sum(x["tokens_in"] * float(os.getenv("USD_PER_M_IN", 0)) +
               x["tokens_out"] * float(os.getenv("USD_PER_M_OUT", 0)) for x in m) / 1e6
    latency = sum(x["latency"] for x in m) / len(m) if m else 0
    advice = {"price": "Lead with lower-priced options and explain value.", "discount": "Ask management whether an approved offer is possible.",
              "competitor": "Prepare a verified comparison sheet.", "undecided": "Review follow-up timing."}
    lines = [f"# Daily sales report ({db.now()[:10]})", "All-time figures.", f"Leads: {len(leads)}. Conversion: {rate:.0%}.",
             f"Status: {dict(status)}", f"Product demand: {dict(demand)}", f"Objections: {dict(obj)}",
             f"Average latency: {latency:.2f}s. LLM cost: ${cost:.4f}. Flagged replies: {sum(bool(x['flag']) for x in m)}.",
             "## Recommended actions"] + ([f"- {advice[k]} ({n} leads)" for k, n in obj.most_common(3)] or ["- Not enough data yet."])
    lines += ["## Leads"] + [f"- {L['id']}: {L['status']}, use {L['use']}, budget {L['budget']}, product {L['product']}, "
                             f"objections: {L['objections'] or 'none'}, next follow-up {L['follow_at']}" for L in leads]
    return "\n\n".join(lines[:7]) + "\n" + "\n".join(lines[7:])

def daily():
    text = report()
    os.makedirs("reports", exist_ok=True)
    open(f"reports/{db.now()[:10]}.md", "w", encoding="utf-8").write(text)
    url = os.getenv("REPORT_WEBHOOK")  # e.g. a Slack incoming webhook
    if url:
        urllib.request.urlopen(urllib.request.Request(url, json.dumps({"text": text}).encode(),
                               {"Content-Type": "application/json"}), timeout=10)
