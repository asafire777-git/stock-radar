"""
Stock Radar - AI Quant Auto-Trading Strategy & 6-Layer Risk Guardrail Engine (KIS VTS)
대표님 전용 한국투자증권 모의투자 자동매매 전략 엔진
- 종목당 투자금액·최대 보유종목·익절/손절·일일 손실 한도 실시간 조정 가능
- 키 미등록 상태에서도 N-Stock AI 추천주 기반 Dry-Run 시뮬레이션 100% 지원
"""

import json
import os
from datetime import datetime, timedelta, timezone
from src.kis_broker import KISVirtualBroker, is_kis_vts_configured

KST = timezone(timedelta(hours=9))
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
CONFIG_FILE = os.path.join(DATA_DIR, "autotrader_config.json")
LOG_FILE = os.path.join(DATA_DIR, "autotrader_logs.json")
HWM_FILE = os.path.join(DATA_DIR, "autotrader_hwm.json")
EQUITY_LEDGER_FILE = os.path.join(DATA_DIR, "autotrader_equity_ledger.json")

DEFAULT_AUTOTRADER_CONFIG = {
    "kill_switch": False,              # True면 모든 신규 매수 즉시 차단
    "budget_per_stock": 1000000,       # 국내 종목당 투자금액 (원) — UI에서 자유 조정 가능 (10만~5,000만)
    "budget_per_us_stock_usd": 500,    # 미국 종목당 투자금액 (USD 달러) — UI에서 자유 조정 가능 ($100~$30,000)
    "max_holdings": 5,                 # 최대 동시 보유 종목 수
    "min_grade": "A",                  # 최소 AI 등급 ('S' 또는 'A')
    "min_score": 80,                   # 최소 AI 종합점수
    "min_upside_prob": 70.0,           # 최소 5일 상승확률 (%)
    "max_day_change_rate": 15.0,       # 추격매수 방지 상한 등락률 (%)
    "take_profit_pct": 10.0,           # 1차 목표 익절률 (%) — 분할 익절 ON 시 50% 매도 후 잔여 50% 트레일링
    "stop_loss_pct": -6.0,             # 기계적 손절률 (%)
    "daily_loss_limit_pct": -3.0,      # 일일 계좌 평가손실 셧다운 한도 (%)
    "enable_news_filter": True,        # 매수 직전 AI 뉴스·악재 자동 판독 차단 필터
    "enable_intraday_timing": True,    # 단타 장중 5분봉/윗꼬리 진입 타이밍 정밀 필터
    "enable_trailing_stop": True,      # 트레일링 스탑 (고점 추적 익절) 활성화
    "enable_partial_tp": True,         # 1차 목표가 도달 시 50% 분할 익절 + 50% 수익 극대화
    "enable_two_strike_sl": True,      # 2회 연속 이탈 확인 손절 (잠깐 흔들림 방어, 1.5배 급락 시 즉시 손절)
    "enable_ai_committee": True,       # 3자 AI 투자위원회 (차트·뉴스·거시) 합의 엔진
    "enable_regime_sizing": True,      # VIX·지수 국면 + ATR 변동성 역가중 자동 비중 조절
    "trailing_activate_pct": 6.0,      # 트레일링 스탑 발동 수익률 (%)
    "trailing_drop_pct": 2.2,          # 최고 수익률 대비 하락 이탈 시 전량 익절 (%)
    "enable_time_stop": True,          # 장기 횡보 좀비 종목 자동 교체 (시간 손절) 활성화
    "time_stop_trading_days": 5,       # 매수 후 경과 거래일 수 (기본 5거래일)
    "time_stop_max_profit_pct": 0.0,   # 시간 손절 기준 수익률 상한 (기본 0.0% 이하)
    "min_cash_reserve_pct": 20.0,      # 예수금 보호 가드레일: 전체 순자산 대비 최소 비상현금 유지 비율 (%)
    "kr_budget_cap_krw": 5000000,      # 국내주식 최대 누적 투입 상한 (원)
    "us_budget_cap_krw": 5000000,      # 미국주식 최대 누적 투입 상한 (원)
    "live_daily_buy_cap_krw": 1000000, # 실전(LIVE) 1일 최대 신규 매수 합계 하드캡 (원)
    "live_max_per_stock_krw": 500000,  # 실전(LIVE) 1종목당 최대 주문 상한 하드캡 (원)
    "enable_high_conviction_boost": True,     # AI S등급·90점+·상승확률 90%+·3/3 만장일치 초확신 부스트 활성화
    "high_conviction_min_prob": 90.0,         # 초확신 부스트 최소 5일 상승확률 (%)
    "high_conviction_min_score": 90,          # 초확신 부스트 최소 AI 종합점수
    "live_high_conviction_cap_krw": 2000000,  # 초확신 종목 1종목 최대 상한 (원)
    "live_high_conviction_daily_cap_krw": 2500000,  # 초확신 종목 포함 시 1일 최대 신규매수 한도 (원)
    "live_high_conviction_budget_boost_krw": 2000000, # 초확신 종목에 한해 전체 현금에서 추가 증액 허용 (원, 비상현금 20%는 절대 보존)
    "live_high_conviction_min_order_krw": 300000,     # 초확신 잔여 한도 맞춤 시 최소 주문 금액 (원 미만 자투리 매수 스킵)
    "live_kr_only": True,              # 실전(LIVE) 전환 시 국내 주식 전용 (미국 자동매매 차단 · 수수료/세금 절감)
    "block_same_day_rebuy": True,      # 당일 이미 매도(익절/손절)한 종목은 당일 재매수 자동 차단 (왕복 수수료 누수 방지)
    "enable_kr_index_brake": True,     # 국내 지수 실시간 급락 브레이크 활성화
    "kr_kospi_brake_pct": -1.5,        # 코스피 실시간 등락률 -1.5% 이하 시 국내 신규 매수 차단
    "kr_kosdaq_brake_pct": -2.0,       # 코스닥 실시간 등락률 -2.0% 이하 시 국내 신규 매수 차단
    "max_daily_stop_losses": 3,        # 당일 순손절(손절 종목수 - 익절 종목수) 도달 시 금일 장 마감까지 신규 매수 영구 잠금
    "max_buys_per_cycle": 1,           # 1회(10분) 사이클당 최대 신규 매수 종목 수 (시간 분산 진입)
}


_HWM_LOCAL_FRESH = False


def load_hwm_state() -> dict:
    """보유 종목별 최고 수익률(High-Water Mark) 및 2회 연속 손절 카운트 로드 (클라우드 영구 동기화 · 프로세스 내 중복 덮어쓰기 방지)"""
    if os.environ.get("GITHUB_ACTIONS") == "true" and not _HWM_LOCAL_FRESH:
        try:
            from src.state_sync import load_cloud_json
            cloud = load_cloud_json("data/autotrader_hwm.json")
            if isinstance(cloud, dict):
                return cloud
        except Exception:
            pass
    try:
        if os.path.exists(HWM_FILE):
            with open(HWM_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                return d
    except Exception:
        pass
    return {}


def save_hwm_state(state: dict):
    global _HWM_LOCAL_FRESH
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(HWM_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
        _HWM_LOCAL_FRESH = True
    except Exception:
        pass
    if os.environ.get("GITHUB_ACTIONS") == "true":
        try:
            from src.state_sync import save_cloud_json
            save_cloud_json("data/autotrader_hwm.json", state, "chore(state): persist HWM & 2-strike SL [skip ci]")
        except Exception:
            pass


def send_telegram_alert(message: str) -> bool:
    """
    다채널 실시간 체결·손절 알림 발송기 (미설정 채널은 조용히 스킵)
    지원 채널:
      1) Telegram Bot (TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID 또는 [telegram])
      2) Discord Webhook (DISCORD_WEBHOOK_URL 또는 [alerts].discord_webhook)
      3) Slack Webhook (SLACK_WEBHOOK_URL 또는 [alerts].slack_webhook)
      4) ntfy.sh 모바일 푸시 (NTFY_TOPIC 또는 [alerts].ntfy_topic)
    """
    import re
    import requests

    sent_any = False
    plain_text = re.sub(r"<[^>]+>", "", str(message or "")).strip()

    def _get_sec(section: str, key: str, env_key: str) -> str:
        val = os.environ.get(env_key, "").strip()
        if val:
            return val
        try:
            import streamlit as st
            if hasattr(st, "secrets") and section in st.secrets:
                return str(st.secrets[section].get(key, "")).strip()
        except Exception:
            pass
        return ""

    # 1) Telegram
    tg_token = _get_sec("telegram", "bot_token", "TELEGRAM_BOT_TOKEN")
    tg_chat = _get_sec("telegram", "chat_id", "TELEGRAM_CHAT_ID")
    if tg_token and tg_chat:
        try:
            r = requests.post(
                f"https://api.telegram.org/bot{tg_token}/sendMessage",
                json={"chat_id": tg_chat, "text": message, "parse_mode": "HTML"},
                timeout=6,
            )
            if r.status_code == 200:
                sent_any = True
        except Exception:
            pass

    # 2) Discord Webhook
    discord_url = _get_sec("alerts", "discord_webhook", "DISCORD_WEBHOOK_URL")
    if discord_url:
        try:
            r = requests.post(discord_url, json={"content": plain_text[:1950]}, timeout=6)
            if r.status_code in (200, 204):
                sent_any = True
        except Exception:
            pass

    # 3) Slack Webhook
    slack_url = _get_sec("alerts", "slack_webhook", "SLACK_WEBHOOK_URL")
    if slack_url:
        try:
            r = requests.post(slack_url, json={"text": plain_text[:3000]}, timeout=6)
            if r.status_code == 200:
                sent_any = True
        except Exception:
            pass

    # 4) ntfy.sh 모바일 푸시 (계정/API키 없이 앱에서 토픽만 구독)
    ntfy_topic = _get_sec("alerts", "ntfy_topic", "NTFY_TOPIC")
    if ntfy_topic:
        try:
            ntfy_url = ntfy_topic if ntfy_topic.startswith("http") else f"https://ntfy.sh/{ntfy_topic}"
            r = requests.post(
                ntfy_url,
                data=plain_text.encode("utf-8"),
                headers={"Title": "N-Stock AutoTrader Alert"},
                timeout=6,
            )
            if r.status_code == 200:
                sent_any = True
        except Exception:
            pass

    return sent_any


def load_autotrader_config() -> dict:
    cfg = dict(DEFAULT_AUTOTRADER_CONFIG)
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                cfg.update(saved)
    except Exception:
        pass
    return cfg


def save_autotrader_config(cfg: dict) -> bool:
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        merged = dict(DEFAULT_AUTOTRADER_CONFIG)
        merged.update(cfg)
        merged["updated_at"] = datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(merged, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def load_trade_logs(limit: int = 50) -> list:
    """자동매매 체결 장부 로드 (로컬 + GitHub 클라우드 영구 장부 자동 병합)"""
    local_data = []
    try:
        if os.path.exists(LOG_FILE):
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, list):
                local_data = d
    except Exception:
        pass

    cloud_data = []
    try:
        from src.state_sync import load_cloud_json
        cd = load_cloud_json("data/autotrader_logs.json")
        if isinstance(cd, list):
            cloud_data = cd
    except Exception:
        pass

    # 클라우드 장부가 더 최신/많으면 우선 사용 (중복 timestamp+code+action 제거 병합)
    merged = []
    seen = set()
    for item in (cloud_data + local_data):
        if not isinstance(item, dict):
            continue
        k = (item.get("timestamp", ""), item.get("code", ""), item.get("action", ""), item.get("order_no", ""))
        if k not in seen:
            seen.add(k)
            merged.append(item)
    merged.sort(key=lambda x: str(x.get("timestamp", "")))
    return list(reversed(merged[-limit:]))


def append_trade_log(entry: dict):
    """자동매매 체결 장부 기록 + 로컬/클라우드 합집합 병합 + GitHub 영구 동기화 ([skip ci])"""
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        cloud_logs = []
        try:
            from src.state_sync import load_cloud_json
            cd = load_cloud_json("data/autotrader_logs.json")
            if isinstance(cd, list):
                cloud_logs = cd
        except Exception:
            pass

        local_logs = []
        if os.path.exists(LOG_FILE):
            try:
                with open(LOG_FILE, "r", encoding="utf-8") as f:
                    d = json.load(f)
                if isinstance(d, list):
                    local_logs = d
            except Exception:
                local_logs = []

        # 클라우드 + 로컬 합집합 병합 (서로 다른 환경에서 기록된 체결 누락 원천 방지)
        logs = []
        seen = set()
        for item in (cloud_logs + local_logs):
            if not isinstance(item, dict):
                continue
            k = (item.get("timestamp", ""), item.get("code", ""), item.get("action", ""), item.get("order_no", ""))
            if k not in seen:
                seen.add(k)
                logs.append(item)

        entry = dict(entry)
        entry["timestamp"] = datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
        logs.append(entry)
        logs.sort(key=lambda x: str(x.get("timestamp", "")))
        if len(logs) > 1000:
            logs = logs[-1000:]
        with open(LOG_FILE, "w", encoding="utf-8") as f:
            json.dump(logs, f, ensure_ascii=False, indent=2)

        # GitHub 영구 장부 커밋 (409 충돌 시 자동 재시도 내장, 토큰 미설정 시 조용히 스킵)
        try:
            from src.state_sync import save_cloud_json
            save_cloud_json(
                "data/autotrader_logs.json",
                logs,
                f"chore(ledger): log {entry.get('action','TRADE')} {entry.get('code','')} [skip ci]",
            )
        except Exception:
            pass
    except Exception:
        pass


def load_equity_ledger() -> list:
    """일별 실전 모의투자 계좌 평가액·수익률·MDD 영구 장부 로드 (클라우드+로컬 합집합 병합)"""
    cloud_data = []
    try:
        from src.state_sync import load_cloud_json
        cd = load_cloud_json("data/autotrader_equity_ledger.json")
        if isinstance(cd, list):
            cloud_data = cd
    except Exception:
        pass
    local_data = []
    try:
        if os.path.exists(EQUITY_LEDGER_FILE):
            with open(EQUITY_LEDGER_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, list):
                local_data = d
    except Exception:
        pass

    by_key = {}
    for item in (local_data + cloud_data):
        if not isinstance(item, dict) or not item.get("date"):
            continue
        k = (item.get("date", ""), item.get("market", "KR"))
        prev = by_key.get(k)
        if not prev or str(item.get("updated_at", "")) >= str(prev.get("updated_at", "")):
            by_key[k] = item
    merged = list(by_key.values())
    merged.sort(key=lambda x: (str(x.get("date", "")), str(x.get("market", ""))))
    return merged


def _estimate_us_realized_profit_krw(fx_rate: float = 1400.0) -> int:
    """
    KIS 모의투자(VTS) 해외주식 매도 대금은 국내 원화 D+2 예수금에 즉시 합산되지 않으므로,
    영구 매매 로그의 미국주식 청산/분할익절 실현손익을 원화로 환산해 장부 착시(익절 시 MDD 급락)를 방지.
    """
    try:
        logs = load_trade_logs()
        if not isinstance(logs, list) or not logs:
            return 0
        # 최신순(역순) 반환 대비 시간 오름차순 정렬 후 평균단가 기준 실현손익 누적
        ordered = sorted(logs, key=lambda r: str(r.get("timestamp", "")))
        avg_cost: dict[str, list[float]] = {}  # code -> [total_qty, total_cost_usd]
        realized_usd = 0.0
        for row in ordered:
            mode = str(row.get("mode", "")).upper()
            if "US" not in mode:
                continue
            status = str(row.get("status", ""))
            if "성공" not in status:
                continue
            code = str(row.get("code", "")).strip().upper()
            action = str(row.get("action", "")).upper()
            qty = int(row.get("qty", 0) or 0)
            px_raw = str(row.get("price", "0")).replace("$", "").replace(",", "").strip()
            try:
                px = float(px_raw)
            except Exception:
                px = 0.0
            if not code or qty <= 0 or px <= 0:
                continue
            if action == "BUY":
                q_prev, c_prev = avg_cost.get(code, [0.0, 0.0])
                avg_cost[code] = [q_prev + qty, c_prev + qty * px]
            elif action in ("SELL", "PARTIAL_TAKE_PROFIT", "TRAILING_STOP", "STOP_LOSS", "EMERGENCY_STOP_LOSS"):
                q_prev, c_prev = avg_cost.get(code, [0.0, 0.0])
                if q_prev > 0:
                    unit_cost = c_prev / q_prev
                    realized_usd += (px - unit_cost) * qty
                    rem_q = max(0.0, q_prev - qty)
                    avg_cost[code] = [rem_q, unit_cost * rem_q]
        return int(round(realized_usd * fx_rate))
    except Exception:
        return 0


def record_daily_equity_snapshot(market: str = "KR", broker: KISVirtualBroker | None = None) -> dict | None:
    """
    일별 모의투자 계좌 스냅샷 기록 (날짜+시장 단위 1일 1행 자동 갱신 + 누적 최고점/MDD 계산 + GitHub 영구 저장)
    - 통합증거금 계좌 구조에 맞춰 US 스냅샷 시 원화 예수금+미국 매입원가 이중 합산 및 익절 시 MDD 착시 원천 차단
    """
    try:
        if not is_kis_vts_configured():
            return None
        b = broker or KISVirtualBroker()
        mkt = str(market or "KR").upper()
        today_str = datetime.now(KST).strftime("%Y-%m-%d")

        kr_bal = b.get_account_balance()
        if not kr_bal.get("ok") or kr_bal.get("stale_notice"):
            return None
        kr_sum = kr_bal.get("summary") or {}
        cash_krw = int(kr_sum.get("cash_available", 0))
        kr_total_eval = int(kr_sum.get("total_eval", 0))

        if mkt == "US":
            us_bal = b.get_us_account_balance("NASD")
            if not us_bal.get("ok") or us_bal.get("stale_notice"):
                return None
            us_sum = us_bal.get("summary") or {}
            stock_eval_krw = int(us_sum.get("total_eval_krw", 0) or (float(us_sum.get("total_eval_usd", 0)) * 1400))
            us_purchase_krw = int(us_sum.get("purchase_total_krw", 0) or (float(us_sum.get("purchase_total_usd", 0)) * 1400))
            eval_profit_krw = int(us_sum.get("eval_profit_krw", 0) or (float(us_sum.get("eval_profit_usd", 0)) * 1400))
            eval_profit_rate = round(float(us_sum.get("eval_profit_rate", 0.0)), 2)
            holdings_cnt = len(us_bal.get("holdings") or [])
            # 통합 순자산 = 국내 총평가(원화현금+국내주식) + 미국 평가손익 + 미국 실현손익(미정산 외화 보정)
            us_realized_krw = _estimate_us_realized_profit_krw(1400.0)
            total_eval_krw = kr_total_eval + eval_profit_krw + us_realized_krw
            cash_krw = max(0, cash_krw - us_purchase_krw)
        else:
            total_eval_krw = kr_total_eval
            stock_eval_krw = int(kr_sum.get("stock_eval", 0))
            eval_profit_krw = int(kr_sum.get("eval_profit", 0))
            eval_profit_rate = round(float(kr_sum.get("eval_profit_rate", 0.0)), 2)
            holdings_cnt = len(kr_bal.get("holdings") or [])

        if total_eval_krw <= 0:
            return None

        ledger = load_equity_ledger()
        # 기존 동일 시장 기록의 최고 자산(Peak Equity) 계산
        prev_peaks = [int(x.get("peak_equity_krw", x.get("total_eval_krw", 0))) for x in ledger if x.get("market") == mkt]
        peak_eq = max(prev_peaks + [total_eval_krw])
        mdd_pct = round(((total_eval_krw - peak_eq) / peak_eq) * 100.0, 2) if peak_eq > 0 else 0.0

        row = {
            "date": today_str,
            "market": mkt,
            "total_eval_krw": total_eval_krw,
            "cash_krw": cash_krw,
            "stock_eval_krw": stock_eval_krw,
            "eval_profit_krw": eval_profit_krw,
            "eval_profit_rate": eval_profit_rate,
            "holdings_count": holdings_cnt,
            "peak_equity_krw": peak_eq,
            "mdd_pct": mdd_pct,
            "updated_at": datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"),
        }

        # 같은 날짜+시장 행이 있으면 덮어쓰기(장 마감 최종값 유지), 없으면 추가
        replaced = False
        for i, item in enumerate(ledger):
            if item.get("date") == today_str and item.get("market") == mkt:
                ledger[i] = row
                replaced = True
                break
        if not replaced:
            ledger.append(row)
        ledger = ledger[-730:]  # 최대 2년 일별 장부 보관

        os.makedirs(DATA_DIR, exist_ok=True)
        with open(EQUITY_LEDGER_FILE, "w", encoding="utf-8") as f:
            json.dump(ledger, f, ensure_ascii=False, indent=2)

        try:
            from src.state_sync import save_cloud_json
            save_cloud_json(
                "data/autotrader_equity_ledger.json",
                ledger,
                f"chore(ledger): update {today_str} {mkt} equity snapshot [skip ci]",
            )
        except Exception:
            pass
        return row
    except Exception:
        return None


def _grade_ok(grade: str, min_grade: str) -> bool:
    order = {"S": 3, "A": 2, "B": 1, "C": 0}
    return order.get(str(grade).upper(), 0) >= order.get(str(min_grade).upper(), 2)


def _lookup_entry_date(code: str, logs_cache: list) -> str:
    """매매 감사 로그에서 해당 종목의 가장 최근 BUY 성공 일자(YYYY-MM-DD) 역조회"""
    c_u = str(code).strip().upper()
    for row in logs_cache:
        if str(row.get("action", "")).upper() != "BUY":
            continue
        if "성공" not in str(row.get("status", "")):
            continue
        r_code = str(row.get("code", "")).strip().upper()
        if r_code == c_u or (c_u.isdigit() and r_code.zfill(6) == c_u.zfill(6)):
            ts = str(row.get("timestamp", ""))
            if len(ts) >= 10:
                return ts[:10]
    return ""


def _count_trading_days_since(entry_date_str: str, now_kst: datetime | None = None) -> int:
    """매수일(YYYY-MM-DD) 이후 오늘까지 경과한 KRX 실제 거래일 수 계산 (주말·공휴일 제외)"""
    if not entry_date_str or len(entry_date_str) < 10:
        return 0
    try:
        from src.krx_holidays import is_krx_holiday
        start_d = datetime.strptime(entry_date_str[:10], "%Y-%m-%d").replace(tzinfo=KST)
        end_d = (now_kst or datetime.now(KST)).replace(hour=12, minute=0, second=0, microsecond=0)
        cur = start_d + timedelta(days=1)
        days_cnt = 0
        while cur.date() <= end_d.date():
            if cur.weekday() <= 4 and not is_krx_holiday(cur):
                days_cnt += 1
            cur += timedelta(days=1)
        return days_cnt
    except Exception:
        return 0


def evaluate_exit_signals(holdings: list, cfg: dict) -> list:
    """
    보유 종목 청산 시그널 평가 (기계적 손절 + 50% 분할 익절 + 고점 추적 트레일링 스탑 + 5거래일 시간 손절)
    """
    exits = []
    tp = float(cfg.get("take_profit_pct", 10.0))
    sl = float(cfg.get("stop_loss_pct", -6.0))
    use_ts = bool(cfg.get("enable_trailing_stop", True))
    use_partial = bool(cfg.get("enable_partial_tp", True))
    use_two_strike = bool(cfg.get("enable_two_strike_sl", True))
    ts_act = float(cfg.get("trailing_activate_pct", 6.0))
    ts_drop = float(cfg.get("trailing_drop_pct", 2.2))
    hard_crash_sl = round(sl * 1.5, 2)  # 예: -6% 설정 시 -9.0% 이상 급락은 1회만에 즉시 손절
    use_time_stop = bool(cfg.get("enable_time_stop", True))
    ts_days_lim = int(cfg.get("time_stop_trading_days", 5))
    ts_max_rt = float(cfg.get("time_stop_max_profit_pct", 0.0))

    hwm = load_hwm_state()
    logs_cache = load_trade_logs(limit=200) if use_time_stop else []
    held_keys = set()
    today_ymd = datetime.now(KST).strftime("%Y-%m-%d")

    for h in holdings:
        code = str(h.get("code", "")).strip().upper()
        held_keys.add(code)
        qty = int(h.get("qty", 0))
        rt = float(h.get("profit_rate", 0.0))
        if qty <= 0:
            continue

        avg_px = float(h.get("avg_price", 0.0) or 0.0)
        rec = hwm.get(code, {"peak_rt": rt, "avg_price": avg_px, "partial_done": False, "sl_strikes": 0})
        prev_avg = float(rec.get("avg_price", 0.0) or 0.0)
        # 재매수로 평단가가 0.5% 이상 변경되었으면 이전 포지션의 낡은 고점(HWM)·매수일 즉시 초기화
        if avg_px > 0 and prev_avg > 0 and abs(avg_px - prev_avg) / prev_avg >= 0.005:
            peak_rt = rt
            partial_done = False
            sl_strikes = 0
            entry_date = _lookup_entry_date(code, logs_cache) or today_ymd
        else:
            peak_rt = max(float(rec.get("peak_rt", rt)), rt)
            partial_done = bool(rec.get("partial_done", False))
            sl_strikes = int(rec.get("sl_strikes", 0))
            entry_date = str(rec.get("entry_date", "") or "") or _lookup_entry_date(code, logs_cache) or today_ymd

        # 1순위: 기계적 손절 (2회 연속 이탈 확인 + 1.5배 급락 시 즉시 손절)
        if rt <= sl:
            sl_strikes += 1
            hwm[code] = {"peak_rt": round(peak_rt, 2), "avg_price": round(avg_px, 4), "partial_done": partial_done, "sl_strikes": sl_strikes, "entry_date": entry_date}
            if (not use_two_strike) or (rt <= hard_crash_sl) or (sl_strikes >= 2):
                reason_sl = (
                    f"급락 즉시 손절 ({rt:+.2f}% ≤ {hard_crash_sl:.1f}%)"
                    if (use_two_strike and rt <= hard_crash_sl and sl_strikes == 1)
                    else (
                        f"2회 연속 이탈 확인 손절 ({rt:+.2f}% ≤ {sl:.1f}%)"
                        if use_two_strike
                        else f"기계적 손절 ({rt:+.2f}% ≤ {sl:.1f}%)"
                    )
                )
                exits.append({**h, "qty": qty, "action": "SELL", "exit_type": "STOP_LOSS", "reason": reason_sl})
            continue
        else:
            # 손절선 위로 회복되면 연속 이탈 카운트 즉시 초기화
            sl_strikes = 0
            hwm[code] = {"peak_rt": round(peak_rt, 2), "avg_price": round(avg_px, 4), "partial_done": partial_done, "sl_strikes": 0, "entry_date": entry_date}

        # 2순위: 트레일링 스탑 (고점 +ts_act% 돌파 후 고점 대비 -ts_drop% 밀리면 전량 익절)
        if use_ts and peak_rt >= ts_act and rt <= (peak_rt - ts_drop):
            exits.append({
                **h,
                "qty": qty,
                "action": "SELL",
                "exit_type": "TRAILING_STOP",
                "reason": f"트레일링 스탑 익절 (최고 {peak_rt:+.2f}% → 현재 {rt:+.2f}%, -{ts_drop:.1f}% 이탈)",
            })
            continue

        # 3순위: 목표 익절 도달 (+tp%)
        if rt >= tp:
            if use_partial and use_ts and not partial_done and qty >= 2:
                sell_qty = max(1, qty // 2)
                hwm[code]["partial_done"] = True
                exits.append({
                    **h,
                    "qty": sell_qty,
                    "action": "SELL",
                    "exit_type": "PARTIAL_TP",
                    "reason": f"1차 50% 분할 익절 ({rt:+.2f}% ≥ +{tp:.1f}%) · 잔여 {qty - sell_qty}주 트레일링",
                })
            elif not use_ts:
                exits.append({**h, "qty": qty, "action": "SELL", "exit_type": "TAKE_PROFIT", "reason": f"목표 익절 도달 ({rt:+.2f}% ≥ +{tp:.1f}%)"})
            continue

        # 4순위: 시간 손절 (Time-Stop) — 5거래일 이상 경과했는데 수익률 <= 0%인 장기 횡보·좀비 종목 자동 교체
        if use_time_stop and ts_days_lim > 0 and rt <= ts_max_rt:
            held_tdays = _count_trading_days_since(entry_date)
            if held_tdays >= ts_days_lim:
                exits.append({
                    **h,
                    "qty": qty,
                    "action": "SELL",
                    "exit_type": "TIME_STOP",
                    "reason": f"⏰ {held_tdays}거래일 시간 손절 ({rt:+.2f}% ≤ {ts_max_rt:+.1f}% · 좀비 종목 교체)",
                })

    # 더 이상 보유하지 않는 종목은 HWM에서 정리 (내부 메타 키 '_' 접두사는 보존)
    for old_k in list(hwm.keys()):
        if not str(old_k).startswith("_") and old_k not in held_keys:
            del hwm[old_k]
    save_hwm_state(hwm)
    return exits


def _get_today_sold_codes(is_us: bool = False) -> set:
    """당일(KST) 이미 전량 매도 성공한 종목 코드 집합 반환 (동일 종목 당일 반복 재매수·수수료 낭비 원천 차단)"""
    today_str = datetime.now(KST).strftime("%Y-%m-%d")
    sold: set = set()
    try:
        for r in load_trade_logs(limit=100):
            ts = str(r.get("timestamp", ""))
            if not ts.startswith(today_str):
                continue
            if "성공" not in str(r.get("status", "")):
                continue
            mode = str(r.get("mode", "")).upper()
            row_is_us = "US" in mode
            if row_is_us != is_us:
                continue
            act = str(r.get("action", "")).upper()
            if act in ("SELL", "STOP_LOSS", "EMERGENCY_STOP_LOSS", "TRAILING_STOP", "TAKE_PROFIT"):
                code = str(r.get("code", "")).strip().upper()
                if code:
                    sold.add(code if is_us else code.zfill(6))
    except Exception:
        pass
    return sold


def evaluate_buy_signals(candidates: list, holdings: list, cfg: dict) -> list:
    """N-Stock AI 추천 후보군 중 6중 안전장치·진입 필터를 통과한 매수 예정 종목 산출"""
    if cfg.get("kill_switch", False):
        return []

    held_codes = {str(h.get("code", "")).zfill(6) for h in holdings}
    sold_today = _get_today_sold_codes(is_us=False) if cfg.get("block_same_day_rebuy", True) else set()
    max_hold = int(cfg.get("max_holdings", 5))
    slots_left = max(0, max_hold - len(held_codes))
    if slots_left <= 0:
        return []

    from src.kis_broker import get_trading_mode
    budget = int(cfg.get("budget_per_stock", 1000000))
    if get_trading_mode() == "LIVE":
        live_cap = int(cfg.get("live_max_per_stock_krw", 500000))
        if live_cap > 0:
            budget = min(budget, live_cap)
    min_grade = str(cfg.get("min_grade", "A"))
    min_score = float(cfg.get("min_score", 80))
    min_prob = float(cfg.get("min_upside_prob", 70.0))
    max_chg = float(cfg.get("max_day_change_rate", 15.0))

    hc_enabled = bool(cfg.get("enable_high_conviction_boost", True))
    hc_min_prob = float(cfg.get("high_conviction_min_prob", 90.0))
    hc_min_score = float(cfg.get("high_conviction_min_score", 90))
    hc_cap_krw = int(cfg.get("live_high_conviction_cap_krw", 2000000))

    buys = []
    for c in candidates or []:
        if len(buys) >= slots_left:
            break
        code = str(c.get("code", "")).zfill(6)
        if not code.isdigit() or code in held_codes or code in sold_today:
            continue
        grade = str(c.get("grade", "B"))
        score = float(c.get("total_score", 0))
        prob = float(c.get("upside_prob", 0))
        chg = float(c.get("change_rate", 0))

        if not _grade_ok(grade, min_grade):
            continue
        if score < min_score or prob < min_prob:
            continue
        if chg > max_chg:
            continue

        is_hc_cand = hc_enabled and grade.upper() == "S" and score >= hc_min_score and prob >= hc_min_prob
        cand_budget = max(budget, hc_cap_krw) if is_hc_cand else budget
        price = int(float(c.get("price", 0)))
        if price <= 0 or price > cand_budget:
            continue

        qty = int(cand_budget // price)
        if qty <= 0:
            continue
        est_amt = qty * price
        buys.append({
            "code": code,
            "name": str(c.get("name", "")),
            "grade": grade,
            "score": score,
            "upside_prob": prob,
            "change_rate": chg,
            "price": price,
            "qty": qty,
            "est_amt": est_amt,
            "action": "BUY",
            "reason": f"AI {grade}등급({score:.0f}점) · 상승확률 {prob:.1f}%",
        })
    return buys


def _apply_intraday_timing_filter(buys: list, is_us: bool = False, enabled: bool = True) -> tuple[list, list]:
    """단타 장중 5분봉/윗꼬리 진입 타이밍 정밀 필터"""
    if not buys:
        return [], []
    if not enabled:
        for b in buys:
            b["timing_label"] = "미사용"
            b["timing_reason"] = "단타 타이밍 필터 꺼짐"
        return buys, []

    from src.intraday_timing import check_krx_intraday_timing, check_us_intraday_5m_timing
    approved, blocked = [], []
    for b in buys:
        if is_us:
            t_res = check_us_intraday_5m_timing(b["code"])
        else:
            t_res = check_krx_intraday_timing(b["code"], fallback_price=b.get("price", 0))
        b["timing_label"] = t_res.get("label", "⚪ 기본 통과")
        b["timing_reason"] = t_res.get("reason", "")
        if not t_res.get("ok", True):
            blocked.append(b)
        else:
            approved.append(b)
    return approved, blocked


def _apply_news_risk_filter(buys: list, is_us: bool = False, enabled: bool = True) -> tuple[list, list]:
    """매수 직전 최종 통과 종목에 대해 실시간 뉴스·공시 AI 악재 필터 적용"""
    if not buys:
        return [], []
    if not enabled:
        for b in buys:
            b["news_label"] = "미사용"
            b["news_reason"] = "뉴스 필터 꺼짐"
            b["news_verdict"] = "NEUTRAL"
        return buys, []

    from src.news_sentiment import analyze_stock_news_risk
    approved, blocked = [], []
    for b in buys:
        n_res = analyze_stock_news_risk(b["code"], b["name"], is_us=is_us)
        b["news_verdict"] = n_res.get("verdict", "NEUTRAL")
        b["news_label"] = n_res.get("label", "⚪ 중립")
        b["news_reason"] = n_res.get("reason", "")
        b["news_engine"] = n_res.get("engine", "")
        b["news_headlines"] = n_res.get("headlines", [])
        if b["news_verdict"] == "CRITICAL_RISK":
            blocked.append(b)
        else:
            approved.append(b)
    return approved, blocked


def _apply_regime_and_committee(
    buys: list,
    cfg: dict,
    is_us: bool = False,
) -> tuple[list, list, dict]:
    """
    거시 시장 국면(VIX + 지수 MA20) 자동 비중 조절 + ATR 변동성 역가중 + 3자 AI 투자위원회 합의 심사
    """
    from src.market_regime import detect_market_regime, compute_atr_volatility_scale
    from src.ai_committee import evaluate_three_agent_committee

    regime = detect_market_regime(is_us=is_us)
    use_regime = bool(cfg.get("enable_regime_sizing", True))
    use_comm = bool(cfg.get("enable_ai_committee", True))

    approved, committee_blocked = [], []
    from src.kis_broker import get_trading_mode
    base_budget = float(cfg.get("budget_per_us_stock_usd", 500) if is_us else cfg.get("budget_per_stock", 1000000))
    if get_trading_mode() == "LIVE":
        live_cap = int(cfg.get("live_max_per_stock_krw", 500000))
        if live_cap > 0:
            base_budget = min(base_budget, (live_cap / 1400.0) if is_us else float(live_cap))

    hc_enabled = (not is_us) and bool(cfg.get("enable_high_conviction_boost", True))
    hc_min_prob = float(cfg.get("high_conviction_min_prob", 90.0))
    hc_min_score = float(cfg.get("high_conviction_min_score", 90))
    hc_cap_krw = int(cfg.get("live_high_conviction_cap_krw", 2000000))

    for b in buys:
        # 1) 3자 AI 투자위원회 (차트·뉴스·거시) 합의 심사 먼저 수행 (초확신 부스트 3/3 만장일치 자격 판별)
        if use_comm:
            t_res = {"ok": True, "label": b.get("timing_label", "⚪ 통과")}
            n_res = {"verdict": b.get("news_verdict", "NEUTRAL"), "reason": b.get("news_reason", "")}
            c_res = evaluate_three_agent_committee(b, t_res, n_res, regime)
            b["committee_badge"] = c_res["badge"]
            b["committee_summary"] = c_res["summary"]
            if not c_res["approved"]:
                committee_blocked.append(b)
                continue
        else:
            b["committee_badge"] = "미사용"
            b["committee_summary"] = "-"

        # 2) 초확신(90%+) 4중 자격 판별: S등급 + 90점+ + 상승확률 90%+ + 3/3 만장일치 + 비하락장
        is_hc = (
            hc_enabled
            and str(b.get("grade", "")).upper() == "S"
            and float(b.get("score", 0)) >= hc_min_score
            and float(b.get("upside_prob", 0)) >= hc_min_prob
            and str(regime.get("regime", "")) != "BEAR"
            and (("3/3" in str(b.get("committee_badge", ""))) or (not use_comm))
        )
        b["high_conviction"] = is_hc
        stock_base = float(max(base_budget, hc_cap_krw)) if is_hc else base_budget

        # 3) 거시 국면 × 종목 변동성(ATR) 리스크 패리티 비중 자동 조절
        reg_mult = float(regime.get("multiplier", 1.0)) if use_regime else 1.0
        atr_mult, atr_lbl = compute_atr_volatility_scale(b.get("change_rate", 0.0)) if use_regime else (1.0, "고정비중")
        eff_budget = stock_base * reg_mult * atr_mult
        px = float(b.get("price_usd") if is_us else b.get("price", 0))
        if px > 0 and use_regime:
            new_qty = max(1, int(eff_budget // px)) if eff_budget >= px else (1 if stock_base >= px else 0)
            b["qty"] = new_qty
            if is_us:
                b["est_amt_usd"] = round(new_qty * px, 2)
            else:
                b["est_amt"] = int(new_qty * px)
        if b.get("qty", 0) <= 0:
            committee_blocked.append(b)
            continue
        hc_tag = f"🔥초확신90%+(상한{hc_cap_krw // 10000}만) · " if is_hc else ""
        b["sizing_note"] = f"{hc_tag}{regime['regime']}({int(reg_mult*100)}%)×{atr_lbl}"

        approved.append(b)
    return approved, committee_blocked, regime


def _get_today_buy_spent_krw() -> int:
    """오늘(KST) 이미 체결된 신규 매수 누적 금액(원) 계산 — 실전 1일 매수 하드캡 검사용"""
    try:
        today_prefix = datetime.now(KST).strftime("%Y-%m-%d")
        logs = load_trade_logs()
        spent = 0
        for row in logs:
            if not str(row.get("timestamp", "")).startswith(today_prefix):
                continue
            if str(row.get("action", "")).upper() != "BUY":
                continue
            if "성공" not in str(row.get("status", "")):
                continue
            qty = int(row.get("qty", 0) or 0)
            px_str = str(row.get("price", "0")).strip()
            is_usd = "$" in px_str or "US" in str(row.get("mode", "")).upper()
            try:
                px = float(px_str.replace("$", "").replace(",", "").replace("원", "").strip())
            except Exception:
                px = 0.0
            if qty > 0 and px > 0:
                spent += int(round(qty * px * (1400.0 if is_usd else 1.0)))
        return spent
    except Exception:
        return 0


def _apply_cash_and_budget_guardrail(
    buys: list,
    cfg: dict,
    is_us: bool,
    cash_available_krw: int,
    total_equity_krw: int,
    market_invested_krw: int,
) -> tuple[list, str]:
    """
    실전투자 대비 예수금 보호 & 시장별 예산 상한(Cap) + LIVE 전용 3중 하드캡 가드레일:
    1) 전체 순자산의 min_cash_reserve_pct(%)는 비상 현금으로 잠금
    2) 국내/미국 각각 kr_budget_cap_krw / us_budget_cap_krw 상한 초과 매수 차단
    3) LIVE 모드 활성 시 1종목당 상한(live_max_per_stock_krw) 및 1일 누적 매수 상한(live_daily_buy_cap_krw) 강제 적용
    """
    if not buys or total_equity_krw <= 0:
        return buys, ""
    from src.kis_broker import get_trading_mode
    is_live_mode = get_trading_mode() == "LIVE"
    reserve_pct = max(0.0, min(80.0, float(cfg.get("min_cash_reserve_pct", 20.0))))
    min_cash_floor = int(total_equity_krw * (reserve_pct / 100.0))
    cap_krw = int(cfg.get("us_budget_cap_krw", 5000000) if is_us else cfg.get("kr_budget_cap_krw", 5000000))
    live_per_stock_cap = int(cfg.get("live_max_per_stock_krw", 500000))
    live_daily_cap = int(cfg.get("live_daily_buy_cap_krw", 1000000))
    hc_per_stock_cap = int(cfg.get("live_high_conviction_cap_krw", 2000000))
    hc_daily_cap = int(cfg.get("live_high_conviction_daily_cap_krw", 2500000))
    hc_budget_boost = int(cfg.get("live_high_conviction_budget_boost_krw", 2000000))
    today_spent = _get_today_buy_spent_krw() if is_live_mode else 0
    remaining_daily_live = max(0, live_daily_cap - today_spent) if is_live_mode else 10**12

    spendable_cash = max(0, int(cash_available_krw) - min_cash_floor)
    remaining_cap = max(0, cap_krw - int(market_invested_krw))
    allowed_buys = []
    block_note = ""

    for b in buys:
        is_hc = (not is_us) and bool(b.get("high_conviction", False)) and bool(cfg.get("enable_high_conviction_boost", True))
        eff_per_stock_cap = max(live_per_stock_cap, hc_per_stock_cap) if is_hc else live_per_stock_cap
        eff_daily_rem = (max(0, max(live_daily_cap, hc_daily_cap) - today_spent) if is_live_mode else 10**12) if is_hc else remaining_daily_live
        eff_rem_cap = (remaining_cap + hc_budget_boost) if is_hc else remaining_cap

        px = float(b.get("limit_price_usd", 0) if is_us else b.get("price", 0))
        qty = int(b.get("qty", 0))
        est_krw = int(round(px * qty * (1400.0 if is_us else 1.0)))
        if est_krw <= 0 or px <= 0:
            continue

        # 초확신 종목이 남은 일일한도/가용예수금/예산상한을 초과하면 최소 주문액(30만원) 이상일 때만 잔여 한도에 맞춤 (미만은 자투리 슬롯 낭비 방지 스킵)
        hc_min_order_krw = int(cfg.get("live_high_conviction_min_order_krw", 300000))
        if is_hc:
            max_allow_krw = min(
                eff_per_stock_cap if (is_live_mode and eff_per_stock_cap > 0) else 10**12,
                eff_daily_rem if (is_live_mode and hc_daily_cap > 0) else 10**12,
                spendable_cash,
                eff_rem_cap if cap_krw > 0 else 10**12,
            )
            if max_allow_krw < est_krw:
                lim_show = max(live_daily_cap, hc_daily_cap)
                if max_allow_krw < hc_min_order_krw or max_allow_krw < px:
                    block_note = f"🔴 LIVE 안전장치: 잔여 한도 부족({int(max_allow_krw):,}원 < 최소 {hc_min_order_krw:,}원 · 일일한도 {lim_show:,}원) — 자투리 매수 스킵"
                    continue
                adj_qty = int(max_allow_krw // px)
                adj_amt = int(adj_qty * px)
                if adj_qty <= 0 or adj_amt < hc_min_order_krw:
                    block_note = f"🔴 LIVE 안전장치: 잔여 한도 부족({adj_amt:,}원 < 최소 {hc_min_order_krw:,}원 · 일일한도 {lim_show:,}원) — 자투리 매수 스킵"
                    continue
                b["qty"] = adj_qty
                b["est_amt"] = adj_amt
                est_krw = adj_amt
                b["sizing_note"] = f"{b.get('sizing_note', '')} (잔여한도 {int(max_allow_krw // 10000)}만 맞춤)".strip()

        if is_live_mode and eff_per_stock_cap > 0 and est_krw > eff_per_stock_cap:
            block_note = f"🔴 LIVE 안전장치: 1종목 주문 상한({eff_per_stock_cap:,}원) 초과 차단 ({est_krw:,}원)"
            continue
        if is_live_mode and (hc_daily_cap if is_hc else live_daily_cap) > 0 and est_krw > eff_daily_rem:
            lim_show = max(live_daily_cap, hc_daily_cap) if is_hc else live_daily_cap
            block_note = f"🔴 LIVE 안전장치: 1일 최대 신규매수 한도({lim_show:,}원) 도달 — 추가 매수 차단"
            continue
        if est_krw > spendable_cash:
            block_note = f"예수금 보호 가드레일 작동 (최소 비상현금 {reserve_pct:.0f}% = {min_cash_floor:,}원 유지)"
            continue
        if cap_krw > 0 and est_krw > eff_rem_cap:
            mkt_nm = "미국주식" if is_us else "국내주식"
            block_note = f"{mkt_nm} 예산 상한({cap_krw:,}원) 도달 — 추가 매수 차단"
            continue
        allowed_buys.append(b)
        spendable_cash -= est_krw
        remaining_cap = max(0, remaining_cap - est_krw)
        remaining_daily_live = max(0, remaining_daily_live - est_krw)
        today_spent += est_krw

    return allowed_buys, block_note


def fetch_kr_intraday_indices() -> dict:
    """네이버 금융 실시간 모바일 지수 API로 코스피·코스닥 장중 등락률(%) 조회 (무인증·초고속)"""
    import requests
    out = {"kospi_pct": None, "kosdaq_pct": None, "kospi_val": "", "kosdaq_val": ""}
    headers = {"User-Agent": "Mozilla/5.0"}
    for idx, k_pct, k_val in (("KOSPI", "kospi_pct", "kospi_val"), ("KOSDAQ", "kosdaq_pct", "kosdaq_val")):
        try:
            r = requests.get(f"https://m.stock.naver.com/api/index/{idx}/basic", headers=headers, timeout=4)
            if r.status_code == 200:
                d = r.json()
                ratio = d.get("fluctuationsRatio")
                if ratio is not None:
                    out[k_pct] = float(str(ratio).replace(",", "").strip())
                out[k_val] = str(d.get("closePrice", "")).strip()
        except Exception:
            pass
    return out


def _check_kr_intraday_crash_brake(cfg: dict) -> tuple[bool, str, dict]:
    """
    국내 지수 실시간 급락 브레이크:
    미국 VIX가 안정적이어도 한국장 단독 급락(KOSPI -1.5% 이하 또는 KOSDAQ -2.0% 이하) 시
    신규 매수를 즉시 차단해 폭락장 떨어지는 칼날 진입을 원천 예방 (기존 보유 손절/익절은 정상 유지)
    """
    idx = fetch_kr_intraday_indices()
    if not bool(cfg.get("enable_kr_index_brake", True)):
        return False, "", idx
    kp_lim = float(cfg.get("kr_kospi_brake_pct", -1.5))
    kq_lim = float(cfg.get("kr_kosdaq_brake_pct", -2.0))
    kp = idx.get("kospi_pct")
    kq = idx.get("kosdaq_pct")
    kp_hit = kp is not None and kp <= kp_lim
    kq_hit = kq is not None and kq <= kq_lim
    if kp_hit or kq_hit:
        kp_s = f"{kp:+.2f}%" if kp is not None else "N/A"
        kq_s = f"{kq:+.2f}%" if kq is not None else "N/A"
        reason = f"국내 지수 실시간 급락 브레이크 발동 (KOSPI {kp_s} / KOSDAQ {kq_s}) — 신규 매수 자동 차단"
        return True, reason, idx
    return False, "", idx


def _count_today_exit_outcomes(market: str = "KR") -> tuple[int, int]:
    """오늘(KST) 해당 시장의 (손절 종목 수, 익절 종목 수) 집계 — 동일 종목 분할익절 중복 카운트 방지"""
    try:
        today_prefix = datetime.now(KST).strftime("%Y-%m-%d")
        mkt = str(market or "KR").upper()
        logs = load_trade_logs(limit=120)
        sl_codes: set[str] = set()
        tp_codes: set[str] = set()
        for row in logs:
            if not str(row.get("timestamp", "")).startswith(today_prefix):
                continue
            if "성공" not in str(row.get("status", "")):
                continue
            mode_u = str(row.get("mode", "")).upper()
            row_is_us = "US" in mode_u
            if (mkt == "US" and not row_is_us) or (mkt == "KR" and row_is_us):
                continue
            code = str(row.get("code", "")).strip().upper() or str(row.get("name", ""))
            act_u = str(row.get("action", "")).upper()
            reason = str(row.get("reason", ""))
            if act_u in ("STOP_LOSS", "EMERGENCY_STOP_LOSS") or ("손절" in reason):
                sl_codes.add(code)
            elif act_u in ("TRAILING_STOP", "TAKE_PROFIT", "PARTIAL_TAKE_PROFIT") or ("익절" in reason) or ("트레일링" in reason):
                tp_codes.add(code)
        return len(sl_codes), len(tp_codes)
    except Exception:
        return 0, 0


def _count_today_stop_losses(market: str = "KR") -> int:
    """오늘(KST) 해당 시장에서 체결된 손절 종목 수 (하위 호환 래퍼)"""
    sl_cnt, _ = _count_today_exit_outcomes(market)
    return sl_cnt


def _check_or_set_daily_loss_latch(market: str, eval_profit_rate: float, cfg: dict) -> tuple[bool, str]:
    """
    일일 손실 한도 당일 영구 잠금 (Daily Latch):
    - 일일 손실 한도(daily_loss_limit_pct) 도달 시 금일 장 마감까지 신규 매수 영구 잠금.
    - 순손절(당일 손절 종목 수 - 당일 익절 종목 수) >= max_daily_stop_losses(기본 3회) 도달 시 영구 잠금.
      (이미 익절로 수익을 쌓은 상승장에서 구 보유종목 손절 2건으로 하루 종일 매수가 잠기는 기회비용 방지)
    """
    today = datetime.now(KST).strftime("%Y-%m-%d")
    mkt = str(market or "KR").upper()
    latch_key = f"{today}:{mkt}"
    loss_lim = float(cfg.get("daily_loss_limit_pct", -3.0))
    sl_lim = int(cfg.get("max_daily_stop_losses", 3))

    hwm = load_hwm_state()
    latches = hwm.get("_daily_loss_latch")
    if not isinstance(latches, dict):
        latches = {}
    # 어제 이전 잠금 자동 해제
    latches = {k: v for k, v in latches.items() if str(k).startswith(today + ":")}

    sl_cnt, tp_cnt = _count_today_exit_outcomes(mkt)
    net_sl = sl_cnt - tp_cnt

    if latch_key in latches:
        existing_msg = str(latches[latch_key])
        # 기존 구(舊) '당일 손절 N회' 잠금이 상향된 순손절 기준(net_sl < sl_lim)을 하회하면 자동 해제
        if ("당일 손절" in existing_msg or "순손절" in existing_msg) and (sl_lim <= 0 or net_sl < sl_lim):
            latches.pop(latch_key, None)
            hwm["_daily_loss_latch"] = latches
            save_hwm_state(hwm)
        else:
            return True, existing_msg

    triggered_reason = ""
    if eval_profit_rate <= loss_lim:
        triggered_reason = f"일일 손실 한도({loss_lim}%) 도달 — 금일 장 마감까지 신규 매수 영구 잠금"
    elif sl_lim > 0 and net_sl >= sl_lim:
        triggered_reason = (
            f"당일 순손절 {net_sl}회 도달 (손절 {sl_cnt}건 - 익절 {tp_cnt}건 ≥ 상한 {sl_lim}회) — 금일 장 마감까지 신규 매수 영구 잠금"
        )

    if triggered_reason:
        latches[latch_key] = triggered_reason
        hwm["_daily_loss_latch"] = latches
        save_hwm_state(hwm)
        return True, triggered_reason

    return False, ""


def run_trading_cycle(candidates: list, dry_run: bool = True) -> dict:
    """
    1회 자동매매 사이클 실행
    - dry_run=True: 실제 주문 없이 매수/매도 예정 시뮬레이션 결과만 반환 (키 미등록 시에도 작동)
    - dry_run=False: 한국투자증권 모의투자 계좌(VTS)에 실제 시장가 주문 전송
    """
    cfg = load_autotrader_config()
    broker = KISVirtualBroker()
    holdings = []
    summary = {}
    blocked_reason = ""

    if broker.is_ready:
        bal = broker.get_account_balance()
        if bal.get("ok"):
            holdings = bal["holdings"]
            summary = bal["summary"]
            latched, latch_reason = _check_or_set_daily_loss_latch("KR", float(summary.get("eval_profit_rate", 0.0)), cfg)
            if latched:
                blocked_reason = latch_reason
        elif not dry_run:
            return {"ok": False, "error": bal.get("error", "모의계좌 연결 실패"), "buys": [], "sells": [], "executed": []}
    elif not dry_run:
        return {"ok": False, "error": "KIS 모의투자 API 키([kis_vts])가 등록되어 있지 않습니다.", "buys": [], "sells": [], "executed": []}

    kr_brake_hit, kr_brake_reason, kr_indices = _check_kr_intraday_crash_brake(cfg)
    if kr_brake_hit and not blocked_reason:
        blocked_reason = kr_brake_reason

    sells = evaluate_exit_signals(holdings, cfg)
    raw_buys = [] if (cfg.get("kill_switch") or blocked_reason) else evaluate_buy_signals(candidates, holdings, cfg)
    timed_buys, timing_blocked = _apply_intraday_timing_filter(raw_buys, is_us=False, enabled=bool(cfg.get("enable_intraday_timing", True)))
    news_ok_buys, news_blocked = _apply_news_risk_filter(timed_buys, is_us=False, enabled=bool(cfg.get("enable_news_filter", True)))
    buys, committee_blocked, regime_info = _apply_regime_and_committee(news_ok_buys, cfg, is_us=False)
    max_per_cycle = max(1, int(cfg.get("max_buys_per_cycle", 1)))
    if len(buys) > max_per_cycle:
        buys = buys[:max_per_cycle]
    if broker.is_ready and summary and buys:
        buys, cash_block = _apply_cash_and_budget_guardrail(
            buys=buys,
            cfg=cfg,
            is_us=False,
            cash_available_krw=int(summary.get("cash_available", 0)),
            total_equity_krw=int(summary.get("total_eval", 0)),
            market_invested_krw=int(summary.get("stock_eval", 0)),
        )
        if cash_block and not blocked_reason and not buys:
            blocked_reason = cash_block

    executed = []
    chased = []
    if not dry_run:
        # Step 1: 이전 사이클의 미체결 주문이 남아있으면 Smart Order Chaser로 자동 취소·재주문
        try:
            chased = broker.chase_unfilled_us_orders()
            for ch in chased:
                append_trade_log({
                    "mode": "SMART_CHASER",
                    "action": ch.get("side", "SELL"),
                    "code": ch.get("code", ""),
                    "name": ch.get("name", ""),
                    "qty": ch.get("qty", 0),
                    "price": f"${ch.get('new_price', 0):.2f}",
                    "reason": f"미체결 자동 추격 정정 (${ch.get('old_price', 0):.2f}→${ch.get('new_price', 0):.2f})",
                    "status": ch.get("status", ""),
                    "order_no": ch.get("order_no", ""),
                })
        except Exception:
            chased = []

        _kr_log_mode = "REAL_LIVE" if broker.is_live else "VTS_LIVE"
        for s in sells:
            res = broker.place_order("SELL", s["code"], s["qty"], order_type="01")
            rec = {
                "mode": _kr_log_mode,
                "action": "SELL",
                "code": s["code"],
                "name": s["name"],
                "qty": s["qty"],
                "price": s.get("cur_price", 0),
                "reason": s["reason"],
                "status": "성공" if res.get("ok") else f"실패({res.get('error', '')[:40]})",
                "order_no": res.get("order_no", ""),
            }
            append_trade_log(rec)
            executed.append(rec)

        for b in buys:
            res = broker.place_order("BUY", b["code"], b["qty"], order_type="01")
            rec = {
                "mode": _kr_log_mode,
                "action": "BUY",
                "code": b["code"],
                "name": b["name"],
                "qty": b["qty"],
                "price": b["price"],
                "reason": b["reason"],
                "status": "성공" if res.get("ok") else f"실패({res.get('error', '')[:40]})",
                "order_no": res.get("order_no", ""),
            }
            append_trade_log(rec)
            executed.append(rec)
    else:
        for item in sells + buys:
            append_trade_log({
                "mode": "DRY_RUN",
                "action": item["action"],
                "code": item["code"],
                "name": item["name"],
                "qty": item["qty"],
                "price": item.get("price") or item.get("cur_price", 0),
                "reason": item["reason"],
                "status": "시뮬레이션 완료",
                "order_no": "-",
            })

    return {
        "ok": True,
        "dry_run": dry_run,
        "kis_connected": broker.is_ready,
        "kill_switch": cfg.get("kill_switch", False),
        "blocked_reason": blocked_reason,
        "summary": summary,
        "holdings": holdings,
        "sells": sells,
        "buys": buys,
        "timing_blocked": timing_blocked,
        "news_blocked": news_blocked,
        "committee_blocked": committee_blocked,
        "regime": regime_info,
        "kr_indices": kr_indices,
        "chased": chased,
        "executed": executed,
    }


def evaluate_us_buy_signals(candidates: list, holdings: list, cfg: dict) -> list:
    """미국주식 AI 추천 후보군 중 안전 필터를 통과한 매수 예정 종목 산출 (USD 기준)"""
    if cfg.get("kill_switch", False):
        return []

    held_codes = {str(h.get("code", "")).strip().upper() for h in holdings}
    sold_today = _get_today_sold_codes(is_us=True) if cfg.get("block_same_day_rebuy", True) else set()
    max_hold = int(cfg.get("max_holdings", 5))
    slots_left = max(0, max_hold - len(held_codes))
    if slots_left <= 0:
        return []

    from src.kis_broker import get_trading_mode
    budget_usd = float(cfg.get("budget_per_us_stock_usd", 500))
    if get_trading_mode() == "LIVE":
        live_cap = int(cfg.get("live_max_per_stock_krw", 500000))
        if live_cap > 0:
            budget_usd = min(budget_usd, round(live_cap / 1400.0, 2))
    min_grade = str(cfg.get("min_grade", "A"))
    min_score = float(cfg.get("min_score", 80))
    min_prob = float(cfg.get("min_upside_prob", 70.0))
    max_chg = float(cfg.get("max_day_change_rate", 15.0))

    buys = []
    for c in candidates or []:
        if len(buys) >= slots_left:
            break
        ticker = str(c.get("code", "")).strip().upper()
        if not ticker or ticker in held_codes or ticker in sold_today:
            continue
        price_usd = float(c.get("price_usd", 0) or 0)
        if price_usd <= 0 or price_usd > budget_usd:
            continue
        grade = str(c.get("grade", "B"))
        score = float(c.get("total_score", 0) or 0)
        prob = float(c.get("upside_prob", 0) or 0)
        chg = float(c.get("change_rate", 0) or 0)

        if not _grade_ok(grade, min_grade):
            continue
        if score < min_score or prob < min_prob:
            continue
        if chg > max_chg:
            continue

        qty = int(budget_usd // price_usd)
        if qty <= 0:
            continue
        # 미국주식 지정가 체결용 +0.5% 버퍼 가격
        limit_price = round(price_usd * 1.005, 2)
        buys.append({
            "code": ticker,
            "name": str(c.get("name", ticker)),
            "market": str(c.get("market", "NASDAQ")),
            "grade": grade,
            "score": score,
            "upside_prob": prob,
            "change_rate": chg,
            "price_usd": round(price_usd, 2),
            "limit_price_usd": limit_price,
            "qty": qty,
            "est_amt_usd": round(qty * price_usd, 2),
            "action": "BUY",
            "reason": f"미국 AI {grade}등급({score:.0f}점) · 상승확률 {prob:.1f}%",
        })
    return buys


def run_us_trading_cycle(candidates: list, dry_run: bool = True) -> dict:
    """미국주식(NASDAQ·NYSE·AMEX) 자동매매 1회 실행 사이클 (실전 국내 전용 시 자동 비활성화)"""
    cfg = load_autotrader_config()
    broker = KISVirtualBroker()
    if broker.is_live and cfg.get("live_kr_only", True):
        return {
            "ok": True,
            "skipped": True,
            "dry_run": dry_run,
            "holdings": [],
            "summary": {},
            "buys": [],
            "sells": [],
            "executed": [],
            "chased": [],
            "timing_blocked": [],
            "news_blocked": [],
            "committee_blocked": [],
            "blocked_reason": "🇰🇷 실전(LIVE) 국내 전용 모드(live_kr_only=ON) — 미국 자동매매 비활성화",
        }
    holdings = []
    summary = {}
    blocked_reason = ""

    if broker.is_ready:
        bal = broker.get_us_account_balance("NASD")
        if bal.get("ok"):
            holdings = bal["holdings"]
            summary = bal["summary"]
            latched, latch_reason = _check_or_set_daily_loss_latch("US", float(summary.get("eval_profit_rate", 0.0)), cfg)
            if latched:
                blocked_reason = latch_reason
        elif not dry_run:
            return {"ok": False, "error": bal.get("error", "미국 모의계좌 조회 실패"), "buys": [], "sells": [], "executed": []}
    elif not dry_run:
        return {"ok": False, "error": "KIS 모의투자 API 키([kis_vts])가 등록되어 있지 않습니다.", "buys": [], "sells": [], "executed": []}

    sells = evaluate_exit_signals(holdings, cfg)
    raw_buys = [] if (cfg.get("kill_switch") or blocked_reason) else evaluate_us_buy_signals(candidates, holdings, cfg)
    timed_buys, timing_blocked = _apply_intraday_timing_filter(raw_buys, is_us=True, enabled=bool(cfg.get("enable_intraday_timing", True)))
    news_ok_buys, news_blocked = _apply_news_risk_filter(timed_buys, is_us=True, enabled=bool(cfg.get("enable_news_filter", True)))
    buys, committee_blocked, regime_info = _apply_regime_and_committee(news_ok_buys, cfg, is_us=True)
    max_per_cycle = max(1, int(cfg.get("max_buys_per_cycle", 1)))
    if len(buys) > max_per_cycle:
        buys = buys[:max_per_cycle]
    if broker.is_ready and summary and buys:
        try:
            kr_ref = broker.get_account_balance()
            kr_sum = kr_ref.get("summary") or {} if kr_ref.get("ok") else {}
            us_eval_krw = int(summary.get("total_eval_krw", 0) or round(float(summary.get("total_eval_usd", 0)) * 1400))
            cash_krw = max(0, int(kr_sum.get("cash_available", 0)) - int(summary.get("purchase_total_krw", 0)))
            tot_eq_krw = int(kr_sum.get("total_eval", 0)) + us_eval_krw
            buys, cash_block = _apply_cash_and_budget_guardrail(
                buys=buys,
                cfg=cfg,
                is_us=True,
                cash_available_krw=cash_krw,
                total_equity_krw=tot_eq_krw,
                market_invested_krw=us_eval_krw,
            )
            if cash_block and not blocked_reason and not buys:
                blocked_reason = cash_block
        except Exception:
            pass

    executed = []
    chased = []
    if not dry_run:
        # Step 1: 이전 사이클의 미체결 주문이 남아있으면 Smart Order Chaser로 자동 취소·재주문
        try:
            chased = broker.chase_unfilled_us_orders()
            for ch in chased:
                append_trade_log({
                    "mode": "SMART_CHASER",
                    "action": ch.get("side", "SELL"),
                    "code": ch.get("code", ""),
                    "name": ch.get("name", ""),
                    "qty": ch.get("qty", 0),
                    "price": f"${ch.get('new_price', 0):.2f}",
                    "reason": f"미체결 자동 추격 정정 (${ch.get('old_price', 0):.2f}→${ch.get('new_price', 0):.2f})",
                    "status": ch.get("status", ""),
                    "order_no": ch.get("order_no", ""),
                })
        except Exception:
            chased = []

        _us_log_mode = "REAL_US_LIVE" if broker.is_live else "VTS_US_LIVE"
        for s in sells:
            sell_px = round(float(s.get("cur_price", 0)) * 0.995, 2)
            res = broker.place_us_order("SELL", s["code"], s["qty"], sell_px, market=s.get("exchange", "NASD"))
            rec = {
                "mode": _us_log_mode,
                "action": "SELL",
                "code": s["code"],
                "name": s["name"],
                "qty": s["qty"],
                "price": f"${sell_px:.2f}",
                "reason": s["reason"],
                "status": "성공" if res.get("ok") else f"실패({res.get('error', '')[:40]})",
                "order_no": res.get("order_no", ""),
            }
            append_trade_log(rec)
            executed.append(rec)

        for b in buys:
            res = broker.place_us_order("BUY", b["code"], b["qty"], b["limit_price_usd"], market=b.get("market", "NASD"))
            rec = {
                "mode": _us_log_mode,
                "action": "BUY",
                "code": b["code"],
                "name": b["name"],
                "qty": b["qty"],
                "price": f"${b['limit_price_usd']:.2f}",
                "reason": b["reason"],
                "status": "성공" if res.get("ok") else f"실패({res.get('error', '')[:40]})",
                "order_no": res.get("order_no", ""),
            }
            append_trade_log(rec)
            executed.append(rec)
    else:
        for item in sells + buys:
            px = item.get("price_usd") or item.get("cur_price", 0)
            append_trade_log({
                "mode": "DRY_RUN_US",
                "action": item["action"],
                "code": item["code"],
                "name": item["name"],
                "qty": item["qty"],
                "price": f"${float(px):.2f}",
                "reason": item["reason"],
                "status": "미국 시뮬레이션 완료",
                "order_no": "-",
            })

    return {
        "ok": True,
        "market": "US",
        "dry_run": dry_run,
        "kis_connected": broker.is_ready,
        "kill_switch": cfg.get("kill_switch", False),
        "blocked_reason": blocked_reason,
        "summary": summary,
        "holdings": holdings,
        "sells": sells,
        "buys": buys,
        "timing_blocked": timing_blocked,
        "news_blocked": news_blocked,
        "committee_blocked": committee_blocked,
        "regime": regime_info,
        "chased": chased,
        "executed": executed,
    }

