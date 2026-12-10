"""
Stock Radar - Phase 2 Unattended Auto-Trading Monitor Worker (KIS VTS)
브라우저를 닫아두어도 장중 5~10분마다 자동 감시·매수·50% 분할익절·트레일링 스탑·손절 수행
- 🇰🇷 한국 정규장 (평일 09:05 ~ 15:20 KST): KRX 60일 퀀트 + 장중 단타 타이밍 + AI 뉴스 필터
- 🇺🇸 미국 정규장 (화~토 00:00~05:50, 월~금 23:35~23:59 KST): 미국 60일 퀀트 + 5분봉 타이밍 + AI 뉴스 필터
- 체결/손절/악재 차단 시 텔레그램 봇 실시간 알림 발송

실행 방법:
  python autotrader_worker.py               # 기본 Dry-Run 안전 모드
  python autotrader_worker.py --live-vts    # 한국투자증권 모의투자 계좌(VTS) 실제 무인 주문
  python autotrader_worker.py --force-kr    # 장외 테스트용 국내 강제 스캔
  python autotrader_worker.py --force-us    # 장외 테스트용 미국 강제 스캔
"""

import argparse
import concurrent.futures
import os
import sys
from datetime import datetime, timedelta, timezone
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from src.auto_trader import (
    fetch_kr_intraday_indices,
    load_autotrader_config,
    load_hwm_state,
    load_trade_logs,
    record_daily_equity_snapshot,
    run_trading_cycle,
    run_us_trading_cycle,
    save_hwm_state,
    send_telegram_alert,
)

KST = timezone(timedelta(hours=9))


def detect_active_market(now_kst: datetime) -> str | None:
    """현재 한국 시각(KST) 기준 정규장 열려 있는 시장 반환 ('KR', 'US', 또는 None)"""
    wd = now_kst.weekday()  # 0=월 ... 6=일
    hm = now_kst.hour * 100 + now_kst.minute

    # 🇰🇷 한국 정규장: 월~금 09:05 ~ 15:20
    if wd <= 4 and 905 <= hm <= 1520:
        return "KR"
    # 🇺🇸 미국 정규장: 월~금 23:35 ~ 23:59 또는 화~토 00:00 ~ 05:50
    if (wd <= 4 and hm >= 2335) or (1 <= wd <= 5 and hm <= 550):
        return "US"
    return None


def scan_krx_candidates_headless() -> list:
    """헤드리스 워커용 국내주식 60일 실측 퀀트 병렬 스캐너"""
    from src.naver_collector import fetch_top_rising_stocks, fetch_top_volume_stocks
    from src.krx_collector import get_stock_ohlcv, get_investor_net_purchases
    from src.technical_analysis import compute_technical_indicators, analyze_stock_signals
    from src.quant_scorer import calculate_quant_score
    from src.prediction_model import predictor

    df_r = fetch_top_rising_stocks(limit=40)
    df_v = fetch_top_volume_stocks(limit=25)
    frames = []
    if df_r is not None and not df_r.empty:
        swing = df_r[(df_r["change_rate"] >= 1.5) & (df_r["change_rate"] <= 18.0)].head(18)
        frames.append(swing if not swing.empty else df_r.head(15))
    if df_v is not None and not df_v.empty:
        frames.append(df_v.head(15))
    if not frames:
        return []
    pool = pd.concat(frames).drop_duplicates(subset=["code"]).head(20)
    records = pool.to_dict("records")

    def _eval_one(row):
        code = str(row.get("code", "")).strip()
        if not code:
            return None
        try:
            ohlcv = get_stock_ohlcv(code, days=60)
            if ohlcv is None or ohlcv.empty or len(ohlcv) < 20:
                return None
            ohlcv_ind = compute_technical_indicators(ohlcv)
            signals = analyze_stock_signals(ohlcv_ind)
            inv_df = get_investor_net_purchases(code, days=15)
            item_dict = {
                "change_rate": float(row.get("change_rate", 0.0)),
                "trade_value_억": float(row.get("trade_value_억", 0.0)),
                "days_since_listing": int(row.get("days_since_listing", 90)),
            }
            q_res = calculate_quant_score(item_dict, signals, inv_df, strategy="단타")
            p_res = predictor.predict_probability(ohlcv_ind, quant_score=q_res["total_score"])
            return {
                "code": code,
                "name": str(row.get("name", "")),
                "market": row.get("market", ""),
                "price": int(float(row.get("price", 0))),
                "change_rate": float(row.get("change_rate", 0.0)),
                "grade": q_res["grade"],
                "total_score": q_res["total_score"],
                "upside_prob": p_res["upside_probability"],
            }
        except Exception:
            return None

    cands = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for f in [ex.submit(_eval_one, r) for r in records]:
            try:
                res = f.result(timeout=7.0)
                if res:
                    cands.append(res)
            except Exception:
                pass
    cands.sort(key=lambda x: (x.get("total_score", 0), x.get("upside_prob", 0)), reverse=True)
    return cands


def format_alert_message(market: str, res: dict) -> str:
    from src.kis_broker import get_trading_mode
    if res.get("dry_run"):
        mode_lbl = "🧪 시뮬레이션"
    elif get_trading_mode() == "LIVE":
        mode_lbl = "🔴 실전 LIVE"
    else:
        mode_lbl = "🛡️ 모의 VTS"
    mkt_lbl = "🇺🇸 미국" if market == "US" else "🇰🇷 국내"

    has_buys = bool(res.get("buys"))
    has_sells = bool(res.get("sells"))
    if has_buys and has_sells:
        top_tag = "🟢🔴 [매수·매도]"
    elif has_buys:
        top_tag = "🟢 [매수]"
    elif has_sells:
        top_tag = "🔴 [매도]"
    else:
        top_tag = "📢 [주요알림]"

    reg = res.get("regime") or {}
    lines = [f"<b>{top_tag} {mkt_lbl} · {mode_lbl}</b>"]
    if reg:
        lines.append(f"🌦️ <b>시장 국면</b>: {reg.get('label', '')} (VIX {reg.get('vix', '-')})")
    kr_idx = res.get("kr_indices") or {}
    if market == "KR" and (kr_idx.get("kospi_pct") is not None or kr_idx.get("kosdaq_pct") is not None):
        kp_s = f"{kr_idx['kospi_pct']:+.2f}%" if kr_idx.get("kospi_pct") is not None else "N/A"
        kq_s = f"{kr_idx['kosdaq_pct']:+.2f}%" if kr_idx.get("kosdaq_pct") is not None else "N/A"
        lines.append(f"📉 <b>국내 지수</b>: KOSPI {kp_s} / KOSDAQ {kq_s}")
    for ch in res.get("chased", []):
        lines.append(f"⚡ <b>미체결 자동 추격</b>: {ch.get('name')}({ch.get('code')}) {ch.get('qty')}주 → ${ch.get('new_price', 0):.2f} ({ch.get('status')})")
    for s in res.get("sells", []):
        lines.append(f"🔴 <b>매도</b>: {s['name']}({s['code']}) {s['qty']}주 — {s['reason']}")
    for b in res.get("buys", []):
        lines.append(
            f"🟢 <b>매수</b>: {b['name']}({b['code']}) {b['qty']}주 | "
            f"{b.get('committee_badge', '')} | {b.get('sizing_note', '')}"
        )
    for nb in res.get("news_blocked", []):
        lines.append(f"🚨 <b>뉴스 VETO 차단</b>: {nb['name']}({nb['code']}) — {nb.get('news_reason', '')}")
    if res.get("blocked_reason"):
        lines.append(f"⛔ {res['blocked_reason']}")
        summ = res.get("summary") or {}
        if summ:
            ev_rt = summ.get("eval_profit_rate")
            if ev_rt is not None:
                lines.append(f"📊 <b>계좌 평가수익률</b>: {float(ev_rt):+.2f}% (오늘 동일 사유 알림은 1회만 발송)")
    return "\n".join(lines)


def _should_send_blocked_only_alert(market: str, blocked_reason: str, now_kst: datetime) -> bool:
    """매매 체결 없이 '차단 사유'만 반복될 때 같은 날 동일 유형 사유 알림은 1회만 발송 (괄호 안 변동 수치 제외)"""
    try:
        today = now_kst.strftime("%Y-%m-%d")
        # 괄호 안 실시간 지수/수치 변동으로 인한 중복 키 생성 방지 (예: '국내 지수 실시간 급락 브레이크 발동')
        reason_norm = str(blocked_reason).split("(")[0].split("—")[0].strip()
        dedup_key = f"{today}:{market}:{reason_norm}"
        hwm = load_hwm_state()
        dedup = hwm.get("_alert_dedup")
        if not isinstance(dedup, dict):
            dedup = {}
        # 어제 이전 기록 정리
        dedup = {k: v for k, v in dedup.items() if str(k).startswith(today + ":")}
        if dedup_key in dedup:
            return False
        dedup[dedup_key] = now_kst.strftime("%H:%M:%S")
        hwm["_alert_dedup"] = dedup
        save_hwm_state(hwm)
        return True
    except Exception:
        return True


def _is_closing_report_window(market: str, now_kst: datetime) -> bool:
    """장 마감 결산 리포트 발송 시간대 판별 (국내 15:08~15:25 / 미국 05:38~05:55 KST)"""
    hm = now_kst.hour * 100 + now_kst.minute
    if str(market).upper() == "US":
        return 538 <= hm <= 555
    return 1508 <= hm <= 1525


def format_daily_closing_report(market: str, snap: dict, res: dict, now_kst: datetime) -> str:
    """하루 1회 장 마감 종합 결산 리포트 포맷팅"""
    from src.kis_broker import get_trading_mode
    mkt = str(market or "KR").upper()
    mode_lbl = "🔴 실전 LIVE" if get_trading_mode() == "LIVE" else "🛡️ 모의 VTS"
    mkt_lbl = "🇺🇸 미국" if mkt == "US" else "🇰🇷 국내"
    today = now_kst.strftime("%Y-%m-%d")

    lines = [f"<b>📊 [일일 마감 결산] {mkt_lbl} · {mode_lbl} ({today})</b>"]

    # 1. 국내장 마감 지수
    if mkt == "KR":
        kr_idx = (res.get("kr_indices") if isinstance(res, dict) else None) or fetch_kr_intraday_indices()
        if kr_idx.get("kospi_pct") is not None or kr_idx.get("kosdaq_pct") is not None:
            kp_s = f"{kr_idx['kospi_pct']:+.2f}%" if kr_idx.get("kospi_pct") is not None else "N/A"
            kq_s = f"{kr_idx['kosdaq_pct']:+.2f}%" if kr_idx.get("kosdaq_pct") is not None else "N/A"
            lines.append(f"📉 <b>마감 지수</b>: KOSPI {kp_s} / KOSDAQ {kq_s}")

    # 2. 계좌 총평가 & 현금 비중 & 누적 MDD
    tot_eval = int(snap.get("total_eval_krw", 0))
    cash_krw = int(snap.get("cash_krw", 0))
    stock_krw = int(snap.get("stock_eval_krw", 0))
    cash_pct = (cash_krw / tot_eval * 100.0) if tot_eval > 0 else 0.0
    ev_pf = int(snap.get("eval_profit_krw", 0))
    ev_rt = float(snap.get("eval_profit_rate", 0.0))
    mdd = float(snap.get("mdd_pct", 0.0))
    h_cnt = int(snap.get("holdings_count", 0))

    lines.append(f"💰 <b>총 평가자산</b>: {tot_eval:,}원 (현금 {cash_krw:,}원 · {cash_pct:.1f}% / 주식 {stock_krw:,}원)")
    lines.append(f"📈 <b>보유 현황</b>: {h_cnt}종목 · 평가손익 {ev_pf:+,}원 ({ev_rt:+.2f}%) · 누적 MDD {mdd:+.2f}%")

    # 3. 금일 체결 요약 (매수 / 익절 / 손절)
    buys_cnt = sells_tp = sells_sl = sells_other = 0
    try:
        for row in load_trade_logs():
            if not str(row.get("timestamp", "")).startswith(today):
                continue
            if "성공" not in str(row.get("status", "")):
                continue
            row_is_us = "US" in str(row.get("mode", "")).upper()
            if (mkt == "US" and not row_is_us) or (mkt == "KR" and row_is_us):
                continue
            act = str(row.get("action", "")).upper()
            rsn = str(row.get("reason", ""))
            if act == "BUY":
                buys_cnt += 1
            elif act in ("SELL", "PARTIAL_TAKE_PROFIT", "TRAILING_STOP", "STOP_LOSS", "EMERGENCY_STOP_LOSS"):
                if "손절" in rsn or "STOP_LOSS" in act:
                    sells_sl += 1
                elif "익절" in rsn or "트레일링" in rsn or act in ("PARTIAL_TAKE_PROFIT", "TRAILING_STOP"):
                    sells_tp += 1
                else:
                    sells_other += 1
    except Exception:
        pass
    tot_sells = sells_tp + sells_sl + sells_other
    lines.append(f"🧾 <b>금일 체결</b>: 매수 {buys_cnt}건 / 매도 {tot_sells}건 (익절 {sells_tp} · 손절 {sells_sl})")
    return "\n".join(lines)


def _is_openchat_briefing_window(now_kst: datetime) -> bool:
    """평일 국내 장마감 직후(15:25~15:45 KST) 카카오 오픈채팅 복붙용 공개 시황 발송 창"""
    wd = now_kst.weekday()
    hm = now_kst.hour * 100 + now_kst.minute
    return wd <= 4 and 1525 <= hm <= 1545


def format_openchat_closing_briefing(now_kst: datetime) -> str:
    """
    카카오 오픈채팅방 일반 채팅창에 5초 만에 복붙할 수 있는 공개용 장마감 AI 퀀트 시황 브리핑 생성
    (개인 계좌 잔고/매매내역 제외, 개별 종목 매수 리딩 배제 — 순수 공개 지수·거래대금·칼럼 요약)
    """
    weekdays = ["월", "화", "수", "목", "금", "토", "일"]
    wd_s = weekdays[now_kst.weekday()]
    date_lbl = f"{now_kst.month}/{now_kst.day}({wd_s})"

    # 1. 실시간 마감 코스피·코스닥 지수
    kr_idx = fetch_kr_intraday_indices()
    kp_val = kr_idx.get("kospi_val") or "-"
    kq_val = kr_idx.get("kosdaq_val") or "-"
    kp_pct = f"{kr_idx['kospi_pct']:+.2f}%" if kr_idx.get("kospi_pct") is not None else "N/A"
    kq_pct = f"{kr_idx['kosdaq_pct']:+.2f}%" if kr_idx.get("kosdaq_pct") is not None else "N/A"

    # 2. 시장 국면(VIX)
    regime_line = "보통 (데이터 기준)"
    try:
        from src.market_regime import detect_market_regime
        reg = detect_market_regime()
        if isinstance(reg, dict) and reg.get("label"):
            regime_line = f"{reg.get('label')} (VIX {reg.get('vix', '-')})"
    except Exception:
        pass

    # 3. 오늘 거래대금·상승 수급 상위 종목 3선 (공개 시장 데이터)
    leaders_txt = "반도체·전력·AI 관련 거래대금 상위주 중심 순환"
    try:
        from src.naver_collector import fetch_top_volume_stocks
        df_v = fetch_top_volume_stocks(limit=15)
        if df_v is not None and not df_v.empty:
            up_df = df_v[df_v["change_rate"] > 0].head(3)
            pick_df = up_df if len(up_df) >= 2 else df_v.head(3)
            picks = []
            for _, r in pick_df.iterrows():
                nm = str(r.get("name", "")).strip()
                rt = float(r.get("change_rate", 0.0))
                if nm:
                    picks.append(f"{nm}({rt:+.1f}%)")
            if picks:
                leaders_txt = " · ".join(picks)
    except Exception:
        pass

    # 4. 오늘의 퀀트 공부 칼럼 (1~30편 일자별 자동 순환)
    col_no = (now_kst.timetuple().tm_yday % 30) + 1
    col_url = f"https://nstock.kr/columns/{col_no}"

    lines = [
        "📋 <b>[오픈채팅 복붙용 · 공개 장마감 브리핑]</b> (아래 내용만 복사해 일반 채팅창에 붙여넣기)",
        "━━━━━━━━━━━━━━",
        f"📊 [N-Stock 장마감 시황] {date_lbl}",
        "",
        f"• 코스피: {kp_val} ({kp_pct})",
        f"• 코스닥: {kq_val} ({kq_pct})",
        f"• 글로벌 국면: {regime_line}",
        f"• 오늘 거래대금 상위 흐름: {leaders_txt}",
        f"• 오늘의 퀀트 칼럼 #{col_no}: {col_url}",
        "",
        "⚡ 내일 관심종목 1초 AI 퀀트 진단 → https://nstock.kr/radar",
        "※ 본 브리핑은 공개 시장 데이터 요약이며, 특정 종목 매수·매도 권유가 아닙니다.",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="N-Stock Phase 2 Unattended Auto-Trading Worker (KIS VTS)")
    parser.add_argument("--live-vts", action="store_true", help="실제 KIS 모의투자(VTS) 주문 전송 (기본은 Dry-Run)")
    parser.add_argument("--force-kr", action="store_true", help="장외 시간에도 국내 스캔 강제 실행")
    parser.add_argument("--force-us", action="store_true", help="장외 시간에도 미국 스캔 강제 실행")
    parser.add_argument("--test-briefing", action="store_true", help="오픈채팅 복붙용 장마감 시황 초안 출력 테스트")
    args = parser.parse_args()

    now_kst = datetime.now(KST)
    if args.test_briefing:
        print(format_openchat_closing_briefing(now_kst))
        return

    # 평일 15:25~15:45 KST 장마감 직후: 오픈채팅방 복붙용 공개 시황 초안을 디스코드로 1일 1회 자동 발송
    if _is_openchat_briefing_window(now_kst) and _should_send_blocked_only_alert("KR", "OPENCHAT_CLOSING_BRIEFING", now_kst):
        brief_msg = format_openchat_closing_briefing(now_kst)
        b_sent = send_telegram_alert(brief_msg)
        print("📋 오픈채팅 복붙용 장마감 시황 발송:", b_sent)

    cfg = load_autotrader_config()
    if cfg.get("kill_switch", False):
        print(f"[{now_kst.strftime('%Y-%m-%d %H:%M:%S KST')}] 🛑 Kill Switch ON — 실행 건너뜀")
        return

    env_live = os.environ.get("AUTOTRADER_LIVE_VTS", "").strip().lower() in ("1", "true", "yes")
    dry_run = not (args.live_vts or env_live)

    market = "KR" if args.force_kr else ("US" if args.force_us else detect_active_market(now_kst))
    if not market:
        print(f"[{now_kst.strftime('%Y-%m-%d %H:%M:%S KST')}] ⏸️ 정규장 외 시간 — 대기 종료")
        return

    print(f"[{now_kst.strftime('%Y-%m-%d %H:%M:%S KST')}] 🚀 무인 워커 시작 | 시장={market} | dry_run={dry_run}")
    if market == "US":
        from src.us_quant_scanner import scan_us_quant_candidates
        cands = scan_us_quant_candidates(limit=25)
        res = run_us_trading_cycle(cands, dry_run=dry_run)
    else:
        cands = scan_krx_candidates_headless()
        res = run_trading_cycle(cands, dry_run=dry_run)

    print(
        f"완료: ok={res.get('ok')} | scanned={len(cands)} | "
        f"buys={len(res.get('buys', []))} | sells={len(res.get('sells', []))} | "
        f"timing_blocked={len(res.get('timing_blocked', []))} | news_blocked={len(res.get('news_blocked', []))}"
    )
    if res.get("error"):
        print("오류:", res["error"])

    has_trade_event = bool(res.get("buys") or res.get("sells") or res.get("chased") or res.get("news_blocked"))
    has_blocked_only = bool(res.get("blocked_reason")) and not has_trade_event
    if has_trade_event or (has_blocked_only and _should_send_blocked_only_alert(market, res["blocked_reason"], now_kst)):
        msg = format_alert_message(market, res)
        sent = send_telegram_alert(msg)
        print("실시간 알림 발송:", sent)
    elif has_blocked_only:
        print("🔇 동일 차단 사유 오늘 이미 알림 발송됨 — 중복 알림 생략")

    # 실전 모의투자 일별 누적 자산·수익률·MDD 영구 장부 자동 기록 (GitHub 동기화)
    snap = record_daily_equity_snapshot(market)
    if snap:
        print(
            f"📒 일별 영구 장부 기록 완료: {snap['date']} [{snap['market']}] "
            f"총평가 {snap['total_eval_krw']:,}원 | 수익률 {snap['eval_profit_rate']:+.2f}% | MDD {snap['mdd_pct']:+.2f}%"
        )
        # 장 마감 직전(국내 15:08~15:25 / 미국 05:38~05:55 KST) 1일 1회 종합 결산 리포트 발송
        if _is_closing_report_window(market, now_kst) and _should_send_blocked_only_alert(market, "DAILY_CLOSING_REPORT", now_kst):
            close_msg = format_daily_closing_report(market, snap, res, now_kst)
            c_sent = send_telegram_alert(close_msg)
            print("📊 일일 마감 결산 리포트 발송:", c_sent)


if __name__ == "__main__":
    main()
