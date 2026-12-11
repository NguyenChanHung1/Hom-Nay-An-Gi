"""HTTP API for the mobile app.

Engines:
  solver - deterministic MILP reference planner (always available)
  model  - fine-tuned LLM behind an OpenAI-compatible endpoint (MODEL_URL), every candidate
           is checked by the verifier; the best one is returned
  auto   - model if configured and it produced a menu that passes every check, else solver

Run:  uvicorn kitchen.api:app --host 0.0.0.0 --port 8000
"""
import json
import os
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import db, prompts, solver
from .verifier import build_plan, select_best, verify

MODEL_URL = os.environ.get("MODEL_URL", "")          # e.g. http://127.0.0.1:8080/v1/chat/completions
MODEL_NAME = os.environ.get("MODEL_NAME", "hom-nay-an-gi")
MODEL_CANDIDATES = int(os.environ.get("MODEL_CANDIDATES", "8"))

app = FastAPI(title="Hôm Nay Ăn Gì?", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class PlanRequest(BaseModel):
    target_calories: float = Field(gt=500, le=6000)
    target_protein: float = Field(gt=10, le=400)
    max_budget: float = Field(gt=10000, le=5_000_000, description="VND for the whole day")
    exclusions: list[str] = Field(default_factory=list, max_length=20)
    engine: str = Field(default="auto", pattern="^(auto|model|solver)$")
    seed: int | None = None


def call_model(request, n=1, temperature=0.0, timeout=8):
    body = {"model": MODEL_NAME, "messages": prompts.messages(request, with_table=False), "max_tokens": 400,
            "temperature": temperature, "n": n}
    req = urllib.request.Request(MODEL_URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        out = json.load(r)
    return [c["message"]["content"] for c in out["choices"]]


def best_model_menu(request):
    n = MODEL_CANDIDATES
    cands = call_model(request, n=n, temperature=0.0 if n == 1 else 0.7)
    text, v = select_best(request, cands)
    return v["reward"], text


@app.get("/health")
def health():
    return {"status": "ok", "model_configured": bool(MODEL_URL), "foods": len(db.foods()),
            "db_sha256": db.load()["sha256"]}


@app.get("/foods")
def foods():
    return [{"id": f["id"], "name": f["name_vi"], "category": f["category"], "calories": f["kcal"],
             "protein": f["protein"], "fat": f["fat"], "carb": f["carb"], "price_per_100g": f["price"],
             "tags": f["tags"]} for f in db.foods()]


_SOLVER_POOL = ThreadPoolExecutor(max_workers=4)


@app.post("/plan")
def plan(body: PlanRequest):
    request = body.model_dump(include={"target_calories", "target_protein", "max_budget", "exclusions"})
    t0 = time.perf_counter()
    output, engine, note = None, None, None
    seed = body.seed if body.seed is not None else time.time_ns() % 1_000_000
    # auto: start the fallback solver now, in parallel with the model call (which only waits on the
    # network), so a rejected model menu costs max(model, solver) instead of model + solver.
    fallback = _SOLVER_POOL.submit(solver.plan, request, seed) if body.engine == "auto" and MODEL_URL else None
    if body.engine in ("auto", "model"):
        if not MODEL_URL:
            if body.engine == "model":
                raise HTTPException(503, "Mô hình chưa được cấu hình (MODEL_URL).")
        else:
            try:
                r, cand = best_model_menu(request)
                if body.engine == "model" or r > -1.0:   # auto: only accept menus passing every check
                    output, engine = cand, "model"
                else:
                    note = "Thực đơn này do bộ giải tối ưu lập, vì các phương án của mô hình AI chưa đạt đủ mọi ràng buộc."
            except Exception as e:  # model server down / timeout
                if body.engine == "model":
                    raise HTTPException(503, f"Không gọi được mô hình: {e}")
                note = "Không gọi được mô hình, đã dùng bộ giải dự phòng."
    if output is None:
        menu = fallback.result() if fallback is not None else solver.plan(request, seed=seed)
        if menu is None:
            raise HTTPException(422, "Không tìm được thực đơn thỏa mãn yêu cầu này. "
                                     "Hãy thử tăng ngân sách, giảm protein hoặc bớt món loại trừ.")
        output, engine = solver.dumps(menu), "solver"
    try:
        result = build_plan(request, output)
    except ValueError as e:
        raise HTTPException(502, f"Mô hình trả về kết quả không hợp lệ: {e}")
    return {"request": request, "engine": engine, "note": note,
            "latency_ms": round((time.perf_counter() - t0) * 1000), **result}
