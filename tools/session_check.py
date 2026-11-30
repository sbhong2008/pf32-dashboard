#!/usr/bin/env python3
"""Claude Code SessionStart 훅: PF32 시세 신선도 점검.
data/data.json 의 PF32 마지막 시세일·Investir 파일 시각·수집 상태와 data/update.log 최근 줄을 읽어,
시세가 2영업일 넘게 멈췄으면 Claude 에게 '세션 첫 작업으로 원인 점검' 컨텍스트를, 사용자에게 경고 한 줄을 준다.
네트워크 접근 없음(로컬 파일만), 실패해도 세션 시작을 막지 않는다."""
import json, sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def bdays(a, b):  # a 다음 날부터 b까지의 평일 수
    n, d = 0, a
    while d < b:
        d += timedelta(days=1)
        if d.weekday() < 5: n += 1
    return n


def main():
    today = datetime.now(timezone(timedelta(hours=9))).date()
    try:
        d = json.loads((ROOT / "data" / "data.json").read_text(encoding="utf-8"))
    except Exception as e:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": f"PF32 시세 점검 실패: data/data.json 을 읽지 못함({e})."}}, ensure_ascii=False)); return
    s = (d.get("series") or {}).get("PF32") or []
    last = date.fromisoformat(s[-1][0]) if s else None
    li = d.get("live_info") or {}
    live_d = date.fromisoformat(li["mtime"][:10]) if li.get("mtime") else None
    newest = max([x for x in (last, live_d) if x], default=None)
    lag = bdays(newest, today) if newest else 99
    log = []
    try:
        lines = (ROOT / "data" / "update.log").read_text(encoding="utf-8", errors="replace").splitlines()[-80:]
        log = [ln for ln in lines if any(k in ln for k in ("Investir", "국채 CSV", "ETag", "data.json 생성"))][-6:]
    except Exception:
        pass
    info = (f"PF32 시세 점검({today}): 국채 CSV 마지막 시세 {last} · Investir 파일 {li.get('mtime')} · "
            f"가장 최근 시세로부터 {lag}영업일 · 수집 상태 {d.get('status')} · 생성 {d.get('generated')}\n"
            + "\n".join("update.log: " + ln for ln in log))
    if lag > 2:
        ctx = ("⚠ PF32 시세가 멈춘 상태입니다. 사용자가 다른 요청을 하기 전이라도, 세션 첫 작업으로 원인을 점검해 보고하세요: "
               "git checkout data && git pull 로 Actions 최신 data 받기 → data/update.log·status 확인 → "
               "Tesouro CSV(ETag 동일이면 원본 미갱신) · Investir CSV(403/404면 update.py fetch_investir 방식 점검, 필요 시 사용자에게 수동 업로드 안내). "
               "수정은 사용자 확인 후, 커밋·푸시는 사용자가 '푸시'라고 할 때만.\n" + info)
        out = {"systemMessage": f"⚠ PF32 시세 {lag}영업일 멈춤(마지막 {newest}) — 원인 점검부터 시작합니다", "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ctx}}
    else:
        out = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "PF32 시세 정상. " + info}}
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    try: main()
    except Exception as e: print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": f"PF32 시세 점검 스크립트 오류: {e}"}}, ensure_ascii=False))
    sys.exit(0)
