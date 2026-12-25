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

from src.krx_holidays import get_krx_holiday_name, is_krx_holiday

KST = timezone(timedelta(hours=9))


def detect_active_market(now_kst: datetime) -> str | None:
    """현재 한국 시각(KST) 기준 정규장 열려 있는 시장 반환 ('KR', 'US', 또는 None)"""
    wd = now_kst.weekday()  # 0=월 ... 6=일
    hm = now_kst.hour * 100 + now_kst.minute

    # 🇰🇷 한국 정규장: 개장 평일(주말·공휴일·연말 휴장일 제외) 09:05 ~ 15:20
    if wd <= 4 and (not is_krx_holiday(now_kst)) and 905 <= hm <= 1520:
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
        s_qty = int(s.get("qty", 0) or 0)
        s_px = float(s.get("cur_price") or s.get("price") or 0)
        s_avg = float(s.get("avg_price") or 0)
        if s_px > 0 and s_qty > 0:
            if market == "US":
                avg_part = f" | 매입가 ${s_avg:,.2f} · 손익 ${(s_px - s_avg) * s_qty:+,.2f}" if s_avg > 0 else ""
                px_txt = f" @ ${s_px:,.2f} (총 ${s_px * s_qty:,.2f}{avg_part})"
            else:
                avg_part = f" | 매입가 {int(round(s_avg)):,}원 · 손익 {int(round((s_px - s_avg) * s_qty)):+,}원" if s_avg > 0 else ""
                px_txt = f" @ {int(round(s_px)):,}원 (총 {int(round(s_px * s_qty)):,}원{avg_part})"
        else:
            px_txt = ""
        lines.append(f"🔴 <b>매도</b>: {s['name']}({s['code']}) {s_qty}주{px_txt} — {s['reason']}")
    for b in res.get("buys", []):
        b_qty = int(b.get("qty", 0) or 0)
        if market == "US":
            b_px = float(b.get("price_usd") or b.get("limit_price_usd") or 0)
            px_txt = f" @ ${b_px:,.2f} (총 ${b_px * b_qty:,.2f})" if (b_px > 0 and b_qty > 0) else ""
        else:
            b_px = float(b.get("price") or 0)
            b_tot = int(b.get("est_amt") or round(b_px * b_qty))
            px_txt = f" @ {int(round(b_px)):,}원 (총 {b_tot:,}원)" if (b_px > 0 and b_qty > 0) else ""
        lines.append(
            f"🟢 <b>매수</b>: {b['name']}({b['code']}) {b_qty}주{px_txt} | "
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
    """장 마감 확정 결산 리포트 발송 시간대 판별 (국내 개장 평일 15:30~15:45 최종 종가 확정 후 / 미국 05:38~05:55 KST)"""
    wd = now_kst.weekday()
    hm = now_kst.hour * 100 + now_kst.minute
    if str(market).upper() == "US":
        return 538 <= hm <= 555
    return wd <= 4 and (not is_krx_holiday(now_kst)) and 1530 <= hm <= 1545


def _record_daily_activity(market: str, res: dict, now_kst: datetime) -> dict:
    """장중 10분 사이클마다 스캔·필터·차단 사유를 _daily_activity에 누적 기록 (장마감 결산 리포트용)"""
    today = now_kst.strftime("%Y-%m-%d")
    key = f"{today}:{str(market or 'KR').upper()}"
    try:
        hwm = load_hwm_state()
        act_map = hwm.get("_daily_activity")
        if not isinstance(act_map, dict):
            act_map = {}
        # 어제 이전 기록 자동 정리
        act_map = {k: v for k, v in act_map.items() if str(k).startswith(today + ":")}
        rec = act_map.get(key)
        if not isinstance(rec, dict):
            rec = {
                "cycles": 0,
                "blocked_reasons": [],
                "timing_blocked": 0,
                "news_blocked": 0,
                "committee_blocked": 0,
            }
        rec["cycles"] = int(rec.get("cycles", 0)) + 1
        rec["timing_blocked"] = int(rec.get("timing_blocked", 0)) + len(res.get("timing_blocked") or [])
        rec["news_blocked"] = int(rec.get("news_blocked", 0)) + len(res.get("news_blocked") or [])
        rec["committee_blocked"] = int(rec.get("committee_blocked", 0)) + len(res.get("committee_blocked") or [])
        br = str(res.get("blocked_reason") or "").strip()
        if br:
            br_short = br.split("(")[0].split("—")[0].strip()
            existing = list(rec.get("blocked_reasons") or [])
            if br_short and br_short not in existing and len(existing) < 4:
                existing.append(br_short)
            rec["blocked_reasons"] = existing
        act_map[key] = rec
        hwm["_daily_activity"] = act_map
        save_hwm_state(hwm)
        return rec
    except Exception:
        return {}


def format_daily_closing_report(market: str, snap: dict, res: dict, now_kst: datetime) -> str:
    """하루 1회 장 마감 종합 결산 리포트 포맷팅 (매매 종목 상세 + 무매매/대기 사유 자동 정리 포함)"""
    from src.kis_broker import get_trading_mode
    mkt = str(market or "KR").upper()
    mode_lbl = "🔴 실전 LIVE" if get_trading_mode() == "LIVE" else "🛡️ 모의 VTS"
    mkt_lbl = "🇺🇸 미국" if mkt == "US" else "🇰🇷 국내"
    today = now_kst.strftime("%Y-%m-%d")
    cfg = load_autotrader_config()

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

    # 3. 금일 체결 요약 (매수 / 익절 / 손절 + 종목별 체결 상세)
    buys_cnt = sells_tp = sells_sl = sells_other = 0
    trade_details: list[str] = []
    try:
        for row in load_trade_logs(limit=120):
            if not str(row.get("timestamp", "")).startswith(today):
                continue
            if "성공" not in str(row.get("status", "")):
                continue
            row_is_us = "US" in str(row.get("mode", "")).upper()
            if (mkt == "US" and not row_is_us) or (mkt == "KR" and row_is_us):
                continue
            act = str(row.get("action", "")).upper()
            rsn = str(row.get("reason", ""))
            nm = str(row.get("name", row.get("code", "")))
            qty = int(row.get("qty", 0) or 0)
            px_raw = str(row.get("price", "")).strip()
            px_num_str = px_raw.replace(",", "").replace("원", "").replace("$", "").strip()
            try:
                px_val = float(px_num_str)
            except Exception:
                px_val = 0.0
            if px_val > 0 and qty > 0:
                if row_is_us:
                    amt_s = f"@ ${px_val:,.2f} (총 ${px_val * qty:,.2f})"
                else:
                    amt_s = f"@ {int(round(px_val)):,}원 (총 {int(round(px_val * qty)):,}원)"
            else:
                amt_s = f"({px_raw})" if px_raw else ""
            if act == "BUY":
                buys_cnt += 1
                if len(trade_details) < 8:
                    trade_details.append(f"  • 🟢 매수: <b>{nm}</b> {qty}주 {amt_s}")
            elif act in ("SELL", "PARTIAL_TAKE_PROFIT", "TRAILING_STOP", "STOP_LOSS", "EMERGENCY_STOP_LOSS", "TAKE_PROFIT"):
                if "손절" in rsn or "STOP_LOSS" in act:
                    sells_sl += 1
                    tag = "🔴 손절"
                elif "익절" in rsn or "트레일링" in rsn or act in ("PARTIAL_TAKE_PROFIT", "TRAILING_STOP", "TAKE_PROFIT"):
                    sells_tp += 1
                    tag = "💰 익절"
                else:
                    sells_other += 1
                    tag = "🔴 매도"
                if len(trade_details) < 8:
                    short_r = rsn.replace("⚡ ", "")[:36]
                    trade_details.append(f"  • {tag}: <b>{nm}</b> {qty}주 {amt_s} — {short_r}")
    except Exception:
        pass

    tot_sells = sells_tp + sells_sl + sells_other
    lines.append(f"🧾 <b>금일 체결</b>: 매수 {buys_cnt}건 / 매도 {tot_sells}건 (익절 {sells_tp} · 손절 {sells_sl})")
    if trade_details:
        lines.extend(trade_details)

    # 4. 매매 진행 / 무매매(대기) 사유 자동 분석 리포트
    hwm = load_hwm_state()
    act_rec = (hwm.get("_daily_activity") or {}).get(f"{today}:{mkt}") or {}
    blocked_reasons = list(act_rec.get("blocked_reasons") or [])
    if isinstance(res, dict) and res.get("blocked_reason"):
        br0 = str(res["blocked_reason"]).split("(")[0].split("—")[0].strip()
        if br0 and br0 not in blocked_reasons:
            blocked_reasons.append(br0)

    max_hold = int(cfg.get("max_holdings", 5))
    tp_pct = float(cfg.get("take_profit_pct", 16.0))
    sl_pct = float(cfg.get("stop_loss_pct", -8.0))
    ts_act = float(cfg.get("trailing_activate_pct", 8.0))

    reason_lines: list[str] = []
    if buys_cnt == 0:
        if cfg.get("kill_switch", False):
            reason_lines.append("  • 신규 매수 없음: 🛑 긴급 킬스위치 ON 상태")
        elif h_cnt >= max_hold:
            reason_lines.append(f"  • 신규 매수 없음: 📦 보유 슬롯 만석 ({h_cnt}/{max_hold}종목 보유 중 · 기존 종목 청산 시 자동 매수 재개)")
        elif blocked_reasons:
            reason_lines.append(f"  • 신규 매수 없음: 🛡️ 안전장치 차단 ({', '.join(blocked_reasons[:3])})")
        else:
            t_blk = int(act_rec.get("timing_blocked", 0))
            n_blk = int(act_rec.get("news_blocked", 0))
            c_blk = int(act_rec.get("committee_blocked", 0))
            if (t_blk + n_blk + c_blk) > 0:
                reason_lines.append(
                    f"  • 신규 매수 없음: 🔍 진입 필터 엄격 차단 (5분봉 타이밍 {t_blk}건 · 뉴스악재 {n_blk}건 · AI위원회 {c_blk}건)"
                )
            else:
                min_g = cfg.get("min_grade", "A")
                min_s = cfg.get("min_score", 75)
                reason_lines.append(f"  • 신규 매수 없음: 🎯 AI {min_g}등급({min_s}점+) 기준 충족 종목 없음 (선별 관망)")

    if tot_sells == 0:
        if h_cnt == 0:
            reason_lines.append("  • 매도 없음: 보유 중인 종목 없음")
        else:
            reason_lines.append(
                f"  • 매도 없음: 보유 {h_cnt}종목 모두 트레일링(+{ts_act:.0f}%)·익절(+{tp_pct:.0f}%)·손절({sl_pct:.0f}%) 기준선 내 정상 보유 유지"
            )

    if reason_lines:
        hdr = "📝 <b>금일 무매매 사유</b>:" if (buys_cnt == 0 and tot_sells == 0) else "📝 <b>금일 대기·보유 사유</b>:"
        lines.append(hdr)
        lines.extend(reason_lines)

    # 5. 마감 기준 보유 종목 요약 (최대 5종목)
    holdings_list = (res.get("holdings") if isinstance(res, dict) else None) or []
    if holdings_list:
        h_parts = []
        for h in holdings_list[:6]:
            nm = str(h.get("name", h.get("code", "")))
            code = str(h.get("code", "")).strip().upper()
            rt = float(h.get("profit_rate", 0.0))
            pk = (hwm.get(code) or {}).get("peak_rt")
            pk_txt = f" (고점 {float(pk):+.1f}%)" if pk is not None else ""
            h_parts.append(f"  • {nm}: {rt:+.2f}%{pk_txt}")
        lines.append("📦 <b>마감 보유 종목</b>:")
        lines.extend(h_parts)

    return "\n".join(lines)


def _is_openchat_briefing_window(now_kst: datetime) -> bool:
    """평일 개장일 국내 장마감 직후(15:25~15:45 KST) 카카오 오픈채팅 복붙용 공개 시황 발송 창"""
    wd = now_kst.weekday()
    hm = now_kst.hour * 100 + now_kst.minute
    return wd <= 4 and (not is_krx_holiday(now_kst)) and 1525 <= hm <= 1545


def _is_morning_us_briefing_window(now_kst: datetime) -> bool:
    """평일 개장일 장전(08:10~08:40 KST) 간밤 미국증시 오픈채팅 복붙용 브리핑 발송 창"""
    wd = now_kst.weekday()
    hm = now_kst.hour * 100 + now_kst.minute
    return wd <= 4 and (not is_krx_holiday(now_kst)) and 810 <= hm <= 840


def _is_weekly_column_briefing_window(now_kst: datetime) -> bool:
    """일요일 저녁(19:40~20:15 KST) 주간 퀀트 칼럼 & 제휴 리소스 브리핑 발송 창"""
    wd = now_kst.weekday()  # 6=일요일
    hm = now_kst.hour * 100 + now_kst.minute
    return wd == 6 and 1940 <= hm <= 2015


def _fetch_yahoo_quote(symbol: str) -> tuple[float | None, float | None]:
    """Yahoo Finance Chart API로 미국 지수·종목 최근 종가 및 등락률(%) 초고속 조회"""
    import requests
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=5d&interval=1d"
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=5).json()
        res = (r.get("chart") or {}).get("result") or []
        if not res:
            return None, None
        closes = [c for c in (((res[0].get("indicators") or {}).get("quote") or [{}])[0].get("close") or []) if c is not None]
        if len(closes) >= 2:
            prev, curr = float(closes[-2]), float(closes[-1])
            pct = ((curr - prev) / prev * 100.0) if prev > 0 else 0.0
            return curr, pct
        if len(closes) == 1:
            return float(closes[-1]), 0.0
    except Exception:
        pass
    return None, None


def format_openchat_morning_us_briefing(now_kst: datetime) -> str:
    """평일 08:20 KST 카톡 오픈채팅 복붙용 간밤 미국증시 3줄 + 빅테크 장전 브리핑 (카톡 PC/모바일 깨짐 없는 포맷)"""
    weekdays = ["월", "화", "수", "목", "금", "토", "일"]
    date_lbl = f"{now_kst.month}/{now_kst.day}({weekdays[now_kst.weekday()]})"

    # 1. 미국 3대 지수 + 필라델피아 반도체 + VIX 병렬 조회
    import concurrent.futures
    syms = [
        ("^IXIC", "나스닥"),
        ("^GSPC", "S&P500"),
        ("^DJI", "다우"),
        ("^SOX", "필라델피아반도체"),
        ("^VIX", "VIX"),
        ("NVDA", "엔비디아"),
        ("TSLA", "테슬라"),
        ("AAPL", "애플"),
        ("MSFT", "마이크로소프트"),
        ("PLTR", "팔란티어"),
    ]
    quotes = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(_fetch_yahoo_quote, s): s for s, _ in syms}
        for f, s in futs.items():
            try:
                quotes[s] = f.result(timeout=6.0)
            except Exception:
                quotes[s] = (None, None)

    def _fmt_idx(sym: str, dec: int = 2) -> str:
        val, pct = quotes.get(sym, (None, None))
        if val is None:
            return "집계 대기"
        return f"{val:,.{dec}f} ({pct:+.2f}%)"

    # 원/달러 환율
    fx = _fetch_naver_market_extras().get("FX", {})
    fx_val = fx.get("val", "-")
    fx_pct = f" ({fx['pct']:+.2f}%)" if fx.get("pct") is not None else ""

    # 빅테크 요약
    tech_lines = []
    for sym, kor in [("NVDA", "엔비디아"), ("TSLA", "테슬라"), ("AAPL", "애플"), ("MSFT", "마이크로소프트"), ("PLTR", "팔란티어")]:
        val, pct = quotes.get(sym, (None, None))
        if val is not None and pct is not None:
            tech_lines.append(f"- {kor}({sym}): ${val:,.2f} ({pct:+.2f}%)")

    # 오늘 국내장 관전 포인트 자동 해석
    ixic_pct = quotes.get("^IXIC", (None, None))[1] or 0.0
    sox_pct = quotes.get("^SOX", (None, None))[1] or 0.0
    vix_val = quotes.get("^VIX", (None, None))[0] or 18.0
    if ixic_pct >= 0.8 and sox_pct >= 1.0:
        kr_view = "미 기술주·반도체 동반 강세! 오늘 국내 반도체·AI·전력 대형주 중심 훈풍이 기대됩니다."
        kr_tip = "시초가 갭상승 종목 추격보다 09:10~09:30 눌림목 수급 유입 종목을 확인하세요."
    elif ixic_pct <= -1.0 or vix_val >= 22.0:
        kr_view = "간밤 미 증시 약세 및 변동성(VIX) 확대. 오늘 국내장 초반 변동성 경계가 필요합니다."
        kr_tip = "장 초반 투매 구간 무리한 진입을 피하고 외인 선물·현물 수급 전환을 확인하세요."
    else:
        kr_view = "간밤 미 증시 혼조 마감. 지수보다 개별 실적·수급 주도 섹터 중심 차별화가 예상됩니다."
        kr_tip = "개장 직후 거래대금이 빠르게 붙는 상위 주도주 흐름을 중심으로 점검하세요."

    lines = [
        "<b>[오픈채팅 복붙용 · 미국 장전 브리핑]</b> (점선 아래 복사 → 카톡 일반 채팅창 붙여넣기)",
        "──────────────",
        f"[N-Stock 장전 미국증시 요약] {date_lbl}",
        "",
        "■ 1. 간밤 미국 증시 마감",
        f"- 나스닥: {_fmt_idx('^IXIC')}",
        f"- S&P500: {_fmt_idx('^GSPC')}",
        f"- 다우존스: {_fmt_idx('^DJI')}",
        f"- 반도체지수(SOX): {_fmt_idx('^SOX')}",
        f"- VIX 공포지수: {_fmt_idx('^VIX')}",
        f"- 원/달러 환율: {fx_val}원{fx_pct}",
    ]
    if tech_lines:
        lines += ["", "■ 2. 주요 AI·빅테크 마감 흐름"] + tech_lines
    lines += [
        "",
        "■ 3. 오늘 국내장 장전 관전 포인트",
        f"- {kr_view}",
        f"- 체크: {kr_tip}",
        "",
        "▶ 09:00 개장 실시간 AI 퀀트 레이더 (무료)",
        "https://nstock.kr/radar",
        "",
        "※ 본 브리핑은 공개 시장 데이터 요약이며, 특정 종목 매수·매도 권유가 아닙니다.",
    ]
    return "\n".join(lines)


def format_openchat_weekly_column_briefing(now_kst: datetime) -> str:
    """일요일 19:50 KST 주간 N-Stock 퀀트 칼럼 + 애드픽 추천 리소스 브리핑 (카톡 깨짐 없는 포맷)"""
    iso_week = now_kst.isocalendar()[1]
    col_no = (iso_week % 30) + 1
    col_title = _fetch_column_title(col_no)
    col_url = f"https://nstock.kr/columns/{col_no}"

    # 검증 완료된 파트너 추천 리소스 (TradingView + 고단가 트레이딩 모니터 + 애드픽 KrisJ) 주차별 자동 순환
    weekly_resources = [
        ("TradingView 실시간 프로 차트 (공식 파트너 · $15 할인 쿠폰)", "코스피·코스닥·나스닥 실시간 고해상도 차트와 보조지표 분석 툴 (유료 플랜 가입 시 $15 할인)", "https://kr.tradingview.com/?aff_id=1178133&aff_sub=nstock_openchat"),
        ("삼성전자 뷰피니티 S7 32인치 4K 트레이딩 모니터 (G마켓)", "4분할 멀티 차트·호가창·재무제표를 선명하게 확인하는 32인치 4K UHD 모니터", "https://bitl.bz/vqss8z"),
        ("LG전자 34U511A 34인치 울트라와이드 IPS 모니터 (Hmall)", "21:9 와이드 화면에 HTS와 N-Stock AI 레이더를 나란히 띄우는 멀티태스킹 모니터", "https://bitl.bz/KK3DRb"),
        ("삼성전자 스마트모니터 M7 32인치 4K UHD (SSG)", "PC 연결 및 단독 앱 실행을 지원하는 32인치 4K 베스트셀러 트레이딩 모니터", "https://bitl.bz/aqh7Ze"),
        ("LG 27U731SAW 27인치 4K USB-PD 스마트모니터 (Hmall)", "노트북 케이블 하나로 충전과 4K 차트 확장을 동시에 해결하는 직장인 데스크 모니터", "https://bitl.bz/DQste2"),
        ("LG 32U731SAW 32인치 4K UHD IPS 스마트모니터 (롯데홈쇼핑)", "넓은 시야각의 32인치 IPS 4K 패널로 장중 멀티 차트 모니터링에 최적화된 모델", "https://bitl.bz/DagraB"),
        ("신용분석사·재무제표 무료 기초회계특강 (애드픽)", "종목 재무제표와 기업 신용 분석 기본기를 다지는 무료 특강", "https://deg.kr/37fd947"),
        ("직장인의 주식투자는 달라야 한다 (SSG · 교보문고)", "본업과 병행하며 리스크를 통제하는 직장인 실전 투자 필독서", "https://bitl.bz/wyL1ab"),
    ]
    res_title, res_desc, res_url = weekly_resources[iso_week % len(weekly_resources)]
    date_lbl = f"{now_kst.month}/{now_kst.day}(일)"

    lines = [
        "<b>[오픈채팅 복붙용 · 주간 퀀트 공부 & 추천 리소스]</b> (점선 아래 복사 → 카톡 일반 채팅창 붙여넣기)",
        "──────────────",
        f"[N-Stock 주말 퀀트 공부 리포트] {date_lbl}",
        "",
        "한 주 고생 많으셨습니다! 내일 월요일 개장을 앞두고 주말 저녁 5분만 투자해 퀀트 원칙을 점검해 보세요.",
        "",
        f"■ 이번 주 추천 필독 칼럼 (#{col_no})",
        f"- {col_title}",
        col_url,
        "",
        "■ 이번 주 투자자 추천 학습 리소스",
        f"- {res_title}",
        f"- {res_desc}",
        res_url,
        "",
        "▶ 내일 관심종목 미리 1초 AI 퀀트 점검하기",
        "https://nstock.kr/radar",
        "",
        "※ 본 게시글의 링크를 통해 구매 시 수수료를 제공받습니다.",
        "※ 모든 정보는 학습·데이터 참고용이며, 특정 종목 매수·매도 권유가 아닙니다.",
    ]
    return "\n".join(lines)


def _fmt_eok(val_eok: float) -> str:
    """거래대금(억원)을 '1조 4,200억' / '7,200억' 형식으로 읽기 쉽게 포맷"""
    v = int(round(float(val_eok or 0)))
    if v >= 10000:
        jo = v // 10000
        rem = v % 10000
        return f"{jo}조 {rem:,}억" if rem > 0 else f"{jo}조"
    return f"{v:,}억"


def _fetch_naver_market_extras() -> dict:
    """네이버 금융 공개 API로 코스피·코스닥 지수/전일대비/투자자 수급 + 원/달러 환율 일괄 조회"""
    import requests
    headers = {"User-Agent": "Mozilla/5.0"}
    out = {
        "KOSPI": {"val": "-", "diff": "", "pct": None, "per": "-", "for": "-", "ins": "-"},
        "KOSDAQ": {"val": "-", "diff": "", "pct": None, "per": "-", "for": "-", "ins": "-"},
        "FX": {"val": "-", "pct": None},
    }
    for idx in ("KOSPI", "KOSDAQ"):
        try:
            r1 = requests.get(f"https://m.stock.naver.com/api/index/{idx}/basic", headers=headers, timeout=4).json()
            out[idx]["val"] = str(r1.get("closePrice", "-")).strip()
            diff_raw = str(r1.get("compareToPreviousClosePrice", "")).strip()
            pct_raw = r1.get("fluctuationsRatio")
            if pct_raw is not None:
                pct_f = float(str(pct_raw).replace(",", "").strip())
                out[idx]["pct"] = pct_f
                sign = "+" if pct_f > 0 and not diff_raw.startswith(("+", "-")) else ""
                out[idx]["diff"] = f"{sign}{diff_raw}p" if diff_raw else ""
        except Exception:
            pass
        try:
            r2 = requests.get(f"https://m.stock.naver.com/api/index/{idx}/trend", headers=headers, timeout=4).json()
            out[idx]["per"] = str(r2.get("personalValue", "-")).strip()
            out[idx]["for"] = str(r2.get("foreignValue", "-")).strip()
            out[idx]["ins"] = str(r2.get("institutionalValue", "-")).strip()
        except Exception:
            pass
    try:
        r_fx = requests.get(
            "https://m.stock.naver.com/front-api/marketIndex/productDetail?category=exchange&reutersCode=FX_USDKRW",
            headers=headers,
            timeout=4,
        ).json()
        res = r_fx.get("result") or {}
        if res.get("closePrice"):
            out["FX"]["val"] = str(res["closePrice"]).strip()
        if res.get("fluctuationsRatio") is not None:
            out["FX"]["pct"] = float(str(res["fluctuationsRatio"]).replace(",", "").strip())
    except Exception:
        pass
    return out


def _fetch_column_title(col_no: int) -> str:
    """nstock.kr 칼럼 페이지에서 실제 제목(h1) 추출 (실패 시 기본 제목 반환)"""
    import re
    import requests
    try:
        r = requests.get(f"https://nstock.kr/columns/{col_no}", timeout=4)
        if r.status_code == 200:
            m = re.search(r"<h1[^>]*>(.*?)</h1>", r.text, re.S | re.I)
            if m:
                title = re.sub(r"<[^>]+>", "", m.group(1)).strip()
                if title:
                    return title
    except Exception:
        pass
    return f"N-Stock 실전 퀀트 투자 칼럼 제 {col_no}편"


def format_openchat_closing_briefing(now_kst: datetime) -> str:
    """
    카카오 오픈채팅방 일반 채팅창에 바로 복붙할 수 있는 기관급 공개 장마감 AI 퀀트 리포트 생성
    (개인 계좌 잔고/매매내역 제외, 개별 종목 매수 권유 배제 — 순수 공개 지수·수급·거래대금·퀀트 스코어·칼럼)
    """
    weekdays = ["월", "화", "수", "목", "금", "토", "일"]
    wd_s = weekdays[now_kst.weekday()]
    date_lbl = f"{now_kst.month}/{now_kst.day}({wd_s})"

    # 1. 지수 + 환율 + 투자자별 수급
    mkt = _fetch_naver_market_extras()
    kp, kq, fx = mkt["KOSPI"], mkt["KOSDAQ"], mkt["FX"]
    kp_pct_s = f"{kp['pct']:+.2f}%" if kp["pct"] is not None else "N/A"
    kq_pct_s = f"{kq['pct']:+.2f}%" if kq["pct"] is not None else "N/A"
    kp_diff_s = f" / {kp['diff']}" if kp["diff"] else ""
    kq_diff_s = f" / {kq['diff']}" if kq["diff"] else ""
    fx_pct_s = f" ({fx['pct']:+.2f}%)" if fx["pct"] is not None else ""

    def _dual_badge(f_str: str, i_str: str) -> str:
        return " ★쌍끌이" if (str(f_str).startswith("+") and str(i_str).startswith("+")) else ""

    kp_badge = _dual_badge(kp["for"], kp["ins"])
    kq_badge = _dual_badge(kq["for"], kq["ins"])

    # 2. 글로벌 VIX 국면 (카톡 PC 깨짐 방지를 위해 이모지 제거한 깔끔한 텍스트 추출)
    import re
    regime_line = "중립 (데이터 기준)"
    vix_val = None
    try:
        from src.market_regime import detect_market_regime
        reg = detect_market_regime()
        if isinstance(reg, dict) and reg.get("label"):
            vix_val = reg.get("vix")
            clean_lbl = re.sub(r"[^\w\s·()가-힣+\-/%]", "", str(reg.get("label", ""))).strip()
            regime_line = f"{clean_lbl} (VIX {vix_val if vix_val is not None else '-'})"
    except Exception:
        pass

    # 3. 거래대금 TOP 5 주도주 & 거래대금 100억+ 급등 모멘텀 TOP 3
    vol_lines = []
    mom_lines = []
    try:
        from src.naver_collector import fetch_top_volume_stocks, fetch_top_rising_stocks
        df_v = fetch_top_volume_stocks(limit=8)
        if df_v is not None and not df_v.empty:
            for _, r in df_v.head(5).iterrows():
                nm = str(r.get("name", "")).strip()
                rt = float(r.get("change_rate", 0.0))
                tv = _fmt_eok(r.get("trade_value_억", 0))
                if nm:
                    vol_lines.append(f"- {nm} ({rt:+.1f}% / {tv})")
        df_r = fetch_top_rising_stocks(limit=35)
        if df_r is not None and not df_r.empty:
            real_up = df_r[df_r["trade_value_억"] >= 100].head(3)
            if real_up.empty:
                real_up = df_r.head(3)
            for _, r in real_up.iterrows():
                nm = str(r.get("name", "")).strip()
                rt = float(r.get("change_rate", 0.0))
                tv = _fmt_eok(r.get("trade_value_억", 0))
                if nm:
                    mom_lines.append(f"- {nm} ({rt:+.1f}% / {tv})")
    except Exception:
        pass

    # 4. N-Stock AI 60일 퀀트 스코어 상위 관측 TOP 3 (실측 연산)
    quant_lines = []
    try:
        cands = scan_krx_candidates_headless()
        for c in (cands or [])[:3]:
            nm = str(c.get("name", "")).strip()
            sc = int(round(float(c.get("total_score", 0))))
            gr = str(c.get("grade", "B"))
            prob = float(c.get("upside_prob", 0.0))
            chg = float(c.get("change_rate", 0.0))
            if nm:
                quant_lines.append(f"- {nm} ({chg:+.1f}%) | {sc}점({gr}) · AI확률 {prob:.0f}%")
    except Exception:
        pass

    # 5. 오늘의 AI 시황 한 줄 해석 & 내일 체크포인트
    kp_p = kp["pct"] if kp["pct"] is not None else 0.0
    kq_p = kq["pct"] if kq["pct"] is not None else 0.0
    if kp_p >= 1.0 and kq_p >= 1.0:
        summary_note = "코스피·코스닥 동반 강세 마감. 거래대금 상위 대형주와 모멘텀주로 매수세가 확산됐습니다."
        next_tip = "내일 시초가 추격보다 5일선 지지·거래대금 유지 여부를 우선 점검하세요."
    elif kp_p <= -1.5 or kq_p <= -2.0:
        summary_note = "지수 급락으로 변동성이 확대된 구간입니다. 무리한 저가 매수보다 현금 방어가 핵심입니다."
        next_tip = "내일 오전 외인·기관 수급 반전과 저점 지지 확인 후 분할 접근을 권장합니다."
    elif kp_badge or kq_badge:
        summary_note = "외국인·기관 쌍끌이 매수세가 유입되며 종목별 차별화 장세가 전개됐습니다."
        next_tip = "외인·기관 수급이 연속 유입되는 주도 섹터 위주로 압축 점검하세요."
    else:
        summary_note = "지수 혼조 속 거래대금이 집중되는 소수 주도 테마 중심의 순환매 장세였습니다."
        next_tip = "돌파 매수보다 거래대금 1,000억 이상 수급 우위 종목의 눌림목 구간을 주목하세요."

    # 6. 오늘의 퀀트 필독 칼럼 (실제 제목 + URL)
    col_no = (now_kst.timetuple().tm_yday % 30) + 1
    col_title = _fetch_column_title(col_no)
    col_url = f"https://nstock.kr/columns/{col_no}"

    lines = [
        "<b>[오픈채팅 복붙용 · 공개 장마감 리포트]</b> (점선 아래 복사 → 카톡 일반 채팅창 붙여넣기)",
        "──────────────",
        f"[N-Stock AI 퀀트 장마감 리포트] {date_lbl}",
        "",
        "■ 1. 지수 · 거시 지표",
        f"- 코스피: {kp['val']} ({kp_pct_s}{kp_diff_s})",
        f"- 코스닥: {kq['val']} ({kq_pct_s}{kq_diff_s})",
        f"- 원/달러: {fx['val']}원{fx_pct_s}",
        f"- 시장국면: {regime_line}",
        "",
        "■ 2. 투자자별 수급 (잠정 · 억원)",
        f"- 코스피: 개인 {kp['per']} / 외인 {kp['for']} / 기관 {kp['ins']}{kp_badge}",
        f"- 코스닥: 개인 {kq['per']} / 외인 {kq['for']} / 기관 {kq['ins']}{kq_badge}",
    ]
    if vol_lines:
        lines += ["", "■ 3. 거래대금 TOP 5 주도주"] + vol_lines
    if mom_lines:
        lines += ["", "■ 4. 거래대금 100억+ 급등 모멘텀 TOP 3"] + mom_lines
    if quant_lines:
        lines += ["", "■ 5. AI 퀀트 스코어 상위 관측 TOP 3"] + quant_lines
    lines += [
        "",
        "■ 6. AI 시황 요약 & 내일 체크포인트",
        f"- {summary_note}",
        f"- 체크: {next_tip}",
        "",
        f"▶ 오늘의 퀀트 필독 칼럼 (#{col_no})",
        f"{col_title}",
        col_url,
        "",
        "▶ 내일 관심종목 1초 AI 퀀트 무료 진단",
        "https://nstock.kr/radar",
        "",
        "※ 본 리포트는 공개 시장 데이터 통계 요약이며, 특정 종목 매수·매도 권유가 아닙니다.",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="N-Stock Phase 2 Unattended Auto-Trading Worker (KIS VTS)")
    parser.add_argument("--live-vts", action="store_true", help="실제 KIS 모의투자(VTS) 주문 전송 (기본은 Dry-Run)")
    parser.add_argument("--force-kr", action="store_true", help="장외 시간에도 국내 스캔 강제 실행")
    parser.add_argument("--force-us", action="store_true", help="장외 시간에도 미국 스캔 강제 실행")
    parser.add_argument("--test-briefing", action="store_true", help="오픈채팅 복붙용 장마감 시황 초안 출력 테스트")
    parser.add_argument("--test-morning", action="store_true", help="오픈채팅 복붙용 미국 장전 브리핑 출력 테스트")
    parser.add_argument("--test-weekly", action="store_true", help="오픈채팅 복붙용 일요일 주간 칼럼·제휴 브리핑 출력 테스트")
    args = parser.parse_args()

    now_kst = datetime.now(KST)
    if args.test_briefing:
        print(format_openchat_closing_briefing(now_kst))
        return
    if args.test_morning:
        print(format_openchat_morning_us_briefing(now_kst))
        return
    if args.test_weekly:
        print(format_openchat_weekly_column_briefing(now_kst))
        return

    # 1) 평일 08:10~08:40 KST: 오픈채팅 복붙용 미국 장전 브리핑 1일 1회 자동 발송
    if _is_morning_us_briefing_window(now_kst) and _should_send_blocked_only_alert("US", "OPENCHAT_MORNING_US_BRIEFING", now_kst):
        m_msg = format_openchat_morning_us_briefing(now_kst)
        m_sent = send_telegram_alert(m_msg)
        print("🌅 오픈채팅 복붙용 미국 장전 브리핑 발송:", m_sent)

    # 2) 평일 15:25~15:45 KST 장마감 직후: 오픈채팅 복붙용 국내 장마감 리포트 1일 1회 자동 발송
    if _is_openchat_briefing_window(now_kst) and _should_send_blocked_only_alert("KR", "OPENCHAT_CLOSING_BRIEFING", now_kst):
        brief_msg = format_openchat_closing_briefing(now_kst)
        b_sent = send_telegram_alert(brief_msg)
        print("📋 오픈채팅 복붙용 장마감 시황 발송:", b_sent)

    # 2-1) 평일 15:30~15:45 KST (15:30 최종 종가 확정 직후): 국내 계좌 최종 영구 장부 갱신 + 일일 마감 결산 리포트 1일 1회 발송
    if _is_closing_report_window("KR", now_kst) and _should_send_blocked_only_alert("KR", "DAILY_CLOSING_REPORT", now_kst):
        snap_close = record_daily_equity_snapshot("KR")
        if snap_close:
            print(
                f"📒 [15:30 최종 종가] 일별 영구 장부 확정: {snap_close['date']} [KR] "
                f"총평가 {snap_close['total_eval_krw']:,}원 | 수익률 {snap_close['eval_profit_rate']:+.2f}% | MDD {snap_close['mdd_pct']:+.2f}%"
            )
            close_holdings = []
            try:
                from src.kis_broker import KISVirtualBroker
                bal_c = KISVirtualBroker().get_account_balance()
                if bal_c.get("ok"):
                    close_holdings = bal_c.get("holdings") or []
            except Exception:
                pass
            res_close = {"holdings": close_holdings, "kr_indices": fetch_kr_intraday_indices()}
            close_msg = format_daily_closing_report("KR", snap_close, res_close, now_kst)
            c_sent = send_telegram_alert(close_msg)
            print("📊 [15:30 최종 종가] 일일 마감 결산 리포트 발송:", c_sent)

    # 3) 일요일 19:40~20:15 KST: 오픈채팅 복붙용 주간 칼럼·제휴 리소스 브리핑 주 1회 자동 발송
    if _is_weekly_column_briefing_window(now_kst) and _should_send_blocked_only_alert("KR", "OPENCHAT_WEEKLY_BRIEFING", now_kst):
        w_msg = format_openchat_weekly_column_briefing(now_kst)
        w_sent = send_telegram_alert(w_msg)
        print("📚 오픈채팅 복붙용 주간 칼럼·제휴 브리핑 발송:", w_sent)

    cfg = load_autotrader_config()
    if cfg.get("kill_switch", False):
        print(f"[{now_kst.strftime('%Y-%m-%d %H:%M:%S KST')}] 🛑 Kill Switch ON — 실행 건너뜀")
        return

    env_live = os.environ.get("AUTOTRADER_LIVE_VTS", "").strip().lower() in ("1", "true", "yes")
    dry_run = not (args.live_vts or env_live)

    market = "KR" if args.force_kr else ("US" if args.force_us else detect_active_market(now_kst))
    if not market:
        hol = get_krx_holiday_name(now_kst)
        if hol:
            print(f"[{now_kst.strftime('%Y-%m-%d %H:%M:%S KST')}] 🏖️ 한국 증시 휴장일({hol}) — 토큰발급·스캔 자동 휴식")
        else:
            print(f"[{now_kst.strftime('%Y-%m-%d %H:%M:%S KST')}] ⏸️ 정규장 외 시간 — 대기 종료")
        return

    from src.kis_broker import get_trading_mode
    if market == "US" and get_trading_mode() == "LIVE" and cfg.get("live_kr_only", True) and not args.force_us:
        print(f"[{now_kst.strftime('%Y-%m-%d %H:%M:%S KST')}] 🇰🇷 실전(LIVE) 국내 전용 모드(live_kr_only=ON) — 미국 장 자동매매 건너뜀")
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

    # 뉴스 VETO 차단 종목은 종목당 1일 1회만 알림 (동일 관리종목 10분마다 반복 스팸 차단)
    fresh_news_blocked = []
    for nb in (res.get("news_blocked") or []):
        nb_code = str(nb.get("code", "")).strip().upper()
        if nb_code and _should_send_blocked_only_alert(market, f"NEWS_VETO:{nb_code}", now_kst):
            fresh_news_blocked.append(nb)

    has_trade_event = bool(res.get("buys") or res.get("sells") or res.get("chased"))
    has_fresh_news = bool(fresh_news_blocked)
    has_fresh_block = bool(res.get("blocked_reason")) and _should_send_blocked_only_alert(market, res["blocked_reason"], now_kst)

    if has_trade_event or has_fresh_news or has_fresh_block:
        alert_res = dict(res)
        alert_res["news_blocked"] = fresh_news_blocked
        if not has_fresh_block and not has_trade_event:
            alert_res["blocked_reason"] = ""
        msg = format_alert_message(market, alert_res)
        sent = send_telegram_alert(msg)
        print("실시간 알림 발송:", sent)
    elif res.get("blocked_reason") or res.get("news_blocked"):
        print("🔇 동일 차단/뉴스 VETO 사유 오늘 이미 알림 발송됨 — 중복 알림 생략")

    # 장중 사이클 활동·필터·차단 사유 누적 기록 (장 마감 결산 리포트의 무매매 사유 분석용)
    _record_daily_activity(market, res, now_kst)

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
