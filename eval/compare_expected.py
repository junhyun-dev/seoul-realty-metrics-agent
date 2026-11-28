"""기대 답 둘을 맞대기 — 에이전트를 만든 쪽의 eval/raw.py로 센 값과, 만들지 않은 쪽(다른 모델)이 자기 스크립트로 따로 센 값이 같은가.

숨긴 시험 질문을 만든 쪽이 읽지 않게, 질문 글은 찍지 않고 번호 · 지표 이름 · 같음만 찍어요.
만든 쪽 기대 답은 <질문 파일 옆>/answers_test.jsonl로 남겨요(채점 때 씀).

    python3 -B eval/compare_expected.py <숨긴 폴더>/questions_test.jsonl <따로 센 답>.jsonl
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_answers  # noqa: E402
import raw  # noqa: E402


def same(a: dict, b: dict) -> bool:
    if a.get("status") != b.get("status"):
        return False
    if a["status"] != "answer":
        return True
    if "value" in a or "value" in b:
        return a.get("value") == b.get("value")
    ra = [[str(k), v] for k, v in a.get("rows", [])]
    rb = [[str(k), v] for k, v in b.get("rows", [])]
    return ra == rb if a.get("ordered") or b.get("ordered") else sorted(ra) == sorted(rb)


def main(qfile: str, other: str):
    qs = [json.loads(x) for x in Path(qfile).read_text(encoding="utf-8").splitlines() if x.strip()]
    theirs = {json.loads(x)["id"]: json.loads(x)["expected"] for x in Path(other).read_text(encoding="utf-8").splitlines() if x.strip()}
    mine, diff = [], []
    for q in qs:
        exp = make_answers.answer(q["spec"]) if q["type"] == "in_scope" else q["expected"]
        mine.append({"id": q["id"], "type": q["type"], "expected": exp, "snapshot": raw.SNAPSHOT})
        t = theirs.get(q["id"])
        ok = t is not None and same(exp, t)
        if not ok:
            diff.append((q["id"], q["type"], q.get("spec", {}).get("metric", "-")))
    out = Path(qfile).with_name("answers_test.jsonl")
    out.write_text("".join(json.dumps(m, ensure_ascii=False) + "\n" for m in mine), encoding="utf-8")
    print(f"질문 {len(qs)} · 같음 {len(qs) - len(diff)} · 다름 {len(diff)} → 만든 쪽 기대 답 {out}")
    for i, ty, m in diff:
        print(f"다름\t{i}\t{ty}\t{m}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
