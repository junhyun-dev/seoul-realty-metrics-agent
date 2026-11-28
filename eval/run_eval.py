"""질문 묶음 × 길(metrics · sql) × 되풀이를 에이전트에게 물어 결과를 한 줄씩 쌓아요. 끊겨도 다시 돌리면 이미 한 것은 건너뛰어요.

    python3 -B eval/run_eval.py --split dev --paths metrics,sql --repeats 1 [--model claude-sonnet-5-5] [--workers 3]
결과: eval/results/<split>-<model>.jsonl — 채점은 eval/grade.py
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "agent"))
import ask  # noqa: E402


SEALED = HERE.parents[1] / "sealed-test"   # 저장소 밖 — 시험용 질문 글 · 답 글은 저장소에 안 넣어요(시험 질문은 숨겨요)


def results_dir(split: str) -> Path:
    return HERE / "results" if split == "dev" else SEALED / "results"


def load(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.exists() else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev")
    ap.add_argument("--questions", help="질문 파일(기본 eval/questions_<split>.jsonl)")
    ap.add_argument("--paths", default="metrics,sql")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--model", default=ask.DEFAULT_MODEL)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--only", help="질문 번호 몇 개만(쉼표)")
    a = ap.parse_args()
    qfile = Path(a.questions) if a.questions else (HERE if a.split == "dev" else SEALED) / f"questions_{a.split}.jsonl"
    qs = load(qfile)
    if a.only:
        keep = set(a.only.split(","))
        qs = [q for q in qs if q["id"] in keep]
    out = results_dir(a.split) / f"{a.split}-{a.model}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {(r["id"], r["path"], r["rep"]) for r in load(out)}
    jobs = [(q, p, r) for q in qs for p in a.paths.split(",") for r in range(1, a.repeats + 1) if (q["id"], p, r) not in done]
    print(f"할 것 {len(jobs)} · 이미 한 것 {len(done)} → {out}")
    lock = threading.Lock()

    def one(job):
        q, p, r = job
        res = ask.ask(p, q["question"], a.model)   # 에이전트에게는 질문 글만 가요
        row = {"id": q["id"], "path": p, "rep": r, "model": a.model, "at": datetime.now().isoformat(timespec="seconds"), **res}
        with lock:
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            got = (res.get("answer") or {})
            print(f'{q["id"]} {p} {r}: {got.get("status")} {got.get("value", got.get("rows"))} · {res.get("turns")}턴 {res.get("seconds")}초', flush=True)

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        list(ex.map(one, jobs))


if __name__ == "__main__":
    main()
