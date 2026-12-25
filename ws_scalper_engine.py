"""
Stock Radar - Step 2: PC Background 0.1s Real-Time WebSocket Scalper Engine (KIS VTS ONLY)
대표님 PC 백그라운드 상시 실행용 한국투자증권 모의투자(VTS) 0.1초 실시간 체결 감시·초단타 청산 엔진

기능:
  1. KIS 모의투자 WebSocket (ws://ops.koreainvestment.com:31000) 직결
     - 국내주식 실시간 체결가: TR_ID = H0STCNT0
     - 미국주식 실시간 체결가: TR_ID = HDFSCNT0 (DNAS / DNYS / DAMS)
  2. 0.1초 단위 실시간 틱 감시:
     - 급락 시 1틱 즉시 비상 손절 (설정 손절폭 × 1.5배 이상 급락)
     - 일반 손절: 순간 이상호가(스파이크) 방어용 3틱 연속 확인 후 즉시 매도
     - 고점 추적 트레일링 스탑 (High-Water Mark 실시간 갱신)
     - 1차 목표가 도달 시 50% 분할 익절 + 잔여 50% 수익 극대화
  3. 3분마다 보유종목 자동 동기화 + KIS PINGPONG 자동 응답 + 끊김 시 자동 재접속
  4. 장외 시간에는 CPU/트래픽 0% 수준 절전 대기

실행 방법:
  - 자가 진단 (키 없이 로직 테스트): python ws_scalper_engine.py --self-test
  - 시뮬레이션 감시 (주문 미전송):   python ws_scalper_engine.py --dry-run
  - 실전 모의투자 상시 감시:         python ws_scalper_engine.py
"""

import argparse
import asyncio
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

import requests

# 프로젝트 루트 경로 등록
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from src.auto_trader import (
    append_trade_log,
    load_autotrader_config,
    load_hwm_state,
    save_hwm_state,
    send_telegram_alert,
)
from src.kis_broker import (
    KIS_LIVE_BASE_URL,
    KIS_LIVE_WS_URL,
    KIS_VTS_BASE_URL,
    KIS_VTS_WS_URL,
    KISVirtualBroker,
    get_trading_mode,
)

KST = timezone(timedelta(hours=9))
# 기본값은 VTS(모의투자 31000) · TRADING_MODE=LIVE + KIS_LIVE_ARMED=YES 2중 해제 시에만 LIVE(21000) 분기
def get_active_ws_endpoints() -> Tuple[str, str, str]:
    mode = get_trading_mode()
    if mode == "LIVE":
        return "LIVE", KIS_LIVE_BASE_URL, KIS_LIVE_WS_URL
    return "VTS", KIS_VTS_BASE_URL, KIS_VTS_WS_URL
SECRETS_TOML_PATH = os.path.join(BASE_DIR, ".streamlit", "secrets.toml")
LOG_OUT_PATH = os.path.join(BASE_DIR, "data", "ws_scalper.log")
PID_FILE_PATH = os.path.join(BASE_DIR, "data", "ws_scalper.pid")
HEARTBEAT_FILE_PATH = os.path.join(BASE_DIR, "data", "ws_scalper_heartbeat.json")


def _is_pid_running(pid: int) -> bool:
    """Windows/POSIX 공통 프로세스 생존 여부 확인"""
    if pid <= 0:
        return False
    try:
        if os.name == "nt":
            import ctypes
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
            if not handle:
                return False
            try:
                exit_code = ctypes.c_ulong()
                if ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                    return exit_code.value == 259  # STILL_ACTIVE
                return True
            finally:
                ctypes.windll.kernel32.CloseHandle(handle)
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def _acquire_single_instance_lock() -> bool:
    """중복 실행(이중 주문·접속키 충돌) 방지를 위한 단일 인스턴스 PID 잠금"""
    try:
        os.makedirs(os.path.dirname(PID_FILE_PATH), exist_ok=True)
        if os.path.exists(PID_FILE_PATH):
            try:
                with open(PID_FILE_PATH, "r", encoding="utf-8") as f:
                    old_pid = int(f.read().strip() or "0")
                if old_pid and old_pid != os.getpid() and _is_pid_running(old_pid):
                    _log(f"ℹ️ 이미 실행 중인 초단타 엔진(PID={old_pid})이 감지되어 중복 실행을 종료합니다.")
                    return False
            except Exception:
                pass
        with open(PID_FILE_PATH, "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))
        return True
    except Exception:
        return True


def _write_heartbeat(status: str, watching: list | None = None, tick_count: int = 0, note: str = ""):
    """엔진 생존 상태(Heartbeat) JSON 갱신"""
    try:
        os.makedirs(os.path.dirname(HEARTBEAT_FILE_PATH), exist_ok=True)
        payload = {
            "pid": os.getpid(),
            "status": status,
            "watching_count": len(watching or []),
            "watching_codes": list(watching or []),
            "tick_count": int(tick_count),
            "note": note,
            "updated_at": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
        }
        with open(HEARTBEAT_FILE_PATH, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

# 주요 NYSE 상장 종목 매핑 (KIS HDFSCNT0 TR_KEY 접두사 DNYS 판별용)
NYSE_TICKERS = {
    "IONQ", "ORCL", "TSM", "BABA", "VRT", "GEV", "SPOT", "UBER",
    "ANET", "RDDT", "SNOW", "NET", "SQ", "SHOP", "PLTR", "NOW",
    "CRM", "KO", "DIS", "JPM", "BAC", "WMT", "LLY", "NVO",
}
# PLTR은 2024년 11월 NASDAQ 이전 완료 -> NASDAQ 우선
NYSE_TICKERS.discard("PLTR")


def _log(msg: str):
    ts = datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}][WS-Scalper] {msg}"
    try:
        os.makedirs(os.path.dirname(LOG_OUT_PATH), exist_ok=True)
        # 2MB 초과 시 자동 로그 로테이션 (PC 디스크 용량 보호)
        if os.path.exists(LOG_OUT_PATH) and os.path.getsize(LOG_OUT_PATH) > 2 * 1024 * 1024:
            bak_path = LOG_OUT_PATH + ".1"
            if os.path.exists(bak_path):
                os.remove(bak_path)
            os.replace(LOG_OUT_PATH, bak_path)
        with open(LOG_OUT_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass
    try:
        if sys.stdout is not None:
            print(line, flush=True)
    except Exception:
        pass


def load_local_secrets_to_env() -> Tuple[str, str, str]:
    """
    환경변수 또는 .streamlit/secrets.toml에서 [kis_vts], [kis_live], [telegram], [alerts], [github] 설정을 로드해 os.environ에 주입.
    (Streamlit 없이 단독 Python 프로세스로 실행될 때 KISVirtualBroker와 100% 호환 · VTS/LIVE 자동 분기)
    """
    if os.path.exists(SECRETS_TOML_PATH):
        try:
            import tomllib
            with open(SECRETS_TOML_PATH, "rb") as f:
                data = tomllib.load(f)
            kis = data.get("kis_vts", {})
            if isinstance(kis, dict):
                if kis.get("app_key") and not os.environ.get("KIS_VTS_APP_KEY"):
                    os.environ["KIS_VTS_APP_KEY"] = str(kis["app_key"]).strip()
                if kis.get("app_secret") and not os.environ.get("KIS_VTS_APP_SECRET"):
                    os.environ["KIS_VTS_APP_SECRET"] = str(kis["app_secret"]).strip()
                if kis.get("account_no") and not os.environ.get("KIS_VTS_ACCOUNT_NO"):
                    os.environ["KIS_VTS_ACCOUNT_NO"] = str(kis["account_no"]).strip()
                if kis.get("account_code") and not os.environ.get("KIS_VTS_ACCOUNT_CODE"):
                    os.environ["KIS_VTS_ACCOUNT_CODE"] = str(kis["account_code"]).strip()
            kis_live = data.get("kis_live", {})
            if isinstance(kis_live, dict):
                if kis_live.get("app_key") and not os.environ.get("KIS_LIVE_APP_KEY"):
                    os.environ["KIS_LIVE_APP_KEY"] = str(kis_live["app_key"]).strip()
                if kis_live.get("app_secret") and not os.environ.get("KIS_LIVE_APP_SECRET"):
                    os.environ["KIS_LIVE_APP_SECRET"] = str(kis_live["app_secret"]).strip()
                if kis_live.get("account_no") and not os.environ.get("KIS_LIVE_ACCOUNT_NO"):
                    os.environ["KIS_LIVE_ACCOUNT_NO"] = str(kis_live["account_no"]).strip()
                if kis_live.get("account_code") and not os.environ.get("KIS_LIVE_ACCOUNT_CODE"):
                    os.environ["KIS_LIVE_ACCOUNT_CODE"] = str(kis_live["account_code"]).strip()
                if bool(kis_live.get("enabled", False)) and str(kis_live.get("armed", "")).strip().upper() == "YES":
                    os.environ.setdefault("TRADING_MODE", "LIVE")
                    os.environ.setdefault("KIS_LIVE_ARMED", "YES")
            tg = data.get("telegram", {})
            if isinstance(tg, dict):
                if tg.get("bot_token") and not os.environ.get("TELEGRAM_BOT_TOKEN"):
                    os.environ["TELEGRAM_BOT_TOKEN"] = str(tg["bot_token"]).strip()
                if tg.get("chat_id") and not os.environ.get("TELEGRAM_CHAT_ID"):
                    os.environ["TELEGRAM_CHAT_ID"] = str(tg["chat_id"]).strip()
            alerts = data.get("alerts", {})
            if isinstance(alerts, dict):
                if alerts.get("discord_webhook") and not os.environ.get("DISCORD_WEBHOOK_URL"):
                    os.environ["DISCORD_WEBHOOK_URL"] = str(alerts["discord_webhook"]).strip()
                if alerts.get("slack_webhook") and not os.environ.get("SLACK_WEBHOOK_URL"):
                    os.environ["SLACK_WEBHOOK_URL"] = str(alerts["slack_webhook"]).strip()
                if alerts.get("ntfy_topic") and not os.environ.get("NTFY_TOPIC"):
                    os.environ["NTFY_TOPIC"] = str(alerts["ntfy_topic"]).strip()
            gh = data.get("github", {})
            if isinstance(gh, dict):
                if gh.get("token") and not os.environ.get("GITHUB_PAT"):
                    os.environ["GITHUB_PAT"] = str(gh["token"]).strip()
        except Exception as e:
            _log(f"secrets.toml 로드 경고: {e}")

    if get_trading_mode() == "LIVE":
        return (
            os.environ.get("KIS_LIVE_APP_KEY", "").strip(),
            os.environ.get("KIS_LIVE_APP_SECRET", "").strip(),
            os.environ.get("KIS_LIVE_ACCOUNT_NO", "").strip(),
        )
    return (
        os.environ.get("KIS_VTS_APP_KEY", "").strip(),
        os.environ.get("KIS_VTS_APP_SECRET", "").strip(),
        os.environ.get("KIS_VTS_ACCOUNT_NO", "").strip(),
    )


def get_kis_ws_approval_key(app_key: str, app_secret: str, base_url: Optional[str] = None) -> str:
    """한국투자증권 WebSocket 접속키(approval_key) 발급 (VTS/LIVE 자동 분기)"""
    _, active_base, _ = get_active_ws_endpoints()
    url = f"{base_url or active_base}/oauth2/Approval"
    payload = {
        "grant_type": "client_credentials",
        "appkey": app_key,
        "secretkey": app_secret,
    }
    resp = requests.post(
        url,
        headers={"content-type": "application/json; charset=utf-8"},
        json=payload,
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()
    key = str(data.get("approval_key", "")).strip()
    if not key:
        raise RuntimeError(f"KIS WebSocket approval_key 발급 실패: {data}")
    return key


def get_active_market_window(now_kst: Optional[datetime] = None) -> Tuple[bool, bool]:
    """
    현재 KST 시각이 국내장/미국장 실시간 감시 시간대인지 반환: (kr_open, us_open)
    - 국내장: 개장 평일(주말·공휴일·연말 휴장일 제외) 08:55 ~ 15:35 KST
    - 미국장: 월 22:25 ~ 토 06:05 KST (서머타임 22:30~05:00 & 겨울 23:30~06:00 모두 커버)
    """
    from src.krx_holidays import is_krx_holiday
    now = now_kst or datetime.now(KST)
    wd = now.weekday()  # 0=Mon .. 5=Sat, 6=Sun
    hhmm = now.hour * 100 + now.minute

    kr_open = (0 <= wd <= 4) and (not is_krx_holiday(now)) and (855 <= hhmm <= 1535)
    us_evening = (0 <= wd <= 4) and (hhmm >= 2225)
    us_morning = (1 <= wd <= 5) and (hhmm <= 605)
    us_open = us_evening or us_morning
    return kr_open, us_open


def build_us_ws_tr_key(symbol: str, exchange: str = "") -> str:
    """미국 종목 심볼 -> KIS HDFSCNT0 TR_KEY (예: NVDA -> DNASNVDA, IONQ -> DNYSIONQ)"""
    sym = str(symbol or "").upper().strip()
    ex = str(exchange or "").upper().strip()
    if ex in ("NYSE", "NYS"):
        prefix = "DNYS"
    elif ex in ("AMEX", "AMS"):
        prefix = "DAMS"
    elif ex in ("NASD", "NAS", "NASDAQ"):
        prefix = "DNAS"
    elif sym in NYSE_TICKERS:
        prefix = "DNYS"
    else:
        prefix = "DNAS"
    return f"{prefix}{sym}"


def parse_kis_ws_tick(raw_msg: str) -> List[Dict]:
    """
    KIS WebSocket 실시간 체결 문자열 파싱 -> [{"market", "code", "price"}, ...]
    - 국내 H0STCNT0: 0|H0STCNT0|001|005930^152959^72500^...
    - 해외 HDFSCNT0: 0|HDFSCNT0|001|DNASNVDA^NVDA^4^...^LAST(idx 11)^...
    """
    ticks: List[Dict] = []
    if not raw_msg or raw_msg[0] not in ("0", "1"):
        return ticks

    parts = raw_msg.split("|")
    if len(parts) < 4:
        return ticks

    tr_id = parts[1].strip()
    body = parts[3]
    fields = body.split("^")

    if tr_id == "H0STCNT0":
        # 국내 실시간 체결: 46개 필드 단위 반복 (code=0, price=2)
        stride = 46
        n_rows = max(1, len(fields) // stride) if len(fields) >= stride else 1
        for i in range(n_rows):
            base = i * stride
            if base + 2 >= len(fields):
                break
            code = fields[base].strip()
            try:
                price = float(fields[base + 2].replace(",", "").strip())
            except Exception:
                continue
            if code and price > 0:
                ticks.append({"market": "KR", "code": code, "price": price})

    elif tr_id == "HDFSCNT0":
        # 해외 실시간 체결: 26개 필드 단위 반복 (rsym=0, symb=1, last=11)
        stride = 26
        n_rows = max(1, len(fields) // stride) if len(fields) >= stride else 1
        for i in range(n_rows):
            base = i * stride
            if base + 11 >= len(fields):
                break
            code = fields[base + 1].strip().upper()
            if not code and fields[base]:
                code = fields[base].strip().upper()[4:]
            try:
                price = float(fields[base + 11].replace(",", "").strip())
            except Exception:
                continue
            if code and price > 0:
                ticks.append({"market": "US", "code": code, "price": price})

    return ticks


class ScalperRiskEvaluator:
    """
    0.1초 실시간 틱 기반 청산 판단 엔진 (순수 로직 분리 -> 단위 테스트 100% 가능)
    """

    def __init__(self, hwm_state: Optional[Dict] = None, sl_confirm_ticks: int = 3):
        self.hwm_state: Dict = dict(hwm_state or {})
        self.sl_confirm_ticks: int = max(1, int(sl_confirm_ticks))
        self._sl_tick_streak: Dict[str, int] = {}
        self._cooldown_until: Dict[str, float] = {}

    def evaluate_tick(
        self,
        holding: Dict,
        live_price: float,
        cfg: Dict,
        now_ts: Optional[float] = None,
    ) -> Optional[Dict]:
        """
        실시간 체결 틱 1건을 평가하여 즉시 매도 시그널 반환 (없으면 None).
        holding: {"market": "KR"|"US", "code", "name", "qty", "avg_price", "exchange"}
        """
        now_t = now_ts if now_ts is not None else time.time()
        code = str(holding.get("code", "")).upper().strip()
        qty = int(holding.get("qty", 0))
        avg_price = float(holding.get("avg_price", 0.0))
        if not code or qty <= 0 or avg_price <= 0 or live_price <= 0:
            return None

        # 직전 주문 후 60초 쿨다운 (중복 주문 원천 차단)
        if now_t < self._cooldown_until.get(code, 0.0):
            return None

        profit_rt = round(((live_price - avg_price) / avg_price) * 100.0, 2)
        tp = float(cfg.get("take_profit_pct", 16.0 if holding.get("market") == "US" else 12.0))
        sl = float(cfg.get("stop_loss_pct", -8.0 if holding.get("market") == "US" else -6.0))
        use_ts = bool(cfg.get("enable_trailing_stop", True))
        use_partial = bool(cfg.get("enable_partial_tp", True))
        ts_act = float(cfg.get("trailing_activate_pct", 8.0 if holding.get("market") == "US" else 6.0))
        ts_drop = float(cfg.get("trailing_drop_pct", 4.0 if holding.get("market") == "US" else 3.0))

        rec = self.hwm_state.get(code, {})
        prev_avg = float(rec.get("avg_price", 0.0) or 0.0)
        # 재매수 감지: 평단가가 0.5% 이상 달라졌으면 이전 포지션의 낡은 고점(HWM)·분할익절 기록 즉시 초기화!
        if prev_avg > 0 and abs(avg_price - prev_avg) / prev_avg >= 0.005:
            prev_peak = profit_rt
            partial_done = False
            prev_sl_strikes = 0
            self._sl_tick_streak[code] = 0
        else:
            prev_peak = float(rec.get("peak_rt", profit_rt))
            partial_done = bool(rec.get("partial_done", False))
            prev_sl_strikes = int(rec.get("sl_strikes", 0))
        peak_rt = max(prev_peak, profit_rt)

        self.hwm_state[code] = {
            "peak_rt": round(peak_rt, 2),
            "avg_price": round(avg_price, 4),
            "partial_done": partial_done,
            "sl_strikes": prev_sl_strikes,
            "updated_at": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S"),
        }

        # 1) 급락 1틱 즉시 비상 손절 (설정 손절폭의 1.5배 이상 급락)
        hard_sl = sl * 1.5
        if profit_rt <= hard_sl:
            self._sl_tick_streak[code] = 0
            self._cooldown_until[code] = now_t + 60.0
            return {
                "code": code,
                "name": holding.get("name", code),
                "market": holding.get("market", "KR"),
                "exchange": holding.get("exchange", "NASD"),
                "qty": qty,
                "avg_price": avg_price,
                "sell_price": live_price,
                "profit_rt": profit_rt,
                "action": "EMERGENCY_STOP_LOSS",
                "reason": f"⚡ 0.1초 급락 비상손절 ({profit_rt:+.2f}% ≤ {hard_sl:.1f}%)",
            }

        # 2) 일반 손절 (순간 이상호가 스파이크 방어: 3틱 연속 이탈 시 즉시 손절)
        if profit_rt <= sl:
            streak = self._sl_tick_streak.get(code, 0) + 1
            self._sl_tick_streak[code] = streak
            if streak >= self.sl_confirm_ticks:
                self._sl_tick_streak[code] = 0
                self._cooldown_until[code] = now_t + 60.0
                return {
                    "code": code,
                    "name": holding.get("name", code),
                    "market": holding.get("market", "KR"),
                    "exchange": holding.get("exchange", "NASD"),
                    "qty": qty,
                    "avg_price": avg_price,
                    "sell_price": live_price,
                    "profit_rt": profit_rt,
                    "action": "STOP_LOSS",
                    "reason": f"⚡ 0.1초 손절 확정 ({profit_rt:+.2f}% ≤ {sl:.1f}%, {streak}틱 연속)",
                }
        else:
            self._sl_tick_streak[code] = 0

        # 3) 고점 추적 트레일링 스탑
        if use_ts and peak_rt >= ts_act and profit_rt <= (peak_rt - ts_drop):
            self._cooldown_until[code] = now_t + 60.0
            return {
                "code": code,
                "name": holding.get("name", code),
                "market": holding.get("market", "KR"),
                "exchange": holding.get("exchange", "NASD"),
                "qty": qty,
                "avg_price": avg_price,
                "sell_price": live_price,
                "profit_rt": profit_rt,
                "action": "TRAILING_STOP",
                "reason": f"⚡ 0.1초 트레일링 스탑 (고점 +{peak_rt:.2f}% → +{profit_rt:.2f}%)",
            }

        # 4) 목표 익절 (50% 분할 익절 또는 전량 익절)
        if profit_rt >= tp:
            if use_partial and (not partial_done) and qty >= 2:
                sell_qty = max(1, qty // 2)
                self.hwm_state[code]["partial_done"] = True
                self._cooldown_until[code] = now_t + 60.0
                return {
                    "code": code,
                    "name": holding.get("name", code),
                    "market": holding.get("market", "KR"),
                    "exchange": holding.get("exchange", "NASD"),
                    "qty": sell_qty,
                    "avg_price": avg_price,
                    "sell_price": live_price,
                    "profit_rt": profit_rt,
                    "action": "PARTIAL_TAKE_PROFIT",
                    "reason": f"⚡ 0.1초 1차 50% 분할익절 (+{profit_rt:.2f}% ≥ +{tp:.1f}%)",
                }
            elif not use_partial or (not partial_done and qty == 1):
                self._cooldown_until[code] = now_t + 60.0
                return {
                    "code": code,
                    "name": holding.get("name", code),
                    "market": holding.get("market", "KR"),
                    "exchange": holding.get("exchange", "NASD"),
                    "qty": qty,
                    "avg_price": avg_price,
                    "sell_price": live_price,
                    "profit_rt": profit_rt,
                    "action": "TAKE_PROFIT",
                    "reason": f"⚡ 0.1초 목표가 도달 익절 (+{profit_rt:.2f}% ≥ +{tp:.1f}%)",
                }

        return None


class KISWebSocketScalper:
    def __init__(self, dry_run: bool = False, force_open: bool = False):
        self.dry_run = dry_run
        self.force_open = force_open
        self.broker = KISVirtualBroker()
        self.evaluator = ScalperRiskEvaluator(load_hwm_state(), sl_confirm_ticks=3)
        self.holdings_map: Dict[str, Dict] = {}
        self.subscribed_keys: set = set()
        self._last_hwm_save: float = 0.0
        self._tick_count: int = 0

    def refresh_holdings(self, kr_open: bool, us_open: bool) -> Dict[str, Dict]:
        """KIS 계좌에서 현재 보유 중인 국내/미국 종목 로드 (실전 국내 전용 시 미국 자동 스킵 + 미보유 낡은 HWM 정리)"""
        merged: Dict[str, Dict] = {}
        kr_synced_ok = False
        us_synced_ok = False
        cfg_now = load_autotrader_config()
        skip_us_live = (get_trading_mode() == "LIVE") and bool(cfg_now.get("live_kr_only", True))

        if kr_open or self.force_open:
            try:
                kr_bal = self.broker.get_account_balance()
                if kr_bal.get("ok"):
                    kr_synced_ok = True
                    for h in kr_bal.get("holdings", []):
                        code = str(h.get("code", "")).strip()
                        qty = int(h.get("qty", 0))
                        if code and qty > 0:
                            merged[code] = {
                                "market": "KR",
                                "code": code,
                                "name": h.get("name", code),
                                "qty": qty,
                                "avg_price": float(h.get("avg_price", 0)),
                                "exchange": "KRX",
                            }
            except Exception as e:
                _log(f"국내 잔고 갱신 오류: {e}")

        if (us_open or self.force_open) and not skip_us_live:
            try:
                us_bal = self.broker.get_us_account_balance("NASD")
                if us_bal.get("ok"):
                    us_synced_ok = True
                    for h in us_bal.get("holdings", []):
                        code = str(h.get("code", "")).upper().strip()
                        qty = int(h.get("qty", 0))
                        if code and qty > 0:
                            merged[code] = {
                                "market": "US",
                                "code": code,
                                "name": h.get("name", code),
                                "qty": qty,
                                "avg_price": float(h.get("avg_price", 0)),
                                "exchange": h.get("exchange", "NASD"),
                            }
            except Exception as e:
                _log(f"미국 잔고 갱신 오류: {e}")

        # 이미 매도 완료되어 계좌에 없는 종목의 낡은 HWM 자동 정리 (재매수 시 즉시 트레일링 오발동 원천 차단)
        pruned = False
        for k in list(self.evaluator.hwm_state.keys()):
            if str(k).startswith("_"):
                continue
            is_kr_key = str(k).isdigit()
            if is_kr_key and kr_synced_ok and k not in merged:
                self.evaluator.hwm_state.pop(k, None)
                self.evaluator._sl_tick_streak.pop(k, None)
                pruned = True
            elif (not is_kr_key) and us_synced_ok and k not in merged:
                self.evaluator.hwm_state.pop(k, None)
                self.evaluator._sl_tick_streak.pop(k, None)
                pruned = True
        if pruned:
            save_hwm_state(self.evaluator.hwm_state)

        self.holdings_map = merged
        return merged

    async def _send_subscribe(self, ws, approval_key: str, tr_id: str, tr_key: str, subscribe: bool = True):
        msg = {
            "header": {
                "approval_key": approval_key,
                "custtype": "P",
                "tr_type": "1" if subscribe else "2",
                "content-type": "utf-8",
            },
            "body": {
                "input": {
                    "tr_id": tr_id,
                    "tr_key": tr_key,
                }
            },
        }
        await ws.send(json.dumps(msg))

    async def sync_subscriptions(self, ws, approval_key: str):
        desired = set()
        for code, h in self.holdings_map.items():
            if h["market"] == "KR":
                desired.add(("H0STCNT0", code))
            else:
                desired.add(("HDFSCNT0", build_us_ws_tr_key(code, h.get("exchange", ""))))

        # 신규 종목 구독
        for tr_id, tr_key in sorted(desired - self.subscribed_keys):
            await self._send_subscribe(ws, approval_key, tr_id, tr_key, subscribe=True)
            _log(f"📡 실시간 틱 구독 시작: {tr_id} / {tr_key}")
            await asyncio.sleep(0.15)

        # 청산된 종목 구독 해제
        for tr_id, tr_key in sorted(self.subscribed_keys - desired):
            await self._send_subscribe(ws, approval_key, tr_id, tr_key, subscribe=False)
            _log(f"🔕 실시간 틱 구독 해제: {tr_id} / {tr_key}")
            await asyncio.sleep(0.15)

        self.subscribed_keys = desired

    def _execute_exit_order(self, sig: Dict):
        """실시간 청산 시그널 발생 시 KIS VTS 즉시 매도 주문 전송"""
        code = sig["code"]
        name = sig["name"]
        market = sig["market"]
        qty = int(sig["qty"])
        price = float(sig["sell_price"])
        reason = sig["reason"]

        if self.dry_run:
            _log(f"[DRY-RUN 매도 시그널] {market} {name}({code}) {qty}주 @ {price} | {reason}")
            append_trade_log({
                "mode": f"WS_DRY_RUN_{market}",
                "action": sig["action"],
                "code": code,
                "name": name,
                "qty": qty,
                "price": f"${price:.2f}" if market == "US" else f"{int(price):,}원",
                "reason": reason,
                "status": "시뮬레이션 감지",
                "order_no": "-",
            })
            return

        try:
            if market == "KR":
                res = self.broker.place_order(
                    side="SELL",
                    code=code,
                    qty=qty,
                    price=0,
                    order_type="01",  # 시장가 즉시 청산
                )
            else:
                # 미국주식 모의투자: 현재가 대비 -0.5% 지정가로 즉시 체결 유도
                limit_px = round(price * 0.995, 2)
                res = self.broker.place_us_order(
                    side="SELL",
                    ticker=code,
                    qty=qty,
                    limit_price_usd=limit_px,
                    market=sig.get("exchange", "NASD"),
                )
            ok = bool(res.get("ok"))
            ord_no = res.get("order_no", "-")
            status_txt = "성공" if ok else f"실패({res.get('error', '')})"
            _log(f"🔥 [0.1초 즉시 매도 {status_txt}] {market} {name}({code}) {qty}주 @ {price} | {reason} | 주문번호={ord_no}")

            _ws_mode_prefix = "WS_LIVE" if get_trading_mode() == "LIVE" else "WS_VTS"
            append_trade_log({
                "mode": f"{_ws_mode_prefix}_{market}",
                "action": sig["action"],
                "code": code,
                "name": name,
                "qty": qty,
                "price": f"${price:.2f}" if market == "US" else f"{int(price):,}원",
                "reason": reason,
                "status": status_txt,
                "order_no": ord_no,
            })
            # 전량 청산이면 로컬 보유 맵 및 HWM 기록에서 즉시 제거 (재매수 시 낡은 고점 오발동 차단)
            if ok and sig["action"] != "PARTIAL_TAKE_PROFIT":
                self.holdings_map.pop(code, None)
                self.evaluator.hwm_state.pop(code, None)
                self.evaluator._sl_tick_streak.pop(code, None)
            elif ok and code in self.holdings_map:
                self.holdings_map[code]["qty"] = max(0, self.holdings_map[code]["qty"] - qty)
            save_hwm_state(self.evaluator.hwm_state)
            if ok and sig["action"] == "PARTIAL_TAKE_PROFIT":
                try:
                    from src.state_sync import save_cloud_json
                    save_cloud_json("data/autotrader_hwm.json", self.evaluator.hwm_state, f"chore(hwm): sync partial TP {code} [skip ci]")
                except Exception:
                    pass

            mode_tag = "🔴 실전 LIVE" if get_trading_mode() == "LIVE" else "🛡️ 모의 VTS"
            mkt_lbl = "🇺🇸 미국" if market == "US" else "🇰🇷 국내"
            avg_px = float(sig.get("avg_price") or (self.holdings_map.get(code) or {}).get("avg_price") or 0.0)
            pnl_rt = float(sig.get("profit_rt", 0.0))
            tot_val = price * qty
            if market == "US":
                amt_txt = f"{qty}주 × ${price:,.2f} (총 ${tot_val:,.2f})"
                if avg_px > 0:
                    pnl_val = (price - avg_px) * qty
                    price_cmp_line = f"• 매입가 → 매도가: ${avg_px:,.2f} → ${price:,.2f} ({pnl_rt:+.2f}% / 손익 ${pnl_val:+,.2f})\n"
                else:
                    price_cmp_line = ""
            else:
                amt_txt = f"{qty}주 × {int(round(price)):,}원 (총 {int(round(tot_val)):,}원)"
                if avg_px > 0:
                    pnl_val = int(round((price - avg_px) * qty))
                    price_cmp_line = f"• 매입가 → 매도가: {int(round(avg_px)):,}원 → {int(round(price)):,}원 ({pnl_rt:+.2f}% / 손익 {pnl_val:+,}원)\n"
                else:
                    price_cmp_line = ""
            send_telegram_alert(
                f"🔴 <b>[매도 · 0.1초 청산] {mkt_lbl} · {mode_tag}</b>\n"
                f"• 종목: <b>{name} ({code})</b>\n"
                f"{price_cmp_line}"
                f"• 수량/금액: {amt_txt}\n"
                f"• 사유: {reason}\n"
                f"• 결과: {status_txt} (주문번호: {ord_no})"
            )
        except Exception as e:
            _log(f"매도 주문 실행 예외 ({code}): {e}")

    async def run_forever(self):
        import websockets

        app_key, app_secret, account_no = load_local_secrets_to_env()
        _warned_no_keys = False
        while not (app_key and app_secret and account_no):
            if not _warned_no_keys:
                _log("⏳ [kis_vts] API 키 대기 중 (백그라운드 상시 대기 모드 활성화)")
                _log(f"   경로: {SECRETS_TOML_PATH} 에 [kis_vts] app_key, app_secret, account_no 를 저장하면 30초 내 자동 연결됩니다.")
                _warned_no_keys = True
            await asyncio.sleep(30)
            app_key, app_secret, account_no = load_local_secrets_to_env()

        if _warned_no_keys:
            _log("✅ [kis_vts] API 키 감지 완료! 브로커를 초기화하고 실시간 엔진을 가동합니다.")
            self.broker = KISVirtualBroker()

        _cur_m = get_trading_mode()
        self.broker = KISVirtualBroker()
        _log(f"🚀 N-Stock 0.1초 실시간 WebSocket 초단타 엔진 가동 ({'🔴 KIS LIVE 실전투자' if _cur_m == 'LIVE' else '🛡️ KIS VTS 모의투자'})")
        if self.dry_run:
            _log("🧪 DRY-RUN 모드: 실시간 체결 감시 및 로그 기록만 수행 (실제 매도 주문 차단)")

        _last_offhours_log = 0.0
        _backoff_sec = 5
        while True:
            try:
                cfg = load_autotrader_config()
                kr_open, us_open = get_active_market_window()
                if get_trading_mode() == "LIVE" and bool(cfg.get("live_kr_only", True)):
                    us_open = False
                if not (kr_open or us_open or self.force_open):
                    _write_heartbeat("standby_offhours", [], self._tick_count, "정규장 외·휴장일 절전 대기")
                    if time.time() - _last_offhours_log >= 3600:
                        _log("🌙 현재 정규장 외/휴장일입니다. 다음 개장 시 자동 연결됩니다 (절전 대기 중).")
                        _last_offhours_log = time.time()
                    await asyncio.sleep(60)
                    continue
                _last_offhours_log = 0.0

                if cfg.get("kill_switch", False):
                    _write_heartbeat("paused_kill_switch", [], self._tick_count, "긴급 킬스위치 ON")
                    _log("🛑 긴급 킬스위치 ON 상태 — 30초 대기 중...")
                    await asyncio.sleep(30)
                    continue

                holdings = self.refresh_holdings(kr_open, us_open)
                if not holdings:
                    _write_heartbeat("standby_no_holdings", [], self._tick_count, "보유 종목 없음")
                    _log("📭 현재 보유 중인 종목이 없습니다. 60초 후 잔고를 재확인합니다...")
                    await asyncio.sleep(60)
                    continue

                mode_lbl, active_base, active_ws = get_active_ws_endpoints()
                approval_key = get_kis_ws_approval_key(app_key, app_secret, base_url=active_base)
                _log(f"🔑 KIS {mode_lbl} WebSocket 접속키 발급 완료 · 감시 종목 {len(holdings)}개: {list(holdings.keys())}")
                self.subscribed_keys = set()

                async with websockets.connect(
                    active_ws,
                    ping_interval=None,  # KIS 자체 PINGPONG 프로토콜 사용
                    max_size=2**20,
                ) as ws:
                    _backoff_sec = 5  # 정상 연결 시 백오프 초기화
                    await self.sync_subscriptions(ws, approval_key)
                    _write_heartbeat("connected", list(self.holdings_map.keys()), self._tick_count, "실시간 0.1초 감시 중")
                    last_sync = time.time()
                    last_hb = time.time()

                    while True:
                        # 60초마다 생존 Heartbeat 갱신
                        if time.time() - last_hb >= 60:
                            _write_heartbeat("connected", list(self.holdings_map.keys()), self._tick_count, "실시간 0.1초 감시 중")
                            last_hb = time.time()

                        # 3분마다 잔고 & 설정 재동기화
                        if time.time() - last_sync >= 180:
                            kr_open, us_open = get_active_market_window()
                            if not (kr_open or us_open or self.force_open):
                                _log("🔔 정규장 종료 감지 — WebSocket 절전 모드로 전환합니다.")
                                break
                            cfg = load_autotrader_config()
                            self.refresh_holdings(kr_open, us_open)
                            await self.sync_subscriptions(ws, approval_key)
                            _write_heartbeat("connected", list(self.holdings_map.keys()), self._tick_count, "잔고·구독 재동기화 완료")
                            last_sync = time.time()
                            if not self.holdings_map:
                                break

                        try:
                            raw_msg = await asyncio.wait_for(ws.recv(), timeout=30.0)
                        except asyncio.TimeoutError:
                            continue

                        if isinstance(raw_msg, bytes):
                            raw_msg = raw_msg.decode("utf-8", errors="ignore")

                        # KIS 제어 JSON 메시지 (PINGPONG / 구독 응답)
                        if raw_msg.startswith("{"):
                            try:
                                j = json.loads(raw_msg)
                                tr_id = j.get("header", {}).get("tr_id", "")
                                if tr_id == "PINGPONG":
                                    await ws.send(raw_msg)
                            except Exception:
                                pass
                            continue

                        # 실시간 체결 틱 파싱 및 0.1초 즉시 판단
                        ticks = parse_kis_ws_tick(raw_msg)
                        for tk in ticks:
                            self._tick_count += 1
                            code = tk["code"]
                            h = self.holdings_map.get(code)
                            if not h:
                                continue
                            sig = self.evaluator.evaluate_tick(h, tk["price"], cfg)
                            if sig:
                                self._execute_exit_order(sig)

                        # HWM 상태 10초 단위 디스크 영구 저장
                        if time.time() - self._last_hwm_save >= 10.0 and self.evaluator.hwm_state:
                            save_hwm_state(self.evaluator.hwm_state)
                            self._last_hwm_save = time.time()

            except Exception as e:
                _write_heartbeat("reconnecting", list(self.holdings_map.keys()), self._tick_count, str(e)[:120])
                _log(f"⚠️ WebSocket/네트워크 끊김·오류: {e} — {_backoff_sec}초 후 자동 재접속합니다...")
                await asyncio.sleep(_backoff_sec)
                _backoff_sec = min(60, _backoff_sec * 2)


def run_self_test() -> int:
    """API 키 없이 0.1초 틱 파서 + 손절/트레일링/분할익절 엔진 단위 검증"""
    print("=== N-Stock 0.1s WebSocket Scalper Self-Test ===")

    # 1. 국내/해외 체결 프레임 파싱 검증
    kr_raw = "0|H0STCNT0|001|005930^100501^72500^2^500^0.69"
    kr_ticks = parse_kis_ws_tick(kr_raw)
    assert len(kr_ticks) == 1 and kr_ticks[0] == {"market": "KR", "code": "005930", "price": 72500.0}, kr_ticks

    us_fields = ["DNASNVDA", "NVDA", "4", "20261128", "20261128", "100501", "20261128", "230501", "180.0", "185.0", "179.0", "184.50"] + ["0"] * 14
    us_raw = "0|HDFSCNT0|001|" + "^".join(us_fields)
    us_ticks = parse_kis_ws_tick(us_raw)
    assert len(us_ticks) == 1 and us_ticks[0] == {"market": "US", "code": "NVDA", "price": 184.50}, us_ticks
    assert build_us_ws_tr_key("NVDA") == "DNASNVDA"
    assert build_us_ws_tr_key("IONQ") == "DNYSIONQ"

    # 2. 0.1초 리스크 평가 검증 (최적 US 파라미터: TP +16%, SL -8%, TS +8% / -4%)
    cfg = {
        "take_profit_pct": 16.0,
        "stop_loss_pct": -8.0,
        "enable_trailing_stop": True,
        "enable_partial_tp": True,
        "trailing_activate_pct": 8.0,
        "trailing_drop_pct": 4.0,
    }
    ev = ScalperRiskEvaluator(sl_confirm_ticks=3)
    h_nvda = {"market": "US", "code": "NVDA", "name": "엔비디아", "qty": 4, "avg_price": 100.0, "exchange": "NASD"}

    # 2-1. 1틱 스파이크 손절은 무시, 3틱 연속 시 손절 확정
    assert ev.evaluate_tick(h_nvda, 91.5, cfg, now_ts=1000.0) is None  # 1틱 (-8.5%)
    assert ev.evaluate_tick(h_nvda, 91.2, cfg, now_ts=1000.1) is None  # 2틱 (-8.8%)
    s_sl = ev.evaluate_tick(h_nvda, 91.0, cfg, now_ts=1000.2)           # 3틱 (-9.0%) -> 확정!
    assert s_sl is not None and s_sl["action"] == "STOP_LOSS", s_sl

    # 2-2. 1.5배 급락(-12.5%)은 1틱 만에 즉시 비상 손절
    h_ionq = {"market": "US", "code": "IONQ", "name": "아이온큐", "qty": 10, "avg_price": 20.0, "exchange": "NYSE"}
    s_emg = ev.evaluate_tick(h_ionq, 17.5, cfg, now_ts=1000.0)
    assert s_emg is not None and s_emg["action"] == "EMERGENCY_STOP_LOSS", s_emg

    # 2-3. 고점 +11% 달성 후 +6.8% 하락 시 트레일링 스탑 발동
    h_pltr = {"market": "US", "code": "PLTR", "name": "팔란티어", "qty": 2, "avg_price": 100.0, "exchange": "NASD"}
    assert ev.evaluate_tick(h_pltr, 111.0, cfg, now_ts=1000.0) is None
    s_ts = ev.evaluate_tick(h_pltr, 106.8, cfg, now_ts=1000.5)
    assert s_ts is not None and s_ts["action"] == "TRAILING_STOP", s_ts

    # 2-4. +16.5% 도달 시 50% 분할 익절 (4주 -> 2주 매도)
    h_tsla = {"market": "US", "code": "TSLA", "name": "테슬라", "qty": 4, "avg_price": 100.0, "exchange": "NASD"}
    s_tp = ev.evaluate_tick(h_tsla, 116.5, cfg, now_ts=1000.0)
    assert s_tp is not None and s_tp["action"] == "PARTIAL_TAKE_PROFIT" and s_tp["qty"] == 2, s_tp

    # 2-5. 재매수 시 평단가 변경 감지 -> 낡은 고점(HWM) 자동 초기화 (APP 무한 왕복 루프 원천 차단 검증)
    ev_rebuy = ScalperRiskEvaluator(
        hwm_state={"APP": {"peak_rt": 11.81, "avg_price": 399.65, "partial_done": False, "sl_strikes": 0}},
        sl_confirm_ticks=3,
    )
    h_app_new = {"market": "US", "code": "APP", "name": "앱러빈", "qty": 1, "avg_price": 443.40, "exchange": "NASD"}
    s_app = ev_rebuy.evaluate_tick(h_app_new, 440.79, cfg, now_ts=2000.0)
    assert s_app is None, f"Stale HWM should have been reset on re-buy! got: {s_app}"
    assert ev_rebuy.hwm_state["APP"]["peak_rt"] < 0.0 and ev_rebuy.hwm_state["APP"]["avg_price"] == 443.4, ev_rebuy.hwm_state["APP"]

    # 3. 브로커 주문 메서드 시그니처 호환성 검증 (KR/US 실주문 파라미터 불일치 원천 차단)
    import inspect
    kr_params = set(inspect.signature(KISVirtualBroker.place_order).parameters.keys())
    us_params = set(inspect.signature(KISVirtualBroker.place_us_order).parameters.keys())
    assert {"side", "code", "qty", "price", "order_type"}.issubset(kr_params), kr_params
    assert {"side", "ticker", "qty", "limit_price_usd", "market"}.issubset(us_params), us_params

    print("✅ ALL 8 SELF-TESTS PASSED (KR/US Tick Parser, 3-Tick SL, 1-Tick Flash Crash SL, Trailing Stop, 50% Partial TP, Re-buy Stale HWM Reset, Broker Signature Check)")
    return 0


def main():
    parser = argparse.ArgumentParser(description="N-Stock 0.1s Real-Time WebSocket Scalper Engine (KIS VTS)")
    parser.add_argument("--self-test", action="store_true", help="API 키 없이 틱 파서 및 청산 로직 자가 진단")
    parser.add_argument("--dry-run", action="store_true", help="실시간 시세 감시만 수행 (매도 주문 미전송)")
    parser.add_argument("--force", action="store_true", help="장외 시간에도 강제 연결 시도")
    args = parser.parse_args()

    if args.self_test:
        sys.exit(run_self_test())

    if not _acquire_single_instance_lock():
        sys.exit(0)

    engine = KISWebSocketScalper(dry_run=args.dry_run, force_open=args.force)
    try:
        asyncio.run(engine.run_forever())
    except KeyboardInterrupt:
        _write_heartbeat("stopped", [], engine._tick_count, "사용자 종료")
        _log("🛑 사용자 요청으로 0.1초 WebSocket 엔진을 안전 종료합니다.")


if __name__ == "__main__":
    main()
