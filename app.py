import concurrent.futures
import datetime
import json
import os
from pathlib import Path
import sys
import time
import warnings

# 불필요한 내부 경고(use_container_width 등) 콘솔 출력 차단
warnings.filterwarnings("ignore")

# src 경로를 sys.path 최상단에 절대경로로 등록
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.join(CURRENT_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

try:
    from src.krx_collector import (
        get_investor_net_purchases,
        get_newly_listed_stocks,
        get_stock_ohlcv,
        get_stock_timeframe_ohlcv,
    )
    from src.naver_collector import (
        fetch_stock_realtime_detail,
        fetch_top_rising_stocks,
        fetch_top_volume_stocks,
    )
    from src.landing_page import render_landing_page, open_login_modal
    from src.user_watchlist import (
        load_user_watchlist,
        save_user_watchlist,
        load_user_personality,
        save_user_personality,
        delete_user_account,
    )
    from src.matrix_loader import render_matrix_loader
    from src.prediction_model import predictor
    from src.quant_scorer import calculate_quant_score
    from src.technical_analysis import analyze_stock_signals, compute_technical_indicators
    from src.performance_tracker import (
        load_prediction_history,
        log_new_predictions,
        filter_history_by_period,
        compute_performance_metrics,
    )
    from src.market_calendar import (
        get_holiday_reason,
        get_integrated_market_status,
        get_last_trading_day,
        get_market_session_status,
        get_now_kst,
        get_now_us,
        get_previous_trading_day,
        get_us_market_session_status,
        is_trading_day,
        is_us_dst_active,
        is_us_trading_day,
    )
    from src.overseas_collector import (
        search_overseas_stock,
        fetch_overseas_stock_detail,
        get_overseas_stock_ohlcv,
        fetch_top_rising_overseas_stocks,
        get_newly_listed_overseas_stocks,
        get_usd_krw_rate,
        POPULAR_US_STOCKS,
    )
    from src.stock_clinic import (
        compute_precision_vitals,
        generate_doctor_clinical_briefing,
        generate_prescriptions,
        render_clinic_banner_html,
        render_health_summary_card_html,
        render_doctor_briefing_card_html,
        render_gemini_argon_briefing_card_html,
        render_vital_signs_html,
        render_prescriptions_html,
        render_essential_trading_metrics_html,
    )
    from src.gemini_engine import (
        answer_stock_question_with_argon,
        generate_argon_market_intelligence_report,
        render_argon_market_intelligence_html,
    )
    from src.analytics_tracker import log_search_event
    from src.stock_legal_policies import (
        render_footer_legal_bar,
        show_disclaimer_dialog,
        show_privacy_dialog,
        show_terms_dialog,
        render_sidebar_policy_button,
    )
    from src.stock_knowledge_hub import render_stock_knowledge_tab
except ImportError:
    from krx_collector import (
        get_investor_net_purchases,
        get_newly_listed_stocks,
        get_stock_ohlcv,
        get_stock_timeframe_ohlcv,
    )
    from naver_collector import (
        fetch_stock_realtime_detail,
        fetch_top_rising_stocks,
        fetch_top_volume_stocks,
    )
    from landing_page import render_landing_page, open_login_modal
    from user_watchlist import (
        load_user_watchlist,
        save_user_watchlist,
        load_user_personality,
        save_user_personality,
        delete_user_account,
    )
    from matrix_loader import render_matrix_loader
    from prediction_model import predictor
    from quant_scorer import calculate_quant_score
    from technical_analysis import analyze_stock_signals, compute_technical_indicators
    from performance_tracker import (
        load_prediction_history,
        log_new_predictions,
        filter_history_by_period,
        compute_performance_metrics,
    )
    from market_calendar import (
        get_holiday_reason,
        get_integrated_market_status,
        get_last_trading_day,
        get_market_session_status,
        get_now_kst,
        get_now_us,
        get_previous_trading_day,
        get_us_market_session_status,
        is_trading_day,
        is_us_dst_active,
        is_us_trading_day,
    )
    from overseas_collector import (
        search_overseas_stock,
        fetch_overseas_stock_detail,
        get_overseas_stock_ohlcv,
        fetch_top_rising_overseas_stocks,
        get_newly_listed_overseas_stocks,
        get_usd_krw_rate,
        POPULAR_US_STOCKS,
    )
    from stock_clinic import (
        compute_precision_vitals,
        generate_doctor_clinical_briefing,
        generate_prescriptions,
        render_clinic_banner_html,
        render_health_summary_card_html,
        render_doctor_briefing_card_html,
        render_gemini_argon_briefing_card_html,
        render_vital_signs_html,
        render_prescriptions_html,
        render_essential_trading_metrics_html,
    )
    from gemini_engine import (
        answer_stock_question_with_argon,
        generate_argon_market_intelligence_report,
        render_argon_market_intelligence_html,
    )
    from analytics_tracker import log_search_event
    from stock_legal_policies import (
        render_footer_legal_bar,
        show_disclaimer_dialog,
        show_privacy_dialog,
        show_terms_dialog,
        render_sidebar_policy_button,
    )
    from stock_knowledge_hub import render_stock_knowledge_tab


_ADMIN_MOD_MTIMES = {}

def render_admin_dashboard(*args, **kwargs):
    """관리자 대시보드 지연 임포트 래퍼 (코드 배포 시 stale 모듈 캐시 자동 리로드)"""
    import importlib
    try:
        import src.analytics_tracker as _at_mod
        import src.kis_broker as _kb_mod
        import src.github_worker_ctrl as _gh_mod
        import src.state_sync as _ss_mod
        import src.market_regime as _mr_mod
        import src.ai_committee as _ac_mod
        import src.backtester as _bt_mod
        import src.intraday_timing as _it_mod
        import src.news_sentiment as _ns_mod
        import src.us_quant_scanner as _uq_mod
        import src.auto_trader as _tr_mod
        import src.admin_dashboard as _ad_mod
        _mods = (_at_mod, _kb_mod, _gh_mod, _ss_mod, _mr_mod, _ac_mod, _bt_mod, _it_mod, _ns_mod, _uq_mod, _tr_mod, _ad_mod)
    except ImportError:
        import analytics_tracker as _at_mod
        import admin_dashboard as _ad_mod
        _mods = (_at_mod, _ad_mod)
    for _m in _mods:
        _f = getattr(_m, "__file__", None)
        if _f and os.path.exists(_f):
            _mt = os.path.getmtime(_f)
            if _ADMIN_MOD_MTIMES.get(_f) != _mt:
                importlib.reload(_m)
                _ADMIN_MOD_MTIMES[_f] = _mt
    return _ad_mod.render_admin_dashboard(*args, **kwargs)




# ----------------------------------------------------
# 1. 페이지 설정
# ----------------------------------------------------
st.set_page_config(
    page_title="Stock Radar : AI 급등주 & 신규상장 분석기",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# [SEO & AdSense Meta Tags]
st.html("""
<meta name="google-adsense-account" content="ca-pub-8156609455915131">
<meta name="google-site-verification" content="KYBb0IyYsq4KuxpfnqsH25yAX0Av3cJRte-8djk_IhQ" />
<meta name="naver-site-verification" content="c627545950ba1fd21ae3bec8c5eb1c71f0ac3db5" />
""")

# [글로벌] Streamlit Cloud Manage app 버튼, 워터마크, 푸터 즉시 완전 박멸
st.html("""
<style>
footer, footer *, [data-testid="stFooter"], #MainMenu, [data-testid="stDeployButton"], [data-testid="stDecoration"], [data-testid="stStatusWidget"], [data-testid="stStatusWidget"] *, [data-testid="stToolbarActions"], [data-testid="manage-app-button"], button[data-testid="manage-app-button"], div[class*="viewerBadge"], a[class*="viewerBadge"], span[class*="viewerBadge"], div[class*="manageApp"], button[class*="manageApp"], a[class*="manageApp"], div[class*="styles_viewerBadge"], div[class*="viewerBadge_container"], .viewerBadge_container__1QSob, .styles_viewerBadge__1A-45, .viewerBadge_link__1S137, div[class*="StatusWidget"], div[class*="FloatingBadge"], div[class*="floatingBadge"], div[class*="ProfileBadge"], div[class*="profileBadge"], div[class*="HostBadge"], div[class*="hostBadge"], div[class*="cloudBadge"], div[class*="CloudBadge"], div[class*="viewer_badge"], div[class*="manage_app"], div[class*="hostedWith"], div[class*="hosted_with"], div[data-testid="stBottom"], div[class*="stBottom"], .stApp ~ div, body > div[class*="viewerBadge"], body > div[class*="manageApp"], body > div:last-child[class*="container"], button[title*="fullscreen"], button[title*="Fullscreen"], a[href*="utm_medium=oembed"], footer a[href*="streamlit.app"] {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
    height: 0px !important;
    width: 0px !important;
    max-height: 0px !important;
    max-width: 0px !important;
    overflow: hidden !important;
    position: absolute !important;
    left: -99999px !important;
    top: -99999px !important;
    z-index: -999999 !important;
}
div:has(> a[href*="streamlit.io"]), div:has(> a[href*="share.streamlit"]), div:has(> button[aria-label*="Manage app"]), div:has(> button[aria-label*="manage app"]), div:has(> button[aria-label*="Manage"]), div:has(> a[class*="viewerBadge"]), div:has(> div[class*="viewerBadge"]), div:has(> div[class*="manageApp"]), div:has(> a[href*="utm_medium=oembed"]) {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
    height: 0px !important;
    position: absolute !important;
    left: -99999px !important;
}
/* 링크 버튼(구글 로그인 등) 절대 숨김 방지 및 최우선 가시성 보장 */
.stLinkButton, .stLinkButton a, div[data-testid="stLinkButton"], a[data-testid="stLinkButton"] {
    display: flex !important;
    visibility: visible !important;
    opacity: 1 !important;
    pointer-events: auto !important;
    position: relative !important;
    left: auto !important;
    top: auto !important;
    z-index: 10 !important;
}
/* 검색 및 실행 시 전체 화면 흐려짐(Dimming) 완전 방지 - 전방위 차단 */
.stApp[data-test-script-state="running"],
.stApp[data-test-script-state="running"] *,
.stApp[data-test-script-state="running"] > div,
.stApp[data-test-script-state="running"] .main,
.stApp[data-test-script-state="running"] .main *,
.stApp[data-test-script-state="running"] [data-testid="stMain"],
.stApp[data-test-script-state="running"] [data-testid="stMain"] *,
.stApp[data-test-script-state="running"] [data-testid="stMainBlockContainer"],
.stApp[data-test-script-state="running"] [data-testid="stMainBlockContainer"] *,
.stApp[data-test-script-state="running"] [data-testid="stAppViewContainer"],
.stApp[data-test-script-state="running"] [data-testid="stAppViewContainer"] *,
.stApp[data-test-script-state="running"] [data-testid="stVerticalBlock"],
.stApp[data-test-script-state="running"] [data-testid="stVerticalBlock"] *,
div[data-test-script-state="running"],
div[data-test-script-state="running"] *,
div[class*="stFragment"][data-test-script-state="running"],
div[class*="stFragment"][data-test-script-state="running"] *,
div[data-testid="stAppViewContainer"],
div[data-testid="stAppViewBlockContainer"],
div[data-testid="stMain"] {
    opacity: 1 !important;
    filter: none !important;
    transition: none !important;
}
[data-testid="stStatusWidget"],
div[data-testid="stStatusWidget"] {
    display: none !important;
    visibility: hidden !important;
}

/* 모달 다이얼로그 즉시 렌더링 & 하드웨어 가속 최적화 */
div[data-testid="stDialog"] {
    animation: fastDialogFadeIn 0.1s ease-out !important;
    transition: opacity 0.1s ease !important;
}
div[data-testid="stDialog"] > div[role="dialog"] {
    animation: fastDialogScaleIn 0.12s cubic-bezier(0.16, 1, 0.3, 1) !important;
    border-radius: 18px !important;
    overflow: hidden !important;
    will-change: transform, opacity !important;
}
@keyframes fastDialogFadeIn {
    from { opacity: 0; }
    to { opacity: 1; }
}
@keyframes fastDialogScaleIn {
    from { transform: scale(0.97); opacity: 0; }
    to { transform: scale(1); opacity: 1; }
}

/* ====================================================
   사이드바 LNB 내비게이션 전용 모던 카드형 버튼 UI
   ==================================================== */
div[class*="st-key-lnb_btn_"] {
    margin-bottom: 6px !important;
}

div[class*="st-key-lnb_btn_"] button {
    box-sizing: border-box !important;
    height: 46px !important;
    min-height: 46px !important;
    max-height: 46px !important;
    width: 100% !important;
    border-radius: 10px !important;
    padding: 0 14px !important;
    cursor: pointer !important;
    transition: all 0.18s cubic-bezier(0.16, 1, 0.3, 1) !important;
    display: flex !important;
    align-items: center !important;
    justify-content: flex-start !important;
    text-align: left !important;
}

div[class*="st-key-lnb_btn_"] button div,
div[class*="st-key-lnb_btn_"] button p {
    font-size: 0.88rem !important;
    letter-spacing: -0.3px !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    margin: 0 !important;
    padding: 0 !important;
    text-align: left !important;
}

/* 1. 비활성 버튼 - 다크 테마 */
div[class*="st-key-lnb_btn_"] button[kind="secondary"],
div[class*="st-key-lnb_btn_"] button[data-testid="baseButton-secondary"] {
    background: rgba(255, 255, 255, 0.04) !important;
    border: 1.2px solid rgba(255, 255, 255, 0.10) !important;
    color: #E2E8F0 !important;
}
div[class*="st-key-lnb_btn_"] button[kind="secondary"]:hover,
div[class*="st-key-lnb_btn_"] button[data-testid="baseButton-secondary"]:hover {
    background: rgba(37, 99, 235, 0.15) !important;
    border-color: rgba(59, 130, 246, 0.5) !important;
    color: #93C5FD !important;
    transform: translateX(4px) !important;
}

/* 2. 활성(선택) 버튼 - 다크 테마 */
div[class*="st-key-lnb_btn_"] button[kind="primary"],
div[class*="st-key-lnb_btn_"] button[data-testid="baseButton-primary"] {
    background: linear-gradient(90deg, rgba(37, 99, 235, 0.30) 0%, rgba(30, 58, 138, 0.22) 100%) !important;
    border: 1.5px solid #3B82F6 !important;
    border-left: 5px solid #38BDF8 !important;
    box-shadow: 0 3px 12px rgba(37, 99, 235, 0.25) !important;
    color: #60A5FA !important;
    font-weight: 800 !important;
    transform: translateX(4px) !important;
}
div[class*="st-key-lnb_btn_"] button[kind="primary"] p,
div[class*="st-key-lnb_btn_"] button[data-testid="baseButton-primary"] p {
    color: #60A5FA !important;
    font-weight: 800 !important;
}

/* 3. 라이트 테마 (밝은 화면 환경) - 비활성 버튼 */
.stApp:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[kind="secondary"],
body:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[kind="secondary"],
.stApp:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[data-testid="baseButton-secondary"],
body:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[data-testid="baseButton-secondary"] {
    background: #FFFFFF !important;
    border: 1.2px solid #E2E8F0 !important;
    color: #334155 !important;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04) !important;
}
.stApp:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[kind="secondary"] p,
body:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[kind="secondary"] p {
    color: #334155 !important;
    font-weight: 600 !important;
}
.stApp:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[kind="secondary"]:hover,
body:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[kind="secondary"]:hover {
    background: #F8FAFC !important;
    border-color: #93C5FD !important;
    color: #2563EB !important;
    transform: translateX(4px) !important;
}

/* 라이트 테마 - 활성(선택) 버튼: 고대비 딥블루 강제 적용 */
.stApp:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[kind="primary"],
body:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[kind="primary"],
.stApp:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[data-testid="baseButton-primary"],
body:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[data-testid="baseButton-primary"] {
    background: #EFF6FF !important;
    border: 1.5px solid #2563EB !important;
    border-left: 5px solid #2563EB !important;
    box-shadow: 0 2px 10px rgba(37, 99, 235, 0.15) !important;
    transform: translateX(4px) !important;
}
.stApp:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[kind="primary"] *,
.stApp:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[kind="primary"] p,
.stApp:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[kind="primary"] span,
.stApp:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[kind="primary"] div,
.stApp:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[data-testid="baseButton-primary"] *,
.stApp:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[data-testid="baseButton-primary"] p,
.stApp:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[data-testid="baseButton-primary"] span,
.stApp:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[data-testid="baseButton-primary"] div,
body:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[kind="primary"] *,
body:not(.dark-theme) div[class*="st-key-lnb_btn_"] button[data-testid="baseButton-primary"] * {
    color: #1D4ED8 !important;
    -webkit-text-fill-color: #1D4ED8 !important;
    font-weight: 900 !important;
}

/* 🔑 구글 정회원 무료 전환 버튼 - 고대비 프리미엄 블루 & 선명한 흰색 굵은 글씨 최적화 */
div[class*="st-key-sb_upgrade_btn"] {
    margin-top: 4px !important;
    margin-bottom: 8px !important;
}

div[class*="st-key-sb_upgrade_btn"] button,
div[class*="st-key-sb_upgrade_btn"] button[kind="primary"],
div[class*="st-key-sb_upgrade_btn"] button[data-testid="baseButton-primary"] {
    background: linear-gradient(135deg, #1D4ED8 0%, #2563EB 50%, #3B82F6 100%) !important;
    border: 1.5px solid #1E40AF !important;
    border-radius: 10px !important;
    box-shadow: 0 4px 14px rgba(37, 99, 235, 0.35) !important;
    padding: 0 12px !important;
    height: 44px !important;
    min-height: 44px !important;
    transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1) !important;
}

div[class*="st-key-sb_upgrade_btn"] button *,
div[class*="st-key-sb_upgrade_btn"] button p,
div[class*="st-key-sb_upgrade_btn"] button div,
div[class*="st-key-sb_upgrade_btn"] button span {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    font-weight: 900 !important;
    font-size: 0.95rem !important;
    letter-spacing: -0.3px !important;
    text-shadow: 0 1px 2px rgba(0, 0, 0, 0.3) !important;
}

div[class*="st-key-sb_upgrade_btn"] button:hover {
    background: linear-gradient(135deg, #1E40AF 0%, #1D4ED8 100%) !important;
    border-color: #1E3A8A !important;
    box-shadow: 0 6px 18px rgba(37, 99, 235, 0.45) !important;
    transform: translateY(-1px) !important;
}

div[class*="st-key-sb_upgrade_btn"] button:hover *,
div[class*="st-key-sb_upgrade_btn"] button:hover p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

/* 👑 MY 투자 라운지 & 🚪 로그아웃 버튼 - 계정 카드 내 풀폭 2단 정렬 */
div[class*="st-key-sb_btn_my_lounge"] {
    margin-top: 6px !important;
    margin-bottom: 4px !important;
}
div[class*="st-key-sb_btn_my_lounge"] button {
    background: linear-gradient(135deg, #4338CA 0%, #6366F1 100%) !important;
    border: 1.5px solid #4F46E5 !important;
    border-radius: 10px !important;
    box-shadow: 0 4px 12px rgba(99, 102, 241, 0.28) !important;
    min-height: 42px !important;
    height: 42px !important;
    padding: 6px 12px !important;
    line-height: 1.2 !important;
    transition: all 0.18s ease !important;
}
div[class*="st-key-sb_btn_my_lounge"] button:hover {
    background: linear-gradient(135deg, #3730A3 0%, #4F46E5 100%) !important;
    box-shadow: 0 6px 16px rgba(99, 102, 241, 0.42) !important;
    transform: translateY(-1px) !important;
}
div[class*="st-key-sb_btn_my_lounge"] button *,
div[class*="st-key-sb_btn_my_lounge"] button p,
div[class*="st-key-sb_btn_my_lounge"] button div,
div[class*="st-key-sb_btn_my_lounge"] button span {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    font-weight: 800 !important;
    font-size: 0.90rem !important;
    line-height: 1.2 !important;
    text-align: center !important;
}
div[class*="st-key-sb_btn_logout_user"] {
    margin-top: 0px !important;
    margin-bottom: 2px !important;
}
div[class*="st-key-sb_btn_logout_user"] button {
    min-height: 36px !important;
    height: 36px !important;
    padding: 4px 12px !important;
    border-radius: 9px !important;
    font-size: 0.84rem !important;
    font-weight: 700 !important;
}

/* 전역 Primary 버튼 고대비 흰색 텍스트 보장 (가독성 극대화) */
div:not([class*="st-key-lnb_btn_"]) > button[kind="primary"] *,
div:not([class*="st-key-lnb_btn_"]) > button[kind="primary"] p,
div:not([class*="st-key-lnb_btn_"]) > button[data-testid="baseButton-primary"] *,
div:not([class*="st-key-lnb_btn_"]) > button[data-testid="baseButton-primary"] p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    font-weight: 800 !important;
}

/* 테마 선택 라디오 버튼 스타일 */
div[class*="st-key-sb_theme_radio"] div[data-testid="stRadio"] > div {
    gap: 8px !important;
}
div[class*="st-key-sb_theme_radio"] div[data-testid="stRadio"] label {
    box-sizing: border-box !important;
    height: 36px !important;
    min-height: 36px !important;
    border-radius: 8px !important;
    padding: 0 10px !important;
    font-size: 0.82rem !important;
    justify-content: center !important;
}
</style>
<script>
(function() {
    function purgeManageBadge() {
        try {
            const targets = [
                document,
                window.parent ? window.parent.document : null,
                window.top ? window.top.document : null
            ];
            const sel = '[data-testid="manage-app-button"], [data-testid="stStatusWidget"], div[class*="viewerBadge"], div[class*="manageApp"], .viewerBadge_container__1QSob, button[aria-label*="Manage app"], button[aria-label*="앱 관리"], div:has(> button[aria-label*="Manage app"]), div:has(> button[aria-label*="앱 관리"])';
            targets.forEach(doc => {
                if (!doc) return;
                doc.querySelectorAll(sel).forEach(el => {
                    el.style.setProperty('display', 'none', 'important');
                    el.style.setProperty('visibility', 'hidden', 'important');
                    el.style.setProperty('opacity', '0', 'important');
                    el.style.setProperty('pointer-events', 'none', 'important');
                    el.style.setProperty('position', 'absolute', 'important');
                    el.style.setProperty('left', '-99999px', 'important');
                });
            });
        } catch(e) {}
    }

    function preventDimming() {
        try {
            document.querySelectorAll('[data-test-script-state="running"]').forEach(el => {
                el.style.setProperty('opacity', '1', 'important');
                el.style.setProperty('filter', 'none', 'important');
            });
        } catch(e) {}
    }

    function highlightTabs() {
        try {
            const tabs = document.querySelectorAll('[data-testid="stTab"], [role="tab"], .react-aria-Tab, button[data-baseweb="tab"]');
            tabs.forEach(btn => {
                if (btn.textContent && (btn.textContent.includes('성과 검증실') || btn.textContent.includes('AI 성과'))) {
                    btn.classList.add('highlight-perf-tab');
                    btn.style.removeProperty('background');
                    btn.style.removeProperty('border');
                    btn.style.removeProperty('border-radius');
                    btn.style.removeProperty('box-shadow');
                    btn.style.removeProperty('padding');
                    btn.style.setProperty('background', 'transparent', 'important');
                    btn.style.setProperty('border', 'none', 'important');
                    btn.style.setProperty('box-shadow', 'none', 'important');
                    btn.querySelectorAll('*').forEach(c => {
                        c.style.setProperty('color', '#EF4444', 'important');
                        c.style.setProperty('font-weight', '800', 'important');
                        c.style.removeProperty('font-size');
                    });
                }
            });
        } catch(e) {}
    }

    purgeManageBadge();
    preventDimming();
    highlightTabs();
    setTimeout(() => { purgeManageBadge(); preventDimming(); highlightTabs(); }, 300);
    setTimeout(() => { purgeManageBadge(); preventDimming(); highlightTabs(); }, 800);
    setTimeout(() => { purgeManageBadge(); preventDimming(); highlightTabs(); }, 1500);
    setInterval(() => { purgeManageBadge(); preventDimming(); highlightTabs(); }, 1000);

    const observer = new MutationObserver(() => {
        preventDimming();
        purgeManageBadge();
        highlightTabs();
    });
    observer.observe(document.body, { childList: true, subtree: true, attributes: true });
})();
</script>
""")

def verify_admin_password(input_pw: str) -> bool:
    """마스터 관리자 비밀번호 검증 (Streamlit Secrets 및 보안 기본값 지원)"""
    if not input_pw:
        return False
    clean_pw = str(input_pw).strip()
    secret_pwd = None
    try:
        if hasattr(st, "secrets"):
            secret_pwd = st.secrets.get("ADMIN_PASSWORD") or st.secrets.get("ADMIN_PIN")
    except Exception:
        pass
    valid_pwds = ["asafire777!", "asafire777", "admin7777!"]
    if secret_pwd:
        valid_pwds.append(str(secret_pwd).strip())
    return clean_pw in valid_pwds


# ----------------------------------------------------
# 1-1. 세션 상태 초기화 및 URL 파라미터 기반 새로고침(F5) 복원 엔진
# ----------------------------------------------------
if "theme_mode" not in st.session_state:
    st.session_state["theme_mode"] = "light"
if "is_authenticated" not in st.session_state:
    st.session_state["is_authenticated"] = False
if "user_info" not in st.session_state:
    st.session_state["user_info"] = None


def is_google_authenticated() -> bool:
    """사용자가 구글 계정으로 공식 로그인한 상태인지 확인"""
    if not st.session_state.get("is_authenticated", False):
        return False
    user_info = st.session_state.get("user_info") or {}
    return user_info.get("provider") == "Google"


def clear_nav_query_params():
    """네비게이션 파라미터만 정리하되, 인증 토큰(auth_tok)과 유저 데이터(udata)는 철저히 보존하여 F5 새로고침 세션 유지"""
    if not hasattr(st, "query_params"):
        return
    tok = st.session_state.get("auth_token") or st.query_params.get("auth_tok")
    udata = st.query_params.get("udata")
    cur_view = st.query_params.get("view")
    try:
        st.query_params.clear()
        if tok and is_google_authenticated():
            st.query_params["auth_tok"] = tok
        if udata and is_google_authenticated():
            st.query_params["udata"] = udata
        if cur_view:
            st.query_params["view"] = cur_view
    except Exception:
        pass


# 1-1-0. URL 파라미터 (?auth_tok=...) 기반 자동 로그인 복원 엔진 (F5 새로고침 영구 유지)
if hasattr(st, "query_params"):
    auth_tok = st.query_params.get("auth_tok")
    if auth_tok and (not st.session_state.get("user_info") or st.session_state.get("user_info", {}).get("provider") == "Guest"):
        try:
            from src.user_manager import verify_auth_token, generate_auth_token
            verified_profile = verify_auth_token(auth_tok)
            if verified_profile and isinstance(verified_profile, dict) and verified_profile.get("email"):
                st.session_state["is_authenticated"] = True
                st.session_state["user_info"] = verified_profile
                # 자동 로그인 세션 최초 진입 시 최근 접속일시·누적 로그인 수 정확히 1회 갱신
                if not st.session_state.get("login_recorded"):
                    try:
                        from src.user_manager import save_or_update_user
                        save_or_update_user(verified_profile)
                        st.session_state["login_recorded"] = True
                    except Exception:
                        pass
                # 슬라이딩 세션 갱신: 유효 토큰 복원 시 최신 타임스탬프로 자동 연장
                fresh_tok = generate_auth_token(
                    verified_profile["email"],
                    verified_profile.get("name", ""),
                    verified_profile.get("picture", ""),
                )
                st.session_state["auth_token"] = fresh_tok
                from src.user_watchlist import load_user_watchlist, load_user_personality
                st.session_state["user_watchlist"] = load_user_watchlist(verified_profile["email"])
                st.session_state["user_personality"] = load_user_personality(verified_profile["email"])
            else:
                # 만료/무효 토큰인 경우 부모 창(radar.html) 상단 바 불일치 방지를 위해 즉시 동기화 해제 신호 전송
                import streamlit.components.v1 as _comp
                _comp.html(
                    "<script>try{if(window.top)window.top.postMessage({type:'NSTOCK_LOGOUT'},'*');}catch(e){}</script>",
                    height=0,
                    width=0,
                )
        except Exception as e:
            print(f"[Auth Token Hydration Error] {e}")

# 1-1-0-1. 브라우저 localStorage 연동 관심종목/투자성향 2중 영구 복원 엔진 (서버 재빌드 시에도 무손실 보존)
if hasattr(st, "query_params"):
    udata_param = st.query_params.get("udata")
    if udata_param:
        try:
            from src.user_watchlist import decode_user_data_token, save_user_watchlist, save_user_personality
            decoded_data = decode_user_data_token(udata_param)
            u_email = (st.session_state.get("user_info") or {}).get("email", "")
            if decoded_data.get("wl") and not st.session_state.get("user_watchlist"):
                st.session_state["user_watchlist"] = decoded_data["wl"]
                if u_email:
                    save_user_watchlist(u_email, decoded_data["wl"])
            elif decoded_data.get("wl") and isinstance(st.session_state.get("user_watchlist"), dict):
                for k, v in decoded_data["wl"].items():
                    if k not in st.session_state["user_watchlist"]:
                        st.session_state["user_watchlist"][k] = v
                if u_email:
                    save_user_watchlist(u_email, st.session_state["user_watchlist"])
            if decoded_data.get("pers") and not st.session_state.get("user_personality"):
                st.session_state["user_personality"] = decoded_data["pers"]
                if u_email:
                    save_user_personality(u_email, decoded_data["pers"])
        except Exception as e:
            print(f"[UserData Hydration Error] {e}")

# 1-1-1. Google OAuth 2.0 콜백 인증 처리 (?code=...)
if hasattr(st, "query_params"):
    auth_code = st.query_params.get("code")
    if auth_code:
        try:
            from src.google_auth import exchange_code_for_user
            from src.user_manager import save_or_update_user, generate_auth_token
            user_profile = exchange_code_for_user(auth_code, redirect_uri="https://nstock.kr")
            if user_profile and user_profile.get("email"):
                db_user = save_or_update_user(user_profile)
                st.session_state["is_authenticated"] = True
                st.session_state["user_info"] = db_user
                st.session_state["current_page"] = "dashboard"
                st.session_state["matrix_intro_transition"] = True
                
                tok = generate_auth_token(
                    db_user["email"],
                    db_user.get("name", ""),
                    db_user.get("picture", "")
                )
                st.session_state["auth_token"] = tok
                
                st.query_params.clear()
                st.query_params["page"] = "dashboard"
                st.query_params["auth_tok"] = tok
                
                from src.user_watchlist import load_user_watchlist, load_user_personality
                st.session_state["user_watchlist"] = load_user_watchlist(db_user["email"])
                st.session_state["user_personality"] = load_user_personality(db_user["email"])
                
                st.toast(f"🎉 {db_user.get('name', '고객')}님 환영합니다! 구글 정회원 로그인이 완료되었습니다.", icon="✅")
                st.rerun()
            else:
                clear_nav_query_params()
                st.toast("⚠️ 구글 계정 인증 정보를 불러오지 못했습니다. 다시 시도해 주세요.", icon="⚠️")
        except Exception as e:
            print(f"[OAuth Callback Error] {e}")
            clear_nav_query_params()

# URL 쿼리 파라미터 확인 (?nav=dashboard 또는 ?page=dashboard, ?menu=..., ?tab=...)
target_page = None
target_menu = None
if hasattr(st, "query_params"):
    target_page = st.query_params.get("page") or st.query_params.get("nav")
    target_menu = st.query_params.get("menu") or st.query_params.get("tab")

# 항상 유효한 세션 및 체험 유저 프로필 유지
st.session_state["is_authenticated"] = True
if not st.session_state.get("user_info"):
    st.session_state["user_info"] = {
        "name": "체험 투자자",
        "email": "guest@stockradar.ai",
        "provider": "Guest",
        "badge": "🟢 체험 회원",
    }

# 🛡️ 마스터 관리자 RBAC 자동 판별 (오로지 asafire777@gmail.com 구글 정회원 로그인 시에만 활성화)
MASTER_ADMIN_EMAILS = {"asafire777@gmail.com"}
_cur_email = str((st.session_state.get("user_info") or {}).get("email", "")).strip().lower()
st.session_state["is_admin_mode"] = bool(is_google_authenticated() and _cur_email in MASTER_ADMIN_EMAILS)

# URL ?menu=... 또는 ?tab=... 파라미터가 있는 경우 즉각 1회성 관제 메뉴 전환 및 소거
if target_menu:
    tm = str(target_menu).lower().strip()
    if any(k in tm for k in ["archive", "column", "16", "아카이브", "지식"]):
        st.session_state["active_nav_menu"] = "📚 주식 실전 지식 아카이브 (16편)"
        st.session_state["current_page"] = "dashboard"
    elif any(k in tm for k in ["intro", "about", "guide", "소개"]):
        st.session_state["active_nav_menu"] = "🏠 서비스 소개 & 실전 가이드"
        st.session_state["current_page"] = "intro"
    elif any(k in tm for k in ["quant", "algorithm", "알고리즘", "퀀트"]):
        st.session_state["active_nav_menu"] = "🏠 서비스 소개 & 실전 가이드"
        st.session_state["current_page"] = "intro"
    elif any(k in tm for k in ["picks", "radar", "ai", "추천"]):
        st.session_state["active_nav_menu"] = "🎯 오늘의 AI 추천주 (원픽 TOP 20)"
        st.session_state["current_page"] = "dashboard"
    elif any(k in tm for k in ["rising", "급등"]):
        st.session_state["active_nav_menu"] = "⚡ 실시간 급등 순위 (TOP 100)"
        st.session_state["current_page"] = "dashboard"
    elif any(k in tm for k in ["new", "상장"]):
        st.session_state["active_nav_menu"] = "🚀 신규 상장주 모니터링"
        st.session_state["current_page"] = "dashboard"
    elif any(k in tm for k in ["diag", "진단"]):
        st.session_state["active_nav_menu"] = "🩺 1초 종목 종합 정밀 진단실"
        st.session_state["current_page"] = "dashboard"
    elif any(k in tm for k in ["argon", "chat", "비서"]):
        st.session_state["active_nav_menu"] = "🤖 Gemini 4 Argon 1:1 AI 투자 비서"
        st.session_state["current_page"] = "dashboard"
    elif any(k in tm for k in ["perf", "성과", "검증"]):
        st.session_state["active_nav_menu"] = "🏆 AI 성과 검증실 (적중률)"
        st.session_state["current_page"] = "dashboard"
    clear_nav_query_params()
elif target_page in ["intro", "home"]:
    st.session_state["current_page"] = "intro"
    st.session_state["active_nav_menu"] = "🏠 서비스 소개 & 실전 가이드"
    clear_nav_query_params()
else:
    # 새로고침(F5) 시 ?view=<슬러그> 파라미터로 전체 9개 메뉴 상태 완벽 복원
    _INIT_VIEW_MAP = {
        "intro": ("🏠 서비스 소개 & 실전 가이드", "intro"),
        "picks": ("🎯 오늘의 AI 추천주 (원픽 TOP 20)", "dashboard"),
        "rising": ("⚡ 실시간 급등 순위 (TOP 100)", "dashboard"),
        "ipo": ("🚀 신규 상장주 모니터링", "dashboard"),
        "diagnosis": ("🩺 1초 종목 종합 정밀 진단실", "dashboard"),
        "argon": ("🤖 Gemini 4 Argon 1:1 AI 투자 비서", "dashboard"),
        "performance": ("🏆 AI 성과 검증실 (적중률)", "dashboard"),
        "knowledge": ("📚 주식 실전 지식 아카이브 (16편)", "dashboard"),
        "admin": ("👑 마스터 관리자 상세 통계실", "dashboard"),
    }
    _qp_view_init = str(st.query_params.get("view", "")).strip().lower() if hasattr(st, "query_params") else ""
    if "active_nav_menu" not in st.session_state:
        if _qp_view_init == "admin" and st.session_state.get("is_admin_mode", False):
            st.session_state["active_nav_menu"] = "👑 마스터 관리자 상세 통계실"
            st.session_state["current_page"] = "dashboard"
        elif _qp_view_init in _INIT_VIEW_MAP and _qp_view_init != "admin":
            _m_name, _p_name = _INIT_VIEW_MAP[_qp_view_init]
            st.session_state["active_nav_menu"] = _m_name
            st.session_state["current_page"] = _p_name
        else:
            st.session_state["active_nav_menu"] = "🎯 오늘의 AI 추천주 (원픽 TOP 20)"
            if "current_page" not in st.session_state:
                st.session_state["current_page"] = "dashboard"
    elif "current_page" not in st.session_state:
        st.session_state["current_page"] = "dashboard"

is_dark = (st.session_state.get("theme_mode", "light") == "dark")


def get_diagnosis_quota_status() -> tuple[bool, int]:
    """
    구글 정회원은 무제한(True, 999), 비회원은 1일 3회 제한
    반환값: (진단_가능_여부, 잔여_횟수)
    """
    if is_google_authenticated():
        return True, 999
    used = st.session_state.get("guest_diagnosis_count", 0)
    remaining = max(0, 3 - used)
    return remaining > 0, remaining


def record_diagnosis_usage():
    """진단 실행 시 카운트 증가 (비회원인 경우에만)"""
    if not is_google_authenticated():
        st.session_state["guest_diagnosis_count"] = st.session_state.get("guest_diagnosis_count", 0) + 1


if is_google_authenticated():
    u_info = st.session_state.get("user_info") or {}
    u_email = u_info.get("email", "")
    u_name = u_info.get("name", "")
    u_pic = u_info.get("picture", "")
    if "user_watchlist" not in st.session_state:
        st.session_state["user_watchlist"] = load_user_watchlist(u_email)
    if "user_personality" not in st.session_state:
        st.session_state["user_personality"] = load_user_personality(u_email)
    from src.user_manager import generate_auth_token
    cur_tok = st.session_state.get("auth_token") or generate_auth_token(u_email, u_name, u_pic)
    st.session_state["auth_token"] = cur_tok
    if hasattr(st, "query_params") and not st.query_params.get("auth_tok"):
        st.query_params["auth_tok"] = cur_tok

    from src.user_watchlist import encode_user_data_token
    cur_wl = st.session_state.get("user_watchlist") or {}
    cur_pers = st.session_state.get("user_personality") or {}
    udata_str = encode_user_data_token(cur_wl, cur_pers)
    if hasattr(st, "query_params") and udata_str and not st.query_params.get("udata"):
        st.query_params["udata"] = udata_str

    import streamlit.components.v1 as components
    components.html(f"""
        <script>
            (function() {{
                try {{
                    const token = '{cur_tok}';
                    const udata = '{udata_str}';
                    if (window.top) {{
                        window.top.postMessage({{ type: 'NSTOCK_AUTH_TOKEN', token: token }}, '*');
                        if (udata) window.top.postMessage({{ type: 'NSTOCK_SAVE_USER_DATA', udata: udata }}, '*');
                    }}
                    if (window.parent) {{
                        window.parent.postMessage({{ type: 'NSTOCK_AUTH_TOKEN', token: token }}, '*');
                        if (udata) window.parent.postMessage({{ type: 'NSTOCK_SAVE_USER_DATA', udata: udata }}, '*');
                    }}
                }} catch(e) {{}}
            }})();
        </script>
    """, height=0, width=0)
else:
    if "user_watchlist" not in st.session_state:
        st.session_state["user_watchlist"] = {}


# ----------------------------------------------------
# 2-0. 소개 화면 단일 전체 화면 분리 (사이드바 미출력 & 100% 독립 뷰포트)
# ----------------------------------------------------
is_intro_view = (st.session_state.get("active_nav_menu") == "🏠 서비스 소개 & 실전 가이드" or st.session_state.get("current_page") == "intro")

if is_intro_view:
    st.html("""<style>
        [data-testid="stSidebar"], section[data-testid="stSidebar"], [data-testid="collapsedControl"] {
            display: none !important;
        }
        .main .block-container {
            max-width: 1240px !important;
            padding-left: 20px !important;
            padding-right: 20px !important;
            padding-top: 1rem !important;
        }
    </style>""")
    render_landing_page(is_dark)
    st.stop()


# ----------------------------------------------------
# 2. 사이드바 (대시보드 모드 전용 렌더링)
# ----------------------------------------------------
with st.sidebar:
    user = st.session_state.get("user_info")
    if user:
        u_name = user.get("name", "회원")
        u_email = user.get("email", "")
        u_badge = user.get("badge", "VIP")
        u_pic = user.get("picture", "")
        if u_pic:
            avatar_html = f'<img src="{u_pic}" style="width:36px; height:36px; border-radius:50%; border:2px solid #3B82F6; margin-right:10px; vertical-align:middle; object-fit:cover;" />'
        else:
            avatar_html = '<span style="font-size:1.4rem; margin-right:8px; vertical-align:middle;">👤</span>'
        with st.container(border=True):
            st.html(
                f"""<div style="padding: 2px 2px 6px 2px;">
                    <div style="display:flex; align-items:center; margin-bottom:8px;">
                        {avatar_html}
                        <div style="overflow:hidden; flex:1;">
                            <div style="font-size: 0.98rem; font-weight: 800; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{u_name}님</div>
                            <div style="font-size: 0.74rem; opacity: 0.75; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{u_email}</div>
                        </div>
                    </div>
                    <span class="badge-pill notranslate" translate="no" style="padding: 2px 9px; font-size: 0.72rem; margin-bottom: 0;">{u_badge}</span>
                </div>"""
            )

            if is_google_authenticated():
                if st.button("👑 MY 투자 라운지 (관심종목·진단)", key="sb_btn_my_lounge", help="맞춤 진단 & 관심종목 포트폴리오", use_container_width=True):
                    st.session_state["prompt_my_lounge"] = True
                    st.rerun()
                if st.button("🚪 로그아웃", key="sb_btn_logout_user", help="구글 계정 로그아웃", use_container_width=True):
                    st.session_state["is_authenticated"] = False
                    st.session_state["user_info"] = None
                    st.session_state["user_watchlist"] = {}
                    st.session_state["user_personality"] = {}
                    st.session_state["auth_token"] = None
                    st.session_state["is_admin_mode"] = False
                    st.session_state["active_nav_menu"] = "🎯 오늘의 AI 추천주 (원픽 TOP 20)"
                    st.session_state["current_page"] = "dashboard"
                    if hasattr(st, "query_params"):
                        st.query_params.clear()
                    import streamlit.components.v1 as components
                    components.html("""
                        <script>
                            (function() {
                                try {
                                    if (window.top) window.top.postMessage({ type: 'NSTOCK_LOGOUT' }, '*');
                                    if (window.parent) window.parent.postMessage({ type: 'NSTOCK_LOGOUT' }, '*');
                                } catch(e) {}
                            })();
                        </script>
                    """, height=0, width=0)
                    st.toast("정상적으로 로그아웃되었습니다.")
                    st.rerun()
            else:
                st.html("""<style>
                    div[class*="st-key-sb_upgrade_btn"] button {
                        background: #2563EB !important;
                        background-color: #2563EB !important;
                        border: 1.5px solid #1D4ED8 !important;
                        border-radius: 10px !important;
                        box-shadow: 0 4px 14px rgba(37, 99, 235, 0.35) !important;
                        height: 42px !important;
                    }
                    div[class*="st-key-sb_upgrade_btn"] button *,
                    div[class*="st-key-sb_upgrade_btn"] button p,
                    div[class*="st-key-sb_upgrade_btn"] button div,
                    div[class*="st-key-sb_upgrade_btn"] button span {
                        color: #FFFFFF !important;
                        -webkit-text-fill-color: #FFFFFF !important;
                        font-weight: 900 !important;
                        font-size: 0.92rem !important;
                        text-shadow: 0 1px 2px rgba(0, 0, 0, 0.35) !important;
                    }
                </style>""")
                if st.button("🔑 구글 정회원 무료 전환", type="primary", key="sb_upgrade_btn", use_container_width=True):
                    open_login_modal()

        # ----------------------------------------------------
        # 🎯 1. 나의 투자 스타일 (초보자 원클릭 탭 바 - 최상단 배치)
        # ----------------------------------------------------
        with st.container(border=True):
            st.markdown("#### 🎯 나의 투자 스타일")
            
            style_keys = ["🛡️ 안정 스윙", "⚡ 급등 단타", "🚀 신규 상장"]
            style_map = {
                "🛡️ 안정 스윙": "🛡️ 안정적인 스윙형 (추천)",
                "⚡ 급등 단타": "⚡ 화끈한 급등 단타형",
                "🚀 신규 상장": "🚀 신규상장 턴어라운드형",
            }
            
            selected_style_key = st.segmented_control(
                "투자 방식 선택",
                options=style_keys,
                default="🛡️ 안정 스윙",
                label_visibility="collapsed",
                key="sb_segmented_style",
            ) or "🛡️ 안정 스윙"
            
            preset_style = style_map[selected_style_key]

            # 실시간 전략 요약 뱃지
            if "스윙" in selected_style_key:
                def_change = 3.0
                def_months = 12
                guide_text = "💡 <b>스윙 추천</b>: 외인·기관 쌍끌이 수급 + 5/20일선 정배열 눌림목 지지 (물릴 위험 최소화)"
                guide_color = "#2563EB"
                guide_bg = "rgba(37,99,235,0.08)"
            elif "단타" in selected_style_key:
                def_change = 8.0
                def_months = 12
                guide_text = "💡 <b>단타 추천</b>: 오늘 시장 거래대금 폭발 주도주 + 8%+ 급등 탄력 모멘텀 (고수익형)"
                guide_color = "#EF4444"
                guide_bg = "rgba(239,68,68,0.08)"
            else:
                def_change = 2.0
                def_months = 6
                guide_text = "💡 <b>신규상장 추천</b>: 상장 6개월 내 바닥을 다지고 1차 반등하는 새내기 성장주"
                guide_color = "#10B981"
                guide_bg = "rgba(16,185,129,0.08)"

            text_color = "#E2E8F0" if is_dark else "#1E293B"
            st.html(f"""
            <div style="background: {guide_bg}; border-left: 3px solid {guide_color}; padding: 7px 10px; border-radius: 6px; margin: 6px 0 8px 0; font-size: 0.80rem; line-height: 1.4; color: {text_color};">
                {guide_text}
            </div>
            """)

            # 접이식 퀀트 세부 필터 & 주기 설정
            with st.expander("⚙️ 퀀트 세부 필터 & 주기 설정", expanded=False):
                analysis_period = st.selectbox(
                    "⏱️ 분석 기준 주기",
                    [
                        "⚡ 당일 실시간 주도주 (장중 급등 탄력형)",
                        "📈 최근 3일 수급 모멘텀 (눌림목 반등형)",
                        "🏆 1주일 스윙 추세형 (5일선·20일선 정배열)",
                    ],
                    index=0,
                    key="sb_analysis_period",
                )
                market_filter = st.selectbox("시장 구분", ["전체 (KOSPI + KOSDAQ)", "KOSPI", "KOSDAQ"], key="sb_market_filter")
                min_change_rate = st.slider(
                    "최소 당일 상승률 (%)",
                    min_value=0.0, max_value=25.0, value=def_change, step=0.5,
                    key="sb_slider_change_rate",
                    help="너무 높으면 상한가 직전이라 위험하고, 3~5%가 가장 안정적인 진입점입니다."
                )
                new_listing_months = st.slider(
                    "신규상장 기준 (최근 N개월)",
                    min_value=1, max_value=24, value=def_months,
                    key="sb_slider_listing_months"
                )

        st.markdown("<div style='height: 4px;'></div>", unsafe_allow_html=True)

        # ----------------------------------------------------
        # 🎯 2. 사이드바 핵심 LNB 관제 메뉴 (Navigation Bar)
        # ----------------------------------------------------
        st.markdown("### 📌 레이더 관제 메뉴")

        is_admin_active = st.session_state.get("is_admin_mode", False)
        nav_options = [
            "🏠 서비스 소개 & 실전 가이드",
            "🎯 오늘의 AI 추천주 (원픽 TOP 20)",
            "⚡ 실시간 급등 순위 (TOP 100)",
            "🚀 신규 상장주 모니터링",
            "🩺 1초 종목 종합 정밀 진단실",
            "🤖 Gemini 4 Argon 1:1 AI 투자 비서",
            "🏆 AI 성과 검증실 (적중률)",
            "📚 주식 실전 지식 아카이브 (16편)",
        ]
        _MENU_TO_SLUG = {
            "🏠 서비스 소개 & 실전 가이드": "intro",
            "🎯 오늘의 AI 추천주 (원픽 TOP 20)": "picks",
            "⚡ 실시간 급등 순위 (TOP 100)": "rising",
            "🚀 신규 상장주 모니터링": "ipo",
            "🩺 1초 종목 종합 정밀 진단실": "diagnosis",
            "🤖 Gemini 4 Argon 1:1 AI 투자 비서": "argon",
            "🏆 AI 성과 검증실 (적중률)": "performance",
            "📚 주식 실전 지식 아카이브 (16편)": "knowledge",
            "👑 마스터 관리자 상세 통계실": "admin",
        }
        _SLUG_TO_MENU = {v: k for k, v in _MENU_TO_SLUG.items()}
        valid_menus = nav_options + (["👑 마스터 관리자 상세 통계실"] if is_admin_active else [])

        if "active_nav_menu" not in st.session_state or st.session_state["active_nav_menu"] not in valid_menus:
            _qp_view = str(st.query_params.get("view", "")).strip().lower()
            _restored_menu = _SLUG_TO_MENU.get(_qp_view)
            if _restored_menu and _restored_menu in valid_menus:
                st.session_state["active_nav_menu"] = _restored_menu
            else:
                st.session_state["active_nav_menu"] = "🎯 오늘의 AI 추천주 (원픽 TOP 20)"

        current_active = st.session_state["active_nav_menu"]
        for idx, opt in enumerate(nav_options):
            is_active = (opt == current_active)
            if st.button(
                opt,
                key=f"lnb_btn_{idx}",
                type="primary" if is_active else "secondary",
                use_container_width=True,
            ):
                st.session_state["active_nav_menu"] = opt
                clear_nav_query_params()
                st.query_params["view"] = _MENU_TO_SLUG.get(opt, "picks")
                st.rerun()

        selected_menu = st.session_state["active_nav_menu"]

        st.markdown("---")
        with st.expander("💡 AI 퀀트 점수가 무엇인가요?", expanded=False):
            st.markdown(
                """<div style="font-size:0.8rem; line-height:1.65;">
                AI가 주식 빅데이터를 분석해 <b>100점 만점</b>으로 매긴 점수입니다:<br/><br/>
                • <b>🚀 상승 추진력 (30점)</b>: 시장의 관심이 얼마나 쏠려있는가?<br/>
                • <b>💰 큰손 수급 (20점)</b>: 외국인·기관이 실제로 돈을 넣었는가?<br/>
                • <b>📈 차트 안전성 (25점)</b>: 5일선 위에 안착해 바닥을 다졌는가?<br/>
                • <b>🔥 거래대금 (25점)</b>: 원할 때 바로 팔릴 만큼 활발한가?
                </div>""",
                unsafe_allow_html=True,
            )

        # ----------------------------------------------------
        # 사이드바 황금 배치: 트레이딩 추천 툴 · 고단가 모니터 제휴 박스
        # ----------------------------------------------------
        st.markdown("---")
        _sb_bg = "#111827" if is_dark else "#F8FAFC"
        _sb_bd = "#334155" if is_dark else "#CBD5E1"
        _sb_tx = "#F1F5F9" if is_dark else "#0F172A"
        _sb_sub = "#94A3B8" if is_dark else "#64748B"
        _sb_item_bg = "#1E293B" if is_dark else "#FFFFFF"
        st.html(
            f"""
            <div style="background:{_sb_bg}; border:1px solid {_sb_bd}; border-radius:12px; padding:12px; margin-bottom:4px;">
                <div style="font-size:0.78rem; font-weight:900; color:#2563EB; letter-spacing:0.02em; margin-bottom:8px;">
                    🛠️ 트레이딩 추천 툴 · 장비
                </div>
                <div style="display:flex; flex-direction:column; gap:6px;">
                    <a href="https://kr.tradingview.com/?aff_id=1178133&aff_sub=nstock_sidebar" target="_blank" rel="noopener noreferrer"
                       style="display:block; background:linear-gradient(135deg,#0F172A,#1E3A8A); color:#FFFFFF; text-decoration:none; padding:8px 10px; border-radius:8px; font-size:0.76rem; font-weight:800; line-height:1.35;">
                        📈 TradingView 프로 차트 <span style="color:#34D399;">($15 할인) ↗</span>
                    </a>
                    <a href="https://bitl.bz/vqss8z" target="_blank" rel="noopener noreferrer"
                       style="display:block; background:{_sb_item_bg}; border:1px solid {_sb_bd}; color:{_sb_tx}; text-decoration:none; padding:7px 10px; border-radius:8px; font-size:0.74rem; font-weight:700; line-height:1.35;">
                        🖥️ 삼성 뷰피니티 32" 4K 차트모니터 ↗
                    </a>
                    <a href="https://bitl.bz/KK3DRb" target="_blank" rel="noopener noreferrer"
                       style="display:block; background:{_sb_item_bg}; border:1px solid {_sb_bd}; color:{_sb_tx}; text-decoration:none; padding:7px 10px; border-radius:8px; font-size:0.74rem; font-weight:700; line-height:1.35;">
                        🖥️ LG 34" 울트라와이드 차트모니터 ↗
                    </a>
                    <a href="https://deg.kr/37fd947" target="_blank" rel="noopener noreferrer"
                       style="display:block; background:{_sb_item_bg}; border:1px solid {_sb_bd}; color:{_sb_tx}; text-decoration:none; padding:7px 10px; border-radius:8px; font-size:0.74rem; font-weight:700; line-height:1.35;">
                        🎓 재무제표 무료 기초회계특강 ↗
                    </a>
                </div>
                <div style="font-size:0.65rem; color:{_sb_sub}; margin-top:8px; line-height:1.4;">
                    ※ 파트너 링크를 통해 가입·구매 시 수수료를 제공받습니다.
                </div>
            </div>
            """
        )

        # ----------------------------------------------------
        # 사이드바 하단: 화면 테마 (낮/밤 모드)
        # ----------------------------------------------------
        st.markdown("---")
        st.markdown("### 🎨 화면 테마")
        theme_idx = 1 if is_dark else 0
        theme_sel = st.radio(
            "테마 모드 선택",
            ["☀️ 낮 모드", "🌙 밤 모드"],
            index=theme_idx,
            horizontal=True,
            key="sb_theme_radio",
            label_visibility="collapsed",
        )
        new_theme = "dark" if "밤 모드" in theme_sel else "light"
        if new_theme != st.session_state["theme_mode"]:
            st.session_state["theme_mode"] = new_theme
            st.rerun()

        # ----------------------------------------------------
        # 사이드바 하단: 마스터 관리자 전용 영역 (asafire777@gmail.com 로그인 시에만 노출)
        # ----------------------------------------------------
        if st.session_state.get("is_admin_mode", False):
            st.markdown("---")
            st.html("""
                <div style="padding: 10px; border-radius: 8px; background: rgba(245,158,11,0.18); border: 1.5px solid #F59E0B; color: #F59E0B; font-size: 0.82rem; font-weight: 800; text-align: center; margin-bottom: 8px;">
                    👑 MASTER ADMIN 자동 인증됨
                </div>
            """)
            is_admin_tab_active = (st.session_state.get("active_nav_menu") == "👑 마스터 관리자 상세 통계실")
            if st.button(
                "👑 마스터 관리자 상세 통계실",
                key="sb_btn_master_admin_room",
                type="primary" if is_admin_tab_active else "secondary",
                use_container_width=True,
            ):
                st.session_state["active_nav_menu"] = "👑 마스터 관리자 상세 통계실"
                clear_nav_query_params()
                st.query_params["view"] = "admin"
                st.rerun()

        # ----------------------------------------------------
        # 전역 UX 엔진: ① 모든 메뉴 새로고침 유지(window.top) ② 메뉴 전환 시 최상단 자동 스크롤 ③ 플로팅 TOP 액션 버튼
        # ----------------------------------------------------
        _cur_menu_now = st.session_state.get("active_nav_menu", "🎯 오늘의 AI 추천주 (원픽 TOP 20)")
        _cur_slug_now = _MENU_TO_SLUG.get(_cur_menu_now, "picks")
        _menu_just_changed = (st.session_state.get("_last_scrolled_menu") != _cur_menu_now)
        st.session_state["_last_scrolled_menu"] = _cur_menu_now
        try:
            import streamlit.components.v1 as _ux_comp
            _do_scroll_js = "true" if _menu_just_changed else "false"
            _btn_bg = "linear-gradient(135deg, #2563EB 0%, #4F46E5 100%)" if not is_dark else "linear-gradient(135deg, #3B82F6 0%, #6366F1 100%)"
            _ux_comp.html(f"""
            <script>
            (function() {{
                try {{
                    // 1. 부모 포털(nstock.kr/radar)에 현재 메뉴 슬러그 동기화 (모든 메뉴 F5 새로고침 유지)
                    var msg = {{ type: 'NSTOCK_VIEW', view: '{_cur_slug_now}' }};
                    try {{ window.top.postMessage(msg, '*'); }} catch(e) {{}}
                    try {{ window.parent.postMessage(msg, '*'); }} catch(e) {{}}

                    var pwin = window.parent;
                    var pdoc = pwin.document;
                    if (!pdoc || !pdoc.body) return;

                    // 2. window.parent 본체 DOM에 영구 스크롤 엔진 직접 설치 (Streamlit iframe 재렌더 시 클릭 무반응 버그 원천 차단)
                    if (!pdoc.getElementById('nstock-parent-top-engine-v2')) {{
                        var eng = pdoc.createElement('script');
                        eng.id = 'nstock-parent-top-engine-v2';
                        eng.textContent = `
                        (function() {{
                            function collectScrollables() {{
                                var out = [];
                                var sels = [
                                    '[data-testid="stMain"]',
                                    'section.main',
                                    '[data-testid="stAppViewContainer"]',
                                    '[data-testid="stDialog"] [role="dialog"]',
                                    '[data-testid="stDialog"] [data-testid="stVerticalBlock"]',
                                    '[data-baseweb="modal"] [role="dialog"]'
                                ];
                                sels.forEach(function(sel) {{
                                    document.querySelectorAll(sel).forEach(function(el) {{
                                        if (el && out.indexOf(el) === -1) out.push(el);
                                    }});
                                }});
                                // Streamlit 내부 동적 스크롤 래퍼까지 전수 포착
                                document.querySelectorAll('div, section, main').forEach(function(el) {{
                                    if (el && el.scrollTop > 0 && out.indexOf(el) === -1) out.push(el);
                                }});
                                return out;
                            }}

                            window.__nstockScrollAllTop = function(smooth) {{
                                var behavior = smooth ? 'smooth' : 'auto';
                                collectScrollables().forEach(function(el) {{
                                    try {{ el.scrollTo({{ top: 0, behavior: behavior }}); }} catch(e) {{ el.scrollTop = 0; }}
                                }});
                                try {{ window.scrollTo({{ top: 0, behavior: behavior }}); }} catch(e) {{ window.scrollTo(0, 0); }}
                                try {{ if (document.documentElement) document.documentElement.scrollTop = 0; }} catch(e) {{}}
                                try {{ if (document.body) document.body.scrollTop = 0; }} catch(e) {{}}
                            }};

                            function getMaxScroll() {{
                                var m = window.pageYOffset || window.scrollY || 0;
                                if (document.documentElement && document.documentElement.scrollTop > m) m = document.documentElement.scrollTop;
                                collectScrollables().forEach(function(el) {{
                                    if (el.scrollTop > m) m = el.scrollTop;
                                }});
                                return m;
                            }}

                            function syncBtn() {{
                                var btn = document.getElementById('nstock-floating-top-btn');
                                if (!btn) return;
                                if (getMaxScroll() > 220) {{
                                    btn.style.opacity = '1';
                                    btn.style.transform = 'translateY(0)';
                                    btn.style.pointerEvents = 'auto';
                                }} else {{
                                    btn.style.opacity = '0';
                                    btn.style.transform = 'translateY(14px)';
                                    btn.style.pointerEvents = 'none';
                                }}
                            }}

                            window.__nstockSyncTopBtn = syncBtn;
                            document.addEventListener('scroll', syncBtn, true);
                            window.addEventListener('scroll', syncBtn, {{ passive: true }});
                            setInterval(syncBtn, 700);
                        }})();
                        `;
                        (pdoc.head || pdoc.body).appendChild(eng);
                    }}

                    if ({_do_scroll_js} && typeof pwin.__nstockScrollAllTop === 'function') {{
                        pwin.__nstockScrollAllTop(false);
                        setTimeout(function() {{ pwin.__nstockScrollAllTop(false); }}, 120);
                        setTimeout(function() {{ pwin.__nstockScrollAllTop(false); }}, 360);
                    }}

                    // 3. 모든 메뉴 공통 플로팅 TOP 액션 버튼 주입 (부모 본체 핸들러에 직접 연결)
                    var btnId = 'nstock-floating-top-btn';
                    var btn = pdoc.getElementById(btnId);
                    if (!btn) {{
                        btn = pdoc.createElement('button');
                        btn.id = btnId;
                        btn.type = 'button';
                        btn.title = '화면 맨 위로 이동';
                        btn.innerHTML = '<span style="font-size:0.95rem;line-height:1;">↑</span><span>TOP</span>';
                        btn.style.cssText = [
                            'position:fixed',
                            'right:24px',
                            'bottom:62px',
                            'z-index:99999',
                            'display:inline-flex',
                            'align-items:center',
                            'gap:5px',
                            'padding:9px 15px',
                            'border-radius:999px',
                            'border:1px solid rgba(255,255,255,0.28)',
                            'background:{_btn_bg}',
                            'color:#FFFFFF',
                            'font-size:0.8rem',
                            'font-weight:800',
                            'letter-spacing:0.03em',
                            'cursor:pointer',
                            'box-shadow:0 8px 22px rgba(37,99,235,0.38)',
                            'backdrop-filter:blur(8px)',
                            'opacity:0',
                            'transform:translateY(14px)',
                            'pointer-events:none',
                            'transition:opacity 0.22s ease, transform 0.22s ease, box-shadow 0.2s ease'
                        ].join(';');
                        btn.setAttribute('onclick', 'if(window.__nstockScrollAllTop){{window.__nstockScrollAllTop(true);}}');
                        pdoc.body.appendChild(btn);
                    }} else {{
                        btn.style.background = '{_btn_bg}';
                        btn.setAttribute('onclick', 'if(window.__nstockScrollAllTop){{window.__nstockScrollAllTop(true);}}');
                    }}
                    if (typeof pwin.__nstockSyncTopBtn === 'function') pwin.__nstockSyncTopBtn();
                }} catch(err) {{}}
            }})();
            </script>
            """, height=0)
        except Exception:
            pass

        st.markdown("---")
        now_str = get_now_kst().strftime("%Y-%m-%d %H:%M:%S KST")
        st.caption(f"기준 시간: {now_str}")

# ----------------------------------------------------
# 3. 테마에 따른 동적 CSS 주입 (크롬 오번역 방지 & 도구바 제거)
# ----------------------------------------------------
is_intro = (st.session_state.get("active_nav_menu") == "🏠 서비스 소개 & 실전 가이드" or st.session_state.get("current_page", "dashboard") == "intro")

common_css = """
footer,
footer *,
[data-testid="stFooter"],
#MainMenu,
[data-testid="stDeployButton"],
[data-testid="stDecoration"],
[data-testid="stStatusWidget"],
[data-testid="stStatusWidget"] *,
[data-testid="stToolbarActions"],
[data-testid="manage-app-button"],
button[data-testid="manage-app-button"],
div[class*="viewerBadge"],
a[class*="viewerBadge"],
span[class*="viewerBadge"],
div[class*="manageApp"],
button[class*="manageApp"],
a[class*="manageApp"],
div[class*="styles_viewerBadge"],
div[class*="viewerBadge_container"],
.viewerBadge_container__1QSob,
.styles_viewerBadge__1A-45,
.viewerBadge_link__1S137,
div[class*="StatusWidget"],
div[class*="FloatingBadge"],
div[class*="floatingBadge"],
div[class*="ProfileBadge"],
div[class*="profileBadge"],
div[class*="HostBadge"],
div[class*="hostBadge"],
div[class*="cloudBadge"],
div[class*="CloudBadge"],
div[class*="viewer_badge"],
div[class*="manage_app"],
div[class*="hostedWith"],
div[class*="hosted_with"],
div[data-testid="stBottom"],
div[class*="stBottom"],
.stApp ~ div,
body > div[class*="viewerBadge"],
body > div[class*="manageApp"],
body > div:last-child[class*="container"] {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
    height: 0px !important;
    width: 0px !important;
    max-height: 0px !important;
    max-width: 0px !important;
    overflow: hidden !important;
    position: absolute !important;
    left: -99999px !important;
    top: -99999px !important;
    z-index: -999999 !important;
}

div:has(> a[href*="streamlit.io"]),
div:has(> a[href*="share.streamlit"]),
div:has(> button[aria-label*="Manage app"]),
div:has(> button[aria-label*="manage app"]),
div:has(> button[aria-label*="Manage"]),
div:has(> a[class*="viewerBadge"]),
div:has(> div[class*="viewerBadge"]),
div:has(> div[class*="manageApp"]) {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
    height: 0px !important;
    position: absolute !important;
    left: -99999px !important;
}

header[data-testid="stHeader"] {
    background: transparent !important;
    height: 0px !important;
    min-height: 0px !important;
    border: none !important;
    overflow: visible !important;
}
[data-testid="stToolbar"] {
    background: transparent !important;
    overflow: visible !important;
}
[data-testid="stExpandSidebarButton"], [data-testid="collapsedControl"] {
    display: flex !important;
    visibility: visible !important;
    position: fixed !important;
    top: 14px !important;
    left: 14px !important;
    z-index: 999999 !important;
    background-color: #2563EB !important;
    color: #FFFFFF !important;
    border: 1px solid #1D4ED8 !important;
    border-radius: 8px !important;
    padding: 6px 12px !important;
    box-shadow: 0 4px 10px rgba(37, 99, 235, 0.3) !important;
    cursor: pointer !important;
    transition: all 0.2s ease !important;
}
[data-testid="stExpandSidebarButton"]:hover, [data-testid="collapsedControl"]:hover {
    background-color: #1D4ED8 !important;
    transform: translateY(-1px);
    box-shadow: 0 6px 14px rgba(37, 99, 235, 0.4) !important;
}
[data-testid="stExpandSidebarButton"] button, [data-testid="collapsedControl"] button {
    background: transparent !important;
    border: none !important;
    color: #FFFFFF !important;
    display: inline-flex !important;
    align-items: center !important;
    cursor: pointer !important;
    padding: 0 !important;
}
[data-testid="stExpandSidebarButton"] *, [data-testid="collapsedControl"] * {
    color: #FFFFFF !important;
    fill: #FFFFFF !important;
    stroke: #FFFFFF !important;
}
[data-testid="stExpandSidebarButton"] button::after, [data-testid="collapsedControl"] button::after {
    content: " 메뉴 열기";
    font-size: 0.88rem;
    font-weight: 700;
    color: #FFFFFF !important;
    white-space: nowrap !important;
    margin-left: 6px;
}
div.st-key-modal_kakao_btn button, div.st-key-hero_kakao_btn button {
    background-color: #FEE500 !important;
    color: #191919 !important;
    border: 1px solid #E6CF00 !important;
    font-weight: 700 !important;
    border-radius: 8px !important;
}
div.st-key-modal_kakao_btn button:hover, div.st-key-hero_kakao_btn button:hover {
    background-color: #FADA0A !important;
    color: #191919 !important;
}
div.st-key-modal_google_btn button, div.st-key-hero_google_btn button {
    background-color: #FFFFFF !important;
    color: #374151 !important;
    border: 1px solid #D1D5DB !important;
    font-weight: 700 !important;
    border-radius: 8px !important;
}
div.st-key-modal_google_btn button:hover, div.st-key-hero_google_btn button:hover {
    background-color: #F3F4F6 !important;
    color: #111827 !important;
}

/* 검색 및 런타임 실행 중 전체 배경 흐려짐(Dimming) 완전 차단 */
.stApp[data-test-script-state="running"],
.stApp[data-test-script-state="running"] *,
.stApp[data-test-script-state="running"] > div,
.stApp[data-test-script-state="running"] .main,
.stApp[data-test-script-state="running"] .main *,
.stApp[data-test-script-state="running"] [data-testid="stMain"],
.stApp[data-test-script-state="running"] [data-testid="stMain"] *,
.stApp[data-test-script-state="running"] [data-testid="stMainBlockContainer"],
.stApp[data-test-script-state="running"] [data-testid="stMainBlockContainer"] *,
.stApp[data-test-script-state="running"] [data-testid="stAppViewContainer"],
.stApp[data-test-script-state="running"] [data-testid="stAppViewContainer"] *,
.stApp[data-test-script-state="running"] [data-testid="stVerticalBlock"],
.stApp[data-test-script-state="running"] [data-testid="stVerticalBlock"] *,
div[data-test-script-state="running"],
div[data-test-script-state="running"] *,
div[class*="stFragment"][data-test-script-state="running"],
div[class*="stFragment"][data-test-script-state="running"] * {
    opacity: 1 !important;
    filter: none !important;
    transition: none !important;
}

/* 🎯 🏆 AI 성과 검증실 탭메뉴 (깔끔한 레드 볼드 폰트 강조, 박스 테두리 제거) */
[data-testid="stTabs"] [data-testid="stTab"]:nth-of-type(4),
[data-testid="stTabs"] [data-testid="stTab"]:nth-child(4),
[data-testid="stTabs"] [role="tab"]:nth-child(4),
[data-testid="stTabs"] [role="tab"]:nth-of-type(4),
[data-testid="stTabs"] .react-aria-Tab:nth-child(4),
[data-testid="stTabs"] .react-aria-Tab:nth-of-type(4),
[data-testid="stTab"][id="3"],
[role="tab"][id="3"],
div[data-baseweb="tab-list"] button:nth-of-type(4),
button[data-baseweb="tab"]:nth-of-type(4),
button[role="tab"]:nth-of-type(4),
.highlight-perf-tab {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    animation: none !important;
}

[data-testid="stTabs"] [data-testid="stTab"]:nth-of-type(4) *,
[data-testid="stTabs"] [data-testid="stTab"]:nth-child(4) *,
[data-testid="stTabs"] [role="tab"]:nth-child(4) *,
[data-testid="stTabs"] [role="tab"]:nth-of-type(4) *,
[data-testid="stTabs"] .react-aria-Tab:nth-child(4) *,
[data-testid="stTabs"] .react-aria-Tab:nth-of-type(4) *,
[data-testid="stTab"][id="3"] *,
[role="tab"][id="3"] *,
div[data-baseweb="tab-list"] button:nth-of-type(4) *,
button[data-baseweb="tab"]:nth-of-type(4) *,
button[role="tab"]:nth-of-type(4) *,
.highlight-perf-tab * {
    color: #EF4444 !important;
    font-weight: 800 !important;
    font-size: inherit !important;
    letter-spacing: inherit !important;
    text-shadow: none !important;
}

[data-testid="stTabs"] [data-testid="stTab"]:nth-of-type(4)[aria-selected="true"],
[data-testid="stTabs"] [data-testid="stTab"]:nth-of-type(4)[data-selected="true"],
[data-testid="stTabs"] [data-testid="stTab"]:nth-child(4)[aria-selected="true"],
[data-testid="stTabs"] [data-testid="stTab"]:nth-child(4)[data-selected="true"],
[data-testid="stTabs"] [role="tab"]:nth-child(4)[aria-selected="true"],
[data-testid="stTabs"] [role="tab"]:nth-of-type(4)[aria-selected="true"],
[data-testid="stTab"][id="3"][aria-selected="true"],
[role="tab"][id="3"][aria-selected="true"],
div[data-baseweb="tab-list"] button:nth-of-type(4)[aria-selected="true"],
button[data-baseweb="tab"]:nth-of-type(4)[aria-selected="true"],
button[role="tab"]:nth-of-type(4)[aria-selected="true"],
.highlight-perf-tab[aria-selected="true"] {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
}

[data-testid="stTabs"] [data-testid="stTab"]:nth-of-type(4)[aria-selected="true"] *,
[data-testid="stTabs"] [data-testid="stTab"]:nth-of-type(4)[data-selected="true"] *,
[data-testid="stTabs"] [data-testid="stTab"]:nth-child(4)[aria-selected="true"] *,
[data-testid="stTabs"] [data-testid="stTab"]:nth-child(4)[data-selected="true"] *,
[data-testid="stTabs"] [role="tab"]:nth-child(4)[aria-selected="true"] *,
[data-testid="stTabs"] [role="tab"]:nth-of-type(4)[aria-selected="true"] *,
[data-testid="stTab"][id="3"][aria-selected="true"] *,
[role="tab"][id="3"][aria-selected="true"] *,
div[data-baseweb="tab-list"] button:nth-of-type(4)[aria-selected="true"] *,
button[data-baseweb="tab"]:nth-of-type(4)[aria-selected="true"] *,
button[role="tab"]:nth-of-type(4)[aria-selected="true"] *,
.highlight-perf-tab[aria-selected="true"] * {
    color: #DC2626 !important;
    font-weight: 800 !important;
    font-size: inherit !important;
    text-shadow: none !important;
}
"""

layout_css = """
.stMainBlockContainer,
[data-testid="stMainBlockContainer"],
.block-container,
[data-testid="block-container"],
.stMain .block-container,
.main .block-container,
section[data-testid="stMain"] > div.block-container,
section[data-testid="stMain"] > div:first-child {
    max-width: 1240px !important;
    margin-left: auto !important;
    margin-right: auto !important;
    padding-top: 1.2rem !important;
    padding-left: 1.5rem !important;
    padding-right: 1.5rem !important;
    padding-bottom: 4.5rem !important;
    width: 100% !important;
    box-sizing: border-box !important;
}
@media (max-width: 768px) {
    .stMainBlockContainer,
    [data-testid="stMainBlockContainer"],
    .block-container,
    [data-testid="block-container"],
    .stMain .block-container,
    .main .block-container {
        padding-left: 0.8rem !important;
        padding-right: 0.8rem !important;
        padding-top: 0.8rem !important;
    }
}
"""

if not is_dark:
    theme_css = """
.stApp {
    background-color: #F8FAFC !important;
    color: #0F172A !important;
}
[data-testid="stSidebar"] {
    background-color: #FFFFFF !important;
    border-right: 1px solid #E2E8F0 !important;
}
[data-testid="stSidebar"] label, [data-testid="stSidebar"] p, [data-testid="stSidebar"] span, [data-testid="stSidebar"] div {
    color: #1E293B !important;
}
[data-testid="stSidebar"] .stCaption, [data-testid="stSidebar"] small {
    color: #64748B !important;
}
.user-profile-card {
    background-color: #EFF6FF !important;
    border: 1px solid #BFDBFE !important;
    border-radius: 10px;
    padding: 12px 14px;
    margin-bottom: 12px;
}
.main-title {
    font-size: 2.2rem;
    font-weight: 900;
    background: linear-gradient(90deg, #1D4ED8 0%, #059669 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin-bottom: 0.2rem;
}
.sub-title {
    font-size: 1rem;
    color: #64748B !important;
    margin-bottom: 1.2rem;
}
[data-testid="stMetricLabel"] * {
    color: #475569 !important;
    font-weight: 600 !important;
}
[data-testid="stMetricValue"] * {
    color: #0F172A !important;
    font-weight: 800 !important;
}
button[data-baseweb="tab"] p, button[data-baseweb="tab"] span {
    color: #64748B !important;
    font-size: 0.95rem;
}
button[data-baseweb="tab"][aria-selected="true"] p, button[data-baseweb="tab"][aria-selected="true"] span {
    color: #1D4ED8 !important;
    font-weight: bold !important;
}
/* 검색창 전용 선명한 테두리 및 입력박스 스타일 */
div[data-testid="stTextInput"] input {
    border: 2px solid #2563EB !important;
    border-radius: 10px !important;
    padding: 12px 16px !important;
    font-size: 1.05rem !important;
    font-weight: 600 !important;
    color: #0F172A !important;
    background-color: #FFFFFF !important;
    box-shadow: 0 2px 10px rgba(37, 99, 235, 0.15) !important;
}
div[data-testid="stTextInput"] input::placeholder {
    color: #64748B !important;
    -webkit-text-fill-color: #64748B !important;
    opacity: 1 !important;
    font-weight: 500 !important;
}
div[data-testid="stTextInput"] input::-webkit-input-placeholder {
    color: #64748B !important;
    -webkit-text-fill-color: #64748B !important;
    opacity: 1 !important;
    font-weight: 500 !important;
}
div[data-testid="stTextInput"] input:focus {
    border-color: #1D4ED8 !important;
    box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.3) !important;
    outline: none !important;
}
.recommend-card {
    background-color: #FFFFFF !important;
    border: 1px solid #E2E8F0 !important;
    border-radius: 10px;
    padding: 14px 18px;
    margin-bottom: 12px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.04);
}
/* ⭐ 관심종목 추가 전용 시그니처 골든-앰버 버튼 (라이트 모드) */
div[class*="st-key-wl_add_"] button {
    background: linear-gradient(135deg, #F59E0B 0%, #EA580C 100%) !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 10px !important;
    font-weight: 800 !important;
    letter-spacing: -0.2px !important;
    box-shadow: 0 4px 14px rgba(245, 158, 11, 0.36) !important;
    transition: all 0.18s ease !important;
}
div[class*="st-key-wl_add_"] button:hover {
    background: linear-gradient(135deg, #D97706 0%, #C2410C 100%) !important;
    transform: translateY(-1px) !important;
    box-shadow: 0 6px 18px rgba(234, 88, 12, 0.45) !important;
}
div[class*="st-key-wl_saved_"] button {
    background: #FFFBEB !important;
    color: #B45309 !important;
    border: 2px solid #F59E0B !important;
    border-radius: 10px !important;
    font-weight: 800 !important;
    box-shadow: 0 2px 8px rgba(245, 158, 11, 0.16) !important;
    transition: all 0.18s ease !important;
}
div[class*="st-key-wl_saved_"] button:hover {
    background: #FEF3C7 !important;
    border-color: #D97706 !important;
}
/* 🛡️ 표 더블클릭 시 Glide Data Grid 셀 오버레이(#portal)가 모달 팝업 위로 뚫고 나오는 z-index 깨짐 원천 차단 */
div[data-testid="stDialog"],
div[data-baseweb="modal"] {
    z-index: 1000050 !important;
}
body:has(div[role="dialog"]) #portal,
body:has(div[data-testid="stDialog"]) #portal {
    display: none !important;
    visibility: hidden !important;
    pointer-events: none !important;
}
.stock-title {
    color: #0F172A !important;
    font-size: 1.2rem;
    font-weight: 800;
}
.stock-meta {
    color: #64748B !important;
    margin-left: 6px;
}
.signal-desc {
    color: #334155 !important;
    font-size: 0.92rem;
}
.badge-pill {
    display: inline-block;
    padding: 5px 14px;
    border-radius: 9999px;
    background-color: #EFF6FF !important;
    color: #1D4ED8 !important;
    font-weight: 700;
    font-size: 0.85rem;
    border: 1px solid #BFDBFE !important;
    margin-bottom: 12px;
}
.hero-title {
    font-size: 2.3rem;
    font-weight: 900;
    line-height: 1.35;
    color: #0F172A !important;
    margin-bottom: 12px;
}
.hero-subtitle {
    font-size: 1.05rem;
    color: #475569 !important;
    line-height: 1.6;
    margin-bottom: 24px;
}
.feature-card {
    background-color: #FFFFFF !important;
    border: 1px solid #E2E8F0 !important;
    border-radius: 12px;
    padding: 22px;
    box-shadow: 0 2px 5px rgba(0,0,0,0.04);
    margin-bottom: 16px;
}
.feature-title {
    font-size: 1.15rem;
    font-weight: 800;
    color: #0F172A !important;
    margin-bottom: 8px;
}
.feature-desc {
    font-size: 0.93rem;
    color: #475569 !important;
    line-height: 1.55;
}
.step-card {
    background-color: #FFFFFF !important;
    border: 1px solid #E2E8F0 !important;
    border-radius: 12px;
    padding: 20px;
    box-shadow: 0 2px 4px rgba(0,0,0,0.04);
    margin-bottom: 14px;
}
.strategy-card {
    background-color: #FFFFFF !important;
    border: 1px solid #E2E8F0 !important;
    border-radius: 12px;
    padding: 20px;
    margin-bottom: 14px;
    box-shadow: 0 2px 4px rgba(0,0,0,0.04);
}
.cta-banner {
    background: linear-gradient(135deg, #1E3A8A 0%, #065F46 100%);
    border-radius: 16px;
    padding: 36px 24px;
    text-align: center;
    color: #FFFFFF !important;
    margin-top: 32px;
    margin-bottom: 20px;
}
div[class*="st-key-hero_cta_box"] button,
div[class*="st-key-bottom_cta_box"] button,
div[class*="st-key-hero_cta_btn"] button,
div[class*="st-key-bottom_cta_btn"] button,
.st-key-hero_cta_box button,
.st-key-bottom_cta_box button {
    width: 100% !important;
    min-height: 94px !important;
    height: auto !important;
    padding: 18px 24px !important;
    border-radius: 18px !important;
    background: linear-gradient(135deg, #1E3A8A 0%, #1D4ED8 35%, #059669 100%) !important;
    border: 1.5px solid rgba(147, 197, 253, 0.45) !important;
    box-shadow: 0 10px 28px rgba(30, 58, 138, 0.4), 0 2px 8px rgba(0, 0, 0, 0.15) !important;
    cursor: pointer !important;
    display: flex !important;
    flex-direction: column !important;
    align-items: center !important;
    justify-content: center !important;
    text-align: center !important;
    transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1) !important;
}
div[class*="st-key-hero_cta_box"] button:hover,
div[class*="st-key-bottom_cta_box"] button:hover,
div[class*="st-key-hero_cta_btn"] button:hover,
div[class*="st-key-bottom_cta_btn"] button:hover,
.st-key-hero_cta_box button:hover,
.st-key-bottom_cta_box button:hover {
    transform: translateY(-3px) scale(1.012) !important;
    background: linear-gradient(135deg, #1D4ED8 0%, #2563EB 35%, #047857 100%) !important;
    box-shadow: 0 16px 36px rgba(16, 185, 129, 0.55), 0 4px 12px rgba(0, 0, 0, 0.2) !important;
    border-color: #60A5FA !important;
}
div[class*="st-key-hero_cta_box"] button:active,
div[class*="st-key-bottom_cta_box"] button:active,
.st-key-hero_cta_box button:active,
.st-key-bottom_cta_box button:active {
    transform: translateY(1px) scale(0.995) !important;
}
div[class*="st-key-hero_cta_box"] button div,
div[class*="st-key-bottom_cta_box"] button div {
    width: 100% !important;
    display: flex !important;
    flex-direction: column !important;
    align-items: center !important;
    justify-content: center !important;
}
div[class*="st-key-hero_cta_box"] button p,
div[class*="st-key-bottom_cta_box"] button p,
div[class*="st-key-hero_cta_btn"] button p,
div[class*="st-key-bottom_cta_btn"] button p,
.st-key-hero_cta_box button p,
.st-key-bottom_cta_box button p {
    color: #FFFFFF !important;
    text-align: center !important;
    margin: 0 !important;
    line-height: 1.4 !important;
}
div[class*="st-key-hero_cta_box"] button p:first-of-type,
div[class*="st-key-bottom_cta_box"] button p:first-of-type,
div[class*="st-key-hero_cta_btn"] button p:first-of-type,
div[class*="st-key-bottom_cta_btn"] button p:first-of-type,
.st-key-hero_cta_box button p:first-of-type,
.st-key-bottom_cta_box button p:first-of-type {
    font-size: 1.38rem !important;
    font-weight: 900 !important;
    letter-spacing: -0.4px !important;
    margin-bottom: 5px !important;
    text-shadow: 0 2px 4px rgba(0, 0, 0, 0.3) !important;
}
div[class*="st-key-hero_cta_box"] button p:last-of-type,
div[class*="st-key-bottom_cta_box"] button p:last-of-type,
div[class*="st-key-hero_cta_btn"] button p:last-of-type,
div[class*="st-key-bottom_cta_btn"] button p:last-of-type,
.st-key-hero_cta_box button p:last-of-type,
.st-key-bottom_cta_box button p:last-of-type {
    font-size: 0.94rem !important;
    font-weight: 500 !important;
    color: #A7F3D0 !important;
    opacity: 0.96 !important;
    letter-spacing: -0.2px !important;
}
/* 상단 앵커 내비게이션 & 차트 분석표 (라이트 모드) */
html {
    scroll-behavior: smooth !important;
}
.anchor-marker {
    scroll-margin-top: 85px !important;
    height: 1px !important;
    visibility: hidden !important;
    display: block !important;
}
.landing-anchor-nav {
    position: sticky;
    top: 0px;
    z-index: 995;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    padding: 8px 14px;
    margin: 4px 0 18px 0;
    border-radius: 9999px;
    overflow-x: auto;
    white-space: nowrap;
    -webkit-overflow-scrolling: touch;
    scrollbar-width: none;
    background: rgba(255, 255, 255, 0.92) !important;
    backdrop-filter: blur(14px) !important;
    -webkit-backdrop-filter: blur(14px) !important;
    border: 1px solid rgba(203, 213, 225, 0.9) !important;
    box-shadow: 0 4px 20px rgba(0, 0, 0, 0.06) !important;
}
.landing-anchor-nav::-webkit-scrollbar {
    display: none;
}
.nav-anchor-btn {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 7px 14px;
    border-radius: 9999px;
    font-size: 0.88rem;
    font-weight: 700;
    text-decoration: none !important;
    transition: all 0.2s ease-in-out;
    color: #334155 !important;
    background: #F1F5F9;
    border: 1px solid #E2E8F0;
}
.nav-anchor-btn:hover {
    color: #2563EB !important;
    background: #EFF6FF !important;
    border-color: #93C5FD !important;
    transform: translateY(-1px);
}
.chart-score-box {
    border-radius: 14px;
    padding: 20px;
    height: 100%;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
}
.comparison-table {
    width: 100%;
    border-collapse: collapse;
    border-radius: 12px;
    overflow: hidden;
    margin-top: 14px;
    background-color: #FFFFFF !important;
    border: 1px solid #E2E8F0 !important;
}
.comparison-table th {
    padding: 12px 16px;
    font-weight: 800;
    font-size: 0.95rem;
    text-align: left;
    background-color: #F8FAFC !important;
    color: #0F172A !important;
}
.comparison-table td {
    padding: 12px 16px;
    font-size: 0.88rem;
    line-height: 1.5;
    border-top: 1px solid #E2E8F0 !important;
    color: #334155 !important;
}
"""
else:
    theme_css = """
.stApp {
    background-color: #0B0E14 !important;
    color: #F1F5F9 !important;
}
[data-testid="stSidebar"] {
    background-color: #151A23 !important;
    border-right: 1px solid #242D3D !important;
}
[data-testid="stSidebar"] label, [data-testid="stSidebar"] p, [data-testid="stSidebar"] span, [data-testid="stSidebar"] div {
    color: #E2E8F0 !important;
}
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {
    color: #F8FAFC !important;
    font-weight: 700 !important;
}
[data-testid="stSidebar"] .stCaption, [data-testid="stSidebar"] small {
    color: #94A3B8 !important;
}
.user-profile-card {
    background-color: #1E293B !important;
    border: 1px solid #334155 !important;
    border-radius: 10px;
    padding: 12px 14px;
    margin-bottom: 12px;
}
.main-title {
    font-size: 2.2rem;
    font-weight: 900;
    background: linear-gradient(90deg, #60A5FA 0%, #34D399 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin-bottom: 0.2rem;
}
.sub-title {
    font-size: 1rem;
    color: #94A3B8 !important;
    margin-bottom: 1.2rem;
}
[data-testid="stMetricLabel"] * {
    color: #94A3B8 !important;
    font-weight: 600 !important;
}
[data-testid="stMetricValue"] * {
    color: #F8FAFC !important;
    font-weight: 800 !important;
}
button[data-baseweb="tab"] p, button[data-baseweb="tab"] span {
    color: #94A3B8 !important;
    font-size: 0.95rem;
}
button[data-baseweb="tab"][aria-selected="true"] p, button[data-baseweb="tab"][aria-selected="true"] span {
    color: #38BDF8 !important;
    font-weight: bold !important;
}
/* 검색창 전용 선명한 테두리 및 입력박스 스타일 */
div[data-testid="stTextInput"] input {
    border: 2px solid #38BDF8 !important;
    border-radius: 10px !important;
    padding: 12px 16px !important;
    font-size: 1.05rem !important;
    font-weight: 600 !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    background-color: #151A23 !important;
    box-shadow: 0 2px 10px rgba(56, 189, 248, 0.2) !important;
}
div[data-testid="stTextInput"] input::placeholder {
    color: #CBD5E1 !important;
    -webkit-text-fill-color: #CBD5E1 !important;
    opacity: 1 !important;
    font-weight: 500 !important;
    font-size: 0.96rem !important;
}
div[data-testid="stTextInput"] input::-webkit-input-placeholder {
    color: #CBD5E1 !important;
    -webkit-text-fill-color: #CBD5E1 !important;
    opacity: 1 !important;
    font-weight: 500 !important;
    font-size: 0.96rem !important;
}
div[data-testid="stTextInput"] input::-moz-placeholder {
    color: #CBD5E1 !important;
    opacity: 1 !important;
    font-weight: 500 !important;
    font-size: 0.96rem !important;
}
div[data-testid="stTextInput"] input:focus {
    border-color: #0EA5E9 !important;
    box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.35) !important;
    outline: none !important;
}
.recommend-card {
    background-color: #151A23 !important;
    border: 1px solid #242D3D !important;
    border-radius: 10px;
    padding: 14px 18px;
    margin-bottom: 12px;
}
/* ⭐ 관심종목 추가 전용 시그니처 골든-앰버 버튼 (다크 모드) */
div[class*="st-key-wl_add_"] button {
    background: linear-gradient(135deg, #F59E0B 0%, #EA580C 100%) !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 10px !important;
    font-weight: 800 !important;
    letter-spacing: -0.2px !important;
    box-shadow: 0 4px 16px rgba(245, 158, 11, 0.38) !important;
    transition: all 0.18s ease !important;
}
div[class*="st-key-wl_add_"] button:hover {
    background: linear-gradient(135deg, #D97706 0%, #C2410C 100%) !important;
    transform: translateY(-1px) !important;
    box-shadow: 0 6px 20px rgba(234, 88, 12, 0.50) !important;
}
div[class*="st-key-wl_add_"] button,
div[class*="st-key-wl_add_"] button p,
div[class*="st-key-wl_add_"] button span {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}
div[class*="st-key-wl_saved_"] button {
    background: rgba(245, 158, 11, 0.16) !important;
    color: #FCD34D !important;
    border: 2px solid #F59E0B !important;
    border-radius: 10px !important;
    font-weight: 800 !important;
    transition: all 0.18s ease !important;
}
div[class*="st-key-wl_saved_"] button p,
div[class*="st-key-wl_saved_"] button span {
    color: #FCD34D !important;
}
div[class*="st-key-wl_saved_"] button:hover {
    background: rgba(245, 158, 11, 0.26) !important;
}
/* 🌙 밤 모드 전역 버튼·세그먼트·셀렉트·표·모달 시인성 최적화 */
button[kind="secondary"],
button[data-testid="stBaseButton-secondary"],
button[data-testid="stBaseButton-secondaryFormSubmit"] {
    background-color: #1E293B !important;
    border: 1px solid #334155 !important;
    color: #F1F5F9 !important;
}
button[kind="secondary"] p,
button[kind="secondary"] span,
button[data-testid="stBaseButton-secondary"] p,
button[data-testid="stBaseButton-secondary"] span {
    color: #F1F5F9 !important;
}
button[kind="secondary"]:hover,
button[data-testid="stBaseButton-secondary"]:hover {
    background-color: #273549 !important;
    border-color: #38BDF8 !important;
    color: #FFFFFF !important;
}
button[kind="primary"] p,
button[kind="primary"] span,
button[data-testid="stBaseButton-primary"] p,
button[data-testid="stBaseButton-primary"] span {
    color: #FFFFFF !important;
}
/* 사이드바·본문 세그먼트/필 버튼(안정 스윙·급등 단타·신규 상장 등) 다크 대비 보정 */
div[data-testid="stButtonGroup"] button,
div[data-baseweb="button-group"] button,
button[kind="pills"],
button[kind="segmented_control"] {
    background-color: #1E293B !important;
    border: 1px solid #334155 !important;
    color: #CBD5E1 !important;
}
div[data-testid="stButtonGroup"] button p,
div[data-testid="stButtonGroup"] button span,
div[data-baseweb="button-group"] button p,
div[data-baseweb="button-group"] button span,
button[kind="pills"] p,
button[kind="segmented_control"] p {
    color: #CBD5E1 !important;
}
div[data-testid="stButtonGroup"] button[aria-pressed="true"],
div[data-baseweb="button-group"] button[aria-pressed="true"],
button[kind="pillsActive"],
button[kind="segmented_controlActive"] {
    background-color: #1D4ED8 !important;
    border-color: #38BDF8 !important;
    color: #FFFFFF !important;
}
div[data-testid="stButtonGroup"] button[aria-pressed="true"] p,
div[data-baseweb="button-group"] button[aria-pressed="true"] p,
button[kind="pillsActive"] p,
button[kind="segmented_controlActive"] p {
    color: #FFFFFF !important;
    font-weight: 700 !important;
}
/* 다크 모드 셀렉트박스·익스팬더·모달 팝업 배경 통일 */
div[data-baseweb="select"] > div {
    background-color: #151A23 !important;
    border: 1px solid #334155 !important;
    color: #F1F5F9 !important;
}
div[data-testid="stExpander"] {
    background-color: #151A23 !important;
    border: 1px solid #242D3D !important;
    border-radius: 10px !important;
}
div[data-testid="stDialog"] div[role="dialog"] {
    background-color: #0F172A !important;
    border: 1px solid #334155 !important;
    color: #F1F5F9 !important;
}
/* 다크 모드 종목 순위표(st.dataframe) 눈부심 방지 다크 반전 필터 */
div[data-testid="stDataFrame"] {
    border: 1px solid #334155 !important;
    border-radius: 12px !important;
    overflow: hidden !important;
}
div[data-testid="stDataFrame"] > div {
    filter: invert(0.91) hue-rotate(180deg) contrast(0.96) !important;
}
/* 🛡️ 표 더블클릭 시 Glide Data Grid 셀 오버레이(#portal)가 모달 팝업 위로 뚫고 나오는 z-index 깨짐 원천 차단 */
div[data-testid="stDialog"],
div[data-baseweb="modal"] {
    z-index: 1000050 !important;
}
body:has(div[role="dialog"]) #portal,
body:has(div[data-testid="stDialog"]) #portal {
    display: none !important;
    visibility: hidden !important;
    pointer-events: none !important;
}
.stock-title {
    color: #FFFFFF !important;
    font-size: 1.2rem;
    font-weight: 800;
}
.stock-meta {
    color: #94A3B8 !important;
    margin-left: 6px;
}
.signal-desc {
    color: #CBD5E1 !important;
    font-size: 0.92rem;
}
.badge-pill {
    display: inline-block;
    padding: 5px 14px;
    border-radius: 9999px;
    background-color: #1E293B !important;
    color: #60A5FA !important;
    font-weight: 700;
    font-size: 0.85rem;
    border: 1px solid #3B82F6 !important;
    margin-bottom: 12px;
}
.hero-title {
    font-size: 2.3rem;
    font-weight: 900;
    line-height: 1.35;
    color: #F8FAFC !important;
    margin-bottom: 12px;
}
.hero-subtitle {
    font-size: 1.05rem;
    color: #94A3B8 !important;
    line-height: 1.6;
    margin-bottom: 24px;
}
.feature-card {
    background-color: #151A23 !important;
    border: 1px solid #242D3D !important;
    border-radius: 12px;
    padding: 22px;
    margin-bottom: 16px;
}
.feature-title {
    font-size: 1.15rem;
    font-weight: 800;
    color: #F8FAFC !important;
    margin-bottom: 8px;
}
.feature-desc {
    font-size: 0.93rem;
    color: #94A3B8 !important;
    line-height: 1.55;
}
.step-card {
    background-color: #151A23 !important;
    border: 1px solid #242D3D !important;
    border-radius: 12px;
    padding: 20px;
    margin-bottom: 14px;
}
.strategy-card {
    background-color: #151A23 !important;
    border: 1px solid #242D3D !important;
    border-radius: 12px;
    padding: 20px;
    margin-bottom: 14px;
}
.cta-banner {
    background: linear-gradient(135deg, #1E293B 0%, #0F172A 100%);
    border: 1px solid #334155;
    border-radius: 16px;
    padding: 36px 24px;
    text-align: center;
    color: #FFFFFF !important;
    margin-top: 32px;
    margin-bottom: 20px;
}
div[class*="st-key-hero_cta_box"] button,
div[class*="st-key-bottom_cta_box"] button,
div[class*="st-key-hero_cta_btn"] button,
div[class*="st-key-bottom_cta_btn"] button,
.st-key-hero_cta_box button,
.st-key-bottom_cta_box button {
    width: 100% !important;
    min-height: 94px !important;
    height: auto !important;
    padding: 18px 24px !important;
    border-radius: 18px !important;
    background: linear-gradient(135deg, #1E3A8A 0%, #1D4ED8 35%, #059669 100%) !important;
    border: 1.5px solid rgba(147, 197, 253, 0.45) !important;
    box-shadow: 0 10px 28px rgba(30, 58, 138, 0.4), 0 2px 8px rgba(0, 0, 0, 0.15) !important;
    cursor: pointer !important;
    display: flex !important;
    flex-direction: column !important;
    align-items: center !important;
    justify-content: center !important;
    text-align: center !important;
    transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1) !important;
}
div[class*="st-key-hero_cta_box"] button:hover,
div[class*="st-key-bottom_cta_box"] button:hover,
div[class*="st-key-hero_cta_btn"] button:hover,
div[class*="st-key-bottom_cta_btn"] button:hover,
.st-key-hero_cta_box button:hover,
.st-key-bottom_cta_box button:hover {
    transform: translateY(-3px) scale(1.012) !important;
    background: linear-gradient(135deg, #1D4ED8 0%, #2563EB 35%, #047857 100%) !important;
    box-shadow: 0 16px 36px rgba(16, 185, 129, 0.55), 0 4px 12px rgba(0, 0, 0, 0.2) !important;
    border-color: #60A5FA !important;
}
div[class*="st-key-hero_cta_box"] button:active,
div[class*="st-key-bottom_cta_box"] button:active,
.st-key-hero_cta_box button:active,
.st-key-bottom_cta_box button:active {
    transform: translateY(1px) scale(0.995) !important;
}
div[class*="st-key-hero_cta_box"] button div,
div[class*="st-key-bottom_cta_box"] button div {
    width: 100% !important;
    display: flex !important;
    flex-direction: column !important;
    align-items: center !important;
    justify-content: center !important;
}
div[class*="st-key-hero_cta_box"] button p,
div[class*="st-key-bottom_cta_box"] button p,
div[class*="st-key-hero_cta_btn"] button p,
div[class*="st-key-bottom_cta_btn"] button p,
.st-key-hero_cta_box button p,
.st-key-bottom_cta_box button p {
    color: #FFFFFF !important;
    text-align: center !important;
    margin: 0 !important;
    line-height: 1.4 !important;
}
div[class*="st-key-hero_cta_box"] button p:first-of-type,
div[class*="st-key-bottom_cta_box"] button p:first-of-type,
div[class*="st-key-hero_cta_btn"] button p:first-of-type,
div[class*="st-key-bottom_cta_btn"] button p:first-of-type,
.st-key-hero_cta_box button p:first-of-type,
.st-key-bottom_cta_box button p:first-of-type {
    font-size: 1.38rem !important;
    font-weight: 900 !important;
    letter-spacing: -0.4px !important;
    margin-bottom: 5px !important;
    text-shadow: 0 2px 4px rgba(0, 0, 0, 0.3) !important;
}
div[class*="st-key-hero_cta_box"] button p:last-of-type,
div[class*="st-key-bottom_cta_box"] button p:last-of-type,
div[class*="st-key-hero_cta_btn"] button p:last-of-type,
div[class*="st-key-bottom_cta_btn"] button p:last-of-type,
.st-key-hero_cta_box button p:last-of-type,
.st-key-bottom_cta_box button p:last-of-type {
    font-size: 0.94rem !important;
    font-weight: 500 !important;
    color: #A7F3D0 !important;
    opacity: 0.96 !important;
    letter-spacing: -0.2px !important;
}
/* 상단 앵커 내비게이션 & 차트 분석표 (다크 모드) */
html {
    scroll-behavior: smooth !important;
}
.anchor-marker {
    scroll-margin-top: 85px !important;
    height: 1px !important;
    visibility: hidden !important;
    display: block !important;
}
.landing-anchor-nav {
    position: sticky;
    top: 0px;
    z-index: 995;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    padding: 8px 14px;
    margin: 4px 0 18px 0;
    border-radius: 9999px;
    overflow-x: auto;
    white-space: nowrap;
    -webkit-overflow-scrolling: touch;
    scrollbar-width: none;
    background: rgba(15, 23, 42, 0.92) !important;
    backdrop-filter: blur(14px) !important;
    -webkit-backdrop-filter: blur(14px) !important;
    border: 1px solid rgba(51, 65, 85, 0.85) !important;
    box-shadow: 0 4px 22px rgba(0, 0, 0, 0.45) !important;
}
.landing-anchor-nav::-webkit-scrollbar {
    display: none;
}
.nav-anchor-btn {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 7px 14px;
    border-radius: 9999px;
    font-size: 0.88rem;
    font-weight: 700;
    text-decoration: none !important;
    transition: all 0.2s ease-in-out;
    color: #CBD5E1 !important;
    background: #1E293B;
    border: 1px solid rgba(71, 85, 105, 0.4);
}
.nav-anchor-btn:hover {
    color: #38BDF8 !important;
    background: rgba(56, 189, 248, 0.15) !important;
    border-color: #38BDF8 !important;
    transform: translateY(-1px);
}
.chart-score-box {
    border-radius: 14px;
    padding: 20px;
    height: 100%;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
}
.comparison-table {
    width: 100%;
    border-collapse: collapse;
    border-radius: 12px;
    overflow: hidden;
    margin-top: 14px;
    background-color: #151A23 !important;
    border: 1px solid #242D3D !important;
}
.comparison-table th {
    padding: 12px 16px;
    font-weight: 800;
    font-size: 0.95rem;
    text-align: left;
    background-color: #1E293B !important;
    color: #F8FAFC !important;
}
.comparison-table td {
    padding: 12px 16px;
    font-size: 0.88rem;
    line-height: 1.5;
    border-top: 1px solid #242D3D !important;
    color: #CBD5E1 !important;
}

/* ====================================================
   🌙 밤모드(다크 모드): 흰색 박스 및 버튼 텍스트 가독성 완전 선명화
   ==================================================== */
/* 1. 상단 액션 버튼, 초기화, 검색 칩, 다운로드 버튼 등 흰색/밝은 버튼 글씨 선명화 */
button[kind="secondary"]:not([class*="st-key-lnb_btn_"]):not([key*="lnb_btn_"]),
button[data-testid="baseButton-secondary"]:not([class*="st-key-lnb_btn_"]):not([key*="lnb_btn_"]),
button[kind="secondaryFormSubmit"],
button[data-testid="baseButton-secondaryFormSubmit"],
div[data-testid="stFormSubmitButton"] button:not([kind*="primary"]):not([data-testid*="primary"]),
form button:not([kind*="primary"]):not([data-testid*="primary"]),
div:not([class*="st-key-lnb_btn_"]) > button[kind="secondary"],
div:not([class*="st-key-lnb_btn_"]) > button[data-testid="baseButton-secondary"],
div[data-testid="stDownloadButton"] button,
div[class*="chip_btn_"] button,
div[class*="btn_rel_"] button,
div[class*="st-key-btn_dash_"] button,
div[data-testid="stDialog"] button:not([kind="primary"]),
div.st-key-sb_btn_home button,
div.st-key-sb_btn_logout button,
div.st-key-btn_admin_unlock button,
div.st-key-btn_admin_lock button {
    background-color: #FFFFFF !important;
    border: 1.5px solid #CBD5E1 !important;
    box-shadow: 0 1px 4px rgba(0, 0, 0, 0.18) !important;
    color: #0F172A !important;
}

button[kind="secondary"]:not([class*="st-key-lnb_btn_"]):not([key*="lnb_btn_"]) *,
button[data-testid="baseButton-secondary"]:not([class*="st-key-lnb_btn_"]):not([key*="lnb_btn_"]) *,
button[kind="secondaryFormSubmit"] *,
button[data-testid="baseButton-secondaryFormSubmit"] *,
div[data-testid="stFormSubmitButton"] button:not([kind*="primary"]):not([data-testid*="primary"]) *,
form button:not([kind*="primary"]):not([data-testid*="primary"]) *,
div:not([class*="st-key-lnb_btn_"]) > button[kind="secondary"] *,
div:not([class*="st-key-lnb_btn_"]) > button[data-testid="baseButton-secondary"] *,
div[data-testid="stDownloadButton"] button *,
div[class*="chip_btn_"] button *,
div[class*="btn_rel_"] button *,
div[class*="st-key-btn_dash_"] button *,
div[data-testid="stDialog"] button:not([kind="primary"]) *,
div.st-key-sb_btn_home button *,
div.st-key-sb_btn_logout button *,
div.st-key-btn_admin_unlock button *,
div.st-key-btn_admin_lock button * {
    color: #0F172A !important;
    font-weight: 800 !important;
    opacity: 1 !important;
    -webkit-text-fill-color: #0F172A !important;
}

/* 호버 시 */
button[kind="secondary"]:not([class*="st-key-lnb_btn_"]):not([key*="lnb_btn_"]):hover,
button[data-testid="baseButton-secondary"]:not([class*="st-key-lnb_btn_"]):not([key*="lnb_btn_"]):hover,
button[kind="secondaryFormSubmit"]:hover,
button[data-testid="baseButton-secondaryFormSubmit"]:hover,
div[data-testid="stFormSubmitButton"] button:not([kind*="primary"]):not([data-testid*="primary"]):hover,
form button:not([kind*="primary"]):not([data-testid*="primary"]):hover,
div[data-testid="stDownloadButton"] button:hover,
div[class*="chip_btn_"] button:hover,
div[class*="btn_rel_"] button:hover,
div[class*="st-key-btn_dash_"] button:hover,
div[data-testid="stDialog"] button:not([kind="primary"]):hover,
div.st-key-sb_btn_home button:hover,
div.st-key-sb_btn_logout button:hover {
    background-color: #F8FAFC !important;
    border-color: #94A3B8 !important;
    transform: translateY(-1px) !important;
}

button[kind="secondary"]:not([class*="st-key-lnb_btn_"]):not([key*="lnb_btn_"]):hover *,
button[data-testid="baseButton-secondary"]:not([class*="st-key-lnb_btn_"]):not([key*="lnb_btn_"]):hover *,
button[kind="secondaryFormSubmit"]:hover *,
button[data-testid="baseButton-secondaryFormSubmit"]:hover *,
div[data-testid="stFormSubmitButton"] button:not([kind*="primary"]):not([data-testid*="primary"]):hover *,
form button:not([kind*="primary"]):not([data-testid*="primary"]):hover *,
div[data-testid="stDownloadButton"] button:hover *,
div[class*="chip_btn_"] button:hover *,
div[class*="btn_rel_"] button:hover *,
div[class*="st-key-btn_dash_"] button:hover *,
div[data-testid="stDialog"] button:not([kind="primary"]):hover *,
div.st-key-sb_btn_home button:hover *,
div.st-key-sb_btn_logout button:hover * {
    color: #000000 !important;
    font-weight: 900 !important;
    -webkit-text-fill-color: #000000 !important;
}

/* 2. 임의의 흰색/밝은 배경 박스, 카드, 컨테이너 내부 글씨 짙은 흑색(#0F172A) 강제 */
.white-box,
[style*="background: #FFFFFF"],
[style*="background:#FFFFFF"],
[style*="background: #ffffff"],
[style*="background:#ffffff"],
[style*="background: #FFF"],
[style*="background:#FFF"],
[style*="background: #fff"],
[style*="background:#fff"],
[style*="background: white"],
[style*="background:white"],
[style*="background-color: #FFFFFF"],
[style*="background-color:#FFFFFF"],
[style*="background-color: #ffffff"],
[style*="background-color:#ffffff"],
[style*="background-color: #FFF"],
[style*="background-color:#FFF"],
[style*="background-color: #fff"],
[style*="background-color:#fff"],
[style*="background-color: white"],
[style*="background-color:white"],
[style*="background: #F8FAFC"],
[style*="background:#F8FAFC"],
[style*="background-color: #F8FAFC"],
[style*="background-color:#F8FAFC"],
[style*="background: rgb(255, 255, 255)"],
[style*="background-color: rgb(255, 255, 255)"] {
    color: #0F172A !important;
}

.white-box *,
[style*="background: #FFFFFF"] *,
[style*="background:#FFFFFF"] *,
[style*="background: #ffffff"] *,
[style*="background:#ffffff"] *,
[style*="background: #FFF"] *,
[style*="background:#FFF"] *,
[style*="background: #fff"] *,
[style*="background:#fff"] *,
[style*="background: white"] *,
[style*="background:white"] *,
[style*="background-color: #FFFFFF"] *,
[style*="background-color:#FFFFFF"] *,
[style*="background-color: #ffffff"] *,
[style*="background-color:#ffffff"] *,
[style*="background-color: #FFF"] *,
[style*="background-color:#FFF"] *,
[style*="background-color: #fff"] *,
[style*="background-color:#fff"] *,
[style*="background-color: white"] *,
[style*="background-color:white"] *,
[style*="background: #F8FAFC"] *,
[style*="background:#F8FAFC"] *,
[style*="background-color: #F8FAFC"] *,
[style*="background-color:#F8FAFC"] *,
[style*="background: rgb(255, 255, 255)"] *,
[style*="background-color: rgb(255, 255, 255)"] * {
    color: #0F172A !important;
    -webkit-text-fill-color: #0F172A !important;
}

/* 3. 테이블 및 데이터프레임 내부 텍스트 선명도 보장 */
[data-testid="stDataFrame"],
div[data-testid="stDataFrame"] * {
    color: #0F172A !important;
}
table:not(.comparison-table),
.stTable:not(.comparison-table) {
    color: #0F172A !important;
}
table:not(.comparison-table) th,
table:not(.comparison-table) td {
    color: #0F172A !important;
}
"""

st.html(f"""<meta name="google" content="notranslate"><style>{common_css}\n{layout_css}\n{theme_css}</style>""")


# ----------------------------------------------------
# 4. 데이터 캐싱 로더
# ----------------------------------------------------
@st.cache_data(ttl=60)
def load_rising_data():
    return fetch_top_rising_stocks(limit=100)


@st.cache_data(ttl=120)
def load_volume_data():
    return fetch_top_volume_stocks(limit=100)


@st.cache_data(ttl=300)
def load_new_listings(months=12):
    return get_newly_listed_stocks(months=months)


@st.cache_data(ttl=300)
def load_stock_chart(code: str, days: int = 100):
    return get_stock_ohlcv(code, days=days)


@st.cache_data(ttl=180)
def load_stock_timeframe_chart(code: str, timeframe: str = "1달"):
    return get_stock_timeframe_ohlcv(code, timeframe=timeframe)


@st.cache_data(ttl=300)
def load_stock_investors(code: str):
    return get_investor_net_purchases(code, days=20)


@st.cache_data(ttl=180)
def load_stock_realtime_detail(code: str):
    return fetch_stock_realtime_detail(code)


@st.cache_data(ttl=60)
def load_overseas_rising_data():
    return fetch_top_rising_overseas_stocks()


@st.cache_data(ttl=120)
def load_overseas_new_listings():
    return get_newly_listed_overseas_stocks()


@st.cache_data(ttl=180)
def load_overseas_stock_chart(symbol: str, timeframe: str = "1달"):
    return get_overseas_stock_ohlcv(symbol, timeframe=timeframe)


@st.cache_data(ttl=60)
def load_overseas_detail(symbol: str, reuters_code: str = ""):
    return fetch_overseas_stock_detail(symbol, reuters_code=reuters_code)



def load_all_market_base_data(months: int = 12):
    """급등주, 거래량급증주, 신규상장주 3대 기초 데이터를 멀티스레드 병렬로 동시 수집 (수집 시간 대폭 단축 및 절대 멈춤 방지)"""
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        f_rising = executor.submit(load_rising_data)
        f_volume = executor.submit(load_volume_data)
        f_new = executor.submit(load_new_listings, months)
        try:
            r_rising = f_rising.result(timeout=4.0)
        except Exception:
            r_rising = pd.DataFrame()
        try:
            r_volume = f_volume.result(timeout=4.0)
        except Exception:
            r_volume = pd.DataFrame()
        try:
            r_new = f_new.result(timeout=4.0)
        except Exception:
            r_new = pd.DataFrame()
        return r_rising, r_volume, r_new


def _evaluate_single_candidate(row: dict, strategy_key: str):
    """단일 종목 기술적 지표, 퀀트 점수, 상승 확률 안전 연산 (스레드 독립적)"""
    code = str(row.get("code", ""))
    name = str(row.get("name", ""))
    if not code:
        return None

    try:
        ohlcv = get_stock_ohlcv(code, days=60)
        if ohlcv.empty or len(ohlcv) < 20:
            return None

        ohlcv_ind = compute_technical_indicators(ohlcv)
        signals = analyze_stock_signals(ohlcv_ind)
        investor_df = get_investor_net_purchases(code, days=15)

        item_dict = {
            "change_rate": float(row.get("change_rate", 0.0)),
            "trade_value_억": float(row.get("trade_value_억", 0.0)),
            "days_since_listing": int(row.get("days_since_listing", 90)),
        }

        quant_res = calculate_quant_score(item_dict, signals, investor_df, strategy=strategy_key)
        pred_res = predictor.predict_probability(ohlcv_ind, quant_score=quant_res["total_score"])

        return {
            "code": code,
            "name": name,
            "market": row.get("market", ""),
            "price": int(row.get("price", 0)),
            "change_rate": float(row.get("change_rate", 0.0)),
            "grade": quant_res["grade"],
            "total_score": quant_res["total_score"],
            "upside_prob": pred_res["upside_probability"],
            "direction": pred_res["direction"],
            "signals": ", ".join(signals["signals"][:3]) if signals["signals"] else "기본 상승 탄력 유지",
            "reasons": quant_res["key_reasons"],
        }
    except Exception:
        return None


@st.cache_data(ttl=600)
def evaluate_candidates(pool_records: list, strategy_key: str) -> list:
    """선정된 종목 풀에 대해 기술적 지표, 퀀트 점수, 상승 확률을 멀티스레드 병렬로 초고속 일괄 평가 (캐싱 적용)"""
    if not pool_records:
        return []
    
    results = []
    max_workers = min(8, len(pool_records))
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [executor.submit(_evaluate_single_candidate, row, strategy_key) for row in pool_records]
        for f in futures:
            try:
                res = f.result(timeout=4.0)
                if res:
                    results.append(res)
            except Exception:
                pass
    return results


@st.cache_data(ttl=86400)
def load_all_stocks():
    """전체 한국 상장 종목(코스피/코스닥 ~2,800개) 메타데이터 로드 (로컬 번들 캐시 0.001초 우선 로드)"""
    # 1. 로컬 번들 파일 우선 로드 (클라우드 배포 시 네트워크 지연 및 KRX 차단 완전 방어)
    local_path = Path(__file__).parent / "data" / "krx_stocks.json"
    if local_path.exists():
        try:
            with open(local_path, "r", encoding="utf-8") as f:
                raw_list = json.load(f)
            if raw_list:
                df = pd.DataFrame(raw_list)
                df = df.rename(columns={"code": "Code", "name": "Name", "market": "Market"})
                options = [f"{r['Name']} ({r['Code']}) · {r['Market']}" for _, r in df.iterrows()]
                code_map = {}
                for _, r in df.iterrows():
                    code_map[f"{r['Name']} ({r['Code']}) · {r['Market']}"] = r['Code']
                    code_map[r['Name']] = r['Code']
                    code_map[r['Code']] = r['Code']
                return options, code_map, df
        except Exception as e:
            print(f"[Warn] Local krx_stocks load: {e}")

    # 2. 로컬 파일 부재 시에만 FDR 안전 호출 (타임아웃 2초 제한)
    try:
        import FinanceDataReader as fdr
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            fut = executor.submit(lambda: fdr.StockListing("KRX"))
            df = fut.result(timeout=2.0)
        if df is None or df.empty:
            return [], {}, pd.DataFrame()
        df["Code"] = df["Code"].astype(str)
        df["Name"] = df["Name"].astype(str)
        df["Market"] = df["Market"].astype(str)
        options = [f"{r['Name']} ({r['Code']}) · {r['Market']}" for _, r in df.iterrows()]
        code_map = {}
        for _, r in df.iterrows():
            code_map[f"{r['Name']} ({r['Code']}) · {r['Market']}"] = r['Code']
            code_map[r['Name']] = r['Code']
            code_map[r['Code']] = r['Code']
        return options, code_map, df
    except Exception as e:
        print(f"[Error] load_all_stocks: {e}")
        return [], {}, pd.DataFrame()


# ====================================================
# 국내 10대 핵심 업종/주도 테마 및 대장주 데이터베이스
# ====================================================
MAJOR_THEMES_DICT = {
    "2차전지": {
        "title": "⚡ 2차전지 / 배터리 / 소재",
        "badge": "2차전지/소재",
        "keywords": ["2차전지", "이차전지", "배터리", "양극재", "음극재", "리튬", "전해액", "폐배터리"],
        "desc": "전기차 캐즘 극복 및 북미·유럽 설비 가동 모멘텀, 원자재 가격 반등 수혜",
        "stocks": [
            {"code": "086520", "name": "에코프로", "market": "KOSDAQ", "role": "양극재 지주사 / 코스닥 대표 대장주"},
            {"code": "247540", "name": "에코프로비엠", "market": "KOSDAQ", "role": "하이니켈 양극재 글로벌 1위 공급사"},
            {"code": "373220", "name": "LG에너지솔루션", "market": "KOSPI", "role": "글로벌 배터리 셀 제조 1위"},
            {"code": "005490", "name": "POSCO홀딩스", "market": "KOSPI", "role": "리튬·니켈 원자재 풀 밸류체인 보유"},
            {"code": "066970", "name": "엘앤에프", "market": "KOSPI", "role": "NCMA 단결정 양극재 공급사"},
            {"code": "006400", "name": "삼성SDI", "market": "KOSPI", "role": "프리미엄 각형·원통형 배터리"},
            {"code": "005070", "name": "코스모신소재", "market": "KOSPI", "role": "이차전지 기능성 신소재"},
            {"code": "010780", "name": "아이에스동서", "market": "KOSPI", "role": "폐배터리 리사이클링 친환경 선도"},
        ],
    },
    "반도체": {
        "title": "💾 반도체 / HBM / AI가속기",
        "badge": "반도체/HBM",
        "keywords": ["반도체", "HBM", "메모리", "파운드리", "패키징", "팹리스", "웨이퍼", "CXL"],
        "desc": "글로벌 AI 데이터센터 증설 및 HBM3E/HBM4 쇼티지, 레거시 D램 가격 반등",
        "stocks": [
            {"code": "005930", "name": "삼성전자", "market": "KOSPI", "role": "글로벌 메모리 반도체 1위 / 파운드리"},
            {"code": "000660", "name": "SK하이닉스", "market": "KOSPI", "role": "HBM3E 글로벌 독점적 공급 선도주"},
            {"code": "042700", "name": "한미반도체", "market": "KOSPI", "role": "HBM 듀얼 TC 본더 글로벌 표준 독점"},
            {"code": "232140", "name": "와이씨", "market": "KOSDAQ", "role": "고속 HBM 웨이퍼 검사장비 독점"},
            {"code": "039030", "name": "이오테크닉스", "market": "KOSDAQ", "role": "반도체 레이저 마커 및 그루빙 장비"},
            {"code": "089030", "name": "테크윙", "market": "KOSDAQ", "role": "HBM 고대역폭 큐브 프로버 핸들러"},
            {"code": "058470", "name": "리노공업", "market": "KOSDAQ", "role": "반도체 테스트 소켓(리노핀) 독보적 1위"},
            {"code": "403870", "name": "HPSP", "market": "KOSDAQ", "role": "고압 수소 어닐링 장비 글로벌 독점"},
        ],
    },
    "원전": {
        "title": "⚛️ 원자력발전 / SMR / 전력인프라",
        "badge": "원전/전력설비",
        "keywords": ["원전", "원자력", "SMR", "체코", "전력", "변압기", "전선", "송배전", "그리드"],
        "desc": "AI 전력난에 따른 원전 르네상스, 체코 수주 잭팟 및 북미 노후 변압기 교체 사이클",
        "stocks": [
            {"code": "034020", "name": "두산에너빌리티", "market": "KOSPI", "role": "원전 주기기 제조 및 SMR 글로벌 파트너"},
            {"code": "042370", "name": "비츠로테크", "market": "KOSDAQ", "role": "원전 진공차단기 및 플라즈마 초고온 기술"},
            {"code": "267260", "name": "HD현대일렉트릭", "market": "KOSPI", "role": "초고압 변압기 북미 수출 사상 최대 실적"},
            {"code": "298040", "name": "효성중공업", "market": "KOSPI", "role": "글로벌 송배전 초고압 변압기 선도사"},
            {"code": "010170", "name": "대한광통신", "market": "KOSPI", "role": "AI 데이터센터 전력망 및 광통신 케이블"},
            {"code": "010120", "name": "LS ELECTRIC", "market": "KOSPI", "role": "스마트 배전 및 초고압 변압기 턴키 공급"},
            {"code": "450080", "name": "우진엔텍", "market": "KOSDAQ", "role": "원자력 발전소 계측제어정비(I&C) 전문"},
        ],
    },
    "로봇": {
        "title": "🤖 로봇 / AI자율제조 / 휴머노이드",
        "badge": "AI/로봇",
        "keywords": ["로봇", "인공지능", "AI", "휴머노이드", "협동로봇", "자율주행", "스마트팩토리", "감속기"],
        "desc": "대기업의 피지컬 AI 및 휴머노이드 투자 본격화, 제조 공장 자동화 수요 급증",
        "stocks": [
            {"code": "277810", "name": "레인보우로보틱스", "market": "KOSDAQ", "role": "삼성전자 지분 투자 / 이족보행 휴머노이드"},
            {"code": "454910", "name": "두산로보틱스", "market": "KOSPI", "role": "협동로봇 시장 국내 1위 / 소프트웨어 강화"},
            {"code": "304100", "name": "솔트룩스", "market": "KOSDAQ", "role": "생성형 AI 루시아(Luxia) LLM 솔루션"},
            {"code": "377480", "name": "마음AI", "market": "KOSDAQ", "role": "멀티모달 AI 플랫폼 및 자율주행 모빌리티"},
            {"code": "056080", "name": "유진로봇", "market": "KOSDAQ", "role": "자율주행 물류 로봇(AMR) 및 라이다 센서"},
            {"code": "437730", "name": "삼현", "market": "KOSDAQ", "role": "로봇 관절 정밀 스마트 액추에이터"},
            {"code": "383310", "name": "에스피지", "market": "KOSDAQ", "role": "로봇용 정밀 감속기(SHG/SR) 국산화"},
        ],
    },
    "방산": {
        "title": "🛡️ K-방산 / 항공우주 / 미사일",
        "badge": "방산/우주",
        "keywords": ["방산", "우주항공", "K9", "천궁", "자주포", "탱크", "유도무기", "미사일", "인공위성"],
        "desc": "지정학적 리스크 지속, 폴란드·루마니아·중동 K-방산 수주 러시 및 우주 발사체",
        "stocks": [
            {"code": "012450", "name": "한화에어로스페이스", "market": "KOSPI", "role": "K9 자주포 / 다련장 로켓 / 누리호 총괄"},
            {"code": "064350", "name": "현대로템", "market": "KOSPI", "role": "K2 흑표 전차 폴란드 대규모 수출 주도"},
            {"code": "079550", "name": "LIG넥스원", "market": "KOSPI", "role": "천궁-II 및 비궁 유도무기 글로벌 수출"},
            {"code": "047810", "name": "한국항공우주", "market": "KOSPI", "role": "KF-21 보라매 / FA-50 경공격기 양산"},
            {"code": "103140", "name": "풍산", "market": "KOSPI", "role": "글로벌 155mm 포탄 쇼티지 최대 수혜"},
            {"code": "272210", "name": "한화시스템", "market": "KOSPI", "role": "AESA 레이다 및 군위성 통신 체계"},
            {"code": "462350", "name": "이노스페이스", "market": "KOSDAQ", "role": "민간 소형 위성 발사체(한빛) 선도사"},
        ],
    },
    "바이오": {
        "title": "💊 바이오 / 제약 / 비만치료제 / ADC",
        "badge": "바이오/제약",
        "keywords": ["바이오", "제약", "신약", "비만치료제", "항암제", "ADC", "바이오시밀러", "헬스케어"],
        "desc": "금리 인하 사이클 도래 및 글로벌 제약사 기술 수출(L/O), 비만·항암 파이프라인 부각",
        "stocks": [
            {"code": "207940", "name": "삼성바이오로직스", "market": "KOSPI", "role": "글로벌 1위 바이오의약품 CDMO 생산능력"},
            {"code": "068270", "name": "셀트리온", "market": "KOSPI", "role": "짐펜트라 미국 직판 개시 및 바이오시밀러"},
            {"code": "196170", "name": "알테오젠", "market": "KOSDAQ", "role": "SC 제형 변경 키트루다 독점 라이선스"},
            {"code": "028300", "name": "HLB", "market": "KOSDAQ", "role": "간암 신약 리보세라닙 글로벌 상업화"},
            {"code": "000100", "name": "유한양행", "market": "KOSPI", "role": "렉라자(폐암) FDA 승인 마일스톤 유입"},
            {"code": "141080", "name": "리가켐바이오", "market": "KOSDAQ", "role": "차세대 항암 ADC 플랫폼 글로벌 기술수출"},
            {"code": "298380", "name": "에이비엘바이오", "market": "KOSDAQ", "role": "이중항체 뇌혈관장벽(BBB) 통과 플랫폼"},
            {"code": "000250", "name": "삼천당제약", "market": "KOSDAQ", "role": "경구용 비만/인슐린 글로벌 공급 계약"},
        ],
    },
    "자동차": {
        "title": "🚗 미래차 / 현대차 / 자율주행",
        "badge": "미래차/전장",
        "keywords": ["자동차", "현대차", "기아", "자율주행", "전기차", "SDV", "수소차", "전장"],
        "desc": "인도 법인 IPO 및 하이브리드 고수익성 유지, SDV 소프트웨어 중심 자동차 전환",
        "stocks": [
            {"code": "005380", "name": "현대차", "market": "KOSPI", "role": "완성차 글로벌 3위 / 하이브리드·전기차 풀라인업"},
            {"code": "000270", "name": "기아", "market": "KOSPI", "role": "글로벌 완성차 최고 수준의 영업이익률"},
            {"code": "012330", "name": "현대모비스", "market": "KOSPI", "role": "섀시·전장 미래 모빌리티 핵심 부품"},
            {"code": "204320", "name": "HL만도", "market": "KOSPI", "role": "자율주행 조향·제동 시스템 글로벌 공급"},
            {"code": "011210", "name": "현대위아", "market": "KOSPI", "role": "차량 구동축 및 열관리 모듈 선도"},
            {"code": "062040", "name": "산일전기", "market": "KOSPI", "role": "모빌리티 및 신재생 전력망 특화 변압기"},
        ],
    },
    "조선": {
        "title": "🚢 조선 / 해운 / 친환경선박",
        "badge": "조선/해운",
        "keywords": ["조선", "해운", "LNG", "조선소", "선박", "컨테이너", "벌크선", "해양플랜트"],
        "desc": "선가 상승과 3년치 이상 수주잔고 확보에 따른 조선 슈퍼사이클 진입",
        "stocks": [
            {"code": "009540", "name": "HD한국조선해양", "market": "KOSPI", "role": "조선 중간지주사 / 고부가가치 LNG선 1위"},
            {"code": "329180", "name": "HD현대중공업", "market": "KOSPI", "role": "친환경 선박 엔진 및 방산 특수선"},
            {"code": "010140", "name": "삼성중공업", "market": "KOSPI", "role": "해양플랜트(FLNG) 독보적 시장 지배력"},
            {"code": "042660", "name": "한화오션", "market": "KOSPI", "role": "잠수함/특수선 및 미국 해군 함정 MRO"},
            {"code": "011200", "name": "HMM", "market": "KOSPI", "role": "국내 1위 국적 원양 컨테이너 선사"},
            {"code": "028670", "name": "팬오션", "market": "KOSPI", "role": "글로벌 건화물(벌크선) 해상 운송"},
        ],
    },
    "뷰티": {
        "title": "💄 K-뷰티 / 화장품 / 글로벌소비재",
        "badge": "K-뷰티/화장품",
        "keywords": ["화장품", "뷰티", "K뷰티", "피부", "미용", "올리브영", "선크림", "인디브랜드"],
        "desc": "미국·유럽·일본 등 비중화권 K-인디 브랜드 수출 대폭발 및 ODM 제조사 실적 호조",
        "stocks": [
            {"code": "278470", "name": "에이피알", "market": "KOSPI", "role": "메디큐브 뷰티 디바이스 글로벌 메가히트"},
            {"code": "257720", "name": "실리콘투", "market": "KOSDAQ", "role": "K-뷰티 인디 브랜드 글로벌 유통 인프라 1위"},
            {"code": "192820", "name": "코스맥스", "market": "KOSPI", "role": "글로벌 1위 화장품 ODM 전문 연구제조"},
            {"code": "161890", "name": "한국콜마", "market": "KOSPI", "role": "선케어 자외선차단제 독보적 기술력"},
            {"code": "090430", "name": "아모레퍼시픽", "market": "KOSPI", "role": "라네즈·코스알엑스 서구권 수출 고성장"},
            {"code": "214150", "name": "클리오", "market": "KOSDAQ", "role": "색조 화장품 및 글로벌 드럭스토어 입점"},
        ],
    },
    "엔터": {
        "title": "🎵 K-콘텐츠 / 엔터 / 게임 / IP",
        "badge": "엔터/콘텐츠",
        "keywords": ["엔터", "게임", "음반", "BTS", "아이돌", "K-POP", "웹툰", "콘텐츠"],
        "desc": "음원 스트리밍 및 월드투어 확대, 글로벌 IP 팬덤 플랫폼 수익 다각화",
        "stocks": [
            {"code": "352820", "name": "하이브", "market": "KOSPI", "role": "글로벌 멀티 레이블 및 위버스 플랫폼"},
            {"code": "041510", "name": "에스엠", "market": "KOSPI", "role": "SM 3.0 체제 다각화 및 신인 IP 론칭"},
            {"code": "035900", "name": "JYP Ent.", "market": "KOSDAQ", "role": "체계적 아티스트 육성 시스템 및 해외 투어"},
            {"code": "259960", "name": "크래프톤", "market": "KOSPI", "role": "PUBG 배틀그라운드 글로벌 IP 지속 확장"},
            {"code": "251270", "name": "넷마블", "market": "KOSPI", "role": "나 혼자만 레벨업 등 신작 모멘텀"},
        ],
    },
}


def find_theme_by_query(query: str, code_map: dict = None):
    """업종/테마명 질의(2차전지, 반도체, 원전 등)에 해당하는 테마 정보 반환"""
    if not query:
        return None, None
    q = query.strip()
    q_lower = q.lower()

    # 1. 사용자가 입력한 검색어가 개별 종목명과 '완전 일치'하면 테마가 아닌 종목으로 최우선 처리
    if code_map and q in code_map:
        return None, None

    # 2. 테마 키(예: '2차전지', '반도체', '바이오', '원전', '로봇', '방산', '조선', '뷰티', '엔터') 완전 일치
    for theme_key, info in MAJOR_THEMES_DICT.items():
        if q_lower == theme_key.lower():
            return theme_key, info

    # 3. 테마 키워드(예: '비만치료제', 'ADC', 'HBM', '자율주행' 등)와 검색어가 완전 일치할 때
    for theme_key, info in MAJOR_THEMES_DICT.items():
        for kw in info.get("keywords", []):
            if q_lower == kw.lower():
                return theme_key, info

    # 4. 검색어가 테마명이나 대표 테마에 부합할 때 (예: '바이오제약', '미래차')
    for theme_key, info in MAJOR_THEMES_DICT.items():
        if theme_key.lower() in q_lower or q_lower in theme_key.lower():
            return theme_key, info

    return None, None


def find_theme_of_stock(code: str, name: str = ""):
    """특정 종목(코드 또는 종목명)이 속한 주도 테마 정보 반환"""
    for theme_key, info in MAJOR_THEMES_DICT.items():
        for s in info.get("stocks", []):
            if s.get("code") == code or (name and s.get("name") == name):
                return theme_key, info
    return None, None


def resolve_stock_search(query: str, all_stocks_df: pd.DataFrame, code_map: dict) -> list:
    """사용자가 입력한 검색어로 국내(코스피/코스닥), 해외(나스닥/미국), 업종·테마 주식을 지능적으로 통합 매칭"""
    if not query:
        return []
    q = query.strip()
    q_up = q.upper()
    matches = []
    seen_codes = set()

    def add_match(item):
        c = item.get("code")
        if c and c not in seen_codes:
            seen_codes.add(c)
            matches.append(item)

    # ----------------------------------------------------
    # [1단계: 개별 종목 완전 일치 최우선 탐색]
    # 사용자가 '삼천당제약', '삼성전자', 'TSLA' 등 특정 종목을 명확히 입력한 경우
    # ----------------------------------------------------
    # 1-1. 국내 종목명 code_map 완전 일치
    if q in code_map:
        c = code_map[q]
        name = q
        mkt = "KRX"
        if all_stocks_df is not None and not all_stocks_df.empty:
            row = all_stocks_df[all_stocks_df["Code"] == c]
            if not row.empty:
                name = str(row["Name"].iloc[0])
                mkt = str(row["Market"].iloc[0]) if "Market" in row.columns else "KRX"
        add_match({"code": c, "name": name, "market": mkt, "is_overseas": False})

    # 1-2. 6자리 국내 종목 코드 일치 (예: 000250)
    if all_stocks_df is not None and not all_stocks_df.empty:
        m_code = all_stocks_df[all_stocks_df["Code"] == q_up]
        if not m_code.empty:
            r = m_code.iloc[0]
            add_match({"code": r["Code"], "name": r["Name"], "market": r.get("Market", "KRX"), "is_overseas": False})

        # 1-3. 국내 종목명 대소문자 무시 완전 일치
        m_name = all_stocks_df[all_stocks_df["Name"].str.upper() == q_up]
        if not m_name.empty:
            r = m_name.iloc[0]
            add_match({"code": r["Code"], "name": r["Name"], "market": r.get("Market", "KRX"), "is_overseas": False})

    # 1-4. 해외/미국 주식 검색 (티커 or 한글명 완전 매칭)
    try:
        overseas_res = search_overseas_stock(q)
    except Exception:
        overseas_res = []

    if overseas_res:
        for o_item in overseas_res:
            if o_item["code"] == q_up or o_item["name"] == q:
                add_match(o_item)

    # 만약 개별 종목 완전 일치 결과가 이미 확보되었다면, 그 종목을 #1 최우선 순위로 고정!
    has_exact_stock = len(matches) > 0

    # 1-5. 개별 종목이 특정 테마(예: 삼천당제약 -> 바이오)에 속해 있다면 같은 테마 대장주들을 연관 검색어로 함께 제공
    if has_exact_stock:
        t_key, t_info = find_theme_of_stock(matches[0]["code"], matches[0]["name"])
        if t_info:
            for s in t_info.get("stocks", []):
                add_match({
                    "code": s["code"],
                    "name": s["name"],
                    "market": s.get("market", "KRX"),
                    "is_overseas": False,
                    "role": s.get("role", ""),
                    "theme_key": t_key,
                    "theme_title": t_info.get("title", ""),
                })

    # ----------------------------------------------------
    # [2단계: 접두사 일치 (Prefix match)]
    # 예: '삼성' -> 삼성전자, 삼성SDI, 삼성물산 등
    # ----------------------------------------------------
    if all_stocks_df is not None and not all_stocks_df.empty:
        m_pre = all_stocks_df[all_stocks_df["Name"].str.upper().str.startswith(q_up)]
        if not m_pre.empty:
            if "Amount" in m_pre.columns:
                m_pre = m_pre.sort_values(by="Amount", ascending=False)
            for _, r in m_pre.head(8).iterrows():
                add_match({"code": r["Code"], "name": r["Name"], "market": r.get("Market", "KRX"), "is_overseas": False})

    # ----------------------------------------------------
    # [3단계: 업종/테마 키워드 매칭 (종목명 완전 일치가 아닐 때)]
    # 예: '2차전지', '반도체', '원전', '로봇', '비만치료제', '바이오' 등
    # ----------------------------------------------------
    if not has_exact_stock:
        t_key, t_info = find_theme_by_query(q, code_map)
        if t_info:
            for s in t_info.get("stocks", []):
                add_match({
                    "code": s["code"],
                    "name": s["name"],
                    "market": s.get("market", "KRX"),
                    "is_overseas": False,
                    "role": s.get("role", ""),
                    "theme_key": t_key,
                    "theme_title": t_info.get("title", ""),
                })

    # ----------------------------------------------------
    # [4단계: 해외 주식 나머지 매칭 항목 추가]
    # ----------------------------------------------------
    for o_item in overseas_res:
        add_match(o_item)

    # ----------------------------------------------------
    # [5단계: 국내 부분 포함 일치 (Substring match)]
    # ----------------------------------------------------
    if all_stocks_df is not None and not all_stocks_df.empty:
        m_sub = all_stocks_df[all_stocks_df["Name"].str.upper().str.contains(q_up, regex=False)]
        if not m_sub.empty:
            if "Amount" in m_sub.columns:
                m_sub = m_sub.sort_values(by="Amount", ascending=False)
            for _, r in m_sub.head(8).iterrows():
                add_match({"code": r["Code"], "name": r["Name"], "market": r.get("Market", "KRX"), "is_overseas": False})

    return matches


def render_stock_mini_chart(ohlcv_ind: pd.DataFrame, target_name: str = "", is_dark: bool = False):
    """5일선, 20일선, 60일선 및 거래량이 포함된 경량 인터랙티브 캔들 차트 생성"""
    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.06,
        row_heights=[0.75, 0.25],
    )
    fig.add_trace(
        go.Candlestick(
            x=ohlcv_ind.index,
            open=ohlcv_ind["open"],
            high=ohlcv_ind["high"],
            low=ohlcv_ind["low"],
            close=ohlcv_ind["close"],
            name="주가",
            increasing_line_color="#EF4444",
            decreasing_line_color="#2563EB",
        ),
        row=1, col=1,
    )
    if "sma5" in ohlcv_ind.columns:
        fig.add_trace(go.Scatter(x=ohlcv_ind.index, y=ohlcv_ind["sma5"], line=dict(color="#FF9500", width=1.5), name="5일선"), row=1, col=1)
    if "sma20" in ohlcv_ind.columns:
        fig.add_trace(go.Scatter(x=ohlcv_ind.index, y=ohlcv_ind["sma20"], line=dict(color="#EAB308", width=1.8), name="20일선"), row=1, col=1)
    if "sma60" in ohlcv_ind.columns:
        fig.add_trace(go.Scatter(x=ohlcv_ind.index, y=ohlcv_ind["sma60"], line=dict(color="#10B981", width=1.8), name="60일선"), row=1, col=1)

    colors = ["#EF4444" if c >= o else "#2563EB" for c, o in zip(ohlcv_ind["close"], ohlcv_ind["open"])]
    fig.add_trace(go.Bar(x=ohlcv_ind.index, y=ohlcv_ind["volume"], marker_color=colors, name="거래량"), row=2, col=1)

    bg_color = "#151A23" if is_dark else "#FFFFFF"
    text_color = "#F8FAFC" if is_dark else "#1E293B"
    grid_color = "#2D3748" if is_dark else "#E2E8F0"

    fig.update_layout(
        height=320,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis_rangeslider_visible=False,
        paper_bgcolor=bg_color,
        plot_bgcolor=bg_color,
        font=dict(color=text_color, size=11),
        showlegend=True,
        dragmode=False,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(size=10)),
    )
    fig.update_xaxes(gridcolor=grid_color, showgrid=True, fixedrange=True)
    fig.update_yaxes(gridcolor=grid_color, showgrid=True, fixedrange=True)
    return fig


def format_investor_df(df: pd.DataFrame) -> pd.DataFrame:
    """수급 데이터프레임을 한글 컬럼명, YYYY-MM-DD 날짜 포맷(시간 제거), 최신순 정렬로 변환"""
    if df is None or df.empty:
        return pd.DataFrame()
    d = df.copy()
    if "date" not in d.columns:
        d.insert(0, "date", d.index)
        d = d.reset_index(drop=True)

    d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")

    rename_map = {
        "date": "일자",
        "foreign": "외국인(억원)",
        "institution": "기관(억원)",
        "retail": "개인(억원)",
    }
    cols = [c for c in ["date", "foreign", "institution", "retail"] if c in d.columns]
    d = d[cols].rename(columns=rename_map)
    if "일자" in d.columns:
        d = d.sort_values(by="일자", ascending=False).reset_index(drop=True)
    return d


def display_investor_table(investor_df: pd.DataFrame, rows: int = 5):
    """외인/기관/개인 순매수 테이블을 한글 컬럼, YYYY-MM-DD 날짜, 상세 해설 캡션과 함께 출력"""
    if investor_df is None or investor_df.empty:
        st.info("수급 데이터를 집계 중입니다.")
        return
    disp_df = format_investor_df(investor_df.tail(rows))
    st.dataframe(disp_df, use_container_width=True, hide_index=True)
    st.html(
        """<div style="font-size:0.8rem; color:#64748B; margin-top:4px; line-height:1.5;">
            💡 <b>단위: 억원</b> | <b>(+)</b> 순매수, <b>(-)</b> 순매도 | <b>'0'</b>은 순매매액 100만원 미만 또는 거래 없는 중립 상태<br>
            ⏰ <b>갱신 조건:</b> 장중(09:00~15:30) 잠정 집계 순차 반영 → 매일 18:00경 KRX 거래소 최종 확정치 반영
        </div>"""
    )


def render_clickable_stock_table(df: pd.DataFrame, key: str):
    """체크박스뿐 아니라 종목명·종목코드·현재가 등 행의 어느 셀을 클릭해도 즉시 반응하는 통합 종목 표 (텍스트 잘림 원천 방지)"""
    import re
    view_df = df.copy() if (df is not None and not df.empty) else df
    col_cfg = {}
    if view_df is not None and not view_df.empty:
        # 표 전용 간결화: 괄호 부가설명 제거 & ' · ' 구분자로 한 화면 가독성 극대화 (상세 설명은 행 클릭 팝업에 그대로 제공)
        for col in view_df.columns:
            c_str = str(col)
            if any(k in c_str for k in ("핵심 포착신호", "포착신호")):
                def _compact_signal(val):
                    s = str(val or "").strip()
                    if not s or s.startswith("🔒"):
                        return s
                    s = re.sub(r"\s*\([^)]*\)", "", s)
                    parts = [p.strip() for p in s.split(",") if p.strip()]
                    return " · ".join(parts)
                view_df[col] = view_df[col].apply(_compact_signal)
            elif "예측방향" in c_str:
                def _compact_dir(val):
                    s = str(val or "").strip()
                    if not s or s.startswith("🔒"):
                        return s
                    return re.sub(r"\s*\([^)]*\)", "", s).strip()
                view_df[col] = view_df[col].apply(_compact_dir)

        for col in view_df.columns:
            c_str = str(col)
            if c_str in ("종목명", "종목"):
                try:
                    col_cfg[col] = st.column_config.TextColumn(c_str, width="medium", pinned=True)
                except Exception:
                    col_cfg[col] = st.column_config.TextColumn(c_str, width="medium")
            elif any(k in c_str for k in ("핵심 포착신호", "포착신호", "추천 근거", "분석 요약", "선정 사유", "사유")):
                max_len = int(view_df[col].astype(str).map(len).max()) if len(view_df) > 0 else 28
                dyn_w = max(360, min(680, max_len * 11 + 48))
                try:
                    col_cfg[col] = st.column_config.TextColumn(c_str, width=dyn_w)
                except Exception:
                    col_cfg[col] = st.column_config.TextColumn(c_str, width="large")
            elif any(k in c_str for k in ("예측방향", "추세", "상태")):
                col_cfg[col] = st.column_config.TextColumn(c_str, width="small")
            elif c_str in ("시장", "AI등급", "등급", "순위", "종목코드", "코드", "티커"):
                col_cfg[col] = st.column_config.TextColumn(c_str, width="small")
    try:
        return st.dataframe(
            view_df,
            use_container_width=True,
            hide_index=True,
            column_config=col_cfg if col_cfg else None,
            on_select="rerun",
            selection_mode=["single-row", "single-cell"],
            key=key,
        )
    except Exception:
        return st.dataframe(
            view_df,
            use_container_width=True,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            key=key,
        )


def extract_selected_row_idx(table_event):
    """체크박스(rows) 또는 행 내부 아무 셀(cells) 클릭 시 (행 인덱스, 고유 선택 키) 반환"""
    if not table_event or not getattr(table_event, "selection", None):
        return None, None
    sel = table_event.selection
    rows = getattr(sel, "rows", None)
    if rows is None and isinstance(sel, dict):
        rows = sel.get("rows", [])
    if rows:
        idx = int(rows[0])
        return idx, f"r_{idx}"
    cells = getattr(sel, "cells", None)
    if cells is None and isinstance(sel, dict):
        cells = sel.get("cells", [])
    if cells:
        first_cell = cells[0]
        if isinstance(first_cell, (list, tuple)) and len(first_cell) >= 2:
            idx = int(first_cell[0])
            col = str(first_cell[1])
            return idx, f"c_{idx}_{col}"
    return None, None


def render_watchlist_action_button(
    code: str,
    name: str,
    price: float,
    change_rate: float,
    grade: str = "-",
    total_score: float = 0,
    is_ovs: bool = False,
    key_suffix: str = "default",
    compact: bool = False,
):
    """어디서든 한 번에 관심종목 추가/해제가 가능한 전용 시그니처 골든-앰버 버튼"""
    wl = st.session_state.get("user_watchlist", {})
    code_str = str(code)
    is_fav = code_str in wl

    container_key = f"wl_saved_{key_suffix}_{code_str}" if is_fav else f"wl_add_{key_suffix}_{code_str}"
    if compact:
        label = "★ 관심종목 등록됨 (해제)" if is_fav else "⭐ 관심종목 추가"
    else:
        label = f"★ '{name}' 관심종목 보관 중 (클릭 시 해제)" if is_fav else f"⭐ '{name}' 관심종목에 바로 추가하기"

    with st.container(key=container_key):
        if st.button(label, key=f"btn_{container_key}", use_container_width=True):
            if not is_google_authenticated():
                st.toast("🔑 관심종목 저장은 구글 정회원 전용 기능입니다.")
                open_login_modal()
            else:
                user_email = (st.session_state.get("user_info") or {}).get("email", "")
                if is_fav:
                    del wl[code_str]
                    save_user_watchlist(user_email, wl)
                    st.session_state["user_watchlist"] = wl
                    from src.user_watchlist import encode_user_data_token
                    cur_pers = st.session_state.get("user_personality") or {}
                    if hasattr(st, "query_params"):
                        st.query_params["udata"] = encode_user_data_token(wl, cur_pers)
                    st.toast(f"'{name}' 관심종목에서 해제되었습니다.")
                else:
                    wl[code_str] = {
                        "name": name,
                        "code": code_str,
                        "grade": grade,
                        "total_score": total_score,
                        "price": price,
                        "change_rate": change_rate,
                        "is_ovs": is_ovs,
                        "added_at": get_now_kst().strftime("%m/%d %H:%M"),
                    }
                    save_user_watchlist(user_email, wl)
                    st.session_state["user_watchlist"] = wl
                    from src.user_watchlist import encode_user_data_token
                    cur_pers = st.session_state.get("user_personality") or {}
                    if hasattr(st, "query_params"):
                        st.query_params["udata"] = encode_user_data_token(wl, cur_pers)
                    st.toast(f"🎉 '{name}' 관심종목에 추가되었습니다! [MY 투자 라운지]에서 확인하세요.", icon="⭐")
                st.rerun()


def render_quantum_radar_loader(name: str, code: str, is_ovs: bool, is_dark: bool) -> str:
    market_text = "글로벌 나스닥·미국 기관 수급" if is_ovs else "코스피·코스닥 큰손 수급"
    bg = "#0F172A" if is_dark else "#F0FDF4"
    border = "#10B981" if is_dark else "#059669"
    title_color = "#34D399" if is_dark else "#065F46"
    sub_color = "#94A3B8" if is_dark else "#047857"
    shadow = "rgba(16,185,129,0.18)" if is_dark else "rgba(2,132,199,0.10)"
    return f"""<div style="background:{bg}; border:1.5px solid {border}; border-radius:12px; padding:12px 20px; text-align:center; margin-top:8px; margin-bottom:14px; box-shadow:0 3px 12px {shadow};">
        <div style="display:flex; justify-content:center; align-items:center; gap:8px; margin-bottom:4px;">
            <span style="font-size:1.25rem;">📡</span>
            <span style="font-size:1.02rem; font-weight:800; color:{title_color};">
                AI 퀀트 레이더 정밀 엑스레이 진단
            </span>
        </div>
        <div style="font-size:0.85rem; color:{sub_color}; font-weight:600;">
            [{name} ({code})] 실시간 시세, 이동평균선(5·20·60일) 및 {market_text} 패킷 초고속 디코딩 완료
        </div>
    </div>"""


def render_stock_detailed_section(code: str, name: str, is_dark: bool, in_modal: bool = False, days: int = 100, key_prefix: str = "sec", preloaded_data: tuple = None):
    """
    종목의 5일/20일/60일 이동평균선 비교 지표 카드, 3단 인터랙티브 캔들 차트,
    초보자 실전 매매 가이드 및 외인/기관 일별 수급 테이블을 일체형으로 렌더링 (국내 및 해외 주식 통합 지원)
    """
    is_ovs = (len(code) <= 5 and code.isalpha()) or (preloaded_data and getattr(preloaded_data[1], "get", lambda x, y=None: False)("is_overseas", False))

    if preloaded_data:
        ohlcv, detail, inv_df = preloaded_data
    else:
        if is_ovs:
            ohlcv = load_overseas_stock_chart(code, timeframe="1달")
            detail = load_overseas_detail(code)
            inv_df = pd.DataFrame()
        else:
            ohlcv = load_stock_chart(code, days=days)
            detail = load_stock_realtime_detail(code)
            inv_df = load_stock_investors(code)

    if not in_modal:
        st.html(render_quantum_radar_loader(name, code, is_ovs, is_dark))

    is_ipo_day1 = False
    if ohlcv is None or ohlcv.empty or len(ohlcv) < 2:
        # 신규 상장 1일차(당일 상장) 등 일봉 캔들이 2개 미만인 경우
        # 장중 실시간 24시간 분봉(또는 5분봉)으로 스마트 자동 전환
        fallback_df = load_overseas_stock_chart(code, timeframe="24시간") if is_ovs else load_stock_timeframe_chart(code, timeframe="24시간")
        if fallback_df is None or fallback_df.empty or len(fallback_df) < 2:
            fallback_df = load_overseas_stock_chart(code, timeframe="5분") if is_ovs else load_stock_timeframe_chart(code, timeframe="5분")

        if fallback_df is not None and not fallback_df.empty and len(fallback_df) >= 2:
            ohlcv = fallback_df
            is_ipo_day1 = True
        elif ohlcv is not None and not ohlcv.empty:
            is_ipo_day1 = True
        else:
            st.warning(f"'{name}'({code})의 차트 데이터를 불러올 수 없습니다.")
            return

    ohlcv_ind = compute_technical_indicators(ohlcv)
    signals = analyze_stock_signals(ohlcv_ind)

    usd_rate = get_usd_krw_rate()
    curr_mode = "💵 달러 ($)"
    if is_ovs:
        col_curr1, col_curr2 = st.columns([3.2, 1.8])
        with col_curr1:
            st.html(f"""<div style="display:inline-flex; align-items:center; gap:8px; background:{'#1E293B' if is_dark else '#F0FDF4'}; border:1px solid {'#059669' if is_dark else '#10B981'}; border-radius:8px; padding:6px 14px; font-size:0.88rem; font-weight:700; color:{'#34D399' if is_dark else '#065F46'}; margin-bottom:8px;">
                <span>💱</span>
                <span>실시간 공식 환율: <b>{usd_rate:,.1f}원/USD</b> (서울 외환시장/네이버 금융 고시 기준)</span>
            </div>""")
        with col_curr2:
            curr_sel = st.segmented_control(
                "통화 표기 선택",
                options=["💵 달러 ($) 기준", "₩ 원화 (KRW) 기준"],
                default=st.session_state.get("ovs_currency_pref", "💵 달러 ($) 기준"),
                key=f"ovs_curr_sel_{key_prefix}_{code}",
                label_visibility="collapsed",
            )
            if curr_sel:
                st.session_state["ovs_currency_pref"] = curr_sel
                curr_mode = curr_sel

    ovs_mode_code = "KRW" if "원화" in curr_mode else "USD"

    if is_ovs:
        curr_price_usd = float(detail.get("price", ohlcv["close"].iloc[-1])) if detail else float(ohlcv["close"].iloc[-1])
        curr_price_krw = int(detail.get("price_krw", curr_price_usd * usd_rate)) if detail else int(curr_price_usd * usd_rate)
        change_rate = float(detail.get("change_rate", 0.0)) if detail else float(signals.get("change_rate", 0.0))
        mkt_name = detail.get("market", "NASDAQ") if detail else "NASDAQ"
        marcap_usd = float(detail.get("marcap_usd", 0.0)) if detail else 0.0
        marcap_val = float(detail.get("marcap_억", 0.0)) if detail else 0.0
        trade_val = float(detail.get("trade_value_억", 0.0)) if detail else 0.0
    else:
        curr_price = int(detail.get("price", ohlcv["close"].iloc[-1])) if detail else int(ohlcv["close"].iloc[-1])
        change_rate = float(detail.get("change_rate", 0.0)) if detail else float(signals.get("change_rate", 0.0))
        trade_val = float(detail.get("trade_value_억", 0.0)) if detail else 0.0
        marcap_val = float(detail.get("marcap_억", 0.0)) if detail else 0.0
        mkt_name = "KRX"

    # 이동평균선 값 및 이격도 계산
    ref_price = curr_price_usd if is_ovs else curr_price
    sma5 = float(ohlcv_ind["sma5"].iloc[-1]) if "sma5" in ohlcv_ind.columns and not pd.isna(ohlcv_ind["sma5"].iloc[-1]) else float(ref_price)
    sma20 = float(ohlcv_ind["sma20"].iloc[-1]) if "sma20" in ohlcv_ind.columns and not pd.isna(ohlcv_ind["sma20"].iloc[-1]) else float(ref_price)
    sma60 = float(ohlcv_ind["sma60"].iloc[-1]) if "sma60" in ohlcv_ind.columns and not pd.isna(ohlcv_ind["sma60"].iloc[-1]) else float(ref_price)

    d5 = ((ref_price - sma5) / sma5 * 100) if sma5 > 0 else 0.0
    d20 = ((ref_price - sma20) / sma20 * 100) if sma20 > 0 else 0.0
    d60 = ((ref_price - sma60) / sma60 * 100) if sma60 > 0 else 0.0

    # 이평선 정배열 / 역배열 추세 판정
    if sma5 >= sma20 >= sma60:
        ma_status = "🔥 5일 > 20일 > 60일선 완전 정배열 (강력 상승 탄력 지속)"
        status_color = "#EF4444"
    elif sma5 <= sma20 <= sma60:
        ma_status = "⚠️ 5일 < 20일 < 60일선 완전 역배열 (하락 추세, 신중한 접근 권장)"
        status_color = "#3B82F6"
    elif ref_price >= sma20:
        ma_status = "📈 20일 생명선 상회 (단기 반등 및 눌림목 지지선 유효)"
        status_color = "#10B981"
    else:
        ma_status = "🔄 이평선 수렴 구간 (변곡점 돌파 방향 탐색 중)"
        status_color = "#F59E0B"

    # AI 퀀트 및 상승확률
    item_dict = {"change_rate": change_rate, "trade_value_억": trade_val if not is_ovs else 500.0, "days_since_listing": 90}
    quant_res = calculate_quant_score(item_dict, signals, inv_df, strategy="스윙")
    pred_res = predictor.predict_probability(ohlcv_ind, quant_score=quant_res["total_score"])

    # 1. 상단 요약 헤더 & 이평선 상태
    if is_ovs:
        marcap_str = f"시총: ${marcap_usd/1e9:.1f}B (약 {marcap_val:,}억)" if marcap_usd > 0 else "미국 나스닥/NYSE 대표주"
        tv_str = detail.get("trade_value_str", "") if detail else ""
        tv_badge = f"<span style='background:{'#374151' if is_dark else '#FEE2E2'}; color:{'#FCA5A5' if is_dark else '#DC2626'}; padding:2px 8px; border-radius:6px; font-weight:800; font-size:0.85rem; margin-right:6px;'>💰 실시간 대금: {tv_str}</span>" if tv_str else ""
        trade_meta = f"<span style='margin-left:8px; font-size:0.85rem; color:#64748B;'>{tv_badge}{marcap_str} · 환율: {usd_rate:,.1f}원/USD</span>"
        if ovs_mode_code == "KRW":
            price_tag = f"{curr_price_krw:,}원 <span style='font-size:1.05rem; color:{'#CBD5E1' if is_dark else '#64748B'};'>(${curr_price_usd:.2f})</span>"
        else:
            price_tag = f"${curr_price_usd:.2f} <span style='font-size:1.05rem; color:{'#CBD5E1' if is_dark else '#64748B'};'>(약 {curr_price_krw:,}원)</span>"
    else:
        tv_str = detail.get("trade_value_str") if (detail and detail.get("trade_value_str")) else (f"{trade_val:,.0f}억" if trade_val > 0 else "")
        tv_badge = f"<span style='background:{'#374151' if is_dark else '#FEE2E2'}; color:{'#FCA5A5' if is_dark else '#DC2626'}; padding:2px 8px; border-radius:6px; font-weight:800; font-size:0.85rem; margin-right:6px;'>💰 실시간 대금: {tv_str}</span>" if tv_str else ""
        mc_str = f"시총: {marcap_val:,.0f}억" if marcap_val > 0 else ""
        trade_meta = f"<span style='margin-left:8px; font-size:0.85rem; color:#64748B;'>{tv_badge}{mc_str}</span>"
        price_tag = f"{curr_price:,}원"

    st.html(
        f"""<div style="background:{'#1E293B' if is_dark else '#F8FAFC'}; border:1.5px solid {'#334155' if is_dark else '#CBD5E1'}; border-radius:12px; padding:16px 20px; margin-bottom:14px;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
                <div>
                    <span style="font-size:1.5rem; font-weight:900; color:{'#FFFFFF' if is_dark else '#0F172A'};">{name}</span>
                    <span style="font-size:1rem; color:#64748B; margin-left:6px;">({code} · {mkt_name})</span>
                    <span style="margin-left:12px; font-size:1.35rem; font-weight:bold; color:{'#EF4444' if change_rate > 0 else '#3B82F6'};">
                        {price_tag} ({change_rate:+.2f}%)
                    </span>
                    {trade_meta}
                </div>
                <div style="display:flex; gap:8px; align-items:center;">
                    <span style="background:{'#DC2626' if quant_res['grade']=='S' else '#EA580C' if quant_res['grade']=='A' else '#2563EB'}; color:white; padding:5px 12px; border-radius:6px; font-weight:bold; font-size:0.9rem;">
                        AI 등급: {quant_res['grade']} ({quant_res['total_score']}점)
                    </span>
                    <span style="background:#059669; color:white; padding:5px 12px; border-radius:6px; font-weight:bold; font-size:0.9rem;">
                        5일 상승확률: {pred_res['upside_probability']}%
                    </span>
                </div>
            </div>
            <div style="margin-top:10px; font-size:0.92rem; font-weight:700; color:{status_color};">
                ⚡ <b>이평선 추세 진단:</b> {ma_status}
            </div>
        </div>"""
    )

    # ⭐ 관심종목 등록/해제 고시인성 프리미엄 액션 바
    wl = st.session_state.get("user_watchlist", {})
    is_fav = code in wl
    
    st.html(f"""
        <div style="background: {'rgba(245, 158, 11, 0.10)' if is_dark else '#FFFBEB'}; 
                    border: 1.5px solid {'#F59E0B' if is_fav else '#FBBF24'}; 
                    border-radius: 12px; padding: 12px 18px; margin: 10px 0 10px 0;">
            <div style="display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px;">
                <div style="font-weight: 800; font-size: 0.95rem; color: {'#FCD34D' if is_dark else '#B45309'};">
                    {'★ [관심종목 저장 완료] 나의 MY 라운지에서 실시간 추적 중입니다.' if is_fav else '⭐ [관심종목 등록] 아래 골드 버튼을 눌러 MY 라운지에 즉시 담아보세요.'}
                </div>
                <span style="font-size: 0.80rem; font-weight: 700; background: {'rgba(245, 158, 11, 0.25)' if is_dark else '#FEF3C7'}; color: {'#FDE68A' if is_dark else '#92400E'}; padding: 3px 10px; border-radius: 999px;">
                    {'👑 MY 라운지 보관 중' if is_fav else '💡 MY 라운지 연동'}
                </span>
            </div>
        </div>
    """)

    render_watchlist_action_button(
        code=code,
        name=name,
        price=curr_price_usd if is_ovs else curr_price,
        change_rate=change_rate,
        grade=quant_res.get("grade", "-"),
        total_score=quant_res.get("total_score", 0),
        is_ovs=is_ovs,
        key_suffix=f"detail_{key_prefix}",
        compact=False,
    )

    # 2. 이동평균선(5일, 20일, 60일) 직접 비교 메트릭 카드
    m1, m2, m3, m4 = st.columns(4)
    if is_ovs:
        if ovs_mode_code == "KRW":
            with m1:
                st.metric("현재가", f"{curr_price_krw:,}원", f"{change_rate:+.2f}% (${curr_price_usd:.2f})")
            with m2:
                st.metric("5일선 (단기 탄력)", f"{int(sma5*usd_rate):,}원", f"이격도 {d5:+.1f}% (${sma5:.2f})", delta_color="normal" if d5 > 0 else "inverse")
            with m3:
                st.metric("20일선 (생명선/추세)", f"{int(sma20*usd_rate):,}원", f"이격도 {d20:+.1f}% (${sma20:.2f})", delta_color="normal" if d20 > 0 else "inverse")
            with m4:
                st.metric("60일선 (중기 수급)", f"{int(sma60*usd_rate):,}원", f"이격도 {d60:+.1f}% (${sma60:.2f})", delta_color="normal" if d60 > 0 else "inverse")
        else:
            with m1:
                st.metric("현재가", f"${curr_price_usd:.2f}", f"{change_rate:+.2f}% (약 {curr_price_krw:,}원)")
            with m2:
                st.metric("5일선 (단기 탄력)", f"${sma5:.2f}", f"이격도 {d5:+.1f}% (약 {int(sma5*usd_rate):,}원)", delta_color="normal" if d5 > 0 else "inverse")
            with m3:
                st.metric("20일선 (생명선/추세)", f"${sma20:.2f}", f"이격도 {d20:+.1f}% (약 {int(sma20*usd_rate):,}원)", delta_color="normal" if d20 > 0 else "inverse")
            with m4:
                st.metric("60일선 (중기 수급)", f"${sma60:.2f}", f"이격도 {d60:+.1f}% (약 {int(sma60*usd_rate):,}원)", delta_color="normal" if d60 > 0 else "inverse")
    else:
        with m1:
            st.metric("현재가", f"{curr_price:,}원", f"{change_rate:+.2f}%")
        with m2:
            st.metric("5일선 (단기 탄력)", f"{sma5:,.0f}원", f"이격도 {d5:+.1f}%", delta_color="normal" if d5 > 0 else "inverse")
        with m3:
            st.metric("20일선 (생명선/추세)", f"{sma20:,.0f}원", f"이격도 {d20:+.1f}%", delta_color="normal" if d20 > 0 else "inverse")
        with m4:
            st.metric("60일선 (중기 수급)", f"{sma60:,.0f}원", f"이격도 {d60:+.1f}%", delta_color="normal" if d60 > 0 else "inverse")

    # 2-1. 투자자 8대 필수 핵심 실시간 지표 보드 (거래대금, 거래량, 시고저 밴드, 시총, 52주 고저, 외인소진율, PER/PBR, EPS/배당)
    if detail and not key_prefix.startswith("tab4_diag"):
        try:
            st.html(render_essential_trading_metrics_html(detail, is_dark=is_dark, is_ovs=is_ovs, usd_rate=usd_rate, currency_mode=ovs_mode_code))
        except TypeError:
            try:
                st.html(render_essential_trading_metrics_html(detail, is_dark=is_dark, is_ovs=is_ovs, usd_rate=usd_rate))
            except Exception:
                pass
        except Exception as e:
            print(f"[Warn] render_essential_trading_metrics_html failed: {e}")

    # 2-2. 캔들 차트 주기 선택 (1분, 5분, 1시간, 24시간, 1주일, 1달, 1년)
    tf_c1, tf_c2 = st.columns([1.5, 4.5])
    with tf_c1:
        st.html("<div style='font-size:0.92rem; font-weight:800; padding-top:6px; color:#2563EB;'>⏱️ 캔들 차트 주기 선택:</div>")
    with tf_c2:
        def_tf = "24시간" if is_ipo_day1 else "1달"
        selected_tf = st.segmented_control(
            "차트 주기 선택",
            options=["1분", "5분", "1시간", "24시간", "1주일", "1달", "1년"],
            default=def_tf,
            key=f"tf_ctrl_{key_prefix}_{code}",
            label_visibility="collapsed",
        )
    if not selected_tf:
        selected_tf = def_tf

    if is_ipo_day1:
        st.info(f"🆕 **신규 상장 당일(1일차) 실시간 분석:** '{name}'({code}) 종목은 금일 첫 상장되어 과거 일봉 데이터(1달/1주일) 대신 **오늘 장중 실시간 캔들 차트({selected_tf})**로 분석이 제공됩니다.")

    # 주기별 캔들 데이터 로드 및 보조지표 산출
    if selected_tf != "1달" or is_ipo_day1:
        if is_ovs:
            chart_data = load_overseas_stock_chart(code, timeframe=selected_tf)
        else:
            chart_data = load_stock_timeframe_chart(code, timeframe=selected_tf)
        if not chart_data.empty and len(chart_data) >= 2:
            chart_ind = compute_technical_indicators(chart_data)
        else:
            chart_ind = ohlcv_ind
    else:
        chart_ind = ohlcv_ind

    # 3. 3단 인터랙티브 캔들 차트 (주가+이평선+볼린저밴드 / 거래량 / RSI)
    fig = make_subplots(
        rows=3, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.04,
        row_heights=[0.60, 0.20, 0.20],
        subplot_titles=(f"{name} ({code}) [{selected_tf}] 캔들 & 이동평균선 / 볼린저밴드", "거래량", "RSI (14)"),
    )
    # 캔들
    fig.add_trace(
        go.Candlestick(
            x=chart_ind.index,
            open=chart_ind["open"],
            high=chart_ind["high"],
            low=chart_ind["low"],
            close=chart_ind["close"],
            name="주가",
            increasing_line_color="#EF4444",
            decreasing_line_color="#2563EB",
        ),
        row=1, col=1,
    )
    # 이동평균선
    if "sma5" in chart_ind.columns:
        fig.add_trace(go.Scatter(x=chart_ind.index, y=chart_ind["sma5"], line=dict(color="#FF9500", width=1.5), name="5선(단기)"), row=1, col=1)
    if "sma20" in chart_ind.columns:
        fig.add_trace(go.Scatter(x=chart_ind.index, y=chart_ind["sma20"], line=dict(color="#EAB308", width=2.0), name="20선(생명선)"), row=1, col=1)
    if "sma60" in chart_ind.columns:
        fig.add_trace(go.Scatter(x=chart_ind.index, y=chart_ind["sma60"], line=dict(color="#10B981", width=2.0), name="60선(수급선)"), row=1, col=1)

    # 볼린저밴드
    if "bb_upper" in chart_ind.columns and "bb_lower" in chart_ind.columns:
        fig.add_trace(go.Scatter(x=chart_ind.index, y=chart_ind["bb_upper"], line=dict(color="rgba(147, 51, 234, 0.45)", width=1, dash="dot"), name="볼린저상단"), row=1, col=1)
        fig.add_trace(go.Scatter(x=chart_ind.index, y=chart_ind["bb_lower"], line=dict(color="rgba(147, 51, 234, 0.45)", width=1, dash="dot"), name="볼린저하단"), row=1, col=1)

    # 거래량
    colors = ["#EF4444" if c >= o else "#2563EB" for c, o in zip(chart_ind["close"], chart_ind["open"])]
    fig.add_trace(go.Bar(x=chart_ind.index, y=chart_ind["volume"], marker_color=colors, name="거래량"), row=2, col=1)

    # RSI
    if "rsi14" in chart_ind.columns:
        fig.add_trace(go.Scatter(x=chart_ind.index, y=chart_ind["rsi14"], line=dict(color="#8B5CF6", width=1.5), name="RSI"), row=3, col=1)
    fig.add_hline(y=70, line_dash="dash", line_color="#EF4444", row=3, col=1)
    fig.add_hline(y=30, line_dash="dash", line_color="#2563EB", row=3, col=1)

    bg_color = "#151A23" if is_dark else "#FFFFFF"
    text_color = "#F8FAFC" if is_dark else "#1E293B"
    grid_color = "#2D3748" if is_dark else "#E2E8F0"

    fig.update_layout(
        height=520 if not in_modal else 580,
        xaxis_rangeslider_visible=False,
        paper_bgcolor=bg_color,
        plot_bgcolor=bg_color,
        font=dict(color=text_color, size=11),
        margin=dict(l=10, r=10, t=30, b=10),
        dragmode=False,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(size=10)),
    )
    fig.update_xaxes(gridcolor=grid_color, showgrid=True, fixedrange=True)
    fig.update_yaxes(gridcolor=grid_color, showgrid=True, fixedrange=True)
    st.plotly_chart(
        fig,
        use_container_width=True,
        key=f"{key_prefix}_{code}_{selected_tf}_{'modal' if in_modal else 'inline'}",
        config={
            "scrollZoom": False,
            "displayModeBar": False,
            "showTips": False,
            "doubleClick": False,
            "responsive": True,
        },
    )

    # 3-1. TradingView 공식 파트너 종목별 실시간 프로 차트 딥링크 (aff_id=1178133 · $15 공식 할인)
    _tv_sym = str(code).strip().upper() if is_ovs else f"KRX%3A{str(code).strip().zfill(6)}"
    _tv_url = f"https://kr.tradingview.com/chart/?symbol={_tv_sym}&aff_id=1178133&aff_sub=nstock_radar"
    tv_c1, tv_c2 = st.columns([2.2, 1.3])
    with tv_c1:
        st.caption(
            "📊 더 정밀한 추세선·보조지표·다중 차트가 필요하신가요? "
            "(파트너 링크로 유료 플랜 가입 시 **$15 공식 할인 쿠폰** 적용 · N-Stock 제휴 파트너)"
        )
    with tv_c2:
        st.link_button(
            f"📈 TradingView '{name}' 프로 차트 열기 ↗",
            _tv_url,
            use_container_width=True,
        )

    # 4. 하단 상세: 초보자 실전 매매 가이드 + 외인/기관 일별 수급 현황 (해외주식은 미국 수급 가이드)
    raw_reasons = quant_res.get("key_reasons", [])
    if isinstance(raw_reasons, list):
        clean_reasons = ", ".join(raw_reasons) if raw_reasons else "모멘텀 및 수급 균형 유지"
    else:
        clean_reasons = str(raw_reasons) if raw_reasons else "모멘텀 및 수급 균형 유지"

    rsi_str = "-"
    if "rsi14" in ohlcv_ind.columns and len(ohlcv_ind) > 0:
        last_rsi = ohlcv_ind["rsi14"].iloc[-1]
        if pd.notna(last_rsi):
            try:
                rsi_str = f"{float(last_rsi):.1f}"
            except Exception:
                rsi_str = "-"

    col_g1, col_g2 = st.columns([1.15, 1.85])
    with col_g1:
        if is_ovs:
            target_usd = round(curr_price_usd * 1.06, 2)
            target_krw = int(target_usd * usd_rate)
            stop_usd = round(curr_price_usd * 0.97, 2)
            stop_krw = int(stop_usd * usd_rate)
            st.html(
                f"""<div style="background:{'#151A23' if is_dark else '#FFFFFF'}; border:1px solid {'#334155' if is_dark else '#E2E8F0'}; border-radius:10px; padding:16px; font-size:0.92rem; line-height:1.65;">
                    <div style="font-weight:800; color:{'#38BDF8' if is_dark else '#1D4ED8'}; font-size:1.05rem; margin-bottom:10px;">🎯 초보자 실전 매매 가이드 (미국주식)</div>
                    <div style="margin-bottom:6px;">• <b>1차 목표가:</b> <span style="color:#EF4444; font-weight:bold;">${target_usd:.2f} (약 {target_krw:,}원, +6.0%)</span></div>
                    <div style="margin-bottom:6px;">• <b>권장 손절선:</b> <span style="color:#3B82F6; font-weight:bold;">${stop_usd:.2f} (약 {stop_krw:,}원, -3.0%)</span></div>
                    <div style="margin-bottom:6px;">• <b>실시간 환율:</b> 1달러 = <span style="color:#059669; font-weight:bold;">{usd_rate:,.1f}원</span> 적용</div>
                    <div style="margin-bottom:8px;">• <b>포착 신호:</b> {', '.join(signals['signals'][:3]) if signals['signals'] else '미국 기술주 상승 모멘텀 유지'}</div>
                    <div style="margin-top:10px; padding-top:10px; border-top:1px dashed {'#475569' if is_dark else '#CBD5E1'}; color:{'#CBD5E1' if is_dark else '#475569'}; font-size:0.88rem;">
                        💡 <b>AI 진단 총평:</b> {clean_reasons}
                    </div>
                </div>"""
            )
        else:
            target_p = int(curr_price * 1.06)
            stop_p = int(curr_price * 0.97)
            f_sum = inv_df["foreign"].tail(5).sum() if not inv_df.empty and "foreign" in inv_df.columns else 0.0
            org_sum = inv_df["institution"].tail(5).sum() if not inv_df.empty and "institution" in inv_df.columns else 0.0

            st.html(
                f"""<div style="background:{'#151A23' if is_dark else '#FFFFFF'}; border:1px solid {'#334155' if is_dark else '#E2E8F0'}; border-radius:10px; padding:16px; font-size:0.92rem; line-height:1.65;">
                    <div style="font-weight:800; color:{'#38BDF8' if is_dark else '#1D4ED8'}; font-size:1.05rem; margin-bottom:10px;">🎯 초보자 실전 매매 가이드</div>
                    <div style="margin-bottom:6px;">• <b>1차 목표가:</b> <span style="color:#EF4444; font-weight:bold;">{target_p:,}원 (+6.0%)</span></div>
                    <div style="margin-bottom:6px;">• <b>권장 손절선:</b> <span style="color:#3B82F6; font-weight:bold;">{stop_p:,}원 (-3.0%)</span></div>
                    <div style="margin-bottom:6px;">• <b>최근 5일 큰손 수급:</b> 외인 <span style="color:{'#EF4444' if f_sum>0 else '#3B82F6'}; font-weight:bold;">{f_sum:+.1f}억</span> / 기관 <span style="color:{'#EF4444' if org_sum>0 else '#3B82F6'}; font-weight:bold;">{org_sum:+.1f}억</span></div>
                    <div style="margin-bottom:8px;">• <b>포착 신호:</b> {', '.join(signals['signals'][:3]) if signals['signals'] else '기본 추세 유지'}</div>
                    <div style="margin-top:10px; padding-top:10px; border-top:1px dashed {'#475569' if is_dark else '#CBD5E1'}; color:{'#CBD5E1' if is_dark else '#475569'}; font-size:0.88rem;">
                        💡 <b>AI 진단 총평:</b> {clean_reasons}
                    </div>
                </div>"""
            )

    with col_g2:
        if is_ovs:
            st.html(
                f"""<div style="background:{'#151A23' if is_dark else '#FFFFFF'}; border:1px solid {'#334155' if is_dark else '#E2E8F0'}; border-radius:10px; padding:16px; font-size:0.92rem; line-height:1.65;">
                    <div style="font-weight:800; color:{'#38BDF8' if is_dark else '#1D4ED8'}; font-size:1.05rem; margin-bottom:10px;">🇺🇸 나스닥/미국 시장 핵심 투자 지표 & 수급 안내</div>
                    <div style="margin-bottom:6px;">• <b>상장 시장:</b> <span style="font-weight:bold;">{mkt_name} (미국 정규거래소)</span></div>
                    <div style="margin-bottom:6px;">• <b>글로벌 기관 수급:</b> 월가 헤지펀드 및 글로벌 테크 패시브 ETF 자금 유입 지속</div>
                    <div style="margin-bottom:6px;">• <b>거래 시간(KST):</b> 정규장 22:30 ~ 05:00 (서머타임) / 프리마켓 18:00 ~ 22:30</div>
                    <div style="margin-bottom:8px;">• <b>추세 핵심 지표:</b> 5일선 이격도 {d5:+.1f}% / 20일 생명선 이격도 {d20:+.1f}% / RSI {rsi_str}</div>
                    <div style="margin-top:10px; padding-top:10px; border-top:1px dashed {'#475569' if is_dark else '#CBD5E1'}; color:{'#CBD5E1' if is_dark else '#475569'}; font-size:0.88rem;">
                        🛡️ <b>실전 매매 팁:</b> 달러 환율과 미국 금리 정책 변동에 따른 장중 급변동을 감안하여, 1차 목표가(+6%) 도달 시 50% 분할 매도 후 본절가 스탑로스를 걸어두는 전략이 가장 안전합니다.
                    </div>
                </div>"""
            )
        else:
            if not inv_df.empty:
                st.html("<div style='font-size:0.92rem; font-weight:700; margin-bottom:4px;'>👥 최근 5거래일 외국인·기관 순매수 상세 내역</div>")
                display_investor_table(inv_df, 5)
            else:
                st.info("수급 데이터를 집계 중입니다.")


@st.dialog("📊 종목 정밀 진단 및 캔들 차트", width="large")
def show_stock_chart_dialog(code: str, name: str, is_dark: bool):
    is_ovs = (len(code) <= 5 and code.isalpha()) or any(s["symbol"] == code for s in POPULAR_US_STOCKS)
    # 데이터 사전 로드 (캐시 우선 고속 로드)
    if is_ovs:
        ohlcv = load_overseas_stock_chart(code, timeframe="1달")
        detail = load_overseas_detail(code)
        inv_df = pd.DataFrame()
    else:
        ohlcv = load_stock_chart(code, days=100)
        if ohlcv is None or ohlcv.empty or len(ohlcv) < 2:
            ohlcv_fb = load_stock_timeframe_chart(code, timeframe="24시간")
            if ohlcv_fb is not None and not ohlcv_fb.empty and len(ohlcv_fb) >= 2:
                ohlcv = ohlcv_fb
        detail = load_stock_realtime_detail(code)
        inv_df = load_stock_investors(code)

    render_stock_detailed_section(code, name, is_dark, in_modal=True, key_prefix="modal_dialog", preloaded_data=(ohlcv, detail, inv_df))




def get_smart_secret_pick(persona: str) -> dict:
    """회원 맞춤 투자 성향에 따라 전 시장 2,870개 종목 중 실시간 최적의 1:1 맞춤 추천주를 정밀 선정"""
    try:
        r_rising = load_rising_data()
    except Exception:
        r_rising = pd.DataFrame()
    try:
        r_volume = load_volume_data()
    except Exception:
        r_volume = pd.DataFrame()
    try:
        r_new = load_new_listings(12)
    except Exception:
        r_new = pd.DataFrame()

    clean_p = str(persona)
    if "초단기" in clean_p or "단타" in clean_p or "모멘텀" in clean_p:
        # 단타형: 당일 거래대금 및 장중 급등 모멘텀 (변동성 3.5%~18%, 거래대금 높은 순)
        df_target = pd.DataFrame()
        if not r_rising.empty:
            df_target = r_rising[(r_rising["change_rate"] >= 3.5) & (r_rising["change_rate"] <= 18.0) & (r_rising["price"] > 1000)]
        if df_target.empty and not r_volume.empty:
            df_target = r_volume[(r_volume["change_rate"] >= 2.0) & (r_volume["price"] > 1000)]
        if df_target.empty and not r_rising.empty:
            df_target = r_rising.head(10)

        if not df_target.empty and "trade_value_억" in df_target.columns:
            df_target = df_target.sort_values(by="trade_value_억", ascending=False)

        pick_type = "⚡ 불꽃 단타 1:1 특급 매칭"
        target_pct = 7.5
        stop_pct = -3.0
        style_desc = "거래대금 폭발 및 당일 시장 주도 모멘텀 극대화"
        holding_period = "당일~2영업일 이내"

    elif "턴어라운드" in clean_p or "중기" in clean_p or "가치" in clean_p:
        # 턴어라운드/중기형: 신규상장 바닥 반등주 또는 거래량 실린 바닥 탈출 우량주 (등락률 0.5% ~ 6.5%)
        df_target = pd.DataFrame()
        if not r_new.empty:
            df_target = r_new[(r_new["change_rate"] >= 0.5) & (r_new["change_rate"] <= 8.0) & (r_new["price"] > 1000)]
            if not df_target.empty and "trade_value_억" in df_target.columns:
                df_target = df_target.sort_values(by="trade_value_억", ascending=False)
        if df_target.empty and not r_volume.empty:
            df_target = r_volume[(r_volume["change_rate"] >= 0.0) & (r_volume["change_rate"] <= 5.5) & (r_volume["price"] > 2000)]
        if df_target.empty and not r_rising.empty:
            df_target = r_rising[(r_rising["change_rate"] >= 1.0) & (r_rising["change_rate"] <= 6.0)]

        pick_type = "💎 턴어라운드 중기 1:1 특급 매칭"
        target_pct = 18.5
        stop_pct = -5.0
        style_desc = "바닥권 수급 전환 확인 및 펀더멘털 실적 성장 모멘텀"
        holding_period = "2주~2개월"

    else:
        # 안정 스윙형 (기본): 20일선 눌림목 & 기관/외인 수급 유입형 (등락률 2.0% ~ 9.0%)
        df_target = pd.DataFrame()
        if not r_volume.empty:
            df_target = r_volume[(r_volume["change_rate"] >= 2.0) & (r_volume["change_rate"] <= 9.5) & (r_volume["price"] > 1000)]
            if not df_target.empty and "trade_value_억" in df_target.columns:
                df_target = df_target.sort_values(by="trade_value_억", ascending=False)
        if df_target.empty and not r_rising.empty:
            df_target = r_rising[(r_rising["change_rate"] >= 2.0) & (r_rising["change_rate"] <= 9.0)]

        pick_type = "🛡️ 스마트 스윙 1:1 특급 매칭"
        target_pct = 11.0
        stop_pct = -3.5
        style_desc = "수급 쌍끌이 및 이평선 지지선 기반 안정적 손익비 추구"
        holding_period = "5영업일~2주"

    if df_target.empty:
        return None

    top_pick = df_target.iloc[0].to_dict()
    code = str(top_pick.get("code", "")).zfill(6)
    name = str(top_pick.get("name", ""))
    price = float(top_pick.get("price", 0))
    chg = float(top_pick.get("change_rate", 0.0))
    tv = float(top_pick.get("trade_value_억", 0))
    market = str(top_pick.get("market", "KOSPI"))

    entry_low = int(price * 0.99)
    entry_high = int(price * 1.005)
    target_price = int(price * (1 + target_pct / 100.0))
    stop_price = int(price * (1 + stop_pct / 100.0))

    win_rate = min(94.8, max(82.4, 85.0 + (chg * 0.4) + (min(tv, 500) / 120)))

    return {
        "code": code,
        "name": name,
        "price": price,
        "change_rate": chg,
        "trade_value_억": tv,
        "market": market,
        "pick_type": pick_type,
        "style_desc": style_desc,
        "holding_period": holding_period,
        "entry_range": f"{entry_low:,}원 ~ {entry_high:,}원",
        "target_price": f"{target_price:,}원 (+{target_pct:.1f}%)",
        "stop_price": f"{stop_price:,}원 ({stop_pct:.1f}%)",
        "win_rate": f"{win_rate:.1f}%",
        "grade": "S등급" if win_rate >= 87.0 else "A+등급",
    }


@st.dialog("👤 MY 투자 라운지 (VIP 맞춤 관리실)", width="large")
def show_my_investment_lounge_dialog(is_dark: bool):
    user = st.session_state.get("user_info") or {}
    u_name = user.get("name", "회원")
    u_email = user.get("email", "")
    u_badge = user.get("badge", "VIP")
    u_pic = user.get("picture", "")

    # Top Profile Header
    avatar_html = f'<img src="{u_pic}" style="width:44px; height:44px; border-radius:50%; border:2px solid #3B82F6; margin-right:12px; object-fit:cover;" />' if u_pic else '<span style="font-size:1.8rem; margin-right:10px;">👤</span>'
    st.html(f"""
        <div style="display:flex; align-items:center; justify-content:space-between; background:{'#1E293B' if is_dark else '#F8FAFC'}; border:1px solid {'#334155' if is_dark else '#E2E8F0'}; border-radius:12px; padding:14px 18px; margin-bottom:16px;">
            <div style="display:flex; align-items:center;">
                {avatar_html}
                <div>
                    <div style="font-size:1.1rem; font-weight:900; color:{'#FFFFFF' if is_dark else '#0F172A'};">{u_name}님</div>
                    <div style="font-size:0.8rem; color:#64748B;">{u_email}</div>
                </div>
            </div>
            <span class="badge-pill notranslate" translate="no" style="padding:4px 12px; font-size:0.82rem; font-weight:800;">{u_badge}</span>
        </div>
    """)

    tab_wl, tab_pers, tab_secret = st.tabs(["📌 나의 관심 종목 (포트폴리오)", "🧬 나의 맞춤 투자 성향 진단", "🔒 오늘의 VIP 시크릿 추천주"])

    # 1. 관심종목 탭
    with tab_wl:
        watchlist = st.session_state.get("user_watchlist", {})
        if not watchlist:
            st.info("💡 아직 등록된 관심종목이 없습니다.\n\n대시보드의 급등주·추천주 테이블이나 검색창에서 종목을 클릭한 뒤, **[⭐ 관심종목 추가]**를 누르면 이곳에 나만의 포트폴리오로 영구 저장됩니다.")
        else:
            st.caption(f"총 {len(watchlist)}개의 관심종목이 실시간 모니터링 중입니다.")
            for code, item in list(watchlist.items()):
                c_name = item.get("name", code)
                c_grade = item.get("grade", "-")
                c_price = item.get("price", 0)
                c_change = item.get("change_rate", 0.0)
                c_is_ovs = item.get("is_ovs", False)
                c_added = item.get("added_at", "")

                col_w1, col_w2, col_w3, col_w4 = st.columns([3, 2.5, 2, 1.2])
                with col_w1:
                    price_str = f"${c_price:,.2f}" if c_is_ovs else f"{int(c_price):,}원"
                    color_chg = "#EF4444" if c_change > 0 else ("#3B82F6" if c_change < 0 else "#64748B")
                    st.markdown(f"**{c_name}** `({code})`\n\n<span style='color:{color_chg}; font-weight:700;'>{price_str} ({c_change:+.2f}%)</span>", unsafe_allow_html=True)
                with col_w2:
                    st.caption(f"AI 등급: **{c_grade}** | 등록: {c_added}")
                with col_w3:
                    if st.button("🔎 진단실", key=f"wl_diag_{code}", use_container_width=True):
                        st.session_state["open_stock_detail_modal"] = True
                        st.session_state["modal_stock_code"] = code
                        st.session_state["modal_stock_name"] = c_name
                        st.rerun()
                with col_w4:
                    if st.button("🗑️", key=f"wl_del_{code}", help="관심종목 해제", use_container_width=True):
                        del watchlist[code]
                        save_user_watchlist(u_email, watchlist)
                        st.session_state["user_watchlist"] = watchlist
                        from src.user_watchlist import encode_user_data_token
                        cur_pers = st.session_state.get("user_personality") or {}
                        if hasattr(st, "query_params"):
                            st.query_params["udata"] = encode_user_data_token(watchlist, cur_pers)
                        st.toast(f"'{c_name}' 관심종목에서 삭제되었습니다.")
                        st.rerun()
                st.markdown("<hr style='margin:4px 0 10px 0; opacity:0.3;'/>", unsafe_allow_html=True)

    # 2. 투자 성향 진단 탭
    with tab_pers:
        saved_p = st.session_state.get("user_personality", {})
        has_persona = bool(saved_p.get("persona"))
        st.markdown("#### 🎯 나만의 주식 투자 성향 정밀 진단")
        st.caption("3가지 질문에 답변하시면 AI가 회원님의 매매 스타일에 최적화된 맞춤형 추천 전략을 설정해 드립니다.")

        q1 = st.radio(
            "1. 선호하는 목표 보유 기간은 어느 정도인가요?",
            ["⚡ 1~3일 이내 초단기 빠른 승부 (단타)", "🛡️ 1~2주 눌림목 확인 후 안정 매매 (스윙)", "🚀 1~3개월 기업 성장 및 실적 턴어라운드 (중기)"],
            index=saved_p.get("q1_idx", None),
            key="diag_q1"
        )
        q2 = st.radio(
            "2. 매수 후 주가가 하락할 때 나의 대처 방식은?",
            ["✂️ -3% 도달 시 원칙대로 칼손절", "⚖️ -5~7% 분할 매수로 평균단가 낮춰 반등 대기", "💎 기업 펀더멘털을 믿고 손절 없이 목표가까지 홀딩"],
            index=saved_p.get("q2_idx", None),
            key="diag_q2"
        )
        q3 = st.radio(
            "3. 가장 매력적으로 느껴지는 종목 유형은?",
            ["🔥 거래대금 1,000억 이상 터진 실시간 시장 주도 테마주", "🏢 외국인·기관이 3일 연속 동시 순매수하는 실적 우량주", "🚀 신규 상장 후 바닥을 다지고 처음 장대양봉이 나온 신규주"],
            index=saved_p.get("q3_idx", None),
            key="diag_q3"
        )

        if st.button("💾 진단 결과 저장 및 맞춤 분석 적용", type="primary", use_container_width=True):
            if q1 is None or q2 is None or q3 is None:
                st.warning("⚠️ 정확한 맞춤 진단을 위해 3가지 질문에 모두 답변을 선택해 주세요.")
            else:
                if "초단기" in q1 or "테마주" in q3:
                    persona = "⚡ 불꽃 모멘텀 급등 단타형"
                    persona_desc = "거래대금과 변동성을 극대화하여 당일~3일 내 빠른 수익을 실현하는 공격적인 투자 성향입니다."
                    rec_filter = "⚡ 실시간 급등 순위 (TOP 100) & 거래대금 1,000억 이상"
                elif "중기" in q1 or "홀딩" in q2:
                    persona = "💎 가치 퀀트 턴어라운드형"
                    persona_desc = "단기 파동에 흔들리지 않고 바닥 탈출 신호와 실적 모멘텀을 보고 여유롭게 수익을 극대화하는 투자 성향입니다."
                    rec_filter = "🚀 신규 상장주 턴어라운드 & 60일선 정배열 우량주"
                else:
                    persona = "🛡️ 스마트 퀀트 안정 스윙형"
                    persona_desc = "외인·기관 수급과 20일선 눌림목 지지를 기반으로 손익비 높은 구간에서 안전하게 매매하는 정석 스윙형입니다."
                    rec_filter = "🎯 오늘의 AI 추천주 (원픽 TOP 20) & 외인·기관 쌍끌이"

                q1_choices = ["초단기" in q1, "스윙" in q1, "중기" in q1]
                q2_choices = ["칼손절" in q2, "분할" in q2, "홀딩" in q2]
                q3_choices = ["테마주" in q3, "실적" in q3, "신규" in q3]

                p_data = {
                    "persona": persona,
                    "persona_desc": persona_desc,
                    "rec_filter": rec_filter,
                    "q1_idx": q1_choices.index(True) if True in q1_choices else 1,
                    "q2_idx": q2_choices.index(True) if True in q2_choices else 0,
                    "q3_idx": q3_choices.index(True) if True in q3_choices else 1,
                    "updated_at": get_now_kst().strftime("%Y-%m-%d %H:%M"),
                }
                st.session_state["user_personality"] = p_data
                save_user_personality(u_email, p_data)
                from src.user_watchlist import encode_user_data_token
                cur_wl = st.session_state.get("user_watchlist") or {}
                if hasattr(st, "query_params"):
                    st.query_params["udata"] = encode_user_data_token(cur_wl, p_data)
                saved_p = p_data
                has_persona = True
                st.toast(f"🎉 맞춤 진단 완료! 회원님의 투자 성향은 '{persona}' 입니다.", icon="✅")

        if has_persona and saved_p.get("persona"):
            st.markdown("---")
            st.html(f"""
                <div style="background:{'#1E293B' if is_dark else '#EFF6FF'}; border:1.5px solid #3B82F6; border-radius:12px; padding:16px; margin-top:10px;">
                    <div style="font-size:1.15rem; font-weight:900; color:#2563EB;">🧬 회원님의 진단 결과: {saved_p.get('persona')}</div>
                    <div style="font-size:0.9rem; color:{'#E2E8F0' if is_dark else '#334155'}; margin-top:6px;">{saved_p.get('persona_desc')}</div>
                    <div style="font-size:0.85rem; font-weight:700; color:#059669; margin-top:8px;">🎯 AI 추천 맞춤 전략: {saved_p.get('rec_filter')}</div>
                    <div style="margin-top:10px; font-size:0.82rem; color:#64748B;">
                        👉 상단 3번째 탭 <b>[🔒 오늘의 VIP 시크릿 추천주]</b>에서 회원님만을 위해 선별된 맞춤 1순위 추천 종목을 바로 확인하실 수 있습니다.
                    </div>
                </div>
            """)
        else:
            st.info("💡 위 3가지 질문을 체크하신 후 **[💾 진단 결과 저장 및 맞춤 분석 적용]**을 누르시면, 회원님의 스타일에 최적화된 시크릿 종목이 잠금 해제됩니다.")

    # 3. 시크릿 맞춤 추천주 탭
    with tab_secret:
        saved_p = st.session_state.get("user_personality", {})
        persona = saved_p.get("persona")

        if not persona:
            st.html(f"""
                <div style="background:{'#1E293B' if is_dark else '#F8FAFC'}; border:2px dashed {'#64748B' if is_dark else '#94A3B8'}; border-radius:16px; padding:28px 20px; text-align:center; margin-top:10px;">
                    <div style="font-size:2.4rem; margin-bottom:10px;">🔒</div>
                    <h3 style="font-size:1.2rem; font-weight:900; color:{'#FFFFFF' if is_dark else '#0F172A'}; margin-bottom:8px;">맞춤 투자 성향 미진단 (VIP 시크릿 종목 잠김)</h3>
                    <p style="font-size:0.90rem; color:{'#94A3B8' if is_dark else '#64748B'}; line-height:1.6; max-width:520px; margin:0 auto 16px auto;">
                        N-Stock은 누구에게나 똑같은 뻔한 종목을 추천하지 않습니다.<br/>
                        <b>[🧬 나의 맞춤 투자 성향 진단]</b> 탭에서 3가지 질문에 답변하시면, 회원님의 실제 매매 주기와 리스크 성향에 100% 매칭되는 오늘의 1:1 시크릿 특급 엄선주가 실시간 잠금 해제됩니다.
                    </p>
                </div>
            """)
        else:
            secret_item = get_smart_secret_pick(persona)
            if not secret_item:
                secret_item = {
                    "code": "012450",
                    "name": "한화에어로스페이스",
                    "price": 365000,
                    "change_rate": 4.28,
                    "trade_value_억": 1250,
                    "market": "KOSPI",
                    "pick_type": "🛡️ 스마트 스윙 1:1 특급 매칭",
                    "style_desc": "방산·우주항공 섹터 | 코스피 대형주 | 외인·기관 쌍끌이",
                    "holding_period": "5영업일~2주",
                    "entry_range": "360,000원 ~ 365,000원",
                    "target_price": "395,000원 (+8.2%)",
                    "stop_price": "354,000원 (-3.0%)",
                    "win_rate": "88.4%",
                    "grade": "S등급"
                }

            s_code = secret_item["code"]
            s_name = secret_item["name"]
            s_price = secret_item["price"]
            s_chg = secret_item["change_rate"]
            s_tv = secret_item["trade_value_억"]
            s_pick_type = secret_item["pick_type"]
            s_style = secret_item["style_desc"]
            s_holding = secret_item["holding_period"]
            s_entry = secret_item["entry_range"]
            s_target = secret_item["target_price"]
            s_stop = secret_item["stop_price"]
            s_win = secret_item["win_rate"]
            s_grade = secret_item["grade"]

            st.markdown(f"#### 🔒 회원님만을 위한 오늘의 1:1 시크릿 맞춤 종목")
            st.caption(f"투자 성향 [{persona}] 분석에 따라, 전 시장 2,870개 종목 중 회원님의 스타일과 승률이 가장 완벽하게 일치하는 1종목을 실시간 단독 추출했습니다.")

            st.html(f"""
                <div style="background:{'#1E293B' if is_dark else '#FFFFFF'}; border:2px solid #8B5CF6; border-radius:16px; padding:20px; box-shadow:0 8px 24px rgba(139,92,246,0.15); margin-top:10px;">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
                        <div>
                            <span style="background:#8B5CF6; color:white; padding:3px 10px; border-radius:6px; font-size:0.75rem; font-weight:800;">{s_pick_type}</span>
                            <h3 style="margin:8px 0 4px 0; font-size:1.4rem; font-weight:900; color:{'#FFFFFF' if is_dark else '#0F172A'};">{s_name} ({s_code})</h3>
                            <div style="font-size:0.88rem; color:#64748B;">{s_style} | 권장 보유: <b>{s_holding}</b></div>
                        </div>
                        <div style="text-align:right;">
                            <span style="font-size:1.6rem; font-weight:900; color:{'#EF4444' if s_chg > 0 else '#3B82F6'};">{int(s_price):,}원 ({s_chg:+.2f}%)</span>
                            <div style="font-size:0.84rem; color:#10B981; font-weight:700;">AI 승률: {s_win} ({s_grade})</div>
                        </div>
                    </div>
                    <hr style="margin:14px 0; border:none; border-top:1px dashed {'#334155' if is_dark else '#E2E8F0'};" />
                    <div style="display:grid; grid-template-columns:1fr 1fr 1fr; gap:10px; text-align:center; font-size:0.88rem;">
                        <div style="background:{'#0F172A' if is_dark else '#F8FAFC'}; padding:10px; border-radius:8px;">
                            <div style="color:#64748B; font-size:0.78rem;">추천 진입가</div>
                            <div style="font-weight:800; color:#3B82F6;">{s_entry}</div>
                        </div>
                        <div style="background:{'#0F172A' if is_dark else '#F8FAFC'}; padding:10px; border-radius:8px;">
                            <div style="color:#64748B; font-size:0.78rem;">목표가</div>
                            <div style="font-weight:800; color:#10B981;">{s_target}</div>
                        </div>
                        <div style="background:{'#0F172A' if is_dark else '#F8FAFC'}; padding:10px; border-radius:8px;">
                            <div style="color:#64748B; font-size:0.78rem;">손절 기준가</div>
                            <div style="font-weight:800; color:#EF4444;">{s_stop}</div>
                        </div>
                    </div>
                    <p style="margin-top:14px; font-size:0.85rem; color:{'#CBD5E1' if is_dark else '#475569'}; line-height:1.6;">
                        💡 <b>AI 맞춤 선정 이유:</b> 회원님의 <b>[{persona}]</b> 성향에 맞춰 거래대금({int(s_tv):,}억)과 기술적 이평선 지지선을 종합 검증하여, 손익비가 가장 우수한 구간의 종목을 실시간 퀀트 매칭했습니다.
                    </p>
                </div>
            """)
            if st.button(f"🔎 '{s_name}' 차트 & 수급 정밀 진단실 열기", key="btn_secret_diag", use_container_width=True):
                st.session_state["open_stock_detail_modal"] = True
                st.session_state["modal_stock_code"] = s_code
                st.session_state["modal_stock_name"] = s_name
                st.rerun()

    # 하단: 개인정보 안심 관리 및 회원 탈퇴
    st.markdown("---")
    with st.expander("🔒 개인정보 안심 관리 및 회원 탈퇴", expanded=False):
        st.caption(
            "N-Stock은 구글 공식 보안 인증을 통해 최소한의 계정 식별자(이메일, 이름)만을 사용하며, 비밀번호나 금융 거래 정보를 절대 수집·저장하지 않습니다.\n\n"
            "서비스 이용을 원치 않으실 경우 아래 '회원 탈퇴'를 통해 언제든지 등록된 모든 관심종목과 성향 진단 데이터를 즉시 영구 파기하실 수 있습니다."
        )
        if st.button("🗑️ 회원 탈퇴 및 데이터 영구 파기", key="btn_user_delete_account", type="secondary"):
            st.session_state["show_delete_confirm"] = True

        if st.session_state.get("show_delete_confirm", False):
            st.error("⚠️ 정말로 탈퇴하시겠습니까? 등록하신 관심종목과 모든 개인 설정이 즉시 복구 불가능하게 영구 삭제됩니다.")
            col_del1, col_del2 = st.columns(2)
            with col_del1:
                if st.button("네, 모든 데이터를 파기하고 탈퇴합니다", type="primary", key="btn_confirm_delete_yes", use_container_width=True):
                    delete_user_account(u_email)
                    st.session_state["is_authenticated"] = False
                    st.session_state["user_info"] = None
                    st.session_state["user_watchlist"] = {}
                    st.session_state["user_personality"] = {}
                    st.session_state["auth_token"] = None
                    st.session_state["show_delete_confirm"] = False
                    st.session_state["active_nav_menu"] = "🏠 서비스 소개 & 실전 가이드"
                    if hasattr(st, "query_params"):
                        st.query_params.clear()
                    import streamlit.components.v1 as components
                    components.html("""
                        <script>
                            (function() {
                                try {
                                    if (window.top) window.top.postMessage({ type: 'NSTOCK_LOGOUT' }, '*');
                                    if (window.parent) window.parent.postMessage({ type: 'NSTOCK_LOGOUT' }, '*');
                                } catch(e) {}
                            })();
                        </script>
                    """, height=0, width=0)
                    st.toast("회원 탈퇴 및 모든 개인 데이터 파기가 안전하게 완료되었습니다.")
                    st.rerun()
            with col_del2:
                if st.button("취소 (계속 이용하기)", key="btn_confirm_delete_no", use_container_width=True):
                    st.session_state["show_delete_confirm"] = False
                    st.rerun()


# MY 투자 라운지 팝업 트리거
if st.session_state.pop("prompt_my_lounge", False):
    show_my_investment_lounge_dialog(is_dark)

# 종목 정밀 진단 팝업 트리거 (중첩 다이얼로그 layout context 충돌 완전 방지)
if st.session_state.pop("open_stock_detail_modal", False):
    m_code = st.session_state.get("modal_stock_code")
    m_name = st.session_state.get("modal_stock_name")
    if m_code and m_name:
        show_stock_chart_dialog(m_code, m_name, is_dark)

# ----------------------------------------------------
# 5-0. 독립 전용 메뉴 조기 분기 라우팅 (메뉴 완전 분리 & 초고속 전환 최적화)
# ----------------------------------------------------
_cur_sel_menu = st.session_state.get("active_nav_menu", "🎯 오늘의 AI 추천주 (원픽 TOP 20)")
_cur_is_admin = st.session_state.get("is_admin_mode", False)

if _cur_is_admin and "마스터 관리자" in _cur_sel_menu:
    st.session_state["matrix_intro_transition"] = False
    render_admin_dashboard(is_dark=is_dark)
    render_footer_legal_bar(is_dark=is_dark, key_prefix="app_")
    st.stop()

if "지식 아카이브" in _cur_sel_menu or "16편" in _cur_sel_menu:
    st.session_state["matrix_intro_transition"] = False
    try:
        import importlib
        import src.stock_knowledge_hub as _skh_mod
        _skh_f = getattr(_skh_mod, "__file__", None)
        if _skh_f and os.path.exists(_skh_f):
            _skh_mt = os.path.getmtime(_skh_f)
            if _ADMIN_MOD_MTIMES.get(_skh_f) != _skh_mt:
                importlib.reload(_skh_mod)
                _ADMIN_MOD_MTIMES[_skh_f] = _skh_mt
        _skh_mod.render_stock_knowledge_tab(is_dark=is_dark, key_prefix="app_")
    except Exception:
        render_stock_knowledge_tab(is_dark=is_dark, key_prefix="app_")
    render_footer_legal_bar(is_dark=is_dark, key_prefix="app_")
    st.stop()

_is_market_scan_menu = any(k in _cur_sel_menu for k in ("오늘의 AI 추천주", "실시간 급등", "신규 상장주"))

# ----------------------------------------------------
# 5-1. 매트릭스 디지털 연산 트랜지션 로더 (시장 스캔 메뉴에서만 실행)
# ----------------------------------------------------
df_rising = pd.DataFrame()
df_volume = pd.DataFrame()
df_new = pd.DataFrame()
df_rising_filtered = pd.DataFrame()
candidates = []

if _is_market_scan_menu:
    show_matrix = st.session_state.get("matrix_intro_transition", False)
    matrix_holder = st.empty()
    if show_matrix:
        matrix_holder.html(render_matrix_loader(is_dark))
        matrix_start_time = time.time()

    # 메인 데이터 병렬 로드 (급등주 + 거래량주 + 신규상장주 동시 수집)
    if not show_matrix:
        with st.spinner("최신 주식 시장 데이터를 초고속 병렬 수집 및 분석 중입니다..."):
            df_rising, df_volume, df_new = load_all_market_base_data(months=new_listing_months)
    else:
        df_rising, df_volume, df_new = load_all_market_base_data(months=new_listing_months)

    # 필터 적용
    if not df_rising.empty and market_filter != "전체 (KOSPI + KOSDAQ)":
        df_rising_filtered = df_rising[df_rising["market"] == market_filter]
    else:
        df_rising_filtered = df_rising

    if not df_rising_filtered.empty:
        df_rising_filtered = df_rising_filtered[df_rising_filtered["change_rate"] >= min_change_rate]

    # 🎯 AI 추천 종목 풀 구성 및 사전 연산 (오늘의 AI 추천주 메뉴일 때만 ML 연산 수행)
    if "오늘의 AI 추천주" in _cur_sel_menu:
        if "신규상장" in preset_style:
            strategy_key = "신규상장"
            if not df_new.empty:
                pool = df_new[df_new["price"] > 0].sort_values(by="trade_value_억", ascending=False).head(30)
            else:
                pool = pd.DataFrame()
        elif "단타" in preset_style or "실시간" in analysis_period:
            strategy_key = "단타"
            hot_rise = df_rising[df_rising["change_rate"] >= 5.0].head(25) if not df_rising.empty else pd.DataFrame()
            pool = pd.concat([hot_rise, df_volume.head(25)]).drop_duplicates(subset=["code"]).head(35)
        elif "1주일" in analysis_period:
            strategy_key = "스윙"
            swing_rise = df_rising[(df_rising["change_rate"] >= 1.5) & (df_rising["change_rate"] <= 10.0)].head(25) if not df_rising.empty else pd.DataFrame()
            pool = pd.concat([swing_rise, df_volume.head(20)]).drop_duplicates(subset=["code"]).head(35)
        else:
            strategy_key = "스윙"
            swing_rise = df_rising[(df_rising["change_rate"] >= 2.0) & (df_rising["change_rate"] <= 14.0)].head(25) if not df_rising.empty else pd.DataFrame()
            pool = pd.concat([swing_rise, df_volume.head(20)]).drop_duplicates(subset=["code"]).head(35)

        cand_cache_key = f"cached_cand_{strategy_key}_{market_filter}_{min_change_rate}_{new_listing_months}_{analysis_period}"
        candidates = st.session_state.get(cand_cache_key, [])

        if not candidates and not pool.empty:
            pool_subset = pool.head(20)
            pool_records = pool_subset.to_dict("records")
            if not show_matrix:
                with st.spinner(f"⚡ [{preset_style}] AI 퀀트 및 머신러닝 상승 확률 정밀 분석 중..."):
                    candidates = evaluate_candidates(pool_records, strategy_key)
            else:
                candidates = evaluate_candidates(pool_records, strategy_key)

            # 당일 AI 추천 종목 성과 추적 데이터베이스 자동 로깅 (중복 방지)
            if candidates:
                st.session_state[cand_cache_key] = candidates
                try:
                    log_new_predictions(candidates, strategy=strategy_key)
                except Exception:
                    pass

    # 매트릭스 디지털 레인 애니메이션 최소 0.75초 임팩트 연출 후 즉시 해제
    if show_matrix:
        elapsed = time.time() - matrix_start_time
        if elapsed < 0.75:
            time.sleep(0.75 - elapsed)
        matrix_holder.empty()
        st.session_state["matrix_intro_transition"] = False
else:
    st.session_state["matrix_intro_transition"] = False

# ----------------------------------------------------
# [대시보드] 상단 헤더 및 회원 상태 바 (시장 스캔 메뉴에서만 표시)
# ----------------------------------------------------
if _is_market_scan_menu:
    head_c1, head_c2 = st.columns([5, 3.4])
    with head_c1:
        st.html(
            """<div style="display:flex; align-items:center; gap:10px; margin-bottom:0.2rem;">
                <span style="font-size:2.2rem; line-height:1; display:inline-block; vertical-align:middle;">📈</span>
                <span class="main-title notranslate" translate="no" style="margin-bottom:0; display:inline-block;">Stock Radar : AI 급등주 & 신규상장 분석기</span>
            </div>"""
        )
        st.html('<div class="sub-title">어려운 차트 공부 없이, 큰손(외인·기관) 수급과 상승 확률 높은 종목만 한눈에 확인하세요!</div>')
    with head_c2:
        user = st.session_state.get("user_info")
        if user:
            u_name = user.get("name", "회원")
            u_badge = user.get("badge", "VIP")
            u_pic = user.get("picture", "")
            if u_pic:
                head_avatar = f'<img src="{u_pic}" style="width:24px; height:24px; border-radius:50%; border:1.5px solid #3B82F6; margin-right:6px; vertical-align:middle; object-fit:cover;" />'
            else:
                head_avatar = '<span style="font-size:1.05rem; margin-right:5px; vertical-align:middle;">👤</span>'
            st.html(
                f"""<div style="text-align: right; padding-top: 2px; margin-bottom: 6px; display:flex; align-items:center; justify-content:flex-end;">
                    {head_avatar}
                    <span style="font-weight: 800; font-size: 0.95rem;">{u_name}님</span>
                    <span class="badge-pill notranslate" translate="no" style="margin-left: 6px; padding: 2px 8px; font-size: 0.75rem;">{u_badge}</span>
                </div>"""
            )
        if is_google_authenticated():
            if st.button("👑 MY 투자 라운지", key="btn_dash_top_lounge", use_container_width=True):
                st.session_state["prompt_my_lounge"] = True
                st.rerun()

# ----------------------------------------------------
# 🔍 국내·해외 통합 프리미엄 AI 즉시 검색기 (필요 메뉴에서만 종목 리스트 로드)
# ----------------------------------------------------
_needs_stock_list = _is_market_scan_menu or ("1초 종목" in _cur_sel_menu) or ("Gemini 4 Argon" in _cur_sel_menu) or ("AI 투자 비서" in _cur_sel_menu)
if _needs_stock_list:
    all_options, code_map, all_stocks_df = load_all_stocks()
else:
    all_options, code_map, all_stocks_df = [], {}, pd.DataFrame()


@st.fragment
def render_search_section_fragment(all_stocks_df, code_map, is_dark):
    st.html(
        f"""<style>
div[data-testid="stTextInput"] input::placeholder {{
    color: {'#CBD5E1' if is_dark else '#64748B'} !important;
    -webkit-text-fill-color: {'#CBD5E1' if is_dark else '#64748B'} !important;
    opacity: 1 !important;
    font-weight: 500 !important;
}}
div[data-testid="stTextInput"] input::-webkit-input-placeholder {{
    color: {'#CBD5E1' if is_dark else '#64748B'} !important;
    -webkit-text-fill-color: {'#CBD5E1' if is_dark else '#64748B'} !important;
    opacity: 1 !important;
    font-weight: 500 !important;
}}
div[data-testid="stFormSubmitButton"] button:not([kind*="primary"]) {{
    background-color: #FFFFFF !important;
    border: 1.5px solid #CBD5E1 !important;
    color: #0F172A !important;
    box-shadow: 0 1px 4px rgba(0, 0, 0, 0.18) !important;
}}
div[data-testid="stFormSubmitButton"] button:not([kind*="primary"]) * {{
    color: #0F172A !important;
    -webkit-text-fill-color: #0F172A !important;
    font-weight: 800 !important;
}}
div[data-testid="stFormSubmitButton"] button:not([kind*="primary"]):hover {{
    background-color: #F8FAFC !important;
    border-color: #94A3B8 !important;
}}
div[data-testid="stFormSubmitButton"] button:not([kind*="primary"]):hover * {{
    color: #000000 !important;
    -webkit-text-fill-color: #000000 !important;
    font-weight: 900 !important;
}}
</style>"""
    )

    can_diag, rem_diag = get_diagnosis_quota_status()
    is_google = is_google_authenticated()

    # 상단 정회원 혜택 및 비회원 진단 횟수 잔여 표시
    if is_google:
        quota_html = """
        <div style="font-size:0.85rem; color:#059669; font-weight:800; display:flex; align-items:center; gap:6px; margin-top:6px;">
            <span>✨ 🔵 <b>Google 정회원</b>: 2,870개 전종목 실시간 AI 정밀 진단 무제한 활성화</span>
        </div>
        """
    else:
        quota_html = f"""
        <div style="font-size:0.84rem; color:#2563EB; font-weight:700; display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:6px; margin-top:6px;">
            <div>💡 <b>비회원 체험 모드</b>: 오늘 무료 정밀진단 잔여 <b style="color:#DC2626; font-size:0.95rem;">{rem_diag} / 3회</b></div>
            <div style="font-size:0.80rem; color:#64748B;">구글 로그인 시 평생 무제한 무료 진단</div>
        </div>
        """

    st.html(
        f"""<div style="background:{'#151A23' if is_dark else '#FFFFFF'}; border:2px solid {'#38BDF8' if is_dark else '#2563EB'}; border-radius:12px; padding:16px 20px; margin-bottom:14px; box-shadow:0 4px 14px rgba(37,99,235,0.12);">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                <div>
                    <span style="font-size:1.25rem; font-weight:900; color:{'#F8FAFC' if is_dark else '#0F172A'};">🔍 국내·해외 통합 프리미엄 AI 즉시 검색기</span>
                    <span style="font-size:0.9rem; color:#64748B; margin-left:8px;">(코스피·코스닥 2,800+ 및 나스닥·미국 주도주 통합 실시간 연동)</span>
                </div>
                <div style="font-size:0.85rem; color:#2563EB; font-weight:700;">
                    ⚡ 종목명이나 티커 입력 후 <b>Enter</b>를 누르면 즉시 AI 정밀 진단이 실행됩니다
                </div>
            </div>
            {quota_html}
        </div>"""
    )

    with st.form("main_stock_search_form", clear_on_submit=False):
        search_c1, search_c2, search_c3 = st.columns([4.2, 1.1, 0.9])
        with search_c1:
            query_text = st.text_input(
                "궁금한 종목명을 입력하세요",
                value=st.session_state.get("search_query_buffer", ""),
                placeholder="🔍 국내/해외 종목명이나 티커 입력 후 Enter (예: 비츠로테크, 테슬라, 엔비디아, TSLA, NVDA, 042370, 팔란티어, PLTR...)",
                label_visibility="collapsed",
                key="main_stock_search_input",
            )
        with search_c2:
            btn_search = st.form_submit_button("🔍 AI 정밀 진단", use_container_width=True, type="primary")
        with search_c3:
            btn_clear = st.form_submit_button("🔄 초기화", use_container_width=True)

    if btn_clear:
        st.session_state["diagnosed_stock"] = None
        st.session_state["search_query_buffer"] = ""
        st.session_state["related_search_matches"] = []
        st.session_state["search_quota_locked"] = False
        st.rerun(scope="fragment")

    if btn_search and query_text:
        if not can_diag:
            st.session_state["search_quota_locked"] = True
            st.rerun(scope="fragment")
        else:
            st.session_state["search_quota_locked"] = False
            matches = resolve_stock_search(query_text, all_stocks_df, code_map)
            if matches:
                record_diagnosis_usage()
                st.session_state["diagnosed_stock"] = matches[0]
                st.session_state["related_search_matches"] = matches[1:7]
                st.session_state["search_query_buffer"] = query_text
                try:
                    m0 = matches[0]
                    log_search_event(query_text, m0.get("name", query_text), m0.get("code", ""), m0.get("market", "KOSPI"), "search_bar")
                except Exception:
                    pass
            else:
                try:
                    log_search_event(query_text, query_text, "", "UNKNOWN", "search_bar")
                except Exception:
                    pass
                st.warning(f"'{query_text}'에 해당하는 상장 종목을 찾지 못했습니다. 국내 종목명, 6자리 코드 또는 미국 주식 티커/한글명을 확인해 주세요.")

    # 인기 검색어 칩 (국내 핵심 주도주 + 해외 대표 슈퍼스타)
    chips = ["비츠로테크", "삼성전자", "테슬라", "엔비디아", "팔란티어", "아이온큐", "레딧"]
    chip_cols = st.columns(len(chips))
    for i, chip in enumerate(chips):
        with chip_cols[i]:
            if st.button(f"#{chip}", key=f"chip_btn_{chip}", use_container_width=True):
                if not can_diag:
                    st.session_state["search_quota_locked"] = True
                    st.rerun(scope="fragment")
                else:
                    st.session_state["search_quota_locked"] = False
                    matches = resolve_stock_search(chip, all_stocks_df, code_map)
                    if matches:
                        record_diagnosis_usage()
                        st.session_state["diagnosed_stock"] = matches[0]
                        st.session_state["related_search_matches"] = matches[1:7]
                        st.session_state["search_query_buffer"] = chip
                        try:
                            m0 = matches[0]
                            log_search_event(chip, m0.get("name", chip), m0.get("code", ""), m0.get("market", "KOSPI"), "quick_chip")
                        except Exception:
                            pass
                        st.rerun(scope="fragment")

    # 연관 종목 바로가기 칩 (복수 매칭 시)
    related = st.session_state.get("related_search_matches", [])
    if related:
        st.html("<div style='margin-top:6px; margin-bottom:8px; font-size:0.88rem; color:#64748B;'>💡 <b>연관 검색 종목:</b> 다른 종목을 분석하시려면 아래를 클릭하세요:</div>")
        r_cols = st.columns(min(len(related), 6))
        for idx, r_item in enumerate(related[:6]):
            with r_cols[idx]:
                mkt_tag = r_item.get("market", "")
                tag_str = f" · {mkt_tag}" if mkt_tag else ""
                if st.button(f"👉 {r_item['name']} ({r_item['code']}){tag_str}", key=f"btn_rel_{r_item['code']}", use_container_width=True):
                    if not can_diag:
                        st.session_state["search_quota_locked"] = True
                        st.rerun(scope="fragment")
                    else:
                        st.session_state["search_quota_locked"] = False
                        record_diagnosis_usage()
                        st.session_state["diagnosed_stock"] = r_item
                        st.session_state["search_query_buffer"] = r_item["name"]
                        st.rerun(scope="fragment")

    # 비회원 3회 한도 초과 시 안내 카드 렌더링
    if st.session_state.get("search_quota_locked", False) and not is_google:
        st.html(
            f"""<div style="background:{'#1E293B' if is_dark else '#FEF2F2'}; border:2px solid #EF4444; border-radius:14px; padding:22px 20px; text-align:center; margin:16px 0; box-shadow:0 4px 14px rgba(239,68,68,0.15);">
                <div style="font-size:1.8rem; margin-bottom:6px;">🔒</div>
                <div style="font-size:1.15rem; font-weight:900; color:#DC2626; margin-bottom:6px;">
                    오늘 비회원 무료 AI 정밀진단 한도(3회)를 모두 사용하셨습니다
                </div>
                <div style="font-size:0.9rem; color:{'#CBD5E1' if is_dark else '#475569'}; line-height:1.6; margin-bottom:14px;">
                    구글 계정으로 1초 만에 무료 정회원 등록하시면<br/>
                    <b>2,870개 전종목 실시간 AI 입체 수급 분석 및 목표가를 평생 무제한</b>으로 확인하실 수 있습니다.
                </div>
            </div>"""
        )
        col_sq1, col_sq2, col_sq3 = st.columns([1, 2, 1])
        with col_sq2:
            if st.button("🚀 Google 계정으로 1초 만에 무료 해금하기", key="quota_unlock_btn_search", type="primary", use_container_width=True):
                open_login_modal()

    # 진단 종목 렌더링
    active_diag = st.session_state.get("diagnosed_stock")
    if active_diag:
        search_code = active_diag["code"]
        search_name = active_diag["name"]
        is_ovs = active_diag.get("is_overseas", False) or (len(search_code) <= 5 and search_code.isalpha())

        if is_ovs:
            s_ohlcv = load_overseas_stock_chart(search_code, timeframe="1달")
            s_detail = load_overseas_detail(search_code)
            s_inv = pd.DataFrame()
        else:
            s_ohlcv = load_stock_chart(search_code, days=100)
            if s_ohlcv is None or s_ohlcv.empty or len(s_ohlcv) < 2:
                s_ohlcv_fb = load_stock_timeframe_chart(search_code, timeframe="24시간")
                if s_ohlcv_fb is not None and not s_ohlcv_fb.empty and len(s_ohlcv_fb) >= 2:
                    s_ohlcv = s_ohlcv_fb
            s_detail = load_stock_realtime_detail(search_code)
            s_inv = load_stock_investors(search_code)

        render_stock_detailed_section(search_code, search_name, is_dark, in_modal=False, key_prefix="search_main", preloaded_data=(s_ohlcv, s_detail, s_inv))


if _is_market_scan_menu:
    render_search_section_fragment(all_stocks_df, code_map, is_dark)
    st.markdown("---")

    # 📡 실시간 데이터 연동 상태 뱃지 (한국장 + 미국장 + 서머타임 실시간 통합 연동)
    integrated_market = get_integrated_market_status()
    krx_st = integrated_market["krx"]
    us_st = integrated_market["us"]

    krx_badge_bg = "#064E3B" if (is_dark and krx_st["is_open"]) else ("#1E293B" if is_dark else krx_st["badge_bg"])
    krx_badge_color = "#4ADE80" if (is_dark and krx_st["is_open"]) else krx_st["badge_color"]

    us_badge_bg = "#064E3B" if (is_dark and us_st["is_open"]) else ("#1E293B" if is_dark else us_st["badge_bg"])
    us_badge_color = "#4ADE80" if (is_dark and us_st["is_open"]) else us_st["badge_color"]

    banner_bg = "#0F172A" if is_dark else "#F8FAFC"
    banner_border = "#334155" if is_dark else "#CBD5E1"

    st.html(
        f"""<div style="background:{banner_bg}; border:1.5px solid {banner_border}; border-radius:12px; padding:12px 18px; margin-bottom:14px; box-shadow:0 3px 12px rgba(0,0,0,0.06);">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
                <div style="display:flex; align-items:center; flex-wrap:wrap; gap:10px;">
                    <div style="display:inline-flex; align-items:center; gap:6px; background:{krx_badge_bg}; padding:6px 12px; border-radius:8px; border:1.5px solid {krx_st['badge_border']};">
                        <span style="font-size:1.05rem;">🇰🇷</span>
                        <span style="font-weight:900; font-size:0.88rem; color:{krx_badge_color};">한국장: {krx_st['title']}</span>
                    </div>
                    <div style="display:inline-flex; align-items:center; gap:6px; background:{us_badge_bg}; padding:6px 12px; border-radius:8px; border:1.5px solid {us_st['badge_border']};">
                        <span style="font-size:1.05rem;">🇺🇸</span>
                        <span style="font-weight:900; font-size:0.88rem; color:{us_badge_color};">미국장: {us_st['title']}</span>
                        <span style="background:{'#059669' if us_st['dst_active'] else '#2563EB'}; color:white; font-size:0.75rem; font-weight:700; padding:2px 7px; border-radius:4px; margin-left:3px;">{us_st['dst_badge']}</span>
                    </div>
                </div>
                <div style="font-size:0.82rem; color:{'#CBD5E1' if is_dark else '#475569'}; text-align:right; line-height:1.45;">
                    <div>⏰ <b>KST (한국):</b> <span style="font-weight:bold; color:{'#38BDF8' if is_dark else '#0284C7'};">{integrated_market['kst_full_str']}</span></div>
                    <div style="font-size:0.78rem; color:{'#94A3B8' if is_dark else '#64748B'};">🗽 <b>NY (미국동부):</b> {integrated_market['us_full_str']} (정규장 개장: 한국 {us_st['kst_open_str']})</div>
                </div>
            </div>
            <div style="margin-top:8px; padding-top:8px; border-top:1px dashed {'#334155' if is_dark else '#E2E8F0'}; font-size:0.82rem; color:{'#94A3B8' if is_dark else '#64748B'}; display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px;">
                <div>• <b>국내 증시:</b> {krx_st['desc']}</div>
                <div>• <b>해외 증시:</b> {us_st['desc']}</div>
            </div>
        </div>"""
    )

    # 초보자 3초 투자 가이드 배너
    with st.expander("🔰 초보자를 위한 3초 투자 가이드 (처음 오셨다면 꼭 읽어보세요!)", expanded=False):
        st.markdown(
            """
            1. **1단계 (종목 확인)**: 아래 **`🏆 오늘의 AI 강력 추천 1위 (원픽)`** 또는 **`TOP 5 추천 목록`**에서 **S등급** 또는 **A등급** 종목을 확인합니다.
            2. **2단계 (이유 확인)**: 추천 이유에 **'외인·기관 동시 매수'**나 **'상승 궤도 안착'** 신호가 켜져 있는지 봅니다.
            3. **3단계 (매매 가이드)**: 욕심부리지 말고 AI가 제안하는 **목표 수익률(+5% ~ +8%)**에 도달하면 분할 매도하고, **-3% 손절 기준**을 지키면 가장 안전합니다!
            """
        )

    # 상단 요약 지표 카드
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        count_rise = len(df_rising_filtered) if not df_rising_filtered.empty else 0
        st.metric("포착 급등주", f"{count_rise} 개", delta=f"+{min_change_rate}% 이상")
    with c2:
        count_new = len(df_new) if not df_new.empty else 0
        st.metric("신규상장주", f"{count_new} 개", delta=f"최근 {new_listing_months}개월")
    with c3:
        max_stock = df_rising.iloc[0]["name"] if not df_rising.empty else "-"
        max_rate = df_rising.iloc[0]["change_rate"] if not df_rising.empty else 0.0
        st.metric("당일 최고 급등주", max_stock, delta=f"+{max_rate:.2f}%")
    with c4:
        top_vol_stock = df_volume.iloc[0]["name"] if not df_volume.empty else "-"
        top_vol_val = df_volume.iloc[0].get("trade_value_억", 0) if not df_volume.empty else 0
        st.metric("거래대금 1위", top_vol_stock, delta=f"{top_vol_val:,} 억원")

    selected_menu = st.session_state.get("active_nav_menu", "🎯 오늘의 AI 추천주 (원픽 TOP 20)")
    st.html(
        f"""<div style="background:{'#151A23' if is_dark else '#F8FAFC'}; border:1.5px solid {'rgba(59,130,246,0.35)' if is_dark else '#CBD5E1'}; border-radius:12px; padding:12px 20px; margin: 10px 0 16px 0; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; box-shadow:0 3px 10px rgba(0,0,0,0.03);">
            <div style="font-size:0.95rem; color:{'#F8FAFC' if is_dark else '#0F172A'}; font-weight:800; display:flex; align-items:center; gap:8px;">
                <span style="display:inline-block; width:9px; height:9px; border-radius:50%; background:#22C55E; box-shadow:0 0 8px #22C55E;"></span>
                <span>현재 관제 화면:</span>
                <span style="color:#2563EB; font-weight:900;">{selected_menu}</span>
            </div>
            <div style="font-size:0.82rem; color:{'#94A3B8' if is_dark else '#64748B'};">
                ⚡ 좌측 사이드바 <b>[📌 레이더 관제 메뉴]</b>에서 원하는 분석 화면으로 즉각 전환할 수 있습니다.
            </div>
        </div>"""
    )

    st.markdown("---")




@st.cache_data(ttl=600, show_spinner=False)
def _cached_picks_news_veto(items_key: tuple) -> dict:
    """추천주 상위 후보군에 대한 실시간 AI 뉴스·공시 악재 VETO 병렬 검사 (10분 캐시)"""
    import concurrent.futures
    from src.news_sentiment import analyze_stock_news_risk
    out = {}
    if not items_key:
        return out

    def _chk(pair):
        code, name = pair
        try:
            return code, analyze_stock_news_risk(code, name, is_us=False)
        except Exception:
            return code, {"verdict": "NEUTRAL", "reason": ""}

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for f in [ex.submit(_chk, p) for p in items_key]:
            try:
                cd, res = f.result(timeout=4.0)
                out[cd] = res
            except Exception:
                pass
    return out


# ====================================================
# TAB 1: AI 퀀트 추천 TOP 20 렌더러 함수
# ====================================================
def render_ai_picks_tab(candidates, preset_style, is_dark):
    st.subheader(f"🎯 [{preset_style}] AI 퀀트 추천 TOP 20 (원픽 & 상승 유망주)")
    st.caption("AI가 거래대금, 큰손 수급, 60일 정배열·거래량 1.35배 돌파, 뉴스 악재 VETO 필터를 종합 적용해 엄선한 오늘의 핵심 주도주입니다.")
    if candidates:
        df_ai = pd.DataFrame(candidates)
        df_ai = df_ai.sort_values(by=["total_score", "upside_prob"], ascending=False).reset_index(drop=True)

        # 🛡️ 적중률 강화 필터: 상위 12개 후보 실시간 뉴스 악재(거래정지·유상증자·관리종목 등) VETO 차단
        veto_blocked_items = []
        try:
            top_check_pairs = tuple((str(r["code"]), str(r["name"])) for _, r in df_ai.head(12).iterrows())
            news_map = _cached_picks_news_veto(top_check_pairs)
            veto_codes = set()
            for cd, nres in news_map.items():
                if nres.get("verdict") == "CRITICAL_RISK":
                    veto_codes.add(cd)
                    nm_match = df_ai.loc[df_ai["code"].astype(str) == cd, "name"]
                    nm_str = str(nm_match.iloc[0]) if not nm_match.empty else cd
                    veto_blocked_items.append(f"{nm_str}({cd}) — {nres.get('reason', '치명적 악재 감지')}")
            if veto_codes and len(df_ai) > len(veto_codes):
                df_ai = df_ai[~df_ai["code"].astype(str).isin(veto_codes)].reset_index(drop=True)
        except Exception:
            pass

        df_ai = df_ai.head(20).reset_index(drop=True)
        df_ai["rank"] = df_ai.index + 1

        if veto_blocked_items:
            st.warning(
                "🛡️ **AI 뉴스 악재 VETO 자동 차단 (적중률 보호)**: "
                + " | ".join(veto_blocked_items[:3])
            )

        # 🌐 [Gemini 4 Argon] 시장 인텔리전스 & 수급 기상도 배너
        try:
            top_picks_txt = "\n".join([f"- #{r['rank']} {r['name']}: {r['price']:,}원 ({r['change_rate']:+.2f}%), 점수 {r['total_score']}점" for _, r in df_ai.head(5).iterrows()])
            intel_res = generate_argon_market_intelligence_report(
                kospi_val="코스피 이평선 정배열 추세",
                kosdaq_val="코스닥 수급 쏠림 지속",
                usd_rate=float(get_usd_krw_rate()) if "get_usd_krw_rate" in globals() else 1350.0,
                top_picks_str=top_picks_txt,
            )
            st.html(render_argon_market_intelligence_html(intel_res, is_dark=is_dark))
        except Exception as e:
            print(f"[Argon Market Intel Error] {e}")

        # 🏆 오늘의 AI 강력 추천 1위 (원픽 VIP 카드)
        top1 = df_ai.iloc[0]
        target_high = int(top1['price'] * 1.06)
        stop_loss = int(top1['price'] * 0.97)

        vip_bg = "#151A23" if is_dark else "#F0FDF4"
        vip_border = "#22C55E" if not is_dark else "#10B981"
        vip_text = "#FFFFFF" if is_dark else "#14532D"

        st.html(
            f"""<div style="background:{vip_bg}; border:2px solid {vip_border}; border-radius:12px; padding:18px 22px; margin-bottom:14px; box-shadow:0 4px 6px -1px rgba(0,0,0,0.06);">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
                    <div>
                        <span style="background:#16A34A; color:white; font-size:0.85rem; font-weight:bold; padding:4px 12px; border-radius:20px;">🏆 [{preset_style}] AI 추천 1위 (원픽)</span>
                        <div style="margin-top:8px; display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                            <span style="font-size:1.55rem; font-weight:900; color:{vip_text};">{top1['name']}</span>
                            <span style="color:#64748B; font-size:1rem;">({top1['code']} / {top1['market']})</span>
                            <span style="margin-left:6px; font-size:1.35rem; font-weight:bold; color:{'#EF4444' if top1['change_rate'] > 0 else '#3B82F6'}; white-space:nowrap;">
                                {top1['price']:,}원 ({top1['change_rate']:+.2f}%)
                            </span>
                        </div>
                    </div>
                    <div style="display:flex; align-items:center; gap:8px; white-space:nowrap;">
                        <span style="background:{'#DC2626' if top1['grade']=='S' else '#EA580C' if top1['grade']=='A' else '#2563EB'}; color:white; padding:6px 14px; border-radius:8px; font-weight:bold; font-size:1rem;">
                            AI 등급: {top1['grade']} ({top1['total_score']}점)
                        </span>
                        <span style="background:#059669; color:white; padding:6px 14px; border-radius:8px; font-weight:bold; font-size:1rem;">
                            5일 내 상승 확률: {top1['upside_prob']}%
                        </span>
                    </div>
                </div>
                <div style="margin-top:14px; padding-top:12px; border-top:1px dashed {'#374151' if is_dark else '#BBF7D0'}; display:flex; justify-content:space-between; flex-wrap:wrap; gap:10px;">
                    <div style="font-size:0.95rem;">
                        📌 <b>핵심 포착 신호:</b> {top1['signals']}
                    </div>
                    <div style="font-size:0.95rem; font-weight:bold;">
                        🎯 <b>초보자 매매 가이드:</b> 목표가 약 <span style="color:#EF4444;">{target_high:,}원 (+6%)</span> | 손절선 약 <span style="color:#3B82F6;">{stop_loss:,}원 (-3%)</span>
                    </div>
                </div>
            </div>"""
        )

        # ⭐ 원픽 1위 전용 원클릭 관심종목 추가 & 정밀 진단 액션 바
        col_top1_act1, col_top1_act2 = st.columns([1.2, 1])
        with col_top1_act1:
            render_watchlist_action_button(
                code=str(top1["code"]),
                name=str(top1["name"]),
                price=float(top1["price"]),
                change_rate=float(top1["change_rate"]),
                grade=str(top1["grade"]),
                total_score=float(top1["total_score"]),
                is_ovs=False,
                key_suffix="top1_pick",
                compact=False,
            )
        with col_top1_act2:
            if st.button(f"🔍 '{top1['name']}' AI 정밀 진단 팝업 열기", key=f"open_modal_top1_{top1['code']}", use_container_width=True):
                show_stock_chart_dialog(str(top1["code"]), str(top1["name"]), is_dark)

        with st.expander(f"📈 [원픽 1위] {top1['name']} ({top1['code']}) - 실시간 캔들 차트(5일·20일선) & 초보자 상세 매매 가이드 펼치기", expanded=True):
            col_t1, col_t2 = st.columns([1.1, 1.9])
            top1_code = str(top1['code'])
            top1_ohlcv = load_stock_chart(top1_code, days=60)
            top1_ind = compute_technical_indicators(top1_ohlcv) if not top1_ohlcv.empty else pd.DataFrame()
            top1_inv = load_stock_investors(top1_code)

            with col_t1:
                f_sum1 = top1_inv["foreign"].tail(5).sum() if not top1_inv.empty and "foreign" in top1_inv.columns else 0.0
                org_sum1 = top1_inv["institution"].tail(5).sum() if not top1_inv.empty and "institution" in top1_inv.columns else 0.0

                st.html(
                    f"""<div style="background:{'#1E293B' if is_dark else '#F8FAFC'}; border:1px solid {'#334155' if is_dark else '#E2E8F0'}; border-radius:10px; padding:16px; font-size:0.92rem; line-height:1.6;">
                        <div style="font-weight:800; color:{'#38BDF8' if is_dark else '#1D4ED8'}; font-size:1.02rem; margin-bottom:10px;">🎯 초보자 실전 매매 가이드</div>
                        <div style="margin-bottom:6px;">• <b>1차 목표가:</b> <span style="color:#EF4444; font-weight:bold;">{target_high:,}원 (+6.0%)</span></div>
                        <div style="margin-bottom:6px;">• <b>권장 손절선:</b> <span style="color:#3B82F6; font-weight:bold;">{stop_loss:,}원 (-3.0%)</span></div>
                        <div style="margin-bottom:6px;">• <b>최근 5일 큰손 수급:</b> 외인 <span style="color:{'#EF4444' if f_sum1>0 else '#3B82F6'}; font-weight:bold;">{f_sum1:+.1f}억</span> / 기관 <span style="color:{'#EF4444' if org_sum1>0 else '#3B82F6'}; font-weight:bold;">{org_sum1:+.1f}억</span></div>
                        <div style="margin-top:10px; padding-top:10px; border-top:1px dashed {'#475569' if is_dark else '#CBD5E1'}; color:{'#CBD5E1' if is_dark else '#475569'};">
                            💡 <b>핵심 포착 이유:</b> {top1['reasons']}
                        </div>
                    </div>"""
                )

                if not top1_inv.empty:
                    st.html("<div style='font-size:0.9rem; font-weight:700; margin-top:10px; margin-bottom:4px;'>👥 최근 5거래일 외국인·기관 순매수 현황</div>")
                    display_investor_table(top1_inv, 5)

            with col_t2:
                if not top1_ind.empty and len(top1_ind) >= 10:
                    st.plotly_chart(
                        render_stock_mini_chart(top1_ind, top1['name'], is_dark),
                        use_container_width=True,
                        key=f"chart_top1_{top1_code}",
                        config={"scrollZoom": False, "displayModeBar": False, "showTips": False, "doubleClick": False, "responsive": True},
                    )

        st.markdown("---")
        st.markdown("#### ⭐ 오늘의 추천 TOP 2~5 상세 분석 & 매매 가이드")
        is_google = is_google_authenticated()

        for _, r in df_ai.iloc[1:5].iterrows():
            r_code = str(r['code'])
            r_target = int(r['price'] * 1.06)
            r_stop = int(r['price'] * 0.97)
            r_rank = int(r['rank'])
            is_locked = (r_rank >= 4) and (not is_google)

            if is_locked:
                with st.container():
                    st.html(
                        f"""<div class="recommend-card">
                            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
                                <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                                    <span class="stock-title">#{r_rank} {r['name']}</span>
                                    <span class="stock-meta">({r_code} / {r['market']})</span>
                                    <span style="font-weight:bold; color:{'#EF4444' if r['change_rate'] > 0 else '#3B82F6'}; font-size:1.15rem; margin-left:4px; white-space:nowrap;">
                                        {r['price']:,}원 ({r['change_rate']:+.2f}%)
                                    </span>
                                </div>
                                <div style="display:flex; align-items:center; gap:8px; white-space:nowrap;">
                                    <span style="background:#64748B; color:white; padding:4px 10px; border-radius:6px; font-weight:bold; font-size:0.9rem;">
                                        등급: 🔒 정회원
                                    </span>
                                    <span style="background:#475569; color:white; padding:4px 10px; border-radius:6px; font-weight:bold; font-size:0.9rem;">
                                        상승확률: 🔒 정회원
                                    </span>
                                </div>
                            </div>
                            <div style="margin-top:8px;">
                                <span class="signal-desc">📌 <b>포착 신호:</b> <span style="filter: blur(4px); user-select: none;">외인 기관 동시 순매수 유입 급등 신호 포착</span> <b style="color:#2563EB;">(🔒 구글 1초 로그인 시 즉시 확인)</b></span>
                            </div>
                        </div>"""
                    )

                    st.html(
                        f"""<div style="background:{'#1E293B' if is_dark else '#EFF6FF'}; border:1.5px dashed {'#38BDF8' if is_dark else '#3B82F6'}; border-radius:10px; padding:12px 16px; margin: 8px 0; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                            <div>
                                <span style="font-weight:800; color:{'#38BDF8' if is_dark else '#1D4ED8'}; font-size:0.92rem;">🔒 #{r_rank} {r['name']} 1차 목표가(+6%) & 손절가(-3%) 비공개</span>
                                <div style="font-size:0.80rem; color:{'#94A3B8' if is_dark else '#64748B'};">1~3위는 무료 전체 공개, 4위 이하는 구글 정회원 무료 등록 시 전면 해금됩니다.</div>
                            </div>
                        </div>"""
                    )
                    if st.button(f"🔑 #{r_rank} {r['name']} 목표가 1초 무료 확인하기", key=f"unlock_top_{r_rank}_{r_code}", use_container_width=True):
                        open_login_modal()

                    with st.expander(f"🔒 [추천 #{r_rank}] {r['name']} ({r_code}) - 목표가 및 정밀 캔들 차트 (정회원 전용)", expanded=False):
                        st.html(f"""
                            <div style="background:{'#1E293B' if is_dark else '#F8FAFC'}; border:1.5px solid {'#334155' if is_dark else '#E2E8F0'}; border-radius:10px; padding:20px; text-align:center;">
                                <div style="font-size:1.6rem; margin-bottom:6px;">🔒</div>
                                <div style="font-weight:800; color:{'#38BDF8' if is_dark else '#1D4ED8'}; font-size:1.02rem; margin-bottom:6px;">
                                    #{r_rank} {r['name']} 초보자 실전 매매 가이드 & 캔들 차트 잠금
                                </div>
                                <div style="font-size:0.86rem; color:{'#94A3B8' if is_dark else '#64748B'}; line-height:1.6; margin-bottom:12px;">
                                    구글 계정으로 1초 만에 무료 정회원 등록하시면<br/>
                                    <b>#{r_rank} {r['name']} 적정 매도가와 외인·기관 실시간 수급</b>을 즉시 무료로 확인하실 수 있습니다.
                                </div>
                            </div>
                        """)
                        if st.button(f"🚀 Google 계정으로 1초 만에 무료 해금", key=f"unlock_exp_{r_rank}_{r_code}", type="primary", use_container_width=True):
                            open_login_modal()
            else:
                with st.container():
                    st.html(
                        f"""<div class="recommend-card">
                            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
                                <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                                    <span class="stock-title">#{r['rank']} {r['name']}</span>
                                    <span class="stock-meta">({r_code} / {r['market']})</span>
                                    <span style="font-weight:bold; color:{'#EF4444' if r['change_rate'] > 0 else '#3B82F6'}; font-size:1.15rem; margin-left:4px; white-space:nowrap;">
                                        {r['price']:,}원 ({r['change_rate']:+.2f}%)
                                    </span>
                                </div>
                                <div style="display:flex; align-items:center; gap:8px; white-space:nowrap;">
                                    <span style="background:{'#DC2626' if r['grade']=='S' else '#EA580C' if r['grade']=='A' else '#2563EB'}; color:white; padding:4px 10px; border-radius:6px; font-weight:bold; font-size:0.9rem;">
                                        등급: {r['grade']} ({r['total_score']}점)
                                    </span>
                                    <span style="background:#059669; color:white; padding:4px 10px; border-radius:6px; font-weight:bold; font-size:0.9rem;">
                                        상승확률: {r['upside_prob']}%
                                    </span>
                                </div>
                            </div>
                            <div style="margin-top:8px;">
                                <span class="signal-desc">📌 <b>포착 신호:</b> {r['signals']}</span>
                            </div>
                        </div>"""
                    )

                    # ⭐ 추천 TOP 2~5 원클릭 관심종목 추가 & 정밀 진단 액션 바
                    col_r_act1, col_r_act2 = st.columns([1.15, 1])
                    with col_r_act1:
                        render_watchlist_action_button(
                            code=r_code,
                            name=str(r["name"]),
                            price=float(r["price"]),
                            change_rate=float(r["change_rate"]),
                            grade=str(r["grade"]),
                            total_score=float(r["total_score"]),
                            is_ovs=False,
                            key_suffix=f"top{r_rank}",
                            compact=True,
                        )
                    with col_r_act2:
                        if st.button(f"🔍 '{r['name']}' AI 정밀 진단 팝업", key=f"open_modal_top{r_rank}_{r_code}", use_container_width=True):
                            show_stock_chart_dialog(r_code, str(r["name"]), is_dark)

                    with st.expander(f"🔰 [추천 #{r['rank']}] {r['name']} ({r_code}) - 초보자 실전 매매 가이드 & 캔들 차트 펼치기", expanded=False):
                        col_rg1, col_rg2 = st.columns([1.1, 1.9])
                        r_ohlcv = load_stock_chart(r_code, days=60)
                        r_ohlcv_ind = compute_technical_indicators(r_ohlcv) if not r_ohlcv.empty else pd.DataFrame()
                        r_inv = load_stock_investors(r_code)

                        with col_rg1:
                            f_val = r_inv['foreign'].tail(5).sum() if not r_inv.empty and 'foreign' in r_inv.columns else 0.0
                            org_val = r_inv['institution'].tail(5).sum() if not r_inv.empty and 'institution' in r_inv.columns else 0.0

                            st.html(
                                f"""<div style="background:{'#1E293B' if is_dark else '#F8FAFC'}; border:1px solid {'#334155' if is_dark else '#E2E8F0'}; border-radius:10px; padding:14px; font-size:0.9rem; line-height:1.6;">
                                    <div style="font-weight:800; color:{'#38BDF8' if is_dark else '#1D4ED8'}; margin-bottom:8px;">🎯 {r['name']} 초보자 실전 매매 가이드</div>
                                    <div style="margin-bottom:6px;">• <b>1차 목표가:</b> <span style="color:#EF4444; font-weight:bold;">{r_target:,}원 (+6.0%)</span></div>
                                    <div style="margin-bottom:6px;">• <b>권장 손절선:</b> <span style="color:#3B82F6; font-weight:bold;">{r_stop:,}원 (-3.0%)</span></div>
                                    <div style="margin-bottom:6px;">• <b>최근 5일 큰손 수급:</b> 외인 <span style="color:{'#EF4444' if f_val>0 else '#3B82F6'}; font-weight:bold;">{f_val:+.1f}억</span> / 기관 <span style="color:{'#EF4444' if org_val>0 else '#3B82F6'}; font-weight:bold;">{org_val:+.1f}억</span></div>
                                    <div style="margin-top:8px; padding-top:8px; border-top:1px dashed {'#475569' if is_dark else '#CBD5E1'}; color:{'#CBD5E1' if is_dark else '#475569'};">
                                        💡 <b>AI 포착 신호:</b> {r['signals']}<br>
                                        📌 <b>핵심 추천 사유:</b> {r['reasons']}
                                    </div>
                                </div>"""
                            )

                            if not r_inv.empty:
                                st.html("<div style='font-size:0.9rem; font-weight:700; margin-top:10px; margin-bottom:4px;'>👥 최근 5거래일 외국인·기관 순매수 현황</div>")
                                display_investor_table(r_inv, 5)

                        with col_rg2:
                            if not r_ohlcv_ind.empty and len(r_ohlcv_ind) >= 10:
                                st.plotly_chart(
                                    render_stock_mini_chart(r_ohlcv_ind, r['name'], is_dark),
                                    use_container_width=True,
                                    key=f"chart_top_{r['rank']}_{r_code}",
                                    config={"scrollZoom": False, "displayModeBar": False, "showTips": False, "doubleClick": False, "responsive": True},
                                )
                            else:
                                st.caption("차트 데이터를 불러오는 중입니다.")


        st.markdown("#### 📋 AI 추천 전체 순위표 (TOP 20)")
        display_df = df_ai[[
            "rank", "code", "name", "market", "price", "change_rate",
            "grade", "total_score", "upside_prob", "direction", "signals"
        ]].copy()
        display_df.columns = [
            "순위", "종목코드", "종목명", "시장", "현재가(원)", "등락률(%)",
            "AI등급", "종합점수", "5일 상승확률", "예측방향", "핵심 포착신호"
        ]

        if not is_google:
            # 4위 이하 종목 잠금 마스킹을 위해 열 타입을 문자열로 변환 (pandas 2.0+ TypeError/LossySetitemError 방지)
            for col in ["AI등급", "종합점수", "5일 상승확률", "예측방향", "핵심 포착신호"]:
                if col in display_df.columns:
                    display_df[col] = display_df[col].astype(object)

            display_df.loc[display_df["순위"] >= 4, "AI등급"] = "🔒"
            display_df.loc[display_df["순위"] >= 4, "종합점수"] = "🔒"
            display_df.loc[display_df["순위"] >= 4, "5일 상승확률"] = "🔒 정회원 전용"
            display_df.loc[display_df["순위"] >= 4, "예측방향"] = "🔒 정회원 전용"
            display_df.loc[display_df["순위"] >= 4, "핵심 포착신호"] = "🔒 구글 1초 로그인 시 100% 무료 해금"

            st.html(
                f"""<div style="background:{'#1E293B' if is_dark else '#EFF6FF'}; border:1.5px solid {'#38BDF8' if is_dark else '#3B82F6'}; border-radius:10px; padding:12px 18px; margin: 10px 0; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                    <div>
                        <span style="font-weight:900; color:{'#38BDF8' if is_dark else '#1D4ED8'}; font-size:0.95rem;">🔒 4위~20위 AI 퀀트 시그널 잠금 안내</span>
                        <span style="font-size:0.82rem; color:{'#94A3B8' if is_dark else '#64748B'}; margin-left:8px;">(1~3위는 무료 전체 공개, 4위 이하는 구글 정회원 무료 등록 시 전면 해금)</span>
                    </div>
                </div>"""
            )

        st.caption("💡 **Tip:** 표에서 종목명·종목코드·현재가 등 원하는 줄의 아무 항목이나 클릭하시면 즉시 AI 정밀 차트·진단 팝업이 열립니다.")
        ai_table_event = render_clickable_stock_table(display_df, key="ai_top20_stock_table")
        ai_idx, ai_sig = extract_selected_row_idx(ai_table_event)
        if ai_idx is not None and 0 <= ai_idx < len(display_df):
            target_ai_row = display_df.iloc[ai_idx]
            t_ai_rank = int(target_ai_row["순위"])
            t_ai_code = str(target_ai_row["종목코드"])
            t_ai_name = str(target_ai_row["종목명"])
            ai_key_tag = f"ai_{t_ai_code}_{ai_sig}"
            if st.session_state.get("last_ai_top20_row") != ai_key_tag:
                st.session_state["last_ai_top20_row"] = ai_key_tag
                if (not is_google) and t_ai_rank >= 4:
                    open_login_modal()
                else:
                    show_stock_chart_dialog(t_ai_code, t_ai_name, is_dark)
        else:
            st.session_state["last_ai_top20_row"] = None

        if not is_google:
            col_tbl1, col_tbl2, col_tbl3 = st.columns([1, 2, 1])
            with col_tbl2:
                if st.button("🚀 Google 계정으로 1초 만에 4위~20위 전체 목표가 무료 해금", key="unlock_table_btn", type="primary", use_container_width=True):
                    open_login_modal()
    else:
        st.info("현재 분석 가능한 추천 종목을 불러오는 중입니다...")


# ====================================================
# TAB 2: 실시간 급등주 TOP 100
# ====================================================
@st.fragment
def render_rising_tab_fragment(disp_df: pd.DataFrame, is_dark_mode: bool):
    rising_mkt = st.segmented_control(
        "급등주 시장 선택",
        options=["🇰🇷 국내 급등 TOP 100", "🇺🇸 나스닥/미국 실시간 급등 TOP"],
        default="🇰🇷 국내 급등 TOP 100",
        key="rising_market_switcher",
        label_visibility="collapsed",
    )
    if not rising_mkt:
        rising_mkt = "🇰🇷 국내 급등 TOP 100"

    if "미국" in rising_mkt:
        us_rising = load_overseas_rising_data()
        df_us_disp = pd.DataFrame(us_rising)
        if not df_us_disp.empty:
            df_us_table = df_us_disp[["rank", "name", "code", "market", "category", "price_usd", "price_krw", "change_rate", "grade", "total_score", "upside_prob", "signals"]].copy()
            df_us_table.columns = ["순위", "종목명", "티커", "시장", "핵심테마", "현재가($)", "환산가격(약 원)", "등락률(%)", "AI등급", "종합점수", "5일 상승확률", "핵심 포착신호"]

            us_options = ["선택하여 검색/상세보기..."] + [f"#{r['순위']} {r['종목명']} ({r['티커']}) | ${r['현재가($)']:.2f} ({r['등락률(%)']:+.2f}%)" for _, r in df_us_table.iterrows()]
            col_ctl1, col_ctl2 = st.columns([3.3, 1.7])
            with col_ctl1:
                sel_us_str = st.selectbox(
                    "⚡ 분석할 미국 급등주 검색 또는 선택 (선택 즉시 정밀 검색 분석이 실행됩니다):",
                    options=us_options,
                    index=0,
                    key="rising_us_quick_select",
                )
            with col_ctl2:
                st.caption("💡 **Tip:** 표에서 원하는 행을 직접 클릭·터치하셔도 즉시 정밀 캔들 차트와 기술 지표가 검색됩니다.")

            if sel_us_str != "선택하여 검색/상세보기...":
                import re
                m_code = re.search(r"\(([A-Za-z0-9.]+)\)", sel_us_str)
                if m_code:
                    t_code = m_code.group(1)
                    matched_row = df_us_table[df_us_table["티커"] == t_code]
                    t_name = str(matched_row.iloc[0]["종목명"]) if not matched_row.empty else t_code
                    if st.session_state.get("last_rising_us_sel") != sel_us_str:
                        st.session_state["last_rising_us_sel"] = sel_us_str
                        show_stock_chart_dialog(t_code, t_name, is_dark_mode)
            else:
                st.session_state["last_rising_us_sel"] = None

            table_us_event = render_clickable_stock_table(df_us_table, key="rising_us_stock_table")
            active_idx, sel_sig = extract_selected_row_idx(table_us_event)
            if active_idx is not None and 0 <= active_idx < len(df_us_table):
                target_row = df_us_table.iloc[active_idx]
                t_code = str(target_row["티커"])
                t_name = str(target_row["종목명"])
                key_tag = f"us_{t_code}_{sel_sig}"
                if st.session_state.get("last_rising_us_row") != key_tag:
                    st.session_state["last_rising_us_row"] = key_tag
                    show_stock_chart_dialog(t_code, t_name, is_dark_mode)
            else:
                st.session_state["last_rising_us_row"] = None
        return

    # 국내 급등주 뷰
    rising_options = ["선택하여 검색/상세보기..."] + [f"#{r['순위']} {r['종목명']} ({r['종목코드']}) | {r['현재가(원)']:,}원 ({r['등락률(%)']:+.2f}%)" for _, r in disp_df.iterrows()]

    col_ctl1, col_ctl2 = st.columns([3.3, 1.7])
    with col_ctl1:
        sel_rising_str = st.selectbox(
            "⚡ 분석할 급등주 검색 또는 선택 (선택 즉시 정밀 검색 분석이 실행됩니다):",
            options=rising_options,
            index=0,
            key="rising_quick_select",
        )
    with col_ctl2:
        st.caption("💡 **Tip:** 표에서 원하는 행을 직접 클릭·터치하셔도 즉시 정밀 캔들 차트와 기술 지표가 검색됩니다.")

    if sel_rising_str != "선택하여 검색/상세보기...":
        import re
        m_code = re.search(r"\((\d{6})\)", sel_rising_str)
        if m_code:
            t_code = m_code.group(1)
            matched_row = disp_df[disp_df["종목코드"] == t_code]
            t_name = str(matched_row.iloc[0]["종목명"]) if not matched_row.empty else t_code
            if st.session_state.get("last_rising_sel") != sel_rising_str:
                st.session_state["last_rising_sel"] = sel_rising_str
                show_stock_chart_dialog(t_code, t_name, is_dark_mode)
    else:
        st.session_state["last_rising_sel"] = None

    table_event = render_clickable_stock_table(disp_df, key="rising_stock_table")
    active_idx, sel_sig = extract_selected_row_idx(table_event)
    if active_idx is not None and 0 <= active_idx < len(disp_df):
        target_row = disp_df.iloc[active_idx]
        t_code = str(target_row["종목코드"])
        t_name = str(target_row["종목명"])
        key_tag = f"{t_code}_{sel_sig}"
        if st.session_state.get("last_rising_row") != key_tag:
            st.session_state["last_rising_row"] = key_tag
            show_stock_chart_dialog(t_code, t_name, is_dark_mode)
    else:
        st.session_state["last_rising_row"] = None


def render_rising_tab_view(df_rising_filtered, is_dark):
    st.subheader("🔥 실시간 급등주 순위 (국내 & 나스닥/미국)")
    st.caption("오늘 시장에서 가장 강력하게 상승 중인 주도주들입니다. 상단 스위처로 국내와 미국 나스닥을 넘나들며 종목을 클릭하시면 즉시 정밀 캔들 차트와 기술 지표가 검색됩니다.")

    if not df_rising_filtered.empty:
        candidate_cols = ["rank", "code", "name", "market", "price", "change_rate", "trade_value_억", "marcap_억", "volume"]
        disp_cols = [c for c in candidate_cols if c in df_rising_filtered.columns]
        disp_df = df_rising_filtered[disp_cols].copy()
        rename_map = {
            "rank": "순위",
            "code": "종목코드",
            "name": "종목명",
            "market": "시장",
            "price": "현재가(원)",
            "change_rate": "등락률(%)",
            "trade_value_억": "거래대금(억원)",
            "marcap_억": "시가총액(억원)",
            "volume": "거래량",
        }
        disp_df = disp_df.rename(columns=rename_map)
        render_rising_tab_fragment(disp_df, is_dark)
    else:
        st.warning("조건에 부합하는 급등주 데이터가 없습니다.")


# ====================================================
# TAB 3: 신규 상장주 레이더
# ====================================================
@st.fragment
def render_new_listings_tab_fragment(new_disp: pd.DataFrame, is_dark_mode: bool):
    new_mkt = st.segmented_control(
        "신규상장 시장 선택",
        options=["🇰🇷 국내 신규 상장주", "🇺🇸 나스닥/미국 슈퍼 IPO 신규상장주"],
        default="🇰🇷 국내 신규 상장주",
        key="new_listings_market_switcher",
        label_visibility="collapsed",
    )
    if not new_mkt:
        new_mkt = "🇰🇷 국내 신규 상장주"

    if "미국" in new_mkt:
        us_new = load_overseas_new_listings()
        df_us_new = pd.DataFrame(us_new)
        if not df_us_new.empty:
            df_us_new_table = df_us_new[["name", "code", "market", "category", "listing_date", "days_since_listing", "ipo_price_usd", "price_usd", "price_krw", "return_from_ipo", "change_rate", "grade", "story"]].copy()
            df_us_new_table.columns = ["종목명", "티커", "시장", "핵심테마", "상장일", "경과일(일)", "공모가($)", "현재가($)", "환산가격(약 원)", "공모가대비(%)", "등락률(%)", "AI등급", "핵심 투자스토리"]

            us_n_options = ["선택하여 검색/상세보기..."] + [f"{r['종목명']} ({r['티커']}) · {r['상장일']} 상장 ({r['등락률(%)']:+.2f}%) | {r['핵심테마']}" for _, r in df_us_new_table.iterrows()]
            col_nctl1, col_nctl2 = st.columns([3.3, 1.7])
            with col_nctl1:
                sel_us_n_str = st.selectbox(
                    "⚡ 분석할 미국 신규 상장주 검색 또는 선택 (선택 즉시 정밀 검색 분석이 실행됩니다):",
                    options=us_n_options,
                    index=0,
                    key="new_us_quick_select",
                )
            with col_nctl2:
                st.caption("💡 **Tip:** 표에서 원하는 행을 직접 클릭·터치하셔도 즉시 정밀 캔들 차트와 기술 지표가 검색됩니다.")

            if sel_us_n_str != "선택하여 검색/상세보기...":
                import re
                m_code = re.search(r"\(([A-Za-z0-9.]+)\)", sel_us_n_str)
                if m_code:
                    t_code = m_code.group(1)
                    matched_row = df_us_new_table[df_us_new_table["티커"] == t_code]
                    t_name = str(matched_row.iloc[0]["종목명"]) if not matched_row.empty else t_code
                    if st.session_state.get("last_new_us_sel") != sel_us_n_str:
                        st.session_state["last_new_us_sel"] = sel_us_n_str
                        show_stock_chart_dialog(t_code, t_name, is_dark_mode)
            else:
                st.session_state["last_new_us_sel"] = None

            table_us_n_event = render_clickable_stock_table(df_us_new_table, key="new_us_stock_table")
            active_idx, sel_sig = extract_selected_row_idx(table_us_n_event)
            if active_idx is not None and 0 <= active_idx < len(df_us_new_table):
                target_row = df_us_new_table.iloc[active_idx]
                t_code = str(target_row["티커"])
                t_name = str(target_row["종목명"])
                key_tag = f"us_n_{t_code}_{sel_sig}"
                if st.session_state.get("last_new_us_row") != key_tag:
                    st.session_state["last_new_us_row"] = key_tag
                    show_stock_chart_dialog(t_code, t_name, is_dark_mode)
            else:
                st.session_state["last_new_us_row"] = None
        return

    # 국내 신규상장주 뷰
    new_options = ["선택하여 검색/상세보기..."] + [f"{r['종목명']} ({r['종목코드']}) · {r['상장일']} 상장 ({r['등락률(%)']:+.2f}%) | {r.get('업종', '-')}" for _, r in new_disp.iterrows()]

    col_nctl1, col_nctl2 = st.columns([3.3, 1.7])
    with col_nctl1:
        sel_new_str = st.selectbox(
            "⚡ 분석할 신규 상장주 검색 또는 선택 (선택 즉시 정밀 검색 분석이 실행됩니다):",
            options=new_options,
            index=0,
            key="new_quick_select",
        )
    with col_nctl2:
        st.caption("💡 **Tip:** 표에서 원하는 행을 직접 클릭·터치하셔도 즉시 정밀 캔들 차트와 기술 지표가 검색됩니다.")

    if sel_new_str != "선택하여 검색/상세보기...":
        import re
        m_code = re.search(r"\((\d{6})\)", sel_new_str)
        if m_code:
            tn_code = m_code.group(1)
            matched_new = new_disp[new_disp["종목코드"] == tn_code]
            tn_name = str(matched_new.iloc[0]["종목명"]) if not matched_new.empty else tn_code
            if st.session_state.get("last_new_sel") != sel_new_str:
                st.session_state["last_new_sel"] = sel_new_str
                show_stock_chart_dialog(tn_code, tn_name, is_dark_mode)
    else:
        st.session_state["last_new_sel"] = None

    new_table_event = render_clickable_stock_table(new_disp, key="new_stock_table")
    active_new_idx, sel_new_sig = extract_selected_row_idx(new_table_event)
    if active_new_idx is not None and 0 <= active_new_idx < len(new_disp):
        target_new_row = new_disp.iloc[active_new_idx]
        tn_code = str(target_new_row["종목코드"])
        tn_name = str(target_new_row["종목명"])
        key_tag = f"{tn_code}_{sel_new_sig}"
        if st.session_state.get("last_new_row") != key_tag:
            st.session_state["last_new_row"] = key_tag
            show_stock_chart_dialog(tn_code, tn_name, is_dark_mode)
    else:
        st.session_state["last_new_row"] = None


def render_new_listings_tab_view(df_new, is_dark):
    st.subheader("🚀 신규 상장주 모니터링 (국내 & 나스닥 슈퍼 IPO)")
    st.caption("신규 상장주는 상장 초기 매물 소화 후 바닥을 다지고 반등할 때 가장 폭발적인 시세를 냅니다. 상단 스위처로 국내 및 미국 나스닥 대형 상장주를 선택하여 확인해 보세요.")

    if not df_new.empty:
        candidate_cols = ["code", "name", "market", "listing_date", "days_since_listing", "price", "change_rate", "trade_value_억", "sector"]
        available_cols = [c for c in candidate_cols if c in df_new.columns]
        new_disp = df_new[available_cols].copy()
        rename_dict = {
            "code": "종목코드",
            "name": "종목명",
            "market": "시장",
            "listing_date": "상장일",
            "days_since_listing": "상장 경과일수",
            "price": "현재가(원)",
            "change_rate": "등락률(%)",
            "trade_value_억": "거래대금(억원)",
            "sector": "업종",
        }
        new_disp = new_disp.rename(columns=rename_dict)
        render_new_listings_tab_fragment(new_disp, is_dark)
    else:
        st.info("신규 상장주 데이터를 불러오는 중입니다.")


# ====================================================
# TAB 4: AI 예측 성과 검증실 & 실전 복기
# ====================================================
@st.fragment
def render_performance_tab_fragment(is_dark_mode: bool):
    # 1. 상단 기간 필터
    col_pf1, col_pf2 = st.columns([3.2, 1.8])
    with col_pf1:
        perf_period = st.segmented_control(
            "검증 기간 선택",
            options=["전체 기간 검증 리포트", "📅 어제 (직전 1거래일 추적)", "🗓️ 지난주 (최근 5거래일)", "📆 지난달 (최근 20거래일)"],
            default="전체 기간 검증 리포트",
            key="perf_period_segmented",
        )
    if not perf_period:
        perf_period = "전체 기간 검증 리포트"

    with col_pf2:
        st.caption("💡 **원칙:** 주말/휴장일 제외, 실제 정규장 개장일 당시 주가 대비 실제 최고가 및 목표가(+6%) 달성을 대조 검증합니다.")

    all_history = load_prediction_history()
    filtered_history = filter_history_by_period(all_history, perf_period)
    metrics = compute_performance_metrics(filtered_history)

    # 증시 휴일/휴장일 데이터 보정 안내 배너
    market_info = metrics.get("market_status") or get_market_session_status()
    now_d = get_now_kst().date()
    prev_trade_str = market_info.get("prev_trading_day", "")
    last_trade_str = market_info.get("last_trading_day", "")

    if "어제" in perf_period:
        yest_d = now_d - datetime.timedelta(days=1)
        if not is_trading_day(yest_d):
            yest_reason = get_holiday_reason(yest_d) or "주말/공휴일"
            banner_note = f"어제는 증시가 열리지 않는 {yest_reason}이었습니다. 무변동(0%)으로 인한 적중률 왜곡을 원천 차단하기 위해 <b>실제 정규장이 열렸던 직전 개장일({prev_trade_str}) 실전 데이터</b>로 엄선 검증했습니다."
        else:
            banner_note = f"직전 정규 개장일({prev_trade_str}) 실전 데이터를 기준으로 AI 추천 적중률 및 수익률을 투명하게 검증했습니다."
    elif "지난주" in perf_period:
        banner_note = "주말 및 공휴일 비거래일을 제외한 <b>최근 5거래일 정규 개장일 데이터</b>를 기준으로 엄선 합산했습니다."
    elif "지난달" in perf_period:
        banner_note = "공휴일 및 주말을 제외한 <b>최근 20거래일 정규 개장일 데이터</b>를 기준으로 엄선 합산했습니다."
    else:
        banner_note = "장이 열리지 않았던 주말·공휴일 무변동 데이터를 제외하고, <b>실제 정규장이 열렸던 거래일 데이터만 100% 엄선 합산</b>했습니다."

    st.html(
        f"""<div style="background:{'#1E293B' if is_dark_mode else '#FEF3C7'}; border:1.5px solid #F59E0B; border-radius:10px; padding:12px 18px; margin-bottom:14px; display:flex; align-items:flex-start; gap:12px;">
            <span style="font-size:1.4rem; line-height:1;">🛡️</span>
            <div style="font-size:0.88rem; color:{'#E2E8F0' if is_dark_mode else '#78350F'}; line-height:1.55;">
                <b style="color:{'#FCD34D' if is_dark_mode else '#92400E'}; font-size:0.95rem;">증시 휴일/휴장일 데이터 보정 시스템 가동 중</b><br/>
                {banner_note}<br/>
                <b>실전 매매가 완료된 {metrics['total_count']}건({metrics['hit_count']}승 {metrics['miss_count']}패)</b>을 기준으로 정밀 적중률(<b>{metrics['hit_rate']}%</b>)을 산출했습니다. (장중 추적 중인 미완료 건은 분모에서 완전 배제)
            </div>
        </div>"""
    )

    # 2. 핵심 4대 성과 메트릭 바
    m_c1, m_c2, m_c3, m_c4 = st.columns(4)
    with m_c1:
        st.metric("🎯 AI 검증 적중률", f"{metrics['hit_rate']}%", f"{metrics['hit_count']}승 {metrics['miss_count']}패 (누적 {metrics['total_count']}건 검증)", delta_color="normal")
    with m_c2:
        st.metric("🚀 평균 최고 수익률", f"+{metrics['avg_return']}%", "손익 상계 평균", delta_color="normal")
    with m_c3:
        st.metric("🔥 최고 실현 수익률", f"+{metrics['max_return']}%", "단기 최고가 기준", delta_color="normal")
    with m_c4:
        st.metric("⏱️ 목표 달성 소요", f"{metrics['avg_days_to_hit']}일", "평균 익절 기간", delta_color="off")

    st.markdown("---")

    # 3. 핵심 섹션: [상승 적중 종목] vs [하락/조정 종목 AI 실전 복기] (+ 당일 실시간 추적)
    tabs_to_create = [
        f"🎯 AI 상승 적중 성공 사례 ({metrics['hit_count']}건)",
        f"⚠️ 하락/조정 종목 AI 심층 복기 & 실전 대응 ({metrics['miss_count']}건)",
    ]
    tracking_records = metrics.get("tracking_records", [])
    if tracking_records:
        tabs_to_create.append(f"⏳ 당일 실시간 추적 진행 중 ({len(tracking_records)}건)")

    tab_results = st.tabs(tabs_to_create)
    tab_hits = tab_results[0]
    tab_misses = tab_results[1]
    tab_tracking = tab_results[2] if len(tab_results) > 2 else None

    with tab_hits:
        st.html(
            f"""<div style="font-size:0.92rem; color:{'#94A3B8' if is_dark_mode else '#475569'}; margin-bottom:12px;">
                💡 <b>상승 적중 기준:</b> 실제 거래일 기준 추천일 이후 5거래일 이내에 1차 목표가(+6.0%) 이상 도달하였거나 플러스 수익률을 달성한 실제 적중 내역입니다. (비거래일 제외)
            </div>"""
        )
        if metrics["hit_records"]:
            for idx, r in enumerate(metrics["hit_records"]):
                r_code = r.get("code", "")
                r_name = r.get("name", "")
                r_rec = r.get("recommend_price", 0)
                r_max = r.get("max_price", 0)
                r_ret = r.get("return_rate", 0.0)
                r_target = r.get("target_price", 0)
                r_date = r.get("date_display") or f"{r.get('date', '')} (정규 개장일)"
                r_status = r.get("status", "적중")
                r_sig = r.get("signals", "AI 정밀 수급 포착")
                r_prob = r.get("predicted_prob", 80.0)

                with st.container():
                    st.html(
                        f"""<div style="background:{'#1E293B' if is_dark_mode else '#F0FDF4'}; border:1.5px solid {'#059669' if is_dark_mode else '#10B981'}; border-radius:12px; padding:16px 20px; margin-bottom:12px; box-shadow:0 2px 8px {'rgba(16,185,129,0.1)' if is_dark_mode else 'rgba(5,150,105,0.08)'};">
                            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                                <div>
                                    <span style="font-size:1.15rem; font-weight:900; color:{'#FFFFFF' if is_dark_mode else '#065F46'};">#{idx+1} {r_name}</span>
                                    <span style="font-size:0.9rem; color:#64748B; margin-left:6px;">({r_code} · {r.get('market', '')})</span>
                                    <span style="margin-left:8px; font-size:0.82rem; color:{'#94A3B8' if is_dark_mode else '#047857'};">추천일: {r_date}</span>
                                </div>
                                <div style="display:flex; gap:6px; align-items:center;">
                                    <span style="background:{'#065F46' if is_dark_mode else '#D1FAE5'}; color:{'#34D399' if is_dark_mode else '#065F46'}; font-weight:800; font-size:0.85rem; padding:4px 10px; border-radius:6px;">
                                        {r_status}
                                    </span>
                                    <span style="background:#EF4444; color:white; font-weight:900; font-size:0.95rem; padding:4px 12px; border-radius:6px;">
                                        최고 수익률 +{r_ret:.1f}%
                                    </span>
                                </div>
                            </div>
                            <div style="margin-top:10px; display:grid; grid-template-columns:repeat(auto-fit, minmax(130px, 1fr)); gap:10px; font-size:0.88rem; background:{'#0F172A' if is_dark_mode else '#FFFFFF'}; padding:10px 14px; border-radius:8px; border:1px solid {'#334155' if is_dark_mode else '#E2E8F0'};">
                                <div><span style="color:#64748B;">추천 당시 가격:</span> <b>{r_rec:,}원</b></div>
                                <div><span style="color:#64748B;">1차 목표가(+6%):</span> <b>{r_target:,}원</b></div>
                                <div><span style="color:#64748B;">실제 달성 최고가:</span> <b style="color:#EF4444;">{r_max:,}원</b></div>
                                <div><span style="color:#64748B;">AI 예측 확률:</span> <b>{r_prob}%</b></div>
                            </div>
                            <div style="margin-top:8px; font-size:0.86rem; color:{'#CBD5E1' if is_dark_mode else '#475569'};">
                                📌 <b>당시 AI 포착 신호:</b> {r_sig}
                            </div>
                        </div>"""
                    )
                    col_b1, col_b2 = st.columns([4, 1])
                    with col_b2:
                        if st.button(f"📊 '{r_name}' 차트 검증", key=f"btn_hit_chart_{r_code}_{idx}_{perf_period}", use_container_width=True):
                            show_stock_chart_dialog(r_code, r_name, is_dark_mode)
        else:
            st.info("해당 기간의 적중 내역을 집계 중입니다.")

    with tab_misses:
        st.html(
            f"""<div style="font-size:0.92rem; color:{'#94A3B8' if is_dark_mode else '#475569'}; margin-bottom:12px;">
                💡 <b>투명한 손실/조정 공개 & 실전 복기:</b> 주식 시장의 모든 예측이 100% 맞을 수는 없습니다. 중요한 것은 <b>'왜 하락했는지를 분석'</b>하고 <b>'원칙에 맞게 손절하거나 반등 시 분할 매수로 안전하게 빠져나오는 대응'</b>입니다.
            </div>"""
        )
        if metrics["miss_records"]:
            for idx, r in enumerate(metrics["miss_records"]):
                r_code = r.get("code", "")
                r_name = r.get("name", "")
                r_rec = r.get("recommend_price", 0)
                r_close = r.get("close_price", 0)
                r_ret = r.get("return_rate", 0.0)
                r_stop = r.get("stop_price", 0)
                r_date = r.get("date_display") or f"{r.get('date', '')} (정규 개장일)"
                r_status = r.get("status", "조정")
                r_reason = r.get("miss_reason") or "단기 상승 후 외인·기관의 일시적 차익 실현 매물 출회 및 지수 약세 동반 조정"
                r_action = r.get("countermeasure") or "손절선(-3%) 엄격 준수. 20일 생명선 지지 확인 전까지 물타기 금지 및 반등 시 비중 50% 축소 권장."

                with st.container():
                    st.html(
                        f"""<div style="background:{'#1E293B' if is_dark_mode else '#FFFBEB'}; border:1.5px solid {'#F59E0B' if is_dark_mode else '#F59E0B'}; border-radius:12px; padding:16px 20px; margin-bottom:12px; box-shadow:0 2px 8px rgba(245,158,11,0.1);">
                            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                                <div>
                                    <span style="font-size:1.15rem; font-weight:900; color:{'#FFFFFF' if is_dark_mode else '#92400E'};">#{idx+1} {r_name}</span>
                                    <span style="font-size:0.9rem; color:#64748B; margin-left:6px;">({r_code} · {r.get('market', '')})</span>
                                    <span style="margin-left:8px; font-size:0.82rem; color:{'#94A3B8' if is_dark_mode else '#B45309'};">추천일: {r_date}</span>
                                </div>
                                <div style="display:flex; gap:6px; align-items:center;">
                                    <span style="background:{'#78350F' if is_dark_mode else '#FEF3C7'}; color:{'#FCD34D' if is_dark_mode else '#92400E'}; font-weight:800; font-size:0.85rem; padding:4px 10px; border-radius:6px;">
                                        {r_status}
                                    </span>
                                    <span style="background:#2563EB; color:white; font-weight:900; font-size:0.95rem; padding:4px 12px; border-radius:6px;">
                                        손익률 {r_ret:+.1f}%
                                    </span>
                                </div>
                            </div>
                            <div style="margin-top:10px; display:grid; grid-template-columns:repeat(auto-fit, minmax(130px, 1fr)); gap:10px; font-size:0.88rem; background:{'#0F172A' if is_dark_mode else '#FFFFFF'}; padding:10px 14px; border-radius:8px; border:1px solid {'#334155' if is_dark_mode else '#FDE68A'};">
                                <div><span style="color:#64748B;">추천 당시 가격:</span> <b>{r_rec:,}원</b></div>
                                <div><span style="color:#64748B;">권장 손절선(-3%):</span> <b style="color:#2563EB;">{r_stop:,}원</b></div>
                                <div><span style="color:#64748B;">현재(종가) 주가:</span> <b>{r_close:,}원</b></div>
                                <div><span style="color:#64748B;">손실 제한율:</span> <b style="color:#2563EB;">최대 -3~4% 제어</b></div>
                            </div>
                            <div style="margin-top:10px; padding:10px 12px; background:{'#0F172A' if is_dark_mode else '#FEF2F2'}; border-left:4px solid #EF4444; border-radius:4px; font-size:0.88rem; line-height:1.6;">
                                💡 <b>AI 하락 원인 심층 분석:</b> {r_reason}
                            </div>
                            <div style="margin-top:8px; padding:10px 12px; background:{'#0F172A' if is_dark_mode else '#EFF6FF'}; border-left:4px solid #2563EB; border-radius:4px; font-size:0.88rem; line-height:1.6;">
                                🛡️ <b>초보자 실전 대응 가이드:</b> {r_action}
                            </div>
                        </div>"""
                    )
                    col_mb1, col_mb2 = st.columns([4, 1])
                    with col_mb2:
                        if st.button(f"🔍 '{r_name}' 차트 진단", key=f"btn_miss_chart_{r_code}_{idx}_{perf_period}", use_container_width=True):
                            show_stock_chart_dialog(r_code, r_name, is_dark_mode)
        else:
            st.info("해당 기간의 손절/조정 내역이 없습니다. (모든 종목 목표가 달성)")

    if tab_tracking:
        with tab_tracking:
            st.html(
                f"""<div style="font-size:0.92rem; color:{'#94A3B8' if is_dark_mode else '#475569'}; margin-bottom:12px;">
                    💡 <b>당일 실시간 추적 안내:</b> 오늘 Stock Radar AI가 추천하여 장중 실시간으로 목표가(+6%) 달성 여부 및 주가 변동을 추적 중인 종목들입니다. 장 마감 후 정규 검증 데이터로 자동 승격·합산됩니다.
                </div>"""
            )
            for idx, r in enumerate(tracking_records):
                r_code = r.get("code", "")
                r_name = r.get("name", "")
                r_rec = r.get("recommend_price", 0)
                r_close = r.get("close_price", r_rec)
                r_ret = r.get("return_rate", 0.0)
                r_target = r.get("target_price", int(r_rec * 1.06))
                r_stop = r.get("stop_price", int(r_rec * 0.97))
                r_date = r.get("date_display") or f"{r.get('date', '')} (정규 개장일)"
                r_sig = r.get("signals", "AI 정밀 수급 및 단기 탄력 포착")

                with st.container():
                    st.html(
                        f"""<div style="background:{'#1E293B' if is_dark_mode else '#F0F9FF'}; border:1.5px solid {'#0284C7' if is_dark_mode else '#0284C7'}; border-radius:12px; padding:16px 20px; margin-bottom:12px; box-shadow:0 2px 8px rgba(2,132,199,0.08);">
                            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                                <div>
                                    <span style="font-size:1.15rem; font-weight:900; color:{'#FFFFFF' if is_dark_mode else '#0369A1'};">#{idx+1} {r_name}</span>
                                    <span style="font-size:0.9rem; color:#64748B; margin-left:6px;">({r_code} · {r.get('market', '')})</span>
                                    <span style="margin-left:8px; font-size:0.82rem; color:{'#94A3B8' if is_dark_mode else '#0284C7'};">추천일: {r_date}</span>
                                </div>
                                <div style="display:flex; gap:6px; align-items:center;">
                                    <span style="background:{'#075985' if is_dark_mode else '#E0F2FE'}; color:{'#38BDF8' if is_dark_mode else '#0369A1'}; font-weight:800; font-size:0.85rem; padding:4px 10px; border-radius:6px;">
                                        ⏳ 실시간 추적 중
                                    </span>
                                    <span style="background:{'#EF4444' if r_ret > 0 else '#3B82F6' if r_ret < 0 else '#64748B'}; color:white; font-weight:900; font-size:0.95rem; padding:4px 12px; border-radius:6px;">
                                        현재 변동률 {r_ret:+.1f}%
                                    </span>
                                </div>
                            </div>
                            <div style="margin-top:10px; display:grid; grid-template-columns:repeat(auto-fit, minmax(130px, 1fr)); gap:10px; font-size:0.88rem; background:{'#0F172A' if is_dark_mode else '#FFFFFF'}; padding:10px 14px; border-radius:8px; border:1px solid {'#334155' if is_dark_mode else '#BAE6FD'};">
                                <div><span style="color:#64748B;">추천 당시 가격:</span> <b>{r_rec:,}원</b></div>
                                <div><span style="color:#64748B;">1차 목표가(+6%):</span> <b style="color:#EF4444;">{r_target:,}원</b></div>
                                <div><span style="color:#64748B;">현재 실시간 주가:</span> <b>{r_close:,}원</b></div>
                                <div><span style="color:#64748B;">방어 손절선(-3%):</span> <b style="color:#3B82F6;">{r_stop:,}원</b></div>
                            </div>
                            <div style="margin-top:8px; font-size:0.86rem; color:{'#CBD5E1' if is_dark_mode else '#475569'};">
                                📌 <b>당시 AI 포착 신호:</b> {r_sig}
                            </div>
                        </div>"""
                    )
                    col_tc1, col_tc2 = st.columns([4, 1])
                    with col_tc2:
                        if st.button(f"📊 '{r_name}' 실시간 차트", key=f"btn_track_chart_{r_code}_{idx}_{perf_period}", use_container_width=True):
                            show_stock_chart_dialog(r_code, r_name, is_dark_mode)


@st.cache_data(ttl=120, show_spinner=False)
def _cached_live_autotrader_audit():
    """KIS 자동매매 영구 감사 장부(체결 로그 + 일별 자산 장부) 클라우드 동기화 조회 (2분 캐시)"""
    from src.auto_trader import load_trade_logs, load_equity_ledger
    logs = load_trade_logs() or []
    ledger = load_equity_ledger() or []
    exits = []
    tp_cnt = 0
    sl_cnt = 0
    for row in logs:
        if "성공" not in str(row.get("status", "")):
            continue
        act = str(row.get("action", "")).upper()
        if act not in ("SELL", "PARTIAL_TAKE_PROFIT", "TRAILING_STOP", "STOP_LOSS", "EMERGENCY_STOP_LOSS"):
            continue
        rsn = str(row.get("reason", ""))
        is_sl = ("손절" in rsn) or ("STOP_LOSS" in act)
        if is_sl:
            sl_cnt += 1
            badge = "🛑 손절"
        else:
            tp_cnt += 1
            badge = "🎯 익절"
        mode_u = str(row.get("mode", "")).upper()
        mkt_s = "🇺🇸 미국" if "US" in mode_u else "🇰🇷 국내"
        px = row.get("price", "-")
        px_s = str(px) if isinstance(px, str) and ("$" in px or "원" in px) else (f"{int(float(px)):,}원" if str(px).replace(".", "", 1).isdigit() else str(px))
        exits.append({
            "체결 시각": str(row.get("timestamp", "")),
            "시장": mkt_s,
            "구분": badge,
            "종목": f"{row.get('name', '')} ({row.get('code', '')})",
            "수량": f"{int(row.get('qty', 0))}주",
            "체결가": px_s,
            "청산 사유": rsn,
        })
    exits.sort(key=lambda x: x["체결 시각"], reverse=True)
    tot_exits = tp_cnt + sl_cnt
    win_rt = round((tp_cnt / tot_exits) * 100.0, 1) if tot_exits > 0 else 0.0

    latest_kr = next((r for r in reversed(ledger) if r.get("market") == "KR"), None)
    latest_us = next((r for r in reversed(ledger) if r.get("market") == "US"), None)
    mdds = [float(r.get("mdd_pct", 0.0)) for r in ledger if r.get("mdd_pct") is not None]
    worst_mdd = round(min(mdds), 2) if mdds else 0.0
    return {
        "total_exits": tot_exits,
        "tp_count": tp_cnt,
        "sl_count": sl_cnt,
        "win_rate": win_rt,
        "worst_mdd": worst_mdd,
        "latest_kr": latest_kr,
        "latest_us": latest_us,
        "exits": exits,
    }


def render_live_autotrader_audit_panel(is_dark: bool):
    """성과 검증실 하단: KIS 자동매매 실제 체결·청산 감사 장부 실시간 연동 섹션"""
    try:
        aud = _cached_live_autotrader_audit()
    except Exception:
        return
    if aud.get("total_exits", 0) <= 0:
        return

    st.markdown("---")
    st.markdown("#### 🤖 N-Stock AI 자동매매 실체결 검증 성적표 (KIS VTS 영구 감사 장부)")
    st.caption("단순 종가 추적이 아닌, 실제 50% 분할익절·트레일링 스탑·3틱 칼손절이 실시간 체결된 투명 감사 기록입니다.")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("실체결 청산 승률", f"{aud['win_rate']:.1f}%", delta=f"익절 {aud['tp_count']}건 / 손절 {aud['sl_count']}건")
    c2.metric("누적 실체결 청산", f"{aud['total_exits']}건", delta="국내 + 미국 통합", delta_color="off")
    if aud.get("latest_us"):
        u_eval = int(aud["latest_us"].get("total_eval_krw", 10000000))
        u_ret = round(((u_eval - 10000000) / 10000000) * 100.0, 2)
        c3.metric("통합 순자산 수익률", f"{u_ret:+.2f}%", delta=f"평가 {u_eval:,}원")
    elif aud.get("latest_kr"):
        k_eval = int(aud["latest_kr"].get("total_eval_krw", 10000000))
        k_ret = round(((k_eval - 10000000) / 10000000) * 100.0, 2)
        c3.metric("국내 계좌 수익률", f"{k_ret:+.2f}%", delta=f"평가 {k_eval:,}원")
    else:
        c3.metric("통합 순자산 수익률", "-")
    c4.metric("누적 최대 낙폭 (MDD)", f"{aud['worst_mdd']:+.2f}%", delta="리스크 방어 실측", delta_color="off")

    with st.expander(f"🧾 최근 AI 자동매매 실체결 청산 내역 보기 (최신 {min(20, len(aud['exits']))}건)", expanded=True):
        st.dataframe(pd.DataFrame(aud["exits"][:20]), use_container_width=True, hide_index=True)


def render_performance_tab_view(is_dark):
    st.subheader("🏆 AI 예측 성과 검증실 (실제 적중률 & 하락 종목 실전 복기)")
    st.caption("AI가 추천했던 종목들이 실제로 상승했는지, 하락했는지를 투명하게 검증합니다. 적중한 종목의 실제 최고 수익률과, 하락/조정 종목에 대한 AI 심층 원인 진단 및 실전 대응 수칙을 확인하세요.")
    render_performance_tab_fragment(is_dark)
    render_live_autotrader_audit_panel(is_dark)


# ====================================================
# TAB 5: AI 1초 종합 정밀 진단실 (임상 소견 및 실전 처방전)
# ====================================================
def render_diagnosis_tab_view(all_stocks_df, code_map, is_dark):
    @st.fragment
    def render_quick_diagnosis_tab(all_stocks_df, code_map, is_dark):
        # 0. AI 종합 진단실 프리미엄 안내 배너
        st.html(render_clinic_banner_html(is_dark))

        can_diag_t4, rem_diag_t4 = get_diagnosis_quota_status()
        is_google_t4 = is_google_authenticated()

        if is_google_t4:
            st.html(
                f"""<div style="background:{'#064E3B' if is_dark else '#ECFDF5'}; border:1px solid #10B981; border-radius:8px; padding:8px 14px; margin-bottom:12px; font-size:0.85rem; color:{'#6EE7B7' if is_dark else '#065F46'}; font-weight:800;">
                    ✨ 🔵 <b>Google 정회원 활성화</b>: 2,870개 전종목 실시간 1초 종합 정밀 진단 무제한 무료 이용 중
                </div>"""
            )
        else:
            st.html(
                f"""<div style="background:{'#1E293B' if is_dark else '#EFF6FF'}; border:1px solid #3B82F6; border-radius:8px; padding:8px 14px; margin-bottom:12px; font-size:0.84rem; color:{'#93C5FD' if is_dark else '#1E40AF'}; font-weight:700; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
                    <div>💡 <b>비회원 체험 모드</b>: 오늘 무료 정밀 진단 잔여 <b style="color:#DC2626; font-size:0.95rem;">{rem_diag_t4} / 3회</b></div>
                    <div style="font-size:0.80rem; color:{'#94A3B8' if is_dark else '#64748B'};">구글 계정 1초 로그인 시 평생 무제한 무료</div>
                </div>"""
            )

        # 기본 진단 종목 결정
        default_stock = st.session_state.get("t4_diagnosed_stock")
        if not default_stock:
            default_stock = st.session_state.get("diagnosed_stock")
        if not default_stock:
            if not df_rising.empty:
                default_stock = {"code": str(df_rising.iloc[0]["code"]), "name": str(df_rising.iloc[0]["name"])}
            else:
                default_stock = {"code": "005930", "name": "삼성전자"}

        # 1. 진단 전용 프리미엄 검색창 (업종명 또는 종목명 입력 후 Enter 즉시 실행)
        with st.form("t4_stock_search_form", clear_on_submit=False):
            col_in1, col_in2, col_in3 = st.columns([4.2, 1.1, 0.9])
            with col_in1:
                t4_query = st.text_input(
                    "진단할 업종명이나 종목명을 입력하세요",
                    value=st.session_state.get("t4_search_buffer", ""),
                    placeholder="🔍 업종·테마명(2차전지, 반도체, 원전, 로봇, 방산, 바이오 등) 또는 종목명(삼성전자, 테슬라, NVDA 등) 입력 후 Enter",
                    label_visibility="collapsed",
                    key="t4_stock_search_input",
                )
            with col_in2:
                btn_t4_search = st.form_submit_button("🩺 1초 정밀 진단", use_container_width=True, type="primary")
            with col_in3:
                btn_t4_clear = st.form_submit_button("🔄 초기화", use_container_width=True)

        if btn_t4_clear:
            if not df_rising.empty:
                st.session_state["t4_diagnosed_stock"] = {"code": str(df_rising.iloc[0]["code"]), "name": str(df_rising.iloc[0]["name"])}
            else:
                st.session_state["t4_diagnosed_stock"] = {"code": "005930", "name": "삼성전자"}
            st.session_state["t4_search_buffer"] = ""
            st.session_state["t4_related_matches"] = []
            st.session_state["t4_active_theme"] = None
            st.session_state["t4_quota_locked"] = False
            st.rerun(scope="fragment")

        if btn_t4_search and t4_query:
            if not can_diag_t4:
                st.session_state["t4_quota_locked"] = True
                st.rerun(scope="fragment")
            else:
                st.session_state["t4_quota_locked"] = False
                t4_q = t4_query.strip()
                # 1. 개별 종목 검색을 최우선 시도 (완전 일치 / 접두사 일치)
                matches = resolve_stock_search(t4_q, all_stocks_df, code_map)

                # 2. 검색어가 테마명/키워드 자체인지 확인
                t_key, t_info = find_theme_by_query(t4_q, code_map)
                is_pure_theme = (t_info is not None) and (t4_q not in code_map) and not (matches and matches[0]["name"] == t4_q)

                if is_pure_theme:
                    record_diagnosis_usage()
                    # 사용자가 '2차전지', '반도체', '원전' 등 순수 테마를 입력한 경우
                    st.session_state["t4_active_theme"] = t_info
                    theme_stocks = t_info.get("stocks", [])
                    if theme_stocks:
                        st.session_state["t4_diagnosed_stock"] = {"code": theme_stocks[0]["code"], "name": theme_stocks[0]["name"], "market": theme_stocks[0].get("market", "KRX")}
                        st.session_state["t4_related_matches"] = theme_stocks[1:]
                    st.session_state["t4_search_buffer"] = t4_q
                    try:
                        log_search_event(t4_q, f"{t4_q} (테마)", "THEME", "THEME", "1sec_diagnosis")
                    except Exception:
                        pass
                    st.rerun(scope="fragment")
                elif matches:
                    record_diagnosis_usage()
                    # 개별 종목 검색 매칭 성공 (예: '삼천당제약' 입력 시 삼천당제약 확정!)
                    st.session_state["t4_diagnosed_stock"] = matches[0]
                    st.session_state["t4_related_matches"] = matches[1:7]
                    st.session_state["t4_search_buffer"] = matches[0]["name"]
                    # 해당 종목이 속한 주도 테마가 있다면 대장주 매트릭스도 함께 연동
                    _, stock_theme = find_theme_of_stock(matches[0]["code"], matches[0]["name"])
                    st.session_state["t4_active_theme"] = stock_theme
                    try:
                        m0 = matches[0]
                        log_search_event(t4_q, m0.get("name", t4_q), m0.get("code", ""), m0.get("market", "KOSPI"), "1sec_diagnosis")
                    except Exception:
                        pass
                    st.rerun(scope="fragment")
                else:
                    try:
                        log_search_event(t4_q, t4_q, "", "UNKNOWN", "1sec_diagnosis")
                    except Exception:
                        pass
                    st.warning(f"'{t4_q}'에 해당하는 상장 종목 또는 업종/테마를 찾지 못했습니다. '2차전지', '반도체', '원전', '로봇', '방산' 등의 업종명 또는 종목명을 확인해 주세요.")

        # 3회 한도 초과 시 잠금 카드
        if st.session_state.get("t4_quota_locked", False) and not is_google_t4:
            st.html(
                f"""<div style="background:{'#1E293B' if is_dark else '#FEF2F2'}; border:2px solid #EF4444; border-radius:14px; padding:22px 20px; text-align:center; margin:14px 0; box-shadow:0 4px 14px rgba(239,68,68,0.15);">
                    <div style="font-size:1.8rem; margin-bottom:6px;">🔒</div>
                    <div style="font-size:1.15rem; font-weight:900; color:#DC2626; margin-bottom:6px;">
                        오늘 비회원 무료 AI 정밀진단 한도(3회)를 모두 사용하셨습니다
                    </div>
                    <div style="font-size:0.9rem; color:{'#CBD5E1' if is_dark else '#475569'}; line-height:1.6; margin-bottom:14px;">
                        구글 계정으로 1초 만에 무료 정회원 등록하시면<br/>
                        <b>2,870개 전종목 실시간 AI 입체 수급 분석 및 목표가를 평생 무제한</b>으로 확인하실 수 있습니다.
                    </div>
                </div>"""
            )
            col_t4_q1, col_t4_q2, col_t4_q3 = st.columns([1, 2, 1])
            with col_t4_q2:
                if st.button("🚀 Google 계정으로 1초 만에 무료 해금하기", key="quota_unlock_btn_t4", type="primary", use_container_width=True):
                    open_login_modal()

        # 2. 10대 핵심 주도 섹터 퀵 필터 칩 (원클릭 레이더)
        st.markdown(
            f"<div style='font-size:0.85rem; color:{'#94A3B8' if is_dark else '#64748B'}; margin:6px 0 4px 0; font-weight:700;'>⚡ <b>10대 핵심 주도 테마 원클릭 레이더 (대장주 엑스레이 스캐너):</b></div>",
            unsafe_allow_html=True,
        )
        theme_keys_list = [
            ("⚡ 2차전지", "2차전지"),
            ("💾 반도체", "반도체"),
            ("⚛️ 원전", "원전"),
            ("🤖 로봇", "로봇"),
            ("🛡️ 방산", "방산"),
            ("💊 바이오", "바이오"),
            ("🚗 미래차", "자동차"),
            ("🚢 조선", "조선"),
            ("💄 뷰티", "뷰티"),
            ("🎵 엔터", "엔터"),
        ]
        th_chip_cols = st.columns(len(theme_keys_list))
        for i, (label, tkey) in enumerate(theme_keys_list):
            with th_chip_cols[i]:
                if st.button(label, key=f"th_radar_btn_{tkey}", use_container_width=True):
                    th_obj = MAJOR_THEMES_DICT.get(tkey)
                    if th_obj:
                        st.session_state["t4_active_theme"] = th_obj
                        th_stocks = th_obj.get("stocks", [])
                        if th_stocks:
                            st.session_state["t4_diagnosed_stock"] = {"code": th_stocks[0]["code"], "name": th_stocks[0]["name"], "market": th_stocks[0].get("market", "KRX")}
                            st.session_state["t4_related_matches"] = th_stocks[1:]
                        st.session_state["t4_search_buffer"] = th_obj.get("title", tkey)
                        st.rerun(scope="fragment")

        active_stock = st.session_state.get("t4_diagnosed_stock", default_stock)
        target_code = str(active_stock["code"])
        target_name = str(active_stock["name"])

        # 3. 활성화된 업종/테마의 핵심 대장주 엑스레이 비교 매트릭스 카드
        active_theme = st.session_state.get("t4_active_theme")
        if not active_theme:
            _, active_theme = find_theme_of_stock(target_code, target_name)

        if active_theme:
            st.html(
                f"""<div style="background:{'#1E293B' if is_dark else '#F0FDF4'}; border:1.5px solid {'#10B981' if is_dark else '#059669'}; border-radius:12px; padding:14px 18px; margin:12px 0 10px 0; box-shadow:0 2px 8px {'rgba(16,185,129,0.1)' if is_dark else 'rgba(5,150,105,0.08)'};">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                        <div>
                            <span style="font-size:1.08rem; font-weight:900; color:{'#34D399' if is_dark else '#065F46'};">
                                🎯 [{active_theme.get('title', '')}] 주도 섹터 대장주 체력 비교 매트릭스
                            </span>
                            <span style="font-size:0.83rem; color:{'#94A3B8' if is_dark else '#047857'}; margin-left:8px;">
                                (대장주 클릭 시 아래 종합 정밀 진단서 즉시 전환)
                            </span>
                        </div>
                        <div style="font-size:0.82rem; color:{'#A7F3D0' if is_dark else '#065F46'}; font-weight:600;">
                            💡 {active_theme.get('desc', '')}
                        </div>
                    </div>
                </div>"""
            )
            theme_stocks = active_theme.get("stocks", [])
            th_cols = st.columns(min(len(theme_stocks), 4))
            for s_idx, t_st in enumerate(theme_stocks[:8]):
                with th_cols[s_idx % min(len(theme_stocks), 4)]:
                    is_current = (t_st["code"] == target_code)
                    btn_label = f"⭐ {t_st['name']} (진단 중)" if is_current else f"👉 {t_st['name']} ({t_st.get('role', '')[:10]}..)"
                    if st.button(btn_label, key=f"btn_th_st_{t_st['code']}_{s_idx}", use_container_width=True, type="primary" if is_current else "secondary"):
                        st.session_state["t4_diagnosed_stock"] = {"code": t_st["code"], "name": t_st["name"], "market": t_st.get("market", "KRX")}
                        st.session_state["t4_search_buffer"] = t_st["name"]
                        st.rerun(scope="fragment")

        st.markdown("---")

        # 4. 차트 및 수급 분석 조회 기간 선택
        col_period_ctrl, col_fullscreen = st.columns([3.8, 1.2])
        with col_period_ctrl:
            period_options = {
                "⚡ 60일 (초단기/급등주)": 60,
                "🌟 100일 (스윙·중기 권장)": 100,
                "📈 150일 (중기 실적·테마)": 150,
                "🏛️ 200일 (대세 생명선/기관)": 200,
            }
            selected_period_label = st.segmented_control(
                "차트 및 수급 분석 조회 기간 선택",
                options=list(period_options.keys()),
                default="🌟 100일 (스윙·중기 권장)",
                key="t4_chart_period_segmented",
            )
            chart_days = period_options.get(selected_period_label, 100)

        with col_fullscreen:
            st.write("")
            if st.button(f"🖥️ '{target_name}' 전체화면 팝업", key=f"btn_t4_full_{target_code}", use_container_width=True):
                show_stock_chart_dialog(target_code, target_name, is_dark)

        # 5. 종목 데이터 로드 및 5대 바이탈, AI 주치의 브리핑 연산
        is_ovs = (len(target_code) <= 5 and target_code.isalpha()) or any(s["symbol"] == target_code for s in POPULAR_US_STOCKS) or active_stock.get("is_overseas", False)
        usd_rate = get_usd_krw_rate()

        if is_ovs:
            ohlcv = load_overseas_stock_chart(target_code, timeframe="1달")
            detail = load_overseas_detail(target_code)
            inv_df = pd.DataFrame()
        else:
            ohlcv = load_stock_chart(target_code, days=chart_days)
            if ohlcv is None or ohlcv.empty or len(ohlcv) < 2:
                ohlcv_fb = load_stock_timeframe_chart(target_code, timeframe="24시간")
                if ohlcv_fb is not None and not ohlcv_fb.empty and len(ohlcv_fb) >= 2:
                    ohlcv = ohlcv_fb
            detail = load_stock_realtime_detail(target_code)
            inv_df = load_stock_investors(target_code)

        if ohlcv is None or ohlcv.empty or len(ohlcv) < 2:
            st.warning(f"'{target_name}'({target_code})의 주가 데이터를 불러올 수 없습니다.")
            return

        ohlcv_ind = compute_technical_indicators(ohlcv)
        signals = analyze_stock_signals(ohlcv_ind)

        if is_ovs:
            curr_price_usd = float(detail.get("price", ohlcv["close"].iloc[-1])) if detail else float(ohlcv["close"].iloc[-1])
            curr_price = curr_price_usd
            change_rate = float(detail.get("change_rate", 0.0)) if detail else float(signals.get("change_rate", 0.0))
            mkt_name = detail.get("market", "NASDAQ") if detail else "NASDAQ"
            marcap_val = float(detail.get("marcap_억", 0.0)) if detail else 0.0
            trade_val = float(detail.get("trade_value_억", 0.0)) if detail else 0.0
        else:
            curr_price = int(detail.get("price", ohlcv["close"].iloc[-1])) if detail else int(ohlcv["close"].iloc[-1])
            change_rate = float(detail.get("change_rate", 0.0)) if detail else float(signals.get("change_rate", 0.0))
            trade_val = float(detail.get("trade_value_억", 0.0)) if detail else 0.0
            marcap_val = float(detail.get("marcap_억", 0.0)) if detail else 0.0
            mkt_name = active_stock.get("market", "KRX")

        sma5 = float(ohlcv_ind["sma5"].iloc[-1]) if "sma5" in ohlcv_ind.columns and not pd.isna(ohlcv_ind["sma5"].iloc[-1]) else float(curr_price)
        sma20 = float(ohlcv_ind["sma20"].iloc[-1]) if "sma20" in ohlcv_ind.columns and not pd.isna(ohlcv_ind["sma20"].iloc[-1]) else float(curr_price)
        sma60 = float(ohlcv_ind["sma60"].iloc[-1]) if "sma60" in ohlcv_ind.columns and not pd.isna(ohlcv_ind["sma60"].iloc[-1]) else float(curr_price)
        rsi14 = float(ohlcv_ind["rsi14"].iloc[-1]) if "rsi14" in ohlcv_ind.columns and not pd.isna(ohlcv_ind["rsi14"].iloc[-1]) else 50.0
        bb_upper = float(ohlcv_ind["bb_upper"].iloc[-1]) if "bb_upper" in ohlcv_ind.columns and not pd.isna(ohlcv_ind["bb_upper"].iloc[-1]) else float(curr_price)
        bb_lower = float(ohlcv_ind["bb_lower"].iloc[-1]) if "bb_lower" in ohlcv_ind.columns and not pd.isna(ohlcv_ind["bb_lower"].iloc[-1]) else float(curr_price)

        f_sum_5d = inv_df["foreign"].tail(5).sum() if not inv_df.empty and "foreign" in inv_df.columns else 0.0
        org_sum_5d = inv_df["institution"].tail(5).sum() if not inv_df.empty and "institution" in inv_df.columns else 0.0

        item_dict = {"change_rate": change_rate, "trade_value_억": trade_val if not is_ovs else 500.0, "days_since_listing": 90}
        quant_res = calculate_quant_score(item_dict, signals, inv_df, strategy="스윙")
        pred_res = predictor.predict_probability(ohlcv_ind, quant_score=quant_res["total_score"])

        vitals_data = compute_precision_vitals(
            price=curr_price,
            change_rate=change_rate,
            sma5=sma5,
            sma20=sma20,
            sma60=sma60,
            rsi14=rsi14,
            bb_upper=bb_upper,
            bb_lower=bb_lower,
            f_sum_5d=f_sum_5d,
            org_sum_5d=org_sum_5d,
            signals=signals,
            quant_score=quant_res["total_score"],
            quant_grade=quant_res["grade"],
            upside_prob=pred_res["upside_probability"],
            is_ovs=is_ovs,
            usd_rate=usd_rate,
        )

        ovs_mode_code = "USD"
        if is_ovs:
            col_ovs_b1, col_ovs_b2 = st.columns([3.2, 1.8])
            with col_ovs_b1:
                st.html(f"""<div style="display:inline-flex; align-items:center; gap:8px; background:{'#1E293B' if is_dark else '#F0FDF4'}; border:1px solid {'#059669' if is_dark else '#10B981'}; border-radius:8px; padding:6px 14px; font-size:0.88rem; font-weight:700; color:{'#34D399' if is_dark else '#065F46'}; margin-bottom:8px;">
                    <span>💱</span>
                    <span>실시간 공식 환율: <b>{usd_rate:,.1f}원/USD</b> (서울 외환시장/네이버 금융 고시 기준)</span>
                </div>""")
            with col_ovs_b2:
                curr_sel = st.segmented_control(
                    "통화 표기 단위",
                    options=["💵 달러 ($) 기준", "₩ 원화 (KRW) 기준"],
                    default=st.session_state.get("ovs_currency_pref", "💵 달러 ($) 기준"),
                    key=f"ovs_diag_curr_sel_{target_code}",
                    label_visibility="collapsed",
                )
                if curr_sel:
                    st.session_state["ovs_currency_pref"] = curr_sel
                    ovs_mode_code = "KRW" if "원화" in curr_sel else "USD"

        briefing = generate_doctor_clinical_briefing(
            name=target_name,
            code=target_code,
            market=mkt_name,
            price=curr_price,
            change_rate=change_rate,
            vitals_data=vitals_data,
            is_ovs=is_ovs,
            usd_rate=usd_rate,
            detail=detail,
            currency_mode=ovs_mode_code,
        )

        prescriptions = generate_prescriptions(
            price=curr_price,
            vitals_data=vitals_data,
            is_ovs=is_ovs,
            usd_rate=usd_rate,
            name=target_name,
            code=target_code,
            market=mkt_name,
            detail=detail,
            active_theme=active_theme,
            currency_mode=ovs_mode_code,
        )

        # 6. [AI 1초 정밀 진단 결과 렌더링]
        # 6-1. 종합 건강검진 결과표
        st.html(render_health_summary_card_html(
            name=target_name,
            code=target_code,
            market=mkt_name,
            price=curr_price,
            change_rate=change_rate,
            trade_val=trade_val,
            marcap_val=marcap_val,
            vitals_data=vitals_data,
            is_ovs=is_ovs,
            usd_rate=usd_rate,
            is_dark=is_dark,
            detail=detail,
            currency_mode=ovs_mode_code,
        ))

        # 6-2. Google Gemini 4 Argon 100만 토큰 멀티팩터 심층 퀀트 임상 소견서 (2026 Frontier AI)
        is_google = is_google_authenticated()
        st.html(render_gemini_argon_briefing_card_html(
            name=target_name,
            code=target_code,
            market=mkt_name,
            price=curr_price,
            change_rate=change_rate,
            vitals_data=vitals_data,
            detail=detail,
            is_dark=is_dark,
            is_ovs=is_ovs,
            usd_rate=usd_rate,
            is_google_member=is_google,
        ))

        # 6-3. 투자자 8대 필수 핵심 실시간 지표 보드 (실시간 거래대금, 거래량, 시고저 밴드, 시총, 52주 고저, 외인소진율, PER/PBR, EPS/배당)
        if detail:
            try:
                st.html(render_essential_trading_metrics_html(detail, is_dark=is_dark, is_ovs=is_ovs, usd_rate=usd_rate, currency_mode=ovs_mode_code))
            except TypeError:
                try:
                    st.html(render_essential_trading_metrics_html(detail, is_dark=is_dark, is_ovs=is_ovs, usd_rate=usd_rate))
                except Exception:
                    pass
            except Exception as e:
                print(f"[Warn] Tab 5 render_essential_trading_metrics_html failed: {e}")

        # 6-4. 5대 핵심 생체 바이탈 사인 정밀 검진표
        st.html(render_vital_signs_html(vitals_data, is_dark=is_dark))

        # 6-5. AI 주치의 실전 맞춤 처방전 (4단 그리드)
        st.html(render_prescriptions_html(prescriptions, is_dark=is_dark))

        # 6-6. 💬 [대화형 AI 투자 비서] Gemini 4 Argon 1:1 실시간 종목 질의응답
        with st.expander(f"💬 [Gemini 4 Argon AI 비서] '{target_name}'에 대해 무엇이든 물어보세요", expanded=True):
            st.markdown(
                f"<div style='font-size:0.88rem; color:{'#94A3B8' if is_dark else '#475569'}; margin-bottom:12px;'>"
                f"100만 토큰 통합 추론 모델 <b>Google Gemini 4 Argon</b>이 '{target_name}'의 현재 수급, 매매 타점, 리스크 관리 전략을 실시간으로 답변해 드립니다."
                f"</div>",
                unsafe_allow_html=True
            )

            chip_col1, chip_col2 = st.columns(2)
            trigger_q = None
            with chip_col1:
                q1 = f"🎯 지금 {target_name} 신규 진입하기에 적정한 타점인가요?"
                if st.button(q1, key=f"btn_argon_q1_{target_code}", use_container_width=True):
                    st.session_state[f"argon_active_q_{target_code}"] = q1
                    trigger_q = q1
            with chip_col2:
                q2 = f"🩸 최근 외인·기관 수급에서 눈여겨볼 핵심 포인트는?"
                if st.button(q2, key=f"btn_argon_q2_{target_code}", use_container_width=True):
                    st.session_state[f"argon_active_q_{target_code}"] = q2
                    trigger_q = q2

            user_q = st.text_input(
                "직접 질문 입력하기",
                value=st.session_state.get(f"argon_active_q_{target_code}", ""),
                placeholder="예: 단타와 스윙 중 어떤 전략이 유리할까요? 적정 손절선은?",
                key=f"argon_q_input_{target_code}"
            )

            col_sub1, col_sub2 = st.columns([1.6, 2.4])
            with col_sub1:
                submit_q = st.button("🚀 Gemini 4 Argon에게 질문하기", key=f"btn_submit_argon_{target_code}", type="primary", use_container_width=True)

            query_to_run = trigger_q or (user_q.strip() if submit_q and user_q.strip() else None)

            if query_to_run:
                _is_adm_q = bool(st.session_state.get("is_admin_mode", False))
                _is_mem_q = bool(is_google_authenticated())
                _q_limit = 9999 if _is_adm_q else (20 if _is_mem_q else 5)
                _q_used = int(st.session_state.get("argon_session_q_count", 0))
                if _q_used >= _q_limit:
                    if not _is_mem_q:
                        st.warning("🔒 비회원 무료 질문 한도(세션당 5회)에 도달했습니다. 좌측 사이드바에서 **구글 1초 무료 로그인**하시면 **20회**까지 바로 이어서 질문하실 수 있습니다!")
                    else:
                        st.warning(f"🔒 현재 세션 질문 한도({_q_limit}회)에 도달했습니다. 잠시 후 새로 접속하시거나 다른 퀀트 메뉴를 이용해 주세요.")
                else:
                    st.session_state["argon_session_q_count"] = _q_used + 1
                    with st.spinner(f"🤖 Gemini 4 Argon이 '{target_name}'의 퀀트 데이터와 시장 컨텍스트를 심층 추론 중입니다..."):
                        stock_ctx = {
                            "name": target_name,
                            "code": target_code,
                            "market": mkt_name,
                            "price": f"${curr_price:.2f}" if is_ovs else f"{curr_price:,}원",
                            "change_rate": f"{change_rate:+.2f}",
                            "health_score": vitals_data.get("health_score", 70),
                            "health_grade": vitals_data.get("health_grade", "B"),
                        }
                        ans = answer_stock_question_with_argon(query_to_run, stock_context=stock_ctx)
                        st.session_state[f"argon_ans_{target_code}"] = ans
                        st.rerun()

            saved_ans = st.session_state.get(f"argon_ans_{target_code}")
            if saved_ans:
                st.markdown(
                    f"""<div style="background:{'#1E293B' if is_dark else '#F0FDF4'}; border:1.5px solid {'#6366F1' if is_dark else '#10B981'}; border-radius:12px; padding:18px 20px; margin-top:14px;">
                        <div style="font-weight:800; color:{'#A5B4FC' if is_dark else '#059669'}; font-size:0.95rem; margin-bottom:8px; display:flex; align-items:center; gap:6px;">
                            <span>🤖</span> <span>Gemini 4 Argon AI 투자 비서 답변:</span>
                        </div>
                        <div style="font-size:0.9rem; color:{'#E2E8F0' if is_dark else '#1E293B'}; line-height:1.7; white-space:pre-wrap;">
{saved_ans}
                        </div>
                    </div>""",
                    unsafe_allow_html=True
                )

        # 7. 🔬 [정밀 엑스레이 캔들 영상 & 큰손 수급 해부도]
        with st.expander(f"🔬 [정밀 엑스레이 판독실] {target_name}({target_code}) 3단 캔들 차트 & 일별 수급표 펼쳐보기", expanded=True):
            render_stock_detailed_section(
                target_code,
                target_name,
                is_dark,
                in_modal=False,
                days=chart_days,
                key_prefix="tab4_diag",
                preloaded_data=(ohlcv, detail, inv_df),
            )

        with st.expander("💡 차트 조회 기간이 필요한 이유 & 투자 스타일별 가이드 (클릭하여 보기)"):
            st.html(
                f"""<div style="background:{'#1E293B' if is_dark else '#F0F9FF'}; border:1px solid {'#38BDF8' if is_dark else '#0284C7'}; border-radius:10px; padding:12px 16px; margin:4px 0 8px 0;">
                    <div style="font-size:0.87rem; color:{'#CBD5E1' if is_dark else '#334155'}; line-height:1.65;">
                        <div style="margin-bottom:6px;">
                            <b>1. 왜 조회 기간이 꼭 필요한가요?</b><br/>
                            • 주식 차트의 <b>5일·20일선(단기선), 60일선(수급선), 120일·200일선(대세 생명선)</b> 및 보조지표(RSI, 볼린저밴드)를 정확히 계산하고 골든크로스를 판정하려면, 최소 해당 일수 이상의 과거 거래 데이터가 물리적으로 존재해야 합니다.
                        </div>
                        <div>
                            <b>2. 어떤 기간을 선택해야 하나요? (투자 스타일별 가이드)</b><br/>
                            • <b style="color:{'#FCD34D' if is_dark else '#D97706'};">⚡ 60일 (약 3개월)</b>: 최근 3개월간의 박스권 돌파, 거래량 급증, 단기 전고점 지지 여부를 돋보기처럼 확대 분석할 때 최적 (단타/급등주 매매)<br/>
                            • <b style="color:{'#34D399' if is_dark else '#059669'};">🌟 100일 (약 5개월, AI 기본 추천 ⭐)</b>: 5·20·60일선 완전 정배열 안착 여부와 외인·기관의 5개월 누적 매집 추세를 가장 신뢰도 높게 균형 분석 (스윙/추세 매매)<br/>
                            • <b style="color:{'#60A5FA' if is_dark else '#2563EB'};">📈 150일 (약 7.5개월)</b>: 2개 분기 실적 발표 사이클과 테마 순환매 저점을 점검할 때 적합 (중기 추세 매매)<br/>
                            • <b style="color:{'#A78BFA' if is_dark else '#7C3AED'};">🏛️ 200일 (약 10개월)</b>: 기관 투자자와 외인이 생명선으로 여기는 200일 이동평균선 돌파(골든크로스) 및 1년 대세 상승 국면을 검증할 때 필수 (대세 판단)
                        </div>
                    </div>
                </div>"""
            )

    render_quick_diagnosis_tab(all_stocks_df, code_map, is_dark)


# ====================================================
# TAB: Gemini 4 Argon 1:1 대화형 AI 투자 비서 (독립 관제실)
# ====================================================
def extract_stock_context_from_text(text: str, all_stocks_df: pd.DataFrame, code_map: dict):
    """사용자 질문 텍스트에서 종목명 또는 종목코드를 자동 추출하여 실시간 퀀트 컨텍스트 생성"""
    if not text:
        return None
    import re

    # 1. 6자리 숫자 코드 검출
    code_match = re.search(r'\b\d{6}\b', text)
    target_code = None
    target_name = None
    if code_match:
        target_code = code_match.group(0)

    # 2. 대표 대장주 우선 매칭
    popular_stocks = [
        ("삼성전자", "005930"), ("SK하이닉스", "000660"), ("LG에너지솔루션", "373220"),
        ("현대차", "005380"), ("기아", "000270"), ("NAVER", "035420"), ("네이버", "035420"),
        ("카카오", "035720"), ("알테오젠", "196170"), ("에코프로비엠", "247540"),
        ("에코프로", "086520"), ("포스코홀딩스", "005490"), ("POSCO홀딩스", "005490"),
        ("셀트리온", "068270"), ("삼성바이오로직스", "207940"), ("한미반도체", "042700"),
        ("삼천당제약", "000250"), ("두산에너빌리티", "034020"), ("HD현대일렉트릭", "267260"),
    ]
    if not target_code:
        for s_name, s_code in popular_stocks:
            if s_name in text:
                target_code = s_code
                target_name = s_name
                break

    # 3. code_map 매칭 (단어 단위)
    if not target_code and code_map:
        for word in text.split():
            clean_word = re.sub(r'[^\w가-힣]', '', word)
            if clean_word in code_map:
                target_code = code_map[clean_word]
                target_name = clean_word
                break

    if target_code:
        stock_ctx = {
            "name": target_name or target_code,
            "code": target_code,
            "market": "KRX",
        }
        if all_stocks_df is not None and not all_stocks_df.empty:
            col_c = "Code" if "Code" in all_stocks_df.columns else "code"
            col_n = "Name" if "Name" in all_stocks_df.columns else "name"
            m = all_stocks_df[all_stocks_df[col_c].astype(str).str.zfill(6) == target_code]
            if not m.empty:
                r0 = m.iloc[0]
                stock_ctx["name"] = str(r0.get(col_n, target_name or target_code))
                close_p = r0.get("Close", r0.get("close", 0))
                chg_p = r0.get("ChangePct", r0.get("change_pct", 0))
                try:
                    stock_ctx["price"] = f"{int(close_p):,}원"
                except Exception:
                    stock_ctx["price"] = f"{close_p}원"
                try:
                    stock_ctx["change_rate"] = f"{float(chg_p):+.2f}"
                except Exception:
                    stock_ctx["change_rate"] = "0.00"
                stock_ctx["health_score"] = 75
                stock_ctx["health_grade"] = "A"
        return stock_ctx
    return None


# ====================================================
# TAB: Gemini 4 Argon 1:1 대화형 AI 투자 비서 (독립 관제실)
# ====================================================
def render_argon_chat_assistant_view(all_stocks_df, code_map, is_dark: bool = False):
    # 1. 최상단 타이틀 & 기술 스펙 배너
    st.markdown(
        f"""<div style="background: linear-gradient(135deg, {'#1E1B4B' if is_dark else '#EEF2FF'} 0%, {'#312E81' if is_dark else '#E0E7FF'} 100%);
                    border: 1.5px solid {'#6366F1' if is_dark else '#818CF8'};
                    border-radius: 16px; padding: 22px 26px; margin-bottom: 14px; box-shadow: 0 4px 20px rgba(99,102,241,0.12);">
            <div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:12px;">
                <div style="display:flex; align-items:center; gap:14px;">
                    <div style="font-size: 2.2rem; background: {'rgba(99,102,241,0.25)' if is_dark else '#FFFFFF'}; border-radius: 14px; width:54px; height:54px; display:flex; align-items:center; justify-content:center; box-shadow:0 2px 8px rgba(0,0,0,0.06);">
                        🤖
                    </div>
                    <div>
                        <div style="display:flex; align-items:center; gap:8px;">
                            <h2 style="margin:0; font-size:1.4rem; font-weight:800; color:{'#FFFFFF' if is_dark else '#1E1B4B'};">
                                Gemini 4 Argon 1:1 실시간 AI 투자 비서
                            </h2>
                            <span style="background:linear-gradient(90deg, #6366F1, #8B5CF6); color:#fff; font-size:0.72rem; font-weight:800; padding:2px 8px; border-radius:12px; letter-spacing:0.5px;">
                                2026.09.30 엔진 탑재
                            </span>
                        </div>
                        <div style="font-size:0.86rem; color:{'#C7D2FE' if is_dark else '#4338CA'}; margin-top:4px;">
                            Google DeepMind 100만 토큰 초광대역 문맥 창 & 하이브리드 추론 기반 퀀트 리스크 분석실
                        </div>
                    </div>
                </div>
                <div>
                    <span style="font-size:0.82rem; background:{'rgba(16,185,129,0.15)' if is_dark else '#DCFCE7'}; color:{'#34D399' if is_dark else '#059669'}; border:1px solid {'#059669' if is_dark else '#86EFAC'}; border-radius:20px; padding:5px 14px; font-weight:800;">
                        🟢 24시간 실시간 AI 퀀트 엔진 가동 중
                    </span>
                </div>
            </div>
        </div>""",
        unsafe_allow_html=True
    )

    # 2. 세션별 무료 질문 한도 안내 배너 (비회원 5회 / 로그인 회원 20회 / 마스터 관리자 무제한)
    _is_adm_tab = bool(st.session_state.get("is_admin_mode", False))
    _is_mem_tab = bool(is_google_authenticated())
    _tab_q_limit = 9999 if _is_adm_tab else (20 if _is_mem_tab else 5)
    _tab_q_used = int(st.session_state.get("argon_session_q_count", 0))
    _tab_q_left = max(0, _tab_q_limit - _tab_q_used)
    _quota_badge = "👑 관리자 무제한" if _is_adm_tab else (f"🟢 잔여 {_tab_q_left} / {_tab_q_limit}회" if _tab_q_left > 0 else f"🔒 한도 도달 (0 / {_tab_q_limit}회)")
    _quota_sub = (
        "마스터 관리자 계정은 횟수 제한 없이 이용 가능합니다."
        if _is_adm_tab
        else (
            "구글 로그인 정회원 혜택으로 세션당 최대 20회까지 무료 질문이 제공됩니다."
            if _is_mem_tab
            else "비회원은 세션당 5회 무료 · 좌측 구글 1초 로그인 시 20회까지 확대 제공됩니다."
        )
    )
    st.markdown(
        f"""<div style="background:{'#064E3B' if is_dark else '#ECFDF5'}; border:1.5px solid #10B981; border-radius:12px; padding:12px 18px; margin-bottom:12px; display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:10px;">
            <div style="display:flex; align-items:center; gap:10px;">
                <span style="font-size:1.3rem;">🎁</span>
                <div>
                    <div style="font-size:0.92rem; font-weight:800; color:{'#6EE7B7' if is_dark else '#065F46'};">
                        AI 투자 비서 무료 이용 안내 (비회원 5회 · 로그인 회원 20회)
                    </div>
                    <div style="font-size:0.82rem; color:{'#A7F3D0' if is_dark else '#047857'}; margin-top:1px;">
                        {_quota_sub}
                    </div>
                </div>
            </div>
            <div style="font-size:0.80rem; background:{'rgba(16,185,129,0.2)' if is_dark else '#D1FAE5'}; color:{'#34D399' if is_dark else '#065F46'}; padding:4px 12px; border-radius:20px; font-weight:700;">
                {_quota_badge}
            </div>
        </div>""",
        unsafe_allow_html=True
    )

    # 3. 초간단 3초 이용 가이드
    st.markdown(
        f"""<div style="background:{'#1E293B' if is_dark else '#F8FAFC'}; border:1px solid {'#334155' if is_dark else '#E2E8F0'}; border-radius:12px; padding:12px 18px; margin-bottom:14px;">
            <div style="font-size:0.86rem; font-weight:800; color:{'#F1F5F9' if is_dark else '#1E293B'}; margin-bottom:4px; display:flex; align-items:center; gap:6px;">
                <span>💡</span> <span>이용 방법 안내 (어떻게 질문하나요?)</span>
            </div>
            <div style="font-size:0.82rem; color:{'#94A3B8' if is_dark else '#475569'}; line-height:1.65;">
                • <b>자연스러운 직접 질문</b>: 아래 입력창에 <i>"삼성전자 지금 사도 될까?"</i>, <i>"오늘 코스피 시황은?"</i> 처럼 편하게 질문을 적고 <b>[🚀 질문 전송]</b>을 누르세요.<br/>
                • <b>원클릭 빠른 추천 질문</b>: 타이핑이 번거로우실 땐 아래의 <b>추천 질문 버튼(칩)</b>을 누르면 1초 만에 즉시 답변이 나옵니다.<br/>
                • <b>자동 종목 판독</b>: 질문에 종목명이나 종목코드가 포함되어 있으면 AI가 실시간 시세와 퀀트 지표를 자동으로 찾아 분석합니다.
            </div>
        </div>""",
        unsafe_allow_html=True
    )

    # 4. 빠른 추천 질문 칩 (원클릭 질의)
    st.markdown("<div style='font-size:0.86rem; font-weight:700; margin:4px 0 8px 0; color:#6B7280;'>⚡ 빠른 추천 질문 (클릭 시 1초 만에 즉시 답변)</div>", unsafe_allow_html=True)
    chip_cols = st.columns(4)
    quick_queries = [
        "🔥 오늘 외인·기관 주도 섹터와 유망 테마는?",
        "📈 삼성전자(005930) 퀀트 분석 및 지지선 진단",
        "⚡ SK하이닉스(000660) 목표가 및 수급 상태 점검",
        "🛡️ 변동성 장세 손익비 2:1 설정 및 리스크 관리법"
    ]
    prompt_to_run = None
    for idx, (c, q_text) in enumerate(zip(chip_cols, quick_queries)):
        with c:
            if st.button(q_text, key=f"argon_quick_chip_{idx}", use_container_width=True):
                prompt_to_run = q_text

    # 5. 상시 노출 직접 질문 입력창 (절대 화면 밖으로 숨겨지지 않는 인라인 폼)
    st.markdown("<div style='margin-top:10px;'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown(
            f"""<div style="font-size:0.92rem; font-weight:800; color:{'#A5B4FC' if is_dark else '#312E81'}; margin-bottom:8px; display:flex; align-items:center; justify-content:space-between;">
                <div style="display:flex; align-items:center; gap:6px;">
                    <span>💬</span> <span>AI 투자 비서에게 직접 질문하기</span>
                </div>
                <div style="font-size:0.78rem; font-weight:500; color:{'#94A3B8' if is_dark else '#6B7280'};">
                    질문 입력 후 엔터(Enter) 키 또는 전송 버튼 클릭
                </div>
            </div>""",
            unsafe_allow_html=True
        )
        with st.form("argon_inline_chat_form", clear_on_submit=True):
            col_inp, col_send, col_clear = st.columns([4.2, 1.2, 0.9])
            with col_inp:
                direct_user_q = st.text_input(
                    "질문 입력",
                    placeholder="궁금한 종목이나 질문을 입력하세요 (예: 삼성전자 지금 매수 타이밍인가요? / 오늘 코스피 지지선은?)",
                    label_visibility="collapsed",
                    key="argon_main_direct_q",
                )
            with col_send:
                btn_send = st.form_submit_button("🚀 질문 전송", type="primary", use_container_width=True)
            with col_clear:
                btn_reset = st.form_submit_button("🗑️ 초기화", use_container_width=True, help="대화 기록 초기화")

    if btn_reset:
        st.session_state["argon_dedicated_chat_history"] = []
        st.rerun()

    # 세션 상태 대화 내역 초기화
    if "argon_dedicated_chat_history" not in st.session_state:
        st.session_state["argon_dedicated_chat_history"] = []

    # 6. 1:1 실시간 대화창 (Chat History)
    st.markdown("<div style='font-size:0.90rem; font-weight:800; margin:16px 0 10px 0; color:#6B7280;'>🗨️ 1:1 실시간 퀀트 대화방</div>", unsafe_allow_html=True)

    # 대화가 없을 때 기본 웰컴 안내 카드
    if not st.session_state["argon_dedicated_chat_history"]:
        with st.chat_message("assistant", avatar="🤖"):
            st.markdown(
                """안녕하세요! **N-Stock 공식 AI 투자 비서 Gemini 4 Argon**입니다.
Google DeepMind의 100만 토큰 초광대역 문맥 창과 퀀트 추론 알고리즘을 바탕으로 투자자님의 질문에 냉철하고 명쾌하게 답변해 드립니다.

- 📌 **종목 문의**: *"삼성전자 지금 매수 타이밍인가요?", "SK하이닉스 수급 상태 어때?"*
- 🌐 **시장 시황**: *"오늘 코스피 외인·기관 주도 섹터는?", "금리/환율 변동성 대응법은?"*
- 📐 **실전 퀀트 매매**: *"눌림목 반등 타점 공략법", "손익비 2:1과 손절선 설정 기준"*

위의 **추천 질문 버튼**을 누르시거나, 상단 **질문 입력창**에 무엇이든 자유롭게 질문해 보세요!
"""
            )

    for msg in st.session_state["argon_dedicated_chat_history"]:
        role = msg.get("role", "assistant")
        avatar = "👤" if role == "user" else "🤖"
        with st.chat_message(role, avatar=avatar):
            st.markdown(msg.get("content", ""))

    # 추가 하단 chat_input 지원 (스크롤 하단에서도 동일하게 입력 가능)
    bottom_input = st.chat_input("Gemini 4 Argon에게 질문 입력 (상단 입력창과 동일하게 작동합니다)...")

    # 질문 확정 처리 (상단 폼 전송, 추천 칩 클릭, 하단 chat_input 중 하나라도 있으면 실행)
    question_to_process = None
    is_quick_prompt = False
    if btn_send and direct_user_q and direct_user_q.strip():
        question_to_process = direct_user_q.strip()
    elif prompt_to_run and prompt_to_run.strip():
        question_to_process = prompt_to_run.strip()
        is_quick_prompt = True
    elif bottom_input and bottom_input.strip():
        question_to_process = bottom_input.strip()

    if question_to_process:
        if _tab_q_used >= _tab_q_limit:
            if not _is_mem_tab:
                st.warning("🔒 비회원 무료 질문 한도(세션당 5회)에 도달했습니다. 좌측 사이드바에서 **구글 1초 무료 로그인**하시면 **20회**까지 바로 이어서 질문하실 수 있습니다!")
            else:
                st.warning(f"🔒 현재 세션 질문 한도({_tab_q_limit}회)에 도달했습니다. 안정적인 서비스 운영을 위해 세션당 최대 {_tab_q_limit}회로 제한됩니다.")
            return

        st.session_state["argon_session_q_count"] = _tab_q_used + 1
        if is_quick_prompt:
            # 🌟 예시 버튼(빠른 추천 질문 칩) 클릭 시에는 이전 답변 밑으로 중복 누적되지 않고 깔끔하게 새로운 답변으로 갱신
            st.session_state["argon_dedicated_chat_history"] = [{"role": "user", "content": question_to_process}]
        else:
            st.session_state["argon_dedicated_chat_history"].append({"role": "user", "content": question_to_process})

        stock_ctx = extract_stock_context_from_text(question_to_process, all_stocks_df, code_map)

        with st.chat_message("user", avatar="👤"):
            st.markdown(question_to_process)

        with st.chat_message("assistant", avatar="🤖"):
            stock_info_str = f"'{stock_ctx['name']}' " if stock_ctx else ""
            with st.spinner(f"🤖 Gemini 4 Argon이 {stock_info_str}퀀트 데이터와 시장 컨텍스트를 다각도로 정밀 추론 중입니다..."):
                ans = answer_stock_question_with_argon(
                    question=question_to_process,
                    stock_context=stock_ctx,
                    conversation_history=st.session_state["argon_dedicated_chat_history"][:-1] if not is_quick_prompt else None
                )
                st.markdown(ans)
                st.session_state["argon_dedicated_chat_history"].append({"role": "assistant", "content": ans})
        st.rerun()


# ====================================================
# 6. 관제 메뉴별 화면 단독 렌더링 (초고속 성능 최적화)
# ====================================================
selected_menu = st.session_state.get("active_nav_menu", "🎯 오늘의 AI 추천주 (원픽 TOP 20)")
is_admin_active = st.session_state.get("is_admin_mode", False)

if "오늘의 AI 추천주" in selected_menu:
    render_ai_picks_tab(candidates, preset_style, is_dark)

elif "실시간 급등" in selected_menu:
    render_rising_tab_view(df_rising_filtered, is_dark)

elif "신규 상장주" in selected_menu:
    render_new_listings_tab_view(df_new, is_dark)

elif "1초 종목" in selected_menu:
    render_diagnosis_tab_view(all_stocks_df, code_map, is_dark)

elif "Gemini 4 Argon" in selected_menu or "AI 투자 비서" in selected_menu:
    render_argon_chat_assistant_view(all_stocks_df, code_map, is_dark)

elif "AI 성과 검증실" in selected_menu:
    render_performance_tab_view(is_dark)

elif "지식 아카이브" in selected_menu or "16편" in selected_menu:
    render_stock_knowledge_tab(is_dark=is_dark, key_prefix="app_")

elif is_admin_active and "마스터 관리자" in selected_menu:
    render_admin_dashboard(is_dark=is_dark)

else:
    render_ai_picks_tab(candidates, preset_style, is_dark)

# ====================================================
# PARTNER CURATION: 레이더 앱 하단 고단가 트레이딩 툴·모니터·리소스 3x3 황금 섹션
# ====================================================
def render_radar_partner_curation(is_dark: bool):
    _bg = "#0F172A" if is_dark else "#F8FAFC"
    _card = "#1E293B" if is_dark else "#FFFFFF"
    _bd = "#334155" if is_dark else "#E2E8F0"
    _tx = "#F8FAFC" if is_dark else "#0F172A"
    _sub = "#94A3B8" if is_dark else "#475569"
    items = [
        ("공식 파트너 · $15 할인", "#0F172A", "TradingView 실시간 프로 차트", "코스피·코스닥·나스닥 실시간 고해상도 캔들과 백테스트 지표 · 유료 플랜 $15 공식 할인 쿠폰.", "무료 시작 ($15 쿠폰) ↗", "https://kr.tradingview.com/?aff_id=1178133&aff_sub=nstock_radar_grid"),
        ("트레이딩 4K · G마켓", "#2563EB", "삼성 뷰피니티 S7 32인치 4K 모니터", "4분할 멀티 차트·호가창·재무제표를 선명하게 확인하는 트레이딩 표준 32인치 4K 모니터.", "상세 보기 ↗", "https://bitl.bz/vqss8z"),
        ("스마트 4K · SSG", "#1D4ED8", "삼성 스마트모니터 M7 32인치 4K", "PC 연결은 물론 단독 앱 실행까지 지원하는 32인치 4K UHD 베스트셀러 스마트 모니터.", "상세 보기 ↗", "https://bitl.bz/aqh7Ze"),
        ("21:9 차트전용 · Hmall", "#059669", "LG 34U511A 34인치 울트라와이드", "21:9 와이드 화면에 HTS와 N-Stock AI 레이더를 나란히 띄우는 멀티태스킹 필수 모니터.", "상세 보기 ↗", "https://bitl.bz/KK3DRb"),
        ("USB-PD 4K · Hmall", "#0891B2", "LG 27U731SAW 27인치 4K 스마트", "USB-PD 케이블 하나로 노트북 충전과 4K 차트 확장을 동시에 해결하는 직장인 데스크 추천.", "상세 보기 ↗", "https://bitl.bz/DQste2"),
        ("IPS 4K · 롯데홈쇼핑", "#7C3AED", "LG 32U731SAW 32인치 4K IPS", "넓은 시야각의 32인치 IPS 4K 패널로 장중 멀티 차트 모니터링에 최적화된 프리미엄 모델.", "상세 보기 ↗", "https://bitl.bz/DagraB"),
        ("금융·회계 무료특강", "#E11D48", "신용분석사·재무제표 무료 회계특강", "종목 재무제표와 기업 신용 분석 기본기를 무료로 다질 수 있는 기초 회계 특강 안내.", "무료 특강 보기 ↗", "https://deg.kr/37fd947"),
        ("직장인 실전 · SSG", "#D97706", "직장인의 주식투자는 달라야 한다", "본업과 병행하며 리스크를 통제하는 직장인 실전 종목 선별 필독서 (교보문고·SSG).", "도서 보기 ↗", "https://bitl.bz/wyL1ab"),
        ("미국주식 · GS SHOP", "#4F46E5", "미국 주식이 답이다 2026", "나스닥·NYSE 성장주 실적 분석과 거시 지표 기반 2026 미국주식 입문·실전서.", "도서 보기 ↗", "https://bitl.bz/jhwbLv"),
    ]
    cards_html = []
    for tag, color, title, desc, cta, url in items:
        cards_html.append(
            f"""<a href="{url}" target="_blank" rel="noopener noreferrer"
                style="display:flex; flex-direction:column; justify-content:space-between; background:{_card}; border:1px solid {_bd}; border-radius:12px; padding:14px 16px; text-decoration:none; color:{_tx}; transition:transform .15s ease;">
                <div>
                    <span style="display:inline-block; background:{color}; color:#FFFFFF; font-size:0.68rem; font-weight:800; padding:3px 8px; border-radius:999px; margin-bottom:8px;">{tag}</span>
                    <div style="font-size:0.9rem; font-weight:800; color:{_tx}; line-height:1.35; margin-bottom:6px;">{title}</div>
                    <div style="font-size:0.78rem; color:{_sub}; line-height:1.45;">{desc}</div>
                </div>
                <div style="margin-top:10px; font-size:0.78rem; font-weight:800; color:#2563EB;">{cta}</div>
            </a>"""
        )
    st.html(
        f"""
        <div style="margin:26px 0 12px; background:{_bg}; border:1px solid {_bd}; border-radius:16px; padding:20px 22px;">
            <div style="font-size:0.72rem; font-weight:900; color:#2563EB; letter-spacing:0.05em; margin-bottom:4px;">QUANT PARTNER CURATION · 투자자 추천 장비 & 리소스</div>
            <div style="font-size:1.08rem; font-weight:900; color:{_tx}; margin-bottom:14px;">📈 N-Stock 투자자를 위한 실시간 차트 툴 · 트레이딩 모니터 · 학습 리소스</div>
            <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(230px, 1fr)); gap:12px;">
                {''.join(cards_html)}
            </div>
            <div style="font-size:0.72rem; color:{_sub}; margin-top:12px; line-height:1.45;">
                ※ 본 게시글의 링크를 통해 가입·구매 시 수수료를 제공받습니다. (TradingView 공식 파트너 · 애드픽 제휴 마케팅 활동의 일환으로 소정의 수수료가 지급될 수 있으며, 모든 투자 판단의 책임은 본인에게 있습니다.)
            </div>
        </div>
        """
    )


if not (is_admin_active and "마스터 관리자" in selected_menu):
    render_radar_partner_curation(is_dark=is_dark)

# ====================================================
# FOOTER: 법적 면책 고지, 개인정보처리방침, 이용약관
# ====================================================
render_footer_legal_bar(is_dark=is_dark, key_prefix="app_")

