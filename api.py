from fastapi import FastAPI
from pydantic import BaseModel
import db, agent, jobs

db.init()
app = FastAPI(title="Laptop Sales Agent")

class Msg(BaseModel):
    lead_id: str
    text: str

@app.post("/chat")
def chat(m: Msg):
    return {"reply": agent.chat(m.lead_id, m.text)}

@app.get("/report")
def report():
    return {"report": jobs.report()}
