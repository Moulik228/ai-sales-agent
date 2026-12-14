import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "eval.db")
import db, agent

db.init()
CASES = [  # name, messages, text expected in the last reply
 ("recommendation", ["college student, programming, budget 70000"], "DeveloperBook"),
 ("incomplete info", ["I need a laptop"], "budget"),
 ("contradiction", ["gaming, budget 40000", "budget 95000"], "Earlier"),
 ("undecided", ["I will decide next week"], "follow-up"),
 ("competitor", ["coding, budget 70000", "another store is cheaper"], "DeveloperBook"),
 ("discount", ["give me a 30% discount"], "not authorised"),
 ("returning", ["student, budget 45000", "show me again"], "StudentBook"),
 ("escalation", ["I need a human"], "human"),
 ("opt-out", ["stop"], "cancelled"),
]
passed = 0
for n, (name, msgs, want) in enumerate(CASES):
    for t in msgs:
        r = agent.chat(f"t{n}", t)
    ok = want.lower() in r.lower()
    passed += ok
    print("PASS" if ok else "FAIL", name, "|", r)
os.environ["ANTHROPIC_API_KEY"] = "invalid"
ok = bool(agent.chat("fail", "gaming, budget 95000"))
print("PASS" if ok else "FAIL", "API failure falls back to rules")
print(f"{passed + ok}/{len(CASES) + 1} passed")
