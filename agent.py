import os, re, json, time, datetime as dt
import db

MODEL = os.getenv("LLM_MODEL", "claude-haiku-5-5")
SYSTEM = """You are the sales agent of an online laptop store. Ask about purpose and budget if unknown,
then recommend from CATALOGUE only, explaining why it fits. Never invent specs, prices or discounts.
Compare competitors only on facts the customer gives, and say they are unverified.
If nothing fits the budget, say so honestly. Point out contradictions and ask which is right.
To buy, the customer must type: confirm order A, B or C. Be brief and polite."""

def has(pattern, text):
    return re.search(pattern, text, re.I)

def later(days):
    return (dt.datetime.now() + dt.timedelta(days=days)).isoformat(timespec="seconds")

def pick(use, budget):
    rows = db.q("SELECT * FROM products WHERE stock>0 ORDER BY price")
    fits = [p for p in rows if not budget or p["price"] <= budget]
    exact = [p for p in fits if p["use"] == use]
    return exact[0] if exact else (fits[-1] if fits else None)

def describe(p):
    return f"{p['name']} (₹{p['price']:,}): {p['specs']}, {p['warranty']} warranty"

def extract(lid, text):
    """Deterministic lead qualification. Returns a note if the customer contradicts themselves."""
    L, t, new, note = db.lead(lid), text.replace(",", ""), {}, ""
    m = has(r"\b(\d{2,3}\s?k|\d{5,6})\b", t)
    if m and not has(r"competitor|another|other (company|store|shop)|elsewhere", t):
        v = m[1].lower().replace(" ", "")
        new["budget"] = int(v[:-1]) * 1000 if v.endswith("k") else int(v)
        if L["budget"] and L["budget"] != new["budget"]:
            note = f"Earlier your budget was ₹{L['budget']:,}; I'm now using ₹{new['budget']:,}. Correct me if not. "
    for use, pat in [("gaming", r"gam(e|ing)"), ("programming", r"program|cod(e|ing)|python|machine learning"),
                     ("student", r"student|college|study")]:
        if has(pat, text):
            new["use"] = use
            break
    for tag, pat in [("price", r"expensive|costly|cheaper"), ("competitor", r"competitor|another|elsewhere"),
                     ("discount", r"discount|\d+ ?% ?off"), ("undecided", r"not sure|later|next week|think about")]:
        if has(pat, text) and tag not in L["objections"]:
            L["objections"] += tag + " "
            new["objections"] = L["objections"]
    if new:
        db.update(lid, **new)
    return note

def policy(lid, text):
    """Hard business rules: these never depend on the LLM."""
    L = db.lead(lid)
    if has(r"\b(stop|unsubscribe|opt.?out|(do not|don't) (contact|message))\b", text):
        db.update(lid, opted_out=1, follow_at=None, status="Opted out")
        return "Understood. I've cancelled all follow-ups and won't contact you again."
    if has(r"\bhuman\b|real person|complaint|refund", text):
        db.update(lid, status="Escalated", follow_at=None)
        return "I've flagged this for a human colleague, who will take over this conversation."
    m = has(r"confirm order ([abc])\b", text)
    if m:
        p = db.q("SELECT * FROM products WHERE id=?", (m[1].upper(),))[0]
        if p["stock"] < 1:
            return f"Sorry, {p['name']} is out of stock."
        db.q("UPDATE products SET stock=stock-1 WHERE id=?", (p["id"],))
        db.update(lid, status="Converted", product=p["id"], follow_at=None)
        return f"Demo order confirmed: {describe(p)}. No payment has been taken."
    if has(r"discount|\d+ ?% ?off", text):
        return "I'm not authorised to offer discounts. I can suggest a lower-priced model or bring in a human."
    if has(r"not sure|later|next week|think about", text) and not L["opted_out"]:
        db.update(lid, status="Interested", follow_at=later(7 if "week" in text.lower() else 2))
        return "No problem. I've saved your requirements and scheduled a follow-up in this chat. Say 'stop' to cancel."

def rules_reply(lid, text):
    L = db.lead(lid)
    if not L["use"] or not L["budget"]:
        return "What will you mainly use the laptop for, and what is your budget?"
    p = pick(L["use"], L["budget"])
    if not p:
        return f"Nothing in stock fits ₹{L['budget']:,}. Our lowest model is {describe(pick(None, None) if False else db.q('SELECT * FROM products ORDER BY price')[0])}."
    db.update(lid, product=p["id"], status="Interested")
    intro = "I understand the price concern. " if has(r"expensive|cheaper|costly", text) else ""
    gap = "" if p["use"] == L["use"] else f" It is not our {L['use']} model, which costs more than your budget or is out of stock."
    return f"{intro}I suggest {describe(p)}.{gap} Type 'confirm order {p['id']}' to buy, or ask me anything."

def llm_reply(lid):
    import anthropic
    hist = db.q("SELECT role,text FROM messages WHERE lead=? ORDER BY id DESC LIMIT 20", (lid,))[::-1]
    msgs = [{"role": h["role"], "content": h["text"]} for h in hist]
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    system = f"{SYSTEM}\nCATALOGUE: {json.dumps(db.q('SELECT * FROM products'))}\nLEAD: {json.dumps(db.lead(lid))}"
    r = anthropic.Anthropic(timeout=20).messages.create(model=MODEL, max_tokens=1000, system=system, messages=msgs)
    text = "".join(b.text for b in r.content if b.type == "text")
    return text, r.usage.input_tokens, r.usage.output_tokens

def chat(lid, text):
    start, mode, tin, tout, flag = time.time(), "rules", 0, 0, ""
    db.lead(lid)
    db.say(lid, "user", text)
    note = extract(lid, text)
    reply = policy(lid, text)
    if not reply and os.getenv("ANTHROPIC_API_KEY"):
        try:
            reply, tin, tout = llm_reply(lid)
            mode = "llm"
            # Price guard: every rupee amount must come from the catalogue or the lead's budget
            allowed = {p["price"] for p in db.q("SELECT price FROM products")} | {db.lead(lid)["budget"]}
            if any(int(x.replace(",", "")) not in allowed for x in re.findall(r"₹\s?(\d[\d,]*)", reply)):
                reply, flag = None, "unverified_price"
            L = db.lead(lid)
            if L["status"] == "New" and L["use"] and L["budget"]:
                p = pick(L["use"], L["budget"])
                db.update(lid, status="Interested", product=p and p["id"])
        except Exception as e:
            reply, flag = None, f"llm_error:{type(e).__name__}"
    reply = reply or note + rules_reply(lid, text)
    db.say(lid, "assistant", reply)
    db.q("INSERT INTO metrics VALUES(?,?,?,?,?,?,?)", (db.now(), lid, mode, time.time() - start, tin, tout, flag))
    return reply
