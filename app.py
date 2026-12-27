from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from agent import AgentError, ask
from db import seed

load_dotenv()
seed()
app = FastAPI(title="AskShop")


class Turn(BaseModel):
    question: str = Field(max_length=300)
    answer: str = Field(max_length=1500)
    sql: str = Field(default="", max_length=2000)


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    history: list[Turn] = Field(default_factory=list, max_length=3)


@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.post("/api/ask")
def ask_route(body: Question):
    try:
        return ask(body.question, [t.model_dump() for t in body.history])
    except AgentError as exc:
        raise HTTPException(502, str(exc))
