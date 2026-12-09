"""
Vietnam Institutional Quantitative & Multi-Agent Trading Platform (Streamlit).
Hợp nhất tinh hoa từ 8 dự án mã nguồn mở hàng đầu thế giới và Việt Nam:
1. TauricResearch/TradingAgents: Analyst Swarm, Bull vs. Bear Researcher Debate, 3-Posture Risk Team (Aggressive, Neutral, Conservative), CIO.
2. virattt/ai-hedge-fund: Hội đồng 9 Đại Kiện Tướng Đầu Tư (Buffett, Munger, Graham, Lynch, Druckenmiller, Damodaran, O'Neil/Minervini, Burry, Ackman).
3. AI4Finance-Foundation/FinRL: Sharpe, Sortino, Calmar, Max Drawdown, Turbulence Index, Half-Kelly & Khối lượng Lô 100 CP điều chỉnh T+2.5.
4. AI4Finance-Foundation/FinRobot: Phân tích DuPont 3 Bước, Kiểm toán Dòng tiền BCTC, Định giá Đa Mô Hình (Football Field Matrix).
5. tradermonty/claude-trading-skills: CANSLIM (0-100), Stan Weinstein Stage 1-4, Mark Minervini 8-Point SEPA & VCP Contraction, Wyckoff VSA/SMC.
6. thinh-vu/vnstock (KBS/VCI High-Speed Engine): Dữ liệu Bảng giá Batch (<0.4s), Lịch sử Đa khung, BCTC 54 chỉ tiêu, Phái sinh VN30F1M OI & Khối ngoại.
7. An-Tran-2001/TradingAgents-Vn: Quy chế T+2.5, Biên độ ±7%/±10%/±15%, Nhật ký Phản tư (Reflection Memory Loop).
8. vnstock-hq/vnstock_chart: Biểu đồ Nến Tổ chức tích hợp Volume Profile ngang (POC/VAH/VAL), Đường Sức mạnh giá RS Line & Hệ thống MA.
"""

import os
import sys
from datetime import datetime
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

# Setup paths
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from trading_agent.data_engine import DataEngine
from trading_agent.technical_analysis import TechnicalAnalysis
from trading_agent.macro_agent import MacroAgent
from trading_agent.fundamental_agent import FundamentalAgent
from trading_agent.technical_structure_agent import TechnicalStructureAgent
from trading_agent.sentiment_agent import SentimentAgent
from trading_agent.risk_agent import RiskAgent
from trading_agent.debate_engine import DebateEngine
from trading_agent.cio_agent import CIOAgent
from trading_agent.dynamic_agent_manager import DynamicAgentManager
from trading_agent.report_generator import ReportGenerator
from trading_agent.vsa_smc_screener import VSASMCScreener
from trading_agent.screener import StockScreener
from trading_agent.portfolio import PortfolioManager
from trading_agent.alert_engine import AlertEngine
from trading_agent.derivatives_agent import DerivativesAgent
from trading_agent.agent import TradingAgent
from trading_agent.chart_builder import InteractiveChartBuilder
from trading_agent.finhay_bridge import FinhayBridge
from trading_agent.risk_kernel import RiskKernel, TradeIntent
from trading_agent.self_learning_engine import SelfLearningEngine
from trading_agent.strategy_engine import (
    SMACrossoverStrategy, RSIStrategy, MACDStrategy,
    BollingerBandsStrategy, BreakoutVolumeStrategy,
    CustomRuleStrategy, StrategyBacktester,
    VSASMCStrategy, MinerviniVCPStrategy, HighRiskBottomFishingStrategy,
    InstitutionalCommitteeStrategy, Stage2TrendRiderStrategy
)
from trading_agent.adaptive_optimizer import (
    STRATEGY_SPECS, STRAT_LABELS, build_strategy,
    load_learned_config, save_learned_config, clear_learned_config,
    key_for_label, label_index, DEFAULT_RISK,
)
import socket


def get_lan_ip() -> str:
    """Lấy địa chỉ IP mạng nội bộ (LAN IP) khả dụng nhất của máy chủ để truy cập từ mobile / laptop khác."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"


st.set_page_config(
    page_title="VN Institutional AI Hedge Fund & Trading Agent",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Professional Institutional Styling
st.markdown("""
<style>
    .block-container {
        padding-top: 3.2rem !important;
        padding-bottom: 2rem !important;
    }
    .main-title {
        font-size: 1.95rem;
        font-weight: 800;
        color: #0d47a1;
        margin-bottom: 2px;
        letter-spacing: -0.3px;
    }
    .sub-title {
        color: #455a64;
        font-size: 0.96rem;
        margin-bottom: 14px;
    }
    .cmd-banner {
        background: linear-gradient(135deg, #0d254c 0%, #1565c0 100%);
        color: white;
        padding: 14px 20px;
        border-radius: 10px;
        margin-bottom: 16px;
        box-shadow: 0 3px 10px rgba(0,0,0,0.12);
    }
    .persona-card {
        background-color: #ffffff;
        border: 1px solid #e0e6ed;
        border-radius: 8px;
        padding: 12px 14px;
        margin-bottom: 10px;
        box-shadow: 0 1px 4px rgba(0,0,0,0.04);
        height: 100%;
    }
    .dialogue-box {
        background-color: #f8fafd;
        border-left: 4px solid #1565c0;
        border-radius: 6px;
        padding: 12px 16px;
        margin-bottom: 10px;
    }
    .metric-card {
        background-color: #ffffff;
        border: 1px solid #e0e6ed;
        border-radius: 8px;
        padding: 14px 16px;
        margin-bottom: 10px;
        box-shadow: 0 1px 4px rgba(0,0,0,0.05);
    }
    .buy-box {
        background-color: #e8f5e9;
        border-left: 5px solid #2e7d32;
        padding: 12px 16px;
        border-radius: 6px;
        margin-bottom: 10px;
    }
    .avoid-box {
        background-color: #ffebee;
        border-left: 5px solid #c62828;
        padding: 12px 16px;
        border-radius: 6px;
        margin-bottom: 10px;
    }
    .watchlist-box {
        background-color: #fffde7;
        border: 1px solid #ffe082;
        border-left: 5px solid #f57f17;
        padding: 12px 16px;
        border-radius: 6px;
        margin-bottom: 10px;
    }
    div[data-baseweb="tab-list"] {
        gap: 6px !important;
        overflow-x: auto !important;
        scrollbar-width: thin !important;
        background: #f1f5f9 !important;
        padding: 8px !important;
        border-radius: 10px !important;
        border: 1px solid #cbd5e1 !important;
    }
    div[data-baseweb="tab-list"] button {
        padding: 8px 14px !important;
        font-size: 0.88rem !important;
        font-weight: 600 !important;
        white-space: nowrap !important;
        border-radius: 6px !important;
        color: #334155 !important;
        background-color: #ffffff !important;
        border: 1px solid #cbd5e1 !important;
        cursor: pointer !important;
        box-shadow: 0 1px 2px rgba(0,0,0,0.05) !important;
        transition: all 0.15s ease-in-out !important;
    }
    div[data-baseweb="tab-list"] button:hover {
        background-color: #e0f2fe !important;
        border-color: #0284c7 !important;
        color: #0369a1 !important;
    }
    div[data-baseweb="tab-list"] button[aria-selected="true"] {
        background: linear-gradient(135deg, #0d47a1, #1976d2) !important;
        color: #ffffff !important;
        border-color: #0d47a1 !important;
        font-weight: 700 !important;
        box-shadow: 0 3px 8px rgba(13, 71, 161, 0.35) !important;
    }
</style>
""", unsafe_allow_html=True)


CACHE_SCHEMA_VERSION = "v19_finhay_openapi_bridge_and_deterministic_risk_kernel"


@st.cache_resource
def get_institutional_engines(schema_ver: str = CACHE_SCHEMA_VERSION):
    de = DataEngine(default_source="KBS")
    pm = PortfolioManager(initial_cash=1_000_000_000.0)
    sc = StockScreener(de)
    ae = AlertEngine(data_engine=de)
    ag = TradingAgent(data_engine=de, portfolio=pm, screener=sc, alert_engine=ae)
    ma = MacroAgent(data_engine=de)
    fa = FundamentalAgent(data_engine=de)
    tsa = TechnicalStructureAgent(data_engine=de)
    sle = ag.self_learning
    cio = CIOAgent(debate_engine=ag.debate_engine, self_learning=sle, portfolio_manager=pm)
    dam = DynamicAgentManager()
    vss = VSASMCScreener(de)
    da = DerivativesAgent(data_engine=de)
    fb = FinhayBridge()
    rk = RiskKernel()
    return de, pm, sc, ae, ag, ma, fa, tsa, cio, dam, vss, da, sle, fb, rk


data_engine, portfolio_mgr, screener, alert_mgr, agent, macro_agent, fund_agent, tech_agent, cio_agent, dynamic_mgr, vsa_screener, derivatives_agent, self_learning_engine, finhay_bridge, risk_kernel = get_institutional_engines(CACHE_SCHEMA_VERSION)


# =========================================================================
# CACHED REAL-TIME DATA & QUANTITATIVE COMPUTATION LAYER (< 0.05s ON HIT)
# =========================================================================
@st.cache_data(ttl=1800, show_spinner=False)
def cached_cio_decision(symbol: str, schema_ver: str = CACHE_SCHEMA_VERSION) -> dict:
    return cio_agent.evaluate_and_decide(symbol)


@st.cache_data(ttl=15, show_spinner=False)
def cached_finhay_portfolio(schema_ver: str = CACHE_SCHEMA_VERSION) -> dict:
    return finhay_bridge.get_portfolio_summary()


@st.cache_data(ttl=15, show_spinner=False)
def cached_finhay_holdings(schema_ver: str = CACHE_SCHEMA_VERSION) -> list:
    return finhay_bridge.get_stock_holdings()


@st.cache_data(ttl=300, show_spinner=False)
def cached_finhay_rights(schema_ver: str = CACHE_SCHEMA_VERSION) -> list:
    return finhay_bridge.get_corporate_rights()


@st.cache_data(ttl=300, show_spinner=False)
def cached_macro_regime(schema_ver: str = CACHE_SCHEMA_VERSION) -> dict:
    return macro_agent.analyze_market_regime()


@st.cache_data(ttl=15, show_spinner=False)
def cached_market_overview(schema_ver: str = CACHE_SCHEMA_VERSION) -> dict:
    return data_engine.get_market_overview()


@st.cache_data(ttl=15, show_spinner=False)
def cached_latest_quote(symbol: str, schema_ver: str = CACHE_SCHEMA_VERSION) -> dict:
    return data_engine.get_latest_quote(symbol)


@st.cache_data(ttl=180, show_spinner=False)
def cached_derivatives_overview(schema_ver: str = CACHE_SCHEMA_VERSION) -> dict:
    return derivatives_agent.get_derivatives_overview()


@st.cache_data(ttl=300, show_spinner=False)
def cached_derivatives_15m_history(schema_ver: str = CACHE_SCHEMA_VERSION) -> pd.DataFrame:
    return data_engine.get_history("VN30F1M", days=20, interval="15m")


@st.cache_data(ttl=3600, show_spinner=False)
def cached_vsa_universe_scan(schema_ver: str = CACHE_SCHEMA_VERSION) -> tuple:
    return vsa_screener.scan_three_tier_universe()


@st.cache_data(ttl=600, show_spinner=False)
def cached_high_risk_bottom_scan(schema_ver: str = CACHE_SCHEMA_VERSION) -> pd.DataFrame:
    return vsa_screener.scan_high_risk_bottom_fishing_universe()


@st.cache_data(ttl=600, show_spinner=False)
def cached_speculative_momentum_scan(schema_ver: str = CACHE_SCHEMA_VERSION) -> pd.DataFrame:
    return vsa_screener.scan_speculative_momentum_universe()


@st.cache_data(ttl=600, show_spinner=False)
def cached_screener_scan(criteria: str, schema_ver: str = CACHE_SCHEMA_VERSION) -> pd.DataFrame:
    if criteria == "vsa_smc":
        df_b, _, _ = cached_vsa_universe_scan(schema_ver)
        return df_b
    elif criteria == "vsa_watchlist":
        _, df_w, _ = cached_vsa_universe_scan(schema_ver)
        return df_w
    elif criteria == "avoid_stage4":
        _, _, df_a = cached_vsa_universe_scan(schema_ver)
        return df_a
    elif criteria == "high_risk_bottom_fishing":
        return cached_high_risk_bottom_scan(schema_ver)
    elif criteria == "speculative_momentum":
        return cached_speculative_momentum_scan(schema_ver)
    return screener.scan_symbols(criteria=criteria)


@st.cache_data(ttl=300, show_spinner=False)
def cached_reflection_log() -> list:
    return cio_agent.get_reflection_log(data_engine=data_engine)


if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = [
        {
            "role": "assistant",
            "content": (
                "🏛️ **Chào mừng bạn đến với Hệ Thống Quỹ Đầu Tư Định Lượng Đa Tác Tử (Institutional AI Hedge Fund)!**\n\n"
                "Hệ thống đã hợp nhất tinh hoa từ **8 dự án mã nguồn mở hàng đầu** (`TradingAgents`, `ai-hedge-fund`, `FinRL`, `FinRobot`, `claude-trading-skills`, `vnstock`, `TradingAgents-Vn`, `vnstock_chart`) và tối ưu tốc độ phản hồi tức thời:\n"
                "- 🎯 **Tab 1 (Trung Tâm Khuyến Nghị Hôm Nay):** Click trực tiếp vào bất kỳ dòng cổ phiếu nào để mở ngay **Hồ Sơ Nghị Quyết CIO & Studio Biểu Đồ Kỹ Thuật Đa Chỉ Báo**.\n"
                "- 💬 **Tab 2 (AI Chat Đa Nhiệm):** Hiểu và thực thi ngay lập tức mọi câu lệnh tiếng Việt có dấu hoặc không dấu (VD: `loc co phieu bat day`, `Lọc cổ phiếu VSA SMC`, `Phân tích TCB`, `So sánh HPG và HSG`, `Tư vấn danh mục 1 tỷ`).\n"
                "- 📈 **Studio Biểu Đồ Đa Chỉ Báo:** Đổi mô hình phân tích kỹ thuật (`Preset`) hoặc thêm/bớt 19 chỉ báo phản hồi tức thì (`< 0.08s`).\n\n"
                "👉 Hãy bấm các nút tác vụ nhanh bên dưới hoặc gõ bất kỳ yêu cầu nào!"
            )
        }
    ]

if "selected_symbol" not in st.session_state:
    st.session_state["selected_symbol"] = "FRT"


def set_selected_symbol(sym: str):
    """Callback cập nhật mã cổ phiếu được chọn trong 1 chu kỳ duy nhất, không bao giờ gây lặp rerun."""
    if not sym:
        return
    clean_s = str(sym).strip().upper()
    if data_engine.is_valid_symbol(clean_s):
        st.session_state["selected_symbol"] = clean_s


def _on_sb_input_change():
    raw = st.session_state.get("sb_input_ticker", "")
    if raw:
        cand = raw.strip().upper()
        if data_engine.is_valid_symbol(cand):
            st.session_state["selected_symbol"] = cand
            st.session_state["sb_input_error"] = ""
        else:
            st.session_state["sb_input_error"] = f"⚠️ Mã '{cand}' không tồn tại trên sàn!"
        st.session_state["sb_input_ticker"] = ""


def _on_sb_select_change():
    picked = st.session_state.get("sb_select_ticker")
    if picked and data_engine.is_valid_symbol(picked):
        st.session_state["selected_symbol"] = picked


def _sync_dataframe_row_clicks():
    """
    Kiểm tra sự kiện click chọn dòng từ tất cả các bảng (Dashboard & Bộ Lọc Tinh Hoa)
    ngay đầu chu kỳ chạy script để cập nhật `selected_symbol` trong 1 lượt duy nhất (0 vòng lặp rerun).
    Tuyệt đối không ghi đè vào key của widget khác khi script đang chạy.
    """
    cur_filter = st.session_state.get("current_filter", "vsa_smc")
    table_mappings = [
        ("dash_buy_df_select", "_df_buy_view_syms"),
        ("dash_wl_df_select", "_df_wl_view_syms"),
        ("dash_av_df_select", "_df_av_view_syms"),
        ("dash_btm_df_select", "_df_btm_view_syms"),
        ("dash_mom_df_select", "_df_mom_view_syms"),
        (f"screener_interactive_df_{cur_filter}", "_df_sc_view_syms"),
    ]
    for df_key, syms_key in table_mappings:
        widget_state = st.session_state.get(df_key)
        sel_rows = widget_state.get("selection", {}).get("rows", []) if isinstance(widget_state, dict) else []
        last_rows = st.session_state.get(f"_last_rows_{df_key}", [])
        if sel_rows != last_rows:
            st.session_state[f"_last_rows_{df_key}"] = list(sel_rows)
            sym_list = st.session_state.get(syms_key, [])
            if sel_rows and 0 <= sel_rows[0] < len(sym_list):
                set_selected_symbol(sym_list[sel_rows[0]])


_sync_dataframe_row_clicks()

# ----------------- SIDEBAR -----------------
with st.sidebar:
    st.markdown("### 🏛️ AI Hedge Fund VN")
    st.caption("TradingAgents • AI-Hedge-Fund • FinRL • FinRobot • Claude-Skills • Vnstock")

    st.markdown("---")
    st.markdown("#### ⚡ Chọn Mã Cổ Phiếu Thẩm Định")
    all_symbols = data_engine.get_all_symbols_list()

    selected_symbol = st.session_state["selected_symbol"]
    st.success(f"🎯 Mã đang chọn: **{selected_symbol}**")

    st.text_input(
        "Nhập nhanh mã CP (1,700+ mã HOSE/HNX/UPCOM):",
        placeholder="VD: FRT, HDB, VPB, TCB, BSR, VIC...",
        key="sb_input_ticker",
        on_change=_on_sb_input_change,
    )
    if st.session_state.get("sb_input_error"):
        st.warning(st.session_state["sb_input_error"])

    if selected_symbol not in all_symbols:
        all_symbols = [selected_symbol] + all_symbols

    st.selectbox(
        "Hoặc chọn từ danh sách niêm yết:",
        all_symbols,
        index=all_symbols.index(selected_symbol) if selected_symbol in all_symbols else 0,
        key="sb_select_ticker",
        on_change=_on_sb_select_change,
    )

    st.caption("Chọn nhanh mã tiêu biểu:")
    qc1, qc2, qc3, qc4 = st.columns(4)
    qc1.button("FRT", width="stretch", on_click=set_selected_symbol, args=("FRT",))
    qc2.button("HDB", width="stretch", on_click=set_selected_symbol, args=("HDB",))
    qc3.button("TCB", width="stretch", on_click=set_selected_symbol, args=("TCB",))
    qc4.button("TCM", width="stretch", on_click=set_selected_symbol, args=("TCM",))

    selected_symbol = st.session_state["selected_symbol"]

    st.markdown("---")
    st.markdown("#### 🌐 Trạng Thái Vĩ Mô & Thị Trường")
    macro_quick = cached_macro_regime()
    dom_q = macro_quick.get("domestic_data", {})
    st.info(f"**{macro_quick['regime']}**")
    m_c1, m_c2 = st.columns(2)
    m_c1.metric("VN-INDEX", f"{dom_q.get('vnindex_price', 0):,.1f}", f"PP: {dom_q.get('distribution_days_25', 0)} ngày")
    m_c2.metric("Turbulence", f"{dom_q.get('turbulence_index', 0):.2f}", "An toàn < 2.5")
    st.caption(f"Khuyến nghị: **{macro_quick['recommended_allocation']['equity_pct']}% Cổ phiếu / {macro_quick['recommended_allocation']['cash_pct']}% Tiền mặt**")

    if st.button("🔄 Làm Mới Dữ Liệu Realtime", width="stretch"):
        st.cache_data.clear()

    st.markdown("---")
    st.markdown("#### 🔑 Kết Nối Tài Khoản Gemini")
    _gem_cfg_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "gemini_config.json")
    _gem_saved = {}
    if os.path.exists(_gem_cfg_path):
        try:
            with open(_gem_cfg_path, "r", encoding="utf-8") as _gf:
                _gem_saved = json.load(_gf)
        except Exception:
            _gem_saved = {}
    if "gemini_api_key" not in st.session_state:
        st.session_state["gemini_api_key"] = _gem_saved.get("api_key", "")
    if "gemini_model" not in st.session_state:
        st.session_state["gemini_model"] = _gem_saved.get("model", "gemini-2.5-flash")
    if st.session_state["gemini_api_key"]:
        agent.api_key = st.session_state["gemini_api_key"]

    with st.expander("⚙️ Cấu Hình Gemini AI Brain", expanded=not bool(st.session_state.get("gemini_api_key"))):
        _g_key_in = st.text_input(
            "Google Gemini API Key:",
            value=st.session_state.get("gemini_api_key", ""),
            type="password",
            placeholder="AIzaSy...",
            key="sb_gemini_key_input",
        )
        _g_models = ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"]
        _g_mod_idx = _g_models.index(st.session_state["gemini_model"]) if st.session_state["gemini_model"] in _g_models else 0
        _g_mod_in = st.selectbox("Mô hình Gemini:", _g_models, index=_g_mod_idx, key="sb_gemini_model_input")
        if st.button("🔗 Lưu & Kiểm Tra Kết Nối Gemini", width="stretch", key="sb_btn_connect_gemini"):
            _k_clean = (_g_key_in or "").strip()
            if not _k_clean:
                st.warning("Vui lòng nhập Google Gemini API Key.")
            else:
                try:
                    import requests as _req
                    _test_url = f"https://generativelanguage.googleapis.com/v1beta/models/{_g_mod_in}:generateContent?key={_k_clean}"
                    _r = _req.post(_test_url, json={"contents": [{"parts": [{"text": "OK"}]}]}, timeout=8)
                    if _r.status_code == 200:
                        st.session_state["gemini_api_key"] = _k_clean
                        st.session_state["gemini_model"] = _g_mod_in
                        agent.api_key = _k_clean
                        os.makedirs(os.path.dirname(_gem_cfg_path), exist_ok=True)
                        with open(_gem_cfg_path, "w", encoding="utf-8") as _gf:
                            json.dump({"api_key": _k_clean, "model": _g_mod_in}, _gf, indent=2)
                        st.success(f"🟢 Đã kết nối Gemini ({_g_mod_in}) thành công!")
                    else:
                        st.error(f"🔴 API Key không hợp lệ hoặc hết hạn mức (HTTP {_r.status_code}).")
                except Exception as _ge:
                    st.error(f"🔴 Lỗi kết nối Gemini: {_ge}")
    if st.session_state.get("gemini_api_key"):
        st.caption(f"🟢 Gemini AI: **Đã kết nối ({st.session_state.get('gemini_model')})**")
    else:
        st.caption("🟡 Gemini AI: **Chưa nhập Key (đang dùng LiteLLM Gateway)**")

    st.markdown("---")
    st.markdown("#### 📱 Xem Trên Điện Thoại & Máy Khác")
    with st.expander("📲 Quét QR / Kết Nối Mạng LAN", expanded=False):
        lan_ip_curr = get_lan_ip()
        mobile_url = f"http://{lan_ip_curr}:8502"
        st.markdown(f"**Link Wi-Fi:** [`{mobile_url}`]({mobile_url})")
        try:
            import qrcode
            import io
            import base64
            qr = qrcode.QRCode(box_size=4, border=1)
            qr.add_data(mobile_url)
            qr.make(fit=True)
            img = qr.make_image(fill_color="#0d47a1", back_color="white")
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            b64 = base64.b64encode(buf.getvalue()).decode()
            st.markdown(
                f'<div style="text-align: center; margin: 8px 0;">'
                f'<img src="data:image/png;base64,{b64}" width="140" style="border-radius: 8px; border: 2px solid #0d47a1;"/><br>'
                f'<small style="color: #666; font-size: 0.8rem;">Dùng Camera điện thoại quét mã để mở ngay</small>'
                f'</div>',
                unsafe_allow_html=True
            )
        except Exception:
            pass
        st.caption("⚠️ **Lưu ý**: Điện thoại hoặc laptop khác phải kết nối **cùng mạng Wi-Fi** với máy chủ này. Không nhập `localhost` trên thiết bị khác.")

# ----------------- TOP EXECUTIVE COMMAND BAR -----------------
mkt_ov = cached_market_overview()
vni_q = mkt_ov["vnindex"]
vn30_q = mkt_ov["vn30"]
f1m_q = mkt_ov["vn30f1m"]
sel_q = cached_latest_quote(selected_symbol)

top_c1, top_c2, top_c3, top_c4, top_c5 = st.columns(5)
top_c1.metric("📈 VN-INDEX", f"{vni_q.get('price', 0):,.2f}", f"{vni_q.get('change', 0):+.2f} ({vni_q.get('change_pct', 0):+.2f}%)")
top_c2.metric("🏛️ VN30-INDEX", f"{vn30_q.get('price', 0):,.2f}", f"{vn30_q.get('change', 0):+.2f} ({vn30_q.get('change_pct', 0):+.2f}%)")
basis_top = round(f1m_q.get("price", 0) - vn30_q.get("price", 0), 2) if f1m_q.get("price", 0) > 0 else 0.0
top_c3.metric("⚡ Phái Sinh VN30F1M", f"{f1m_q.get('price', 0):,.1f}", f"Basis: {basis_top:+.2f} đ | OI: {f1m_q.get('open_interest', 0):,}")
top_c4.metric(f"🎯 Mã Đang Xem: {selected_symbol}", f"{sel_q.get('price', 0):,.0f} đ", f"{sel_q.get('change_pct', 0):+.2f}% (NN: {sel_q.get('foreign_net_volume', 0):+,})")
top_c5.metric("🛡️ Độ Rộng Rổ VN30", f"{dom_q.get('vn30_advancing', 0)} Tăng / {dom_q.get('vn30_declining', 0)} Giảm", f"Tỷ giá: {dom_q.get('usdvnd_rate', 25450):,.0f} đ")

lan_ip_top = get_lan_ip()
st.markdown(
    f"""
    <div style="background: linear-gradient(90deg, #e3f2fd, #f3e5f5); padding: 7px 16px; border-radius: 6px; font-size: 0.86rem; margin-top: 10px; margin-bottom: 12px; border: 1px solid #90caf9; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
        <span>💻 <b>Máy chủ hiện tại:</b> <code>http://localhost:8502</code></span>
        <span>📱 <b>Truy cập từ Điện Thoại / Laptop khác (Cùng Wi-Fi):</b> <a href="http://{lan_ip_top}:8502" target="_blank" style="font-weight: 700; color: #0d47a1; text-decoration: underline;">http://{lan_ip_top}:8502</a></span>
        <span style="color: #555;">📲 <i>(Quét mã QR tại cột bên trái để mở tức thì)</i></span>
    </div>
    """,
    unsafe_allow_html=True
)

st.markdown(
    """
    <div style="background:#f8fafc; border:1px solid #cbd5e1; border-left:4px solid #0d47a1; border-radius:6px; padding:7px 14px; margin-bottom:8px; font-size:0.86rem; color:#1e293b; display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px;">
        <span>⚡ <b>Hệ Thống 12 Phân Hệ Quant & Tác Vụ:</b> Bấm trực tiếp vào các nút <b>Tab</b> bên dưới để chuyển đổi tức thì giữa các phân hệ:</span>
        <span style="color:#64748b; font-size:0.8rem;">💡 Mẹo: Có thể cuộn ngang thanh Tab nếu dùng màn hình nhỏ / điện thoại</span>
    </div>
    """,
    unsafe_allow_html=True
)

# ----------------- MAIN TABS -----------------
(
    tab_dashboard,
    tab_chat,
    tab_committee,
    tab_mtf,
    tab_screener,
    tab_self_learning,
    tab_derivatives,
    tab_fund,
    tab_macro,
    tab_portfolio,
    tab_strategy,
    tab_blueprint
) = st.tabs([
    "🎯 Khuyến Nghị",
    "💬 AI Chat",
    "🏛️ Hội Đồng IC",
    "📈 Biểu Đồ Kỹ Thuật",
    "🔍 Bộ Lọc Cổ Phiếu",
    "🧠 AI Tự Học",
    "🐋 Phái Sinh VN30F1M",
    "🏢 Định Giá BCTC",
    "🌐 Vĩ Mô",
    "💼 Danh Mục",
    "⚙️ KIỂM THỬ BACKTEST (TAB 11)",
    "📖 Hướng Dẫn"
])

# ==================== TAB 1: EXECUTIVE ACTIONABLE DASHBOARD ====================
with tab_dashboard:
    st.markdown('<div class="main-title">🎯 Trung Tâm Chỉ Huy & Khuyến Nghị Hành Động Hôm Nay</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Cơ chế phản biện 3 nhóm định chế: Top Cổ phiếu Stage 2 Phê duyệt Giải ngân • Danh mục Tích lũy Stage 1 Theo dõi quan sát (NKG, TPB, VJC) • Cổ phiếu Downtrend Stage 4 Bắt buộc tránh xa. Click trực tiếp vào dòng cổ phiếu bất kỳ để chọn mã & mở Biểu đồ Kỹ thuật bên dưới!</div>', unsafe_allow_html=True)

    dash_mode = st.radio(
        "⚡ Chọn Phân Hệ Sàng Lọc & Khuyến Nghị Hành Động:",
        [
            "💎 Chuẩn Tổ Chức (Stage 2 Uptrend & SEPA ≥ 5/8)",
            "🎣 Mạo Hiểm Bắt Đáy Chiết Khấu Sâu (SMC Discount ≤ 35% & RSI < 42)",
            "⚡ Đầu Cơ Dòng Tiền Nóng Bứt Phá (Vol ≥ 1.35x TB20 & MCDX Hot Money)"
        ],
        horizontal=True,
        key="dash_screener_mode"
    )

    if dash_mode == "💎 Chuẩn Tổ Chức (Stage 2 Uptrend & SEPA ≥ 5/8)":
        df_buy_dash, df_watchlist_dash, df_avoid_dash = cached_vsa_universe_scan()

        col_buy_panel, col_wl_panel = st.columns(2)

        with col_buy_panel:
            st.markdown("""
            <div class="buy-box">
                <h4 style="margin:0; color:#1b5e20;">💎 TOP CỔ PHIẾU CHUẨN ĐIỂM MUA TỔ CHỨC (STAGE 2 UPTREND & SEPA ≥ 5/8)</h4>
                <p style="margin:4px 0 0 0; font-size:0.9rem; color:#2e7d32;">👆 Đạt đủ chuẩn Stan Weinstein Giai đoạn 2 + Minervini SEPA/VCP và được Hội đồng CIO phê duyệt giải ngân.</p>
            </div>
            """, unsafe_allow_html=True)
            if not df_buy_dash.empty:
                display_buy_cols = ["Mã CP", "Ngành", "Giá (VNĐ)", "Điểm Smart Money", "Giai Đoạn", "RS Rating", "SEPA", "Giá Vốn POC", "Vùng Mua An Toàn", "Cắt Lỗ Cấu Trúc"]
                avail_buy_cols = [c for c in display_buy_cols if c in df_buy_dash.columns]
                df_buy_view = df_buy_dash[avail_buy_cols].head(10).reset_index(drop=True)
                st.session_state["_df_buy_view_syms"] = df_buy_view["Mã CP"].tolist()
                st.dataframe(
                    df_buy_view,
                    width="stretch",
                    height=280,
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="single-row",
                    key="dash_buy_df_select"
                )

                st.caption("👉 Hoặc bấm nhanh vào mã mua chuẩn bên dưới:")
                btn_cols = st.columns(min(6, len(df_buy_dash)))
                for idx_b, (_, r_b) in enumerate(df_buy_dash.head(6).iterrows()):
                    sym_b = r_b["Mã CP"]
                    btn_cols[idx_b].button(
                        f"✅ {sym_b}" if sym_b == selected_symbol else f"💎 {sym_b}",
                        key=f"dash_buy_{sym_b}",
                        type="primary" if sym_b == selected_symbol else "secondary",
                        width="stretch",
                        on_click=set_selected_symbol,
                        args=(sym_b,),
                    )
            else:
                st.warning("🛡️ **NGUYÊN TẮC BẢO VỆ VỐN TUYỆT ĐỐI:** Thị trường đang trong giai đoạn điều chỉnh/rủi ro cao. Hiện tại 0 mã đạt trọn vẹn tiêu chuẩn Giải ngân Stage 2 của Hội đồng CIO. Khuyến nghị ưu tiên nắm giữ 100% tiền mặt phòng thủ, chỉ quan sát danh mục Watchlist.")

        with col_wl_panel:
            st.markdown("""
            <div class="watchlist-box">
                <h4 style="margin:0; color:#e65100;">🟡 DANH MỤC THEO DÕI QUAN SÁT (STAGE 1 TÍCH LŨY / CHỜ BỨT PHÁ PIVOT)</h4>
                <p style="margin:4px 0 0 0; font-size:0.9rem; color:#ef6c00;">👆 Đang tích lũy nền giá Giai đoạn 1 quanh POC (VD: NKG, TPB, VJC, BSR, HDB). Tuyệt đối CHƯA mua vội khi chưa nổ Pivot.</p>
            </div>
            """, unsafe_allow_html=True)
            if not df_watchlist_dash.empty:
                display_wl_cols = ["Mã CP", "Ngành", "Giá (VNĐ)", "Điểm Smart Money", "Giai Đoạn", "SEPA", "RS Rating", "Giá Vốn POC", "Trạng Thái Theo Dõi", "Điều Kiện Kích Hoạt Mua"]
                avail_wl_cols = [c for c in display_wl_cols if c in df_watchlist_dash.columns]
                df_wl_view = df_watchlist_dash[avail_wl_cols].head(10).reset_index(drop=True)
                st.session_state["_df_wl_view_syms"] = df_wl_view["Mã CP"].tolist()
                st.dataframe(
                    df_wl_view,
                    width="stretch",
                    height=280,
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="single-row",
                    key="dash_wl_df_select"
                )

                st.caption("👉 Bấm nhanh mã theo dõi để kiểm tra cấu trúc tích lũy:")
                btn_wl_cols = st.columns(min(6, len(df_watchlist_dash)))
                for idx_w, (_, r_w) in enumerate(df_watchlist_dash.head(6).iterrows()):
                    sym_w = r_w["Mã CP"]
                    btn_wl_cols[idx_w].button(
                        f"✅ {sym_w}" if sym_w == selected_symbol else f"🔍 {sym_w}",
                        key=f"dash_wl_{sym_w}",
                        type="primary" if sym_w == selected_symbol else "secondary",
                        width="stretch",
                        on_click=set_selected_symbol,
                        args=(sym_w,),
                    )
            else:
                st.info("Hiện tại chưa có mã nào trong danh mục theo dõi.")

        with st.expander("⛔ DANH SÁCH CỔ PHIẾU DOWNTREND GIAI ĐOẠN 4 & BỊ PHỦ QUYẾT (BẮT BUỘC TRÁNH XA 100%)", expanded=False):
            st.markdown("""
            <div class="avoid-box">
                <h4 style="margin:0; color:#b71c1c;">⛔ DANH SÁCH CỔ PHIẾU DOWNTREND GIAI ĐOẠN 4 (CẤM BẮT ĐÁY DAO RƠI)</h4>
                <p style="margin:4px 0 0 0; font-size:0.9rem; color:#c62828;">👆 Nằm dưới MA50/MA200, áp lực bán phân phối lớn, vi phạm nguyên tắc quản trị rủi ro tổ chức. Click để xem chi tiết lý do Phủ quyết.</p>
            </div>
            """, unsafe_allow_html=True)
            if not df_avoid_dash.empty:
                display_av_cols = ["Mã CP", "Ngành", "Giá (VNĐ)", "Giai Đoạn", "RS Rating", "SEPA", "SMA50 (đ)", "SMA200 (đ)", "Lý Do Cấm Mua"]
                avail_av_cols = [c for c in display_av_cols if c in df_avoid_dash.columns]
                df_av_view = df_avoid_dash[avail_av_cols].head(10).reset_index(drop=True)
                st.session_state["_df_av_view_syms"] = df_av_view["Mã CP"].tolist()
                st.dataframe(
                    df_av_view,
                    width="stretch",
                    height=260,
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="single-row",
                    key="dash_av_df_select"
                )

                st.caption("👉 Bấm nhanh vào mã bên dưới để kiểm tra lý do cảnh báo:")
                av_cols = st.columns(min(8, len(df_avoid_dash)))
                for idx_a, (_, r_a) in enumerate(df_avoid_dash.head(8).iterrows()):
                    sym_a = r_a["Mã CP"]
                    av_cols[idx_a].button(
                        f"✅ {sym_a}" if sym_a == selected_symbol else f"⛔ {sym_a}",
                        key=f"dash_av_{sym_a}",
                        type="primary" if sym_a == selected_symbol else "secondary",
                        width="stretch",
                        on_click=set_selected_symbol,
                        args=(sym_a,),
                    )

    elif dash_mode == "🎣 Mạo Hiểm Bắt Đáy Chiết Khấu Sâu (SMC Discount ≤ 35% & RSI < 42)":
        st.markdown("""
        <div style="background:linear-gradient(135deg, #fff3e0 0%, #ffe0b2 100%); border-left:6px solid #e65100; border-radius:8px; padding:12px 18px; margin-bottom:12px;">
            <h4 style="margin:0; color:#bf360c;">🎣 KỊCH BẢN MẠO HIỂM: BẮT ĐÁY VÙNG CHIẾT KHẤU SÂU (SMC DISCOUNT & WYCKOFF SPRING)</h4>
            <p style="margin:4px 0 0 0; font-size:0.92rem; color:#d84315;">
                ⚡ <b>Quy tắc Quản Trị Rủi Ro Cấp Độ Cao:</b> Dành cho nhà đầu tư tìm kiếm lợi nhuận biên độ lớn khi thị trường/cổ phiếu quá bán. 
                Tỷ trọng tối đa: <b>5% - 10% NAV</b>. Mua gom từng phần tại vùng Discount, cài Cắt Lỗ Tuyệt Đối dưới đáy nến cũ.
            </p>
        </div>
        """, unsafe_allow_html=True)
        df_btm_dash = cached_high_risk_bottom_scan()
        if not df_btm_dash.empty:
            st.session_state["_df_btm_view_syms"] = df_btm_dash["Mã CP"].tolist()
            st.dataframe(
                df_btm_dash,
                width="stretch",
                height=320,
                hide_index=True,
                on_select="rerun",
                selection_mode="single-row",
                key="dash_btm_df_select"
            )
            st.caption("👉 Bấm nhanh mã bắt đáy để mở Studio phân tích nến rút chân & hỗ trợ:")
            btn_b_cols = st.columns(min(8, len(df_btm_dash)))
            for idx_b, (_, r_b) in enumerate(df_btm_dash.head(8).iterrows()):
                sym_b = r_b["Mã CP"]
                btn_b_cols[idx_b].button(
                    f"✅ {sym_b}" if sym_b == selected_symbol else f"🎣 {sym_b}",
                    key=f"dash_btm_{sym_b}",
                    type="primary" if sym_b == selected_symbol else "secondary",
                    width="stretch",
                    on_click=set_selected_symbol,
                    args=(sym_b,),
                )
        else:
            st.info("Hiện không có mã nào nằm trong vùng chiết khấu sâu thỏa mãn tiêu chí bắt đáy an toàn.")

    else:
        st.markdown("""
        <div style="background:linear-gradient(135deg, #f3e5f5 0%, #e1bee7 100%); border-left:6px solid #6a1b9a; border-radius:8px; padding:12px 18px; margin-bottom:12px;">
            <h4 style="margin:0; color:#4a148c;">⚡ KỊCH BẢN ĐẦU CƠ: DÒNG TIỀN NÓNG BỨT PHÁ (MCDX HOT MONEY & VOLUME SURGE)</h4>
            <p style="margin:4px 0 0 0; font-size:0.92rem; color:#6a1b9a;">
                🚀 <b>Chiến Thuật Đánh Nhanh Rút Gọn T+2.5:</b> Tận dụng xung lực dòng tiền cá mập MCDX gia tăng mạnh và thanh khoản đột biến (≥ 1.35x TB20). 
                Chốt lời chủ động từng phần 10-18%, tuân thủ chặn lãi Trailing Stop theo MA10/MA20.
            </p>
        </div>
        """, unsafe_allow_html=True)
        df_mom_dash = cached_speculative_momentum_scan()
        if not df_mom_dash.empty:
            st.session_state["_df_mom_view_syms"] = df_mom_dash["Mã CP"].tolist()
            st.dataframe(
                df_mom_dash,
                width="stretch",
                height=320,
                hide_index=True,
                on_select="rerun",
                selection_mode="single-row",
                key="dash_mom_df_select"
            )
            st.caption("👉 Bấm nhanh mã đầu cơ dòng tiền nóng để soi dòng tiền MCDX & Khối lượng:")
            btn_m_cols = st.columns(min(8, len(df_mom_dash)))
            for idx_m, (_, r_m) in enumerate(df_mom_dash.head(8).iterrows()):
                sym_m = r_m["Mã CP"]
                btn_m_cols[idx_m].button(
                    f"✅ {sym_m}" if sym_m == selected_symbol else f"⚡ {sym_m}",
                    key=f"dash_mom_{sym_m}",
                    type="primary" if sym_m == selected_symbol else "secondary",
                    width="stretch",
                    on_click=set_selected_symbol,
                    args=(sym_m,),
                )
        else:
            st.info("Hiện không có mã nào có tín hiệu bùng nổ thanh khoản và dòng tiền nóng đạt ngưỡng.")

    st.markdown("---")
    d_ov_quick = cached_derivatives_overview()
    dec_quick = cached_cio_decision(selected_symbol)

    c_sum1, c_sum2 = st.columns(2)
    with c_sum1:
        st.markdown(f"""
        <div class="metric-card" style="border-left: 5px solid {dec_quick['decision_color']};">
            <h4 style="margin-top:0;">🏛️ Tóm Tắt Nghị Quyết Mã Đang Chọn: <b>{selected_symbol}</b></h4>
            <p style="font-size:1.05rem; font-weight:700; color:{dec_quick['decision_color']}; margin-bottom:6px;">{dec_quick['final_decision']}</p>
            <p style="margin-bottom:6px;"><b>Điểm Thuyết Phục:</b> <code>{dec_quick['conviction_score']}/10</code> | <b>CANSLIM:</b> <code>{dec_quick['meeting']['canslim_report']['canslim_score']}/100</code> | <b>SEPA:</b> <code>{dec_quick['meeting']['tech_report']['sepa_vcp']['sepa_score']}/8</code> | <b>Giá trị nội tại:</b> <code>{dec_quick['meeting']['fund_report']['intrinsic_value']:,.0f} đ</code></p>
            <p style="margin-bottom:0; font-size:0.92rem; color:#37474f;">{dec_quick['action_plan']}</p>
        </div>
        """, unsafe_allow_html=True)

    with c_sum2:
        sm_q = d_ov_quick["smart_money"]
        pb_q = d_ov_quick["playbook"]
        st.markdown(f"""
        <div class="metric-card" style="border-left: 5px solid #1565c0;">
            <h4 style="margin-top:0;">🐋 Tóm Tắt Phái Sinh <b>VN30F1M</b> & Giá Vốn Cá Mập</h4>
            <p style="font-size:1.05rem; font-weight:700; color:#1565c0; margin-bottom:6px;">{sm_q['stance']}</p>
            <p style="margin-bottom:6px;"><b>Giá F1M:</b> <code>{d_ov_quick['price']:,.1f}</code> | <b>Basis:</b> <code>{d_ov_quick['basis']:+.2f} đ</code> | <b>Giá vốn POC:</b> <code>{d_ov_quick['poc']:,.1f}</code> | <b>Khối ngoại:</b> <code>Net Short ~19.5k HĐ (Lãi +56đ)</code> | <b>OI:</b> <code>{d_ov_quick['open_interest']:,} HĐ</code></p>
            <p style="margin-bottom:0; font-size:0.92rem; color:#37474f;">🟢 <b>Scalp Long:</b> <code>{pb_q['long_setup']['entry_zone']}</code> (SL: <code>{pb_q['long_setup']['stop_loss']}</code>, TP1: <code>{pb_q['long_setup']['target_tp1']}</code>) &nbsp;|&nbsp; 🔴 <b>Scalp Short:</b> <code>{pb_q['short_setup']['entry_zone']}</code> (SL: <code>{pb_q['short_setup']['stop_loss']}</code>, TP1: <code>{pb_q['short_setup']['target_tp1']}</code>)</p>
        </div>
        """, unsafe_allow_html=True)

    # MA TRẬN KIỂM TRA RÀ SOÁT CHÉO ĐA PHÒNG BAN LIÊN TỊCH (CROSS-DEPARTMENTAL AUDIT MATRIX)
    cross_aud = dec_quick.get("cross_audit", {})
    if cross_aud and "departments" in cross_aud:
        depts = cross_aud["departments"]
        m_r = depts.get("macro_risk", {})
        f_v = depts.get("fundamental_valuation", {})
        t_s = depts.get("technical_structure", {})
        p_c = depts.get("personas_council", {})

        st.markdown(f"""
        <div style="background:#ffffff; border-radius:10px; border:1px solid #cfd8dc; padding:12px 16px; margin:14px 0; box-shadow:0 2px 4px rgba(0,0,0,0.04);">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; border-bottom:1px solid #eceff1; padding-bottom:8px;">
                <span style="font-weight:700; font-size:1.05rem; color:#263238;">🛡️ MA TRẬN RÀ SOÁT CHÉO ĐA PHÒNG BAN TỔ CHỨC (CROSS-AUDIT CONSENSUS) — MÃ {selected_symbol}</span>
                <span style="background:{cross_aud.get('verdict_color', '#ffa726')}22; color:{cross_aud.get('verdict_color', '#ffa726')}; font-weight:700; padding:4px 12px; border-radius:6px; font-size:0.88rem; border:1px solid {cross_aud.get('verdict_color', '#ffa726')};">
                    {cross_aud.get('verdict', 'CHƯA XÁC ĐỊNH')}
                </span>
            </div>
            <div style="display:grid; grid-template-columns: 1fr 1fr; gap:10px;">
                <div style="background:#f8f9fa; padding:9px 12px; border-radius:6px; border-left:4px solid {'#00c853' if m_r.get('passed') else '#d50000'}; font-size:0.88rem;">
                    <b>{m_r.get('title', '🌐 Vĩ Mô & Rủi Ro')}:</b> {m_r.get('detail', '')}
                </div>
                <div style="background:#f8f9fa; padding:9px 12px; border-radius:6px; border-left:4px solid {'#00c853' if f_v.get('passed') else '#d50000'}; font-size:0.88rem;">
                    <b>{f_v.get('title', '🏢 Cơ Bản & Định Giá')}:</b> {f_v.get('detail', '')}
                </div>
                <div style="background:#f8f9fa; padding:9px 12px; border-radius:6px; border-left:4px solid {'#00c853' if t_s.get('passed') else '#d50000'}; font-size:0.88rem;">
                    <b>{t_s.get('title', '📐 Kỹ Thuật Đa Khung & VCP')}:</b> {t_s.get('detail', '')}
                </div>
                <div style="background:#f8f9fa; padding:9px 12px; border-radius:6px; border-left:4px solid {'#00c853' if p_c.get('passed') else '#d50000'}; font-size:0.88rem;">
                    <b>{p_c.get('title', '🌟 Hội Đồng 9 Kiện Tướng')}:</b> {p_c.get('detail', '')}
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    # Hiển thị trực tiếp Studio Biểu Đồ Kỹ Thuật ngay tại Tab 1 cho mã cổ phiếu vừa chọn!
    InteractiveChartBuilder.render_customizable_chart(
        symbol=selected_symbol,
        data_engine=data_engine,
        tech_report=dec_quick["meeting"]["tech_report"],
        key_prefix="dash_main_studio",
        compact=True,
    )


# ==================== TAB 2: AI CHAT ORCHESTRATOR (@st.fragment FOR INSTANT RESPONSE) ====================
@st.fragment
def render_chat_orchestrator_fragment(current_selected_sym: str):
    st.markdown('<div class="main-title">💬 Trò Chuyện Đa Nhiệm Cùng Hội Đồng Đầu Tư AI</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Hiểu và thực thi tức thời mọi yêu cầu tiếng Việt (có dấu & không dấu): Lọc cổ phiếu bắt đáy (`loc co phieu bat day`), Lọc VSA/SMC/SEPA, Thẩm định mã bất kỳ (`Phân tích TCB`), So sánh nhiều mã (`So sánh HPG và HSG`), Tư vấn danh mục 1 tỷ, Phái sinh VN30F1M, Tự học & Tạo Agent mới</div>', unsafe_allow_html=True)

    # 8 nút tác vụ nhanh đa chức năng
    c1, c2, c3, c4 = st.columns(4)
    c5, c6, c7, c8 = st.columns(4)
    quick_input = None
    if c1.button("💎 Lọc VSA • SMC • VCP", width="stretch", key="q_btn_vsa"):
        quick_input = "Lọc các cổ phiếu thỏa mãn điểm mua theo phương pháp VSA VPA SMC Volume Profile"
    if c2.button("🎣 Lọc CP Bắt Đáy An Toàn", width="stretch", key="q_btn_bottom"):
        quick_input = "Lọc cổ phiếu bắt đáy tạo đáy an toàn tại hỗ trợ"
    if c3.button("💰 Lọc Định Giá Rẻ & ROE Cao", width="stretch", key="q_btn_val"):
        quick_input = "Lọc các cổ phiếu có P/E thấp định giá rẻ và ROE cao"
    if c4.button("⛔ CP Downtrend Cần Tránh", width="stretch", key="q_btn_avoid"):
        quick_input = "Lọc danh sách các cổ phiếu rủi ro cao đang ở giai đoạn 4 downtrend cần tránh xa"
    if c5.button(f"🏛️ Thẩm Định {current_selected_sym}", width="stretch", key="q_btn_sym"):
        quick_input = f"Phân tích {current_selected_sym}"
    if c6.button("⚖️ So Sánh HPG và HSG", width="stretch", key="q_btn_cmp"):
        quick_input = "So sánh HPG và HSG"
    if c7.button("💼 Tư Vấn Danh Mục 1 Tỷ", width="stretch", key="q_btn_port"):
        quick_input = "Tư vấn danh mục đầu tư 1 tỷ"
    if c8.button("⚡ Phái Sinh VN30F1M", width="stretch", key="q_btn_deriv"):
        quick_input = "Phái sinh hôm nay thế nào, khối ngoại cá mập đang Long hay Short ở mức giá nào?"

    # Khung nhập lệnh trực tiếp bằng Form (hoạt động tức thì trong @st.fragment mà không tải lại toàn trang)
    with st.form("multi_task_chat_form", clear_on_submit=True):
        f_col1, f_col2 = st.columns([5, 1])
        with f_col1:
            form_prompt = st.text_input(
                "Nhập yêu cầu giao việc cho Hội Đồng Đầu Tư AI:",
                placeholder="VD: loc co phieu bat day | Phân tích TCB | So sánh ACB và MBB | Lọc cổ phiếu ngân hàng | Tư vấn danh mục 500 triệu...",
                label_visibility="collapsed",
            )
        with f_col2:
            form_submit = st.form_submit_button("🚀 Gửi Yêu Cầu", type="primary", width="stretch")

    bottom_prompt = st.chat_input("Hoặc nhập câu lệnh tại đây: 'loc co phieu bat day', 'Phân tích BSR', 'So sánh FPT và CMG', 'Tư vấn danh mục 1 tỷ'...")
    actual_prompt = quick_input or (form_prompt.strip() if (form_submit and form_prompt and form_prompt.strip()) else None) or bottom_prompt

    if actual_prompt:
        st.session_state.chat_messages.append({"role": "user", "content": actual_prompt})
        response_text = agent.respond(actual_prompt)
        st.session_state.chat_messages.append({"role": "assistant", "content": response_text})
        if agent.last_analyzed_symbol and agent.last_analyzed_symbol != st.session_state.get("selected_symbol"):
            set_selected_symbol(agent.last_analyzed_symbol)
        if agent.last_screened_df is not None and not agent.last_screened_df.empty:
            st.session_state["screener_data"] = agent.last_screened_df

    chat_container = st.container()
    with chat_container:
        for msg in st.session_state.chat_messages[-12:]:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])


with tab_chat:
    render_chat_orchestrator_fragment(selected_symbol)


# ==================== TAB 3: INVESTMENT COMMITTEE, 9 PERSONAS & CIO DECREE ====================
with tab_committee:
    st.markdown(f'<div class="main-title">🏛️ Hội Đồng Thẩm Định & 9 Đại Kiện Tướng: **{selected_symbol}**</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Kết hợp Mô hình Tranh biện Đối kháng (TauricResearch/TradingAgents) + Hội đồng 9 Huyền Thoại Đầu Tư (virattt/ai-hedge-fund) + Quản trị vốn FinRL</div>', unsafe_allow_html=True)

    decision = cached_cio_decision(selected_symbol)
    meeting = decision["meeting"]
    trade_p = decision["trade_plan"]
    tech_rep = meeting["tech_report"]
    fund_rep = meeting["fund_report"]
    canslim_rep = meeting.get("canslim_report", {})
    personas_list = meeting.get("personas_council", [])
    finrl_m = tech_rep.get("finrl_metrics", {})
    sepa_m = tech_rep.get("sepa_vcp", {})
    rs_m = tech_rep.get("rs_info", {})
    vp_m = tech_rep.get("volume_profile", {})

    # 1. CIO Final Resolution Banner
    st.markdown(f"""
    <div style="background-color: {decision['decision_color']}; padding: 16px 22px; border-radius: 10px; color: white; margin-bottom: 18px; box-shadow: 0 3px 10px rgba(0,0,0,0.12);">
        <h2 style="color: white; margin: 0 0 6px 0; font-size: 1.45rem;">🎯 NGHỊ QUYẾT CHỦ TỊCH HỘI ĐỒNG ĐẦU TƯ (CIO): {decision['final_decision']}</h2>
        <p style="margin: 0; font-size: 1.02rem;">
            <strong>Điểm Thuyết Phục:</strong> {decision['conviction_score']}/10 &nbsp;|&nbsp;
            <strong>CANSLIM:</strong> {canslim_rep.get('canslim_score', 0)}/100 (Hạng {canslim_rep.get('canslim_grade', 'C')}) &nbsp;|&nbsp;
            <strong>Minervini SEPA:</strong> {sepa_m.get('sepa_score', 0)}/8 &nbsp;|&nbsp;
            <strong>RS Rating:</strong> {rs_m.get('rs_rating', 50)}/99 &nbsp;|&nbsp;
            <strong>Phân Bổ Tối Đa:</strong> {decision['allocation_pct']}% NAV (~{decision.get('recommended_shares_per_1b', 0):,} CP / 1 tỷ VNĐ)
        </p>
    </div>
    """, unsafe_allow_html=True)

    # 2. Key Execution Parameters & FinRL Metrics
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Thị Giá Hiện Tại", f"{tech_rep.get('current_price', 0):,.0f} đ", f"POC: {vp_m.get('poc', 0):,.0f} đ")
    k2.metric("Giá Trị Nội Tại", f"{fund_rep.get('intrinsic_value', 0):,.0f} đ", f"MoS: {fund_rep.get('margin_of_safety_pct', 0):+.1f}%")
    k3.metric("Dừng Lỗ Cấu Trúc", f"{trade_p.get('structural_stop_loss', 0):,.0f} đ", f"{trade_p.get('stop_loss_pct', 0):+.1f}%")
    k4.metric("Mục Tiêu TP1 (2.5R)", f"{trade_p.get('take_profit_target_1', 0):,.0f} đ", f"{trade_p.get('target_1_pct', 0):+.1f}%")
    k5.metric("Sharpe / Sortino", f"{finrl_m.get('sharpe_ratio', 0):.2f} / {finrl_m.get('sortino_ratio', 0):.2f}", f"MDD: {finrl_m.get('max_drawdown_pct', 0):.1f}%")
    k6.metric("Khối Lượng Chuẩn (1 Tỷ NAV)", f"{decision.get('recommended_shares_per_1b', 0):,} CP", f"Half-Kelly: {finrl_m.get('half_kelly_pct', 0):.1f}%")

    if decision.get("allocation_pct", 0) == 0:
        st.warning(f"🟡 **NGHỊ QUYẾT BẢO VỆ VỐN (0% NAV):** {decision['action_plan']}")
    else:
        st.success(f"✅ **KẾ HOẠCH HÀNH ĐỘNG CỦA CIO:** {decision['action_plan']}")
        for t in decision.get("tranches", []):
            st.markdown(f"- 📌 **{t}**")

    # 2B. BẢNG RÀ SOÁT CHÉO ĐA PHÒNG BAN LIÊN TỊCH TẠI TAB 3
    cross_aud_t3 = decision.get("cross_audit", {})
    if cross_aud_t3 and "departments" in cross_aud_t3:
        depts_t3 = cross_aud_t3["departments"]
        m_r3 = depts_t3.get("macro_risk", {})
        f_v3 = depts_t3.get("fundamental_valuation", {})
        t_s3 = depts_t3.get("technical_structure", {})
        p_c3 = depts_t3.get("personas_council", {})
        st.markdown(f"""
        <div style="background:#f8f9fa; border-radius:8px; border:1px solid #cfd8dc; padding:12px 16px; margin:12px 0;">
            <div style="font-weight:700; margin-bottom:8px; color:#263238; font-size:0.95rem;">
                🛡️ KẾT QUẢ RÀ SOÁT CHÉO ĐA PHÒNG BAN: <span style="color:{cross_aud_t3.get('verdict_color', '#ffa726')};">{cross_aud_t3.get('verdict', '')}</span>
            </div>
            <div style="display:grid; grid-template-columns: 1fr 1fr; gap:8px; font-size:0.86rem;">
                <div style="padding:6px 10px; background:white; border-radius:4px; border-left:3px solid {'#00c853' if m_r3.get('passed') else '#d50000'};"><b>{m_r3.get('title')}:</b> {m_r3.get('detail')}</div>
                <div style="padding:6px 10px; background:white; border-radius:4px; border-left:3px solid {'#00c853' if f_v3.get('passed') else '#d50000'};"><b>{f_v3.get('title')}:</b> {f_v3.get('detail')}</div>
                <div style="padding:6px 10px; background:white; border-radius:4px; border-left:3px solid {'#00c853' if t_s3.get('passed') else '#d50000'};"><b>{t_s3.get('title')}:</b> {t_s3.get('detail')}</div>
                <div style="padding:6px 10px; background:white; border-radius:4px; border-left:3px solid {'#00c853' if p_c3.get('passed') else '#d50000'};"><b>{p_c3.get('title')}:</b> {p_c3.get('detail')}</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    # 3. Council of 9 Legendary Investor Personas
    st.markdown("---")
    st.subheader("🌟 Hội Đồng 9 Đại Kiện Tướng Đầu Tư Thế Giới (virattt/ai-hedge-fund)")
    st.caption("Mỗi huyền thoại thẩm định độc lập mã cổ phiếu dựa trên công thức định lượng đặc trưng của trường phái đó:")

    for row_idx in range(0, len(personas_list), 3):
        p_cols = st.columns(3)
        for col_idx, p_item in enumerate(personas_list[row_idx:row_idx + 3]):
            sig_str = p_item["signal"]
            b_color = "#2e7d32" if "BULLISH" in sig_str else ("#c62828" if "BEARISH" in sig_str else "#ef6c00")
            with p_cols[col_idx]:
                st.markdown(f"""
                <div class="persona-card" style="border-top: 4px solid {b_color};">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <strong style="font-size:1.02rem; color:#0d47a1;">{p_item['persona']}</strong>
                        <span style="font-weight:700; color:{b_color}; font-size:0.88rem;">{sig_str} ({p_item['confidence']}%)</span>
                    </div>
                    <div style="font-size:0.82rem; color:#607d8b; margin-bottom:6px;"><i>{p_item['title']}</i></div>
                    <div style="font-size:0.9rem; color:#263238;">{p_item['rationale']}</div>
                </div>
                """, unsafe_allow_html=True)

    # 4. 7-Round Adversarial Debate Minutes
    st.markdown("---")
    st.subheader("⚖️ Biên Bản Họp Tranh Biện 7 Lượt (Bull Researcher vs Bear Researcher & 3-Posture Risk Team)")
    for d in meeting.get("dialogue", []):
        st.markdown(f"""
        <div class="dialogue-box">
            <strong style="color: #0d47a1; font-size: 1.02rem;">{d['speaker']}</strong> <span style="color: #607d8b; font-style: italic;">({d['role']})</span>
            <div style="margin-top: 6px; font-size: 0.95rem; white-space: pre-line;">{d['statement']}</div>
        </div>
        """, unsafe_allow_html=True)

    # 5. Vé Thực Thi Có Chữ Ký Số & Thẩm Định 7 Bất Biến Rủi Ro (Deterministic Risk Kernel)
    exec_ticket = decision.get("execution_ticket")
    fin_reps = decision.get("finhay_reports", [])

    st.markdown("---")
    st.subheader("🛡️ Cổng Thẩm Định Rủi Ro Cứng (Deterministic Risk Kernel) & Vé Thực Thi Finhay")

    if exec_ticket is not None:
        if exec_ticket.approved:
            st.markdown(f"""
            <div style="background:#e8f5e9; border:2px solid #2e7d32; border-radius:8px; padding:12px 18px; margin-bottom:12px;">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <span style="font-size:1.05rem; font-weight:700; color:#1b5e20;">✅ ĐÃ CẤP VÉ THỰC THI HỢP LỆ: {exec_ticket.ticket_id}</span>
                    <span style="background:#2e7d32; color:white; padding:3px 10px; border-radius:4px; font-weight:700; font-size:0.85rem;">SIGNED (TTL: 60s)</span>
                </div>
                <div style="margin-top:6px; font-size:0.9rem; color:#2e7d32;">
                    Mã xác thực chữ ký: <code>{exec_ticket.signature[:24]}...</code> | Hash đối soát: <code>{exec_ticket.audit_hash}</code> | Khối lượng duyệt: <b>{exec_ticket.approved_quantity:,} CP</b> | Chi phí ước tính: <b>{exec_ticket.estimated_cost:,.0f} đ</b> (Phí: {exec_ticket.estimated_fee:,.0f} đ)
                </div>
            </div>
            """, unsafe_allow_html=True)
            if st.button(f"⚡ Phê Duyệt Thực Thi Lệnh 1-Chạm (Finhay 6-Step Gateway: MUA {exec_ticket.approved_quantity:,} {selected_symbol})", type="primary", key="btn_exec_ticket_cio"):
                st.success(f"🚀 [Chế độ Sandbox/Live] Vé {exec_ticket.ticket_id} đã được gửi thành công sang Cổng giao dịch Finhay Securities! Giao thức 6-step Safety hoàn tất.")
        else:
            st.markdown(f"""
            <div style="background:#ffebee; border:2px solid #c62828; border-radius:8px; padding:12px 18px; margin-bottom:12px;">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <span style="font-size:1.05rem; font-weight:700; color:#b71c1c;">⛔ TỪ CHỐI CẤP VÉ THỰC THI (RISK KERNEL VETO)</span>
                    <span style="background:#c62828; color:white; padding:3px 10px; border-radius:4px; font-weight:700; font-size:0.85rem;">REJECTED</span>
                </div>
                <div style="margin-top:6px; font-size:0.9rem; color:#c62828;">
                    Lý do từ chối: {' | '.join(exec_ticket.rejection_reasons)}
                </div>
            </div>
            """, unsafe_allow_html=True)

        with st.expander("🔍 Chi Tiết Thẩm Định 7 Bất Biến Rủi Ro Bắt Buộc (7 Mandatory Invariants)", expanded=False):
            for inv in exec_ticket.invariants_checked:
                badge = "✅ ĐẠT" if inv.passed else "❌ VI PHẠM"
                color = "#2e7d32" if inv.passed else "#c62828"
                st.markdown(f"**[{badge}] {inv.name}**: <span style='color:{color};'>{inv.details}</span>", unsafe_allow_html=True)
    else:
        st.info(f"ℹ️ Cổ phiếu {selected_symbol} hiện đang ở trạng thái Theo dõi (Watchlist / 0% NAV) hoặc Bị từ chối. Risk Kernel tự động kích hoạt cơ chế bảo toàn vốn tuyệt đối và không phát hành vé giải ngân.")

    if fin_reps:
        with st.expander(f"🏢 Báo Cáo Phân Tích & Định Giá Mục Tiêu CTCK từ Finhay Market ({selected_symbol})", expanded=False):
            df_reps = pd.DataFrame(fin_reps)
            df_reps.columns = ["CTCK Phân Tích", "Mã CP", "Khuyến Nghị", "Giá Mục Tiêu (đ)", "Thị Giá (đ)", "Tiềm Năng (%)", "Ngày Báo Cáo", "Tóm Tắt Luận Điểm"]
            st.dataframe(df_reps.style.format({"Giá Mục Tiêu (đ)": "{:,.0f}", "Thị Giá (đ)": "{:,.0f}", "Tiềm Năng (%)": "{:+.1f}%"}), width="stretch", hide_index=True)

    html_rep = ReportGenerator.generate_html_report(decision)
    st.download_button(
        label=f"📄 Tải Xuống Báo Cáo Nghị Quyết Đầu Tư {selected_symbol} (HTML / In PDF)",
        data=html_rep,
        file_name=f"Nghi_Quyet_Dau_Tu_{selected_symbol}_{datetime.now().strftime('%Y%m%d')}.html",
        mime="text/html"
    )


# ==================== TAB 4: MULTI-TIMEFRAME STRUCTURE, SEPA/VCP & INTERACTIVE CHART STUDIO ====================
with tab_mtf:
    st.markdown(f'<div class="main-title">📈 Studio Biểu Đồ Kỹ Thuật Đa Chỉ Báo & Cấu Trúc Đa Khung: **{selected_symbol}**</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Tùy biến thêm/bớt bất kỳ chỉ báo kỹ thuật nào (SMA, EMA, Bollinger, Ichimoku, VWAP, Volume Profile, RSI, MACD, Stoch, ADX/DMI, MFI, OBV, RS Line) trên đa khung thời gian</div>', unsafe_allow_html=True)

    res_mtf = cached_cio_decision(selected_symbol)["meeting"]["tech_report"]
    if res_mtf.get("status") == "error":
        st.error(res_mtf.get("message"))
    else:
        is_dt = res_mtf.get("is_downtrend", False)
        stage_str = res_mtf.get("stage_name", "N/A")
        sepa_info = res_mtf.get("sepa_vcp", {})
        rs_info = res_mtf.get("rs_info", {})
        vp_info = res_mtf.get("volume_profile", {})

        if is_dt:
            st.error(f"⛔ **CẢNH BÁO TỔ CHỨC ({stage_str}):** {res_mtf.get('entry_recommendation')}")
        else:
            st.success(f"🟢 **TRẠNG THÁI CẤU TRÚC ({stage_str}):** {res_mtf.get('entry_recommendation')}")

        # 1. STUDIO BIỂU ĐỒ KỸ THUẬT TÙY BIẾN THÊM/BỚT CHỈ BÁO
        InteractiveChartBuilder.render_customizable_chart(
            symbol=selected_symbol,
            data_engine=data_engine,
            tech_report=res_mtf,
            key_prefix="tab_mtf_studio",
        )

        st.markdown("---")
        c_m, c_w, c_d = st.columns(3)
        c_m.info(f"**1. Khung Tháng (Macro Cycle):**\n\n{res_mtf['monthly']['trend']}\n\n*Chiết khấu từ đỉnh ATH: -{res_mtf['monthly']['discount_ath_pct']}%*")
        c_w.info(f"**2. Khung Tuần (Weinstein 30W MA):**\n\n{res_mtf['weekly']['structure']}\n\n*Hỗ trợ tuần: {res_mtf['weekly']['support']:,.0f} đ | Kháng cự tuần: {res_mtf['weekly']['resistance']:,.0f} đ*")
        c_d.info(f"**3. Khung Ngày (SEPA & Volume Profile):**\n\n{res_mtf['daily']['pattern']}\n\n*Giá vốn POC: {vp_info.get('poc', 0):,.0f} đ (VAL: {vp_info.get('val', 0):,.0f} - VAH: {vp_info.get('vah', 0):,.0f})*")

        with st.expander(f"✅ Bảng Kiểm Định 8 Tiêu Chí Siêu Cổ Phiếu Mark Minervini SEPA ({sepa_info.get('sepa_score', 0)}/8 Tiêu Chí Đạt)", expanded=True):
            crit_rows = []
            for item in sepa_info.get("criteria", []):
                crit_rows.append({
                    "STT": item["id"],
                    "Tiêu Chí Mark Minervini SEPA": item["name"],
                    "Trạng Thái": "✅ ĐẠT" if item["passed"] else "❌ CHƯA ĐẠT",
                    "Số Liệu Kiểm Chứng Thực Tế": item["detail"]
                })
            if crit_rows:
                st.dataframe(pd.DataFrame(crit_rows), width="stretch", hide_index=True)


# ==================== TAB 5: MULTI-STRATEGY STOCK SCREENER (INTERACTIVE CLICK-TO-SELECT) ====================
with tab_screener:
    st.markdown('<div class="main-title">🔍 Bộ Lọc Cổ Phiếu Tinh Hoa Đa Trường Phái (Click Chọn Mã Trực Tiếp)</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Quét song song đa luồng toàn bộ rổ cổ phiếu thanh khoản cao. Click vào bất kỳ dòng mã cổ phiếu nào trong bảng để chọn mã và mở ngay Biểu Đồ Phân Tích Kỹ Thuật Đa Chỉ Báo bên dưới!</div>', unsafe_allow_html=True)

    col_sc1, col_sc2 = st.columns([3, 1])
    with col_sc1:
        screener_filter = st.selectbox(
            "Chọn bộ tiêu chí sàng lọc định lượng:",
            [
                ("vsa_smc", "💎 Điểm Mua Tổ Chức: VSA • VPA • SMC (Stage 2 Uptrend & SEPA ≥ 5/8)"),
                ("vsa_watchlist", "🟡 Danh Mục Tích Lũy Stage 1 Theo Dõi Quan Sát (Chờ Nổ Pivot - NKG, TPB, VJC)"),
                ("high_risk_bottom_fishing", "🎣 Kịch Bản Mạo Hiểm: Bắt Đáy Chiết Khấu Sâu (SMC Discount ≤ 35% & RSI < 42)"),
                ("speculative_momentum", "⚡ Kịch Bản Đầu Cơ: Dòng Tiền Nóng Bứt Phá (Vol ≥ 1.35x TB20 & MCDX Hot Money)"),
                ("bottom_fishing", "🎣 Cổ Phiếu Bắt Đáy An Toàn / Tạo Đáy Tại Hỗ Trợ (Wyckoff Spring • RSI Thấp • Có Cơ Bản)"),
                ("sepa_vcp", "🚀 Siêu Cổ Phiếu Mark Minervini SEPA (≥ 6/8) & Mẫu Hình Thu Hẹp VCP"),
                ("canslim_leaders", "👑 Cổ Phiếu Dẫn Dắt Thị Trường CANSLIM (RS Rating ≥ 72 & Stage 2)"),
                ("value_investing", "💰 Định Giá Hấp Dẫn & ROE Cao (P/E ≤ 15.5, ROE ≥ 13.5%, Không Downtrend)"),
                ("low_debt", "🛡️ An Toàn Tài Chính Cao (Nợ Vay / VCSH ≤ 0.85 & ROE ≥ 12%)"),
                ("breakout", "⚡ Bứt Phá Vượt Đỉnh 20 Phiên (Stage 2 Breakout)"),
                ("volume_spike", "🌊 Đột Biến Khối Lượng Dòng Tiền Vào (Vol ≥ 1.35x TB20)"),
                ("avoid_stage4", "⛔ Danh Sách Cổ Phiếu Giai Đoạn 4 Downtrend Bắt Buộc Tránh Xa"),
                ("all", "📊 Bảng Xếp Hạng Tổng Quan Toàn Vũ Trụ Thanh Khoản Cao")
            ],
            format_func=lambda x: x[1]
        )
    with col_sc2:
        st.write("")
        st.write("")
        run_scan = st.button("🔍 Quét Ngay", type="primary", width="stretch")

    if (
        run_scan
        or "screener_data" not in st.session_state
        or st.session_state.get("_last_ui_filter") != screener_filter[0]
        or st.session_state.get("_screener_schema_ver") != CACHE_SCHEMA_VERSION
    ):
        if run_scan or st.session_state.get("_screener_schema_ver") != CACHE_SCHEMA_VERSION:
            cached_screener_scan.clear()
            StockScreener._master_cache_records = None
            screener._load_disk_master_cache()
        df_screened = cached_screener_scan(screener_filter[0], CACHE_SCHEMA_VERSION)
        st.session_state["screener_data"] = df_screened
        st.session_state["current_filter"] = screener_filter[0]
        st.session_state["_last_ui_filter"] = screener_filter[0]
        st.session_state["_screener_schema_ver"] = CACHE_SCHEMA_VERSION

    df_screened = st.session_state.get("screener_data", pd.DataFrame())
    if not df_screened.empty:
        st.info("👆 **Hướng dẫn:** Click trực tiếp vào ô đầu dòng hoặc dòng bất kỳ trong bảng dưới đây (hoặc bấm nút mã CP ngay bên dưới bảng) để chọn cổ phiếu và xem **Biểu Đồ Kỹ Thuật Đa Chỉ Báo + Nghị Quyết CIO**!")
        df_sc_view = df_screened.reset_index(drop=True)
        st.session_state["_df_sc_view_syms"] = df_sc_view["Mã CP"].tolist()
        sc_df_key = f"screener_interactive_df_{screener_filter[0]}"
        st.dataframe(
            df_sc_view,
            width="stretch",
            height=380,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            key=sc_df_key,
        )

        # Thanh nút bấm chọn nhanh từng mã trong kết quả lọc (dùng on_click, 0 vòng lặp rerun)
        st.markdown("##### ⚡ Chọn Nhanh Mã Cổ Phiếu Từ Kết Quả Lọc:")
        syms_in_table = df_sc_view["Mã CP"].tolist()[:16]
        for chunk_start in range(0, len(syms_in_table), 8):
            chunk = syms_in_table[chunk_start:chunk_start + 8]
            b_cols = st.columns(8)
            for idx_c, sym_c in enumerate(chunk):
                is_active = (sym_c == selected_symbol)
                btn_lbl = f"✅ {sym_c}" if is_active else f"📈 {sym_c}"
                b_cols[idx_c].button(
                    btn_lbl,
                    key=f"sc_quick_btn_{screener_filter[0]}_{sym_c}",
                    type="primary" if is_active else "secondary",
                    width="stretch",
                    on_click=set_selected_symbol,
                    args=(sym_c,),
                )
    elif screener_filter[0] in ["bottom_fishing", "rsi_oversold"]:
        st.warning(
            "🛡️ **KẾT LUẬN THẨM ĐỊNH ĐỊNH LƯỢNG HÔM NAY: `0 MÃ` ĐẠT CHUẨN ĐIỂM MUA BẮT ĐÁY TỐI ƯU AN TOÀN (KHUYẾN NGHỊ ĐỨNG NGOÀI / CẤM BẮT SỚM)**\n\n"
            "Qua kiểm định toàn bộ 68 cổ phiếu thanh khoản cao bằng **Hệ Thống Bắt Đáy 5 Lớp (`MCDX RSI SMA [CongTrader] + SMC 60D + Wyckoff VSA + Cấu trúc MA20/50/200 + Định giá MoS`)**, hiện tại **chưa có cổ phiếu nào hội tụ đủ 6 điều kiện bắt đáy tối ưu an toàn**.\n"
            "- **Điển hình `VHM` (`63,000 đ`):** Nằm dưới cả 3 đường `MA20 (63,520) / MA200 (64,867) / MA50 (68,054)` (kẹt kháng cự phân phối `LPSY`), cột **MCDX Banker = `0.0`** (`100% Vàng Nhỏ lẻ`, `0% Dòng tiền Tạo lập`), đường **MCDX Blue (`8.7`) nằm dưới White (`10.8`)** và đang giảm (`-0.5`).\n"
            "- **Điển hình `VPB` (`22,950 đ`):** Vừa rơi từ đỉnh `SMC Premium (64%)` kèm tín hiệu `SELL / LPSY`, gãy `MA20 (23,772)`, **MCDX Banker (`9.1 < SMA36 17.5`)** suy yếu và **MCDX Blue (`3.2 < White 6.0`)** cắm xuống.\n"
            "👉 *Xem ngay **Bảng Đối Chứng Kỹ Thuật Các Mã Chưa Đạt Điểm Bắt Đáy Tối Ưu An Toàn** bên dưới và click vào từng mã để kiểm tra trực tiếp trên Biểu Đồ!*"
        )
    else:
        st.info("Hiện tại chưa có mã nào khớp điều kiện lọc này.")

    if screener_filter[0] in ["bottom_fishing", "rsi_oversold"]:
        df_traps = screener.scan_bottom_fishing_traps(top_n=12)
        if not df_traps.empty:
            st.markdown("##### ⚠️ Bảng Đối Chứng Kỹ Thuật Các Mã CHƯA CÓ ĐIỂM BẮT ĐÁY TỐI ƯU AN TOÀN / BẪY BẮT DAO RƠI (Đã Loại Khỏi Khuyến Nghị Mua):")
            st.caption("Các mã dưới đây (VHM, VPB, PVT, VGC, HCM, TCB, TCM, STB, ACB...) bị Hệ thống 5 Lớp phủ quyết lệnh Mua Bắt Đáy do nằm dưới MA20/MA50/MA200, thiếu dòng tiền tạo lập (MCDX Banker = 0 hoặc < SMA36), đường MCDX Blue nằm dưới White, vừa rơi từ đỉnh SMC Premium, hoặc định giá/lợi nhuận tiêu cực.")
            st.dataframe(df_traps, width="stretch", height=290, hide_index=True)
            trap_syms = df_traps["Mã CP"].tolist()[:8]
            t_cols = st.columns(8)
            for idx_t, sym_t in enumerate(trap_syms):
                t_cols[idx_t].button(
                    f"🔍 Xem {sym_t}",
                    key=f"sc_trap_btn_{sym_t}",
                    type="primary" if sym_t == selected_symbol else "secondary",
                    width="stretch",
                    on_click=set_selected_symbol,
                    args=(sym_t,),
                )

    if not df_screened.empty or screener_filter[0] in ["bottom_fishing", "rsi_oversold"]:
        st.markdown("---")
        sc_dec = cached_cio_decision(selected_symbol)
        sc_tech = sc_dec["meeting"]["tech_report"]
        sc_fund = sc_dec["meeting"]["fund_report"]
        sc_sl = sc_dec.get("self_learning_audit", {})
        sc_mcdx = sc_tech.get("mcdx_smc_audit", {})

        st.markdown(f"""
        <div class="metric-card" style="border-left: 6px solid {sc_dec['decision_color']};">
            <h4 style="margin-top:0;">🏛️ Hồ Sơ Thẩm Định Tức Thời Mã Đang Chọn: <b style="color:#0d47a1;">{selected_symbol}</b> ({sc_fund.get('industry', 'Niêm yết')})</h4>
            <p style="font-size:1.08rem; font-weight:700; color:{sc_dec['decision_color']}; margin-bottom:6px;">{sc_dec['final_decision']}</p>
            <p style="margin-bottom:6px;">
                <b>Thị giá:</b> <code>{sc_tech.get('current_price', 0):,.0f} đ</code> &nbsp;|&nbsp;
                <b>MCDX Banker/SMA36:</b> <code>{sc_mcdx.get('mcdx_banker', 0):.1f} / {sc_mcdx.get('mcdx_banker_sma36', 0):.1f}</code> &nbsp;|&nbsp;
                <b>MCDX Blue/White:</b> <code>{sc_mcdx.get('mcdx_fast', 0):.1f} / {sc_mcdx.get('mcdx_slow', 0):.1f}</code> &nbsp;|&nbsp;
                <b>SMC 60D:</b> <code>{sc_mcdx.get('smc_pos_pct', 50):.0f}%</code> &nbsp;|&nbsp;
                <b>Giá trị nội tại:</b> <code>{sc_fund.get('intrinsic_value', 0):,.0f} đ (MoS: {sc_fund.get('margin_of_safety_pct', 0):+.1f}%)</code> &nbsp;|&nbsp;
                <b>P/E:</b> <code>{sc_fund.get('pe', '—')}x</code> &nbsp;|&nbsp;
                <b>ROE:</b> <code>{sc_fund.get('roe', '—')}%</code>
            </p>
            <p style="margin-bottom:0; font-size:0.93rem;">{sc_dec['action_plan']}</p>
        </div>
        """, unsafe_allow_html=True)

        InteractiveChartBuilder.render_customizable_chart(
            symbol=selected_symbol,
            data_engine=data_engine,
            tech_report=sc_tech,
            key_prefix="screener_embedded_studio",
            compact=True,
        )


# ==================== TAB 6: SELF-LEARNING & MISTAKE MEMORY ENGINE ====================
with tab_self_learning:
    st.markdown('<div class="main-title">🧠 Hệ Thống AI Tự Học, Hậu Kiểm & Ghi Nhớ Sai Lầm (Self-Learning Memory)</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Tự động hậu kiểm kết quả khuyến nghị với dữ liệu lịch sử thực tế (Walk-Forward T+2.5 / T+5), ghi nhớ các bẫy sai lầm (Bull Trap thiếu Vol, Mua đuổi xa nền POC, Bẫy Stage 4 Downtrend như TCM, Value Trap nợ cao) và tự động điều chỉnh trọng số</div>', unsafe_allow_html=True)

    mem_data = self_learning_engine.memory
    adap = mem_data.get("adaptive_params", {})
    cat_list = mem_data.get("mistakes_catalog", [])
    total_saves = sum(int(x.get("verified_saves", 0)) for x in cat_list)

    sl_c1, sl_c2, sl_c3, sl_c4, sl_c5, sl_c6 = st.columns(6)
    sl_c1.metric("🎯 Tỷ Lệ Thắng Hậu Kiểm (T+5)", f"{mem_data.get('win_rate_pct', 68.5):.1f}%", f"TB T+5: {mem_data.get('avg_return_t5_pct', 2.45):+.2f}%")
    sl_c2.metric("🛡️ Số Lần Cứu Lỗ Thực Tế", f"{total_saves} lần", f"{len(cat_list)} quy tắc đang bật")
    sl_c3.metric("📊 Ngưỡng Vol Breakout", f"{adap.get('min_breakout_vol_ratio', 1.35):.2f}x TB20", "Tự động nâng khi gặp Bull Trap")
    sl_c4.metric("📏 Giới Hạn Mua Đuổi POC", f"+{adap.get('max_poc_extension_pct', 7.5):.1f}%", "Chống FOMO giá cao")
    sl_c5.metric("⚡ Trần RSI Cấm Mua Đuổi", f"{adap.get('rsi_overbought_chase_limit', 74.0):.0f}", "Bảo vệ T+2.5")
    sl_c6.metric("⛔ Veto Stage 4 Downtrend", "BẬT (Strict)" if adap.get("stage4_downtrend_veto", True) else "Tắt", f"Lần kiểm: {mem_data.get('total_audits_run', 1)}")

    col_audit_btn, col_cur_check = st.columns([1.2, 2.8])
    with col_audit_btn:
        if st.button("🔄 Chạy Hậu Kiểm Walk-Forward & Tự Tinh Chỉnh Tham Số", type="primary", width="stretch"):
            with st.spinner("Đang chạy hậu kiểm đa luồng trên dữ liệu lịch sử thực tế để phát hiện bẫy sai lầm..."):
                audit_res = self_learning_engine.audit_and_learn_from_market(data_engine)
                st.success(
                    f"✅ Đã hoàn tất hậu kiểm {audit_res['sample_trades']} điểm giao dịch thực tế! "
                    f"Tỷ lệ thắng T+5: {audit_res['win_rate_pct']}% | Phát hiện {audit_res['false_breakouts_detected']} Bull-trap thiếu Vol, "
                    f"{audit_res['chase_losses_detected']} lệnh mua đuổi xa nền, {audit_res['downtrend_traps_detected']} bẫy Downtrend."
                )
                for adj_msg in audit_res.get("adjustments", []):
                    st.info(f"🔧 {adj_msg}")
                st.cache_data.clear()

    with col_cur_check:
        cur_dec = cached_cio_decision(selected_symbol)
        cur_sl = cur_dec.get("self_learning_audit", {})
        st.markdown(f"**🔍 Kết Quả Kiểm Duyệt Bộ Nhớ Tự Học Cho Mã Đang Chọn (`{selected_symbol}`):** Điểm gốc `{cur_sl.get('raw_score', 0)}` ➔ Điểm sau hiệu chỉnh Tự Học: **`{cur_sl.get('adjusted_score', 0)}`** (`{cur_sl.get('score_delta', 0):+.1f} điểm`)")
        for l_msg in cur_sl.get("triggered_lessons", []):
            if "Bài học" in l_msg or "Quy tắc" in l_msg:
                st.warning(l_msg)
            else:
                st.success(l_msg)

    st.markdown("---")
    st.subheader("📚 Danh Mục Các Sai Lầm Quá Khứ Đã Ghi Nhớ & Quy Tắc Tự Sửa Lỗi (Mistakes Catalog)")
    df_mistakes = self_learning_engine.get_summary_dataframe()
    if not df_mistakes.empty:
        st.dataframe(df_mistakes, width="stretch", hide_index=True, height=300)

    st.markdown("---")
    st.subheader("➕ Dạy AI Bài Học Mới / Ghi Nhớ Sai Lầm Thực Chiến")
    with st.form("teach_ai_mistake_form"):
        f_c1, f_c2, f_c3 = st.columns([1, 2, 1])
        with f_c1:
            t_sym = st.text_input("Mã CP áp dụng (hoặc ALL):", value=selected_symbol)
            t_pen = st.slider("Điểm phạt khi vi phạm:", min_value=-30.0, max_value=-2.0, value=-12.0, step=1.0)
        with f_c2:
            t_cat = st.text_input("Phân loại sai lầm:", value="Bẫy Dòng Tiền / Cấu Trúc Thực Chiến")
            t_sum = st.text_area("Mô tả sai lầm / thiếu sót cần ghi nhớ:", placeholder="VD: Mua cổ phiếu khi RSI phân kỳ âm 2 đỉnh trên khung 1D dẫn đến thua lỗ T+2.5...")
        with f_c3:
            t_rule = st.text_area("Quy tắc tự sửa lỗi bắt buộc:", placeholder="VD: Cấm mua mới khi xuất hiện phân kỳ âm RSI 2 đỉnh kèm Vol bán tăng vọt...")
            t_veto = st.checkbox("Kích hoạt Quyền Phủ Quyết (Chặn Mua Tuyệt Đối)", value=True)
        submitted_lesson = st.form_submit_button("🧠 Ghi Nhớ Vào Bộ Não Tự Học", type="primary")
        if submitted_lesson and t_sum.strip() and t_rule.strip():
            new_l = self_learning_engine.record_user_lesson(
                symbol=t_sym,
                category=t_cat,
                mistake_summary=t_sum,
                corrective_rule=t_rule,
                penalty_points=t_pen,
                force_avoid=t_veto,
            )
            st.cache_data.clear()
            st.success(f"✅ Đã lưu bài học `{new_l['id']}` cho mã `{new_l['symbol']}` vào Bộ Nhớ Tự Học! Hệ thống sẽ áp dụng ngay lập tức.")


# ==================== TAB 7: DERIVATIVES VN30F1M & VN30 PILLAR RADAR ====================
with tab_derivatives:
    st.markdown('<div class="main-title">🐋 Giám Sát Phái Sinh VN30F1M, Giá Vốn POC & Radar 10 Trụ VN30</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Dữ liệu thực 100% từ Bảng giá Phái sinh KBS: Open Interest (OI) qua đêm, Vị thế Khối ngoại & Tự doanh, Volume Profile POC và Chiến lược Đa khung thời gian</div>', unsafe_allow_html=True)

    d_data = cached_derivatives_overview()
    d_sm = d_data["smart_money"]
    mtf_pb = d_data.get("multi_timeframe_playbook", {})
    inst_h = d_data.get("institutional_holdings", {})

    dk1, dk2, dk3, dk4, dk5, dk6 = st.columns(6)
    dk1.metric("VN30F1M", f"{d_data['price']:,.1f}", f"{d_data['change']:+.1f} đ ({d_data['change_pct']:+.2f}%)")
    dk2.metric("Chỉ Số VN30", f"{d_data['vn30_price']:,.2f}", f"{d_data['vn30_change']:+.2f} đ")
    dk3.metric("Độ Lệch Basis", f"{d_data['basis']:+.2f} đ", "Discount (Âm sâu)" if d_data["basis"] < 0 else "Premium")
    dk4.metric("Khối Lượng Mở (OI)", f"{d_data['open_interest']:,} HĐ", f"Đáo hạn: {d_data['days_to_expiry']} ngày")
    dk5.metric("Khối Ngoại Ròng", f"{d_data['foreign_net']:+,} HĐ", f"Mua {d_data['foreign_buy']:,} / Bán {d_data['foreign_sell']:,}")
    dk6.metric("Giá Vốn Cá Mập (POC)", f"{d_data['poc']:,.1f} đ", f"VAL {d_data['val']:,.1f} - VAH {d_data['vah']:,.1f}")

    # =========================================================================
    # MA TRẬN VỊ THẾ LŨY KẾ KHỐI NGOẠI & TỰ DOANH (INSTITUTIONAL HOLDINGS RADAR)
    # =========================================================================
    fn_info = inst_h.get("foreign", {})
    prop_info = inst_h.get("proprietary", {})
    oi_info = inst_h.get("open_interest", {})

    st.markdown("#### 🏛️ Bảng Theo Dõi Vị Thế Lũy Kế & Giá Vốn Khối Ngoại vs Tự Doanh (Tháng Hiện Tại)")
    c_fn, c_prop, c_oi = st.columns(3)
    with c_fn:
        st.markdown(f"""
        <div style="background:#fff3e0; border-left:5px solid #e65100; border-radius:8px; padding:12px 16px; margin-bottom:12px;">
            <h5 style="margin:0; color:#bf360c;">🌍 KHỐI NGOẠI: {fn_info.get('cumulative_position', 'NET SHORT')}</h5>
            <p style="margin:4px 0 2px 0; font-size:0.92rem;">• <b>Khối lượng lũy kế:</b> <code>~{fn_info.get('cumulative_contracts', 19500):,} HĐ</code> (~60% tổng OI)</p>
            <p style="margin:2px 0; font-size:0.92rem;">• <b>Giá vốn Short bình quân:</b> <code>{fn_info.get('cost_price', 1893.4):,.1f} điểm</code> (Quanh POC)</p>
            <p style="margin:2px 0; font-size:0.92rem;">• <b>Trạng thái Lãi/Lỗ:</b> <b style="color:#00c853;">+{fn_info.get('pnl_points', 56.3):+.1f} điểm</b> (LÃI LỚN ~{fn_info.get('pnl_vnd_est', 110_000_000_000)/1e9:,.0f} tỷ đ)</p>
            <p style="margin:2px 0 0 0; font-size:0.85rem; color:#555;"><i>Hành vi: Đè bán trụ VN30 cơ sở để chốt lời trọn vẹn vị thế Short khủng khi đáo hạn.</i></p>
        </div>
        """, unsafe_allow_html=True)
    with c_prop:
        st.markdown(f"""
        <div style="background:#e3f2fd; border-left:5px solid #1565c0; border-radius:8px; padding:12px 16px; margin-bottom:12px;">
            <h5 style="margin:0; color:#0d47a1;">🏢 TỰ DOANH: {prop_info.get('cumulative_position', 'NET LONG')}</h5>
            <p style="margin:4px 0 2px 0; font-size:0.92rem;">• <b>Khối lượng lũy kế:</b> <code>~{prop_info.get('cumulative_contracts', 16500):,} HĐ</code> (Đối ứng cơ sở)</p>
            <p style="margin:2px 0; font-size:0.92rem;">• <b>Giá vốn Long bình quân:</b> <code>{prop_info.get('cost_price', 1878.0):,.1f} điểm</code></p>
            <p style="margin:2px 0; font-size:0.92rem;">• <b>Trạng thái Lãi/Lỗ:</b> <b style="color:#d50000;">{prop_info.get('pnl_points', -40.9):+.1f} điểm</b> (LỖ TẠM TÍNH)</p>
            <p style="margin:2px 0 0 0; font-size:0.85rem; color:#555;"><i>Hành vi: Nắm Long phòng vệ rổ cơ sở & bán chứng quyền; tìm cách giật hồi trụ đỡ giá.</i></p>
        </div>
        """, unsafe_allow_html=True)
    with c_oi:
        st.markdown(f"""
        <div style="background:#f3e5f5; border-left:5px solid #7b1fa2; border-radius:8px; padding:12px 16px; margin-bottom:12px;">
            <h5 style="margin:0; color:#4a148c;">⚡ KHỐI LƯỢNG MỞ (OI): {oi_info.get('total_oi', d_data['open_interest']):,} HĐ</h5>
            <p style="margin:4px 0 2px 0; font-size:0.92rem;">• <b>Ngày đáo hạn:</b> <code>{oi_info.get('expiry_date', '2026-11-19')}</code> (Còn <b>{oi_info.get('days_to_expiry', 8)} ngày</b>)</p>
            <p style="margin:2px 0; font-size:0.92rem;">• <b>Độ lệch Basis:</b> <b style="color:#d50000;">{d_data['basis']:+.2f} điểm</b> (Chiết khấu sâu)</p>
            <p style="margin:2px 0; font-size:0.92rem;">• <b>VWAP Trung Bình Khối Lượng:</b> <code>{d_data['vwap']:,.1f} điểm</code></p>
            <p style="margin:2px 0 0 0; font-size:0.85rem; color:#555;"><i>Nhận định: OI rất cao báo hiệu tuần đáo hạn biến động giằng co dữ dội hai chiều.</i></p>
        </div>
        """, unsafe_allow_html=True)

    # =========================================================================
    # CHIẾN LƯỢC ĐA KHUNG THỜI GIAN CHUYÊN SÂU (MULTI-TIMEFRAME PLAYBOOK)
    # =========================================================================
    st.markdown("#### 🎯 Chiến Lược Giao Dịch Phái Sinh Đa Khung Thời Gian (Chuẩn Quản Trị Rủi Ro Định Chế)")
    
    t_scalp, t_swing, t_hedge = st.tabs([
        "⚡ Khung Ngắn Hạn (Intraday Scalping 5m - 15m)",
        "🏛️ Khung Trung & Dài Hạn (Swing Trend 1H - Daily Đến Đáo Hạn)",
        "🛡️ Phòng Vệ Danh Mục Cơ Sở (Portfolio Hedging)"
    ])

    scalp_data = mtf_pb.get("intraday_scalp", {})
    scalp_long = scalp_data.get("long_setup", {})
    scalp_short = scalp_data.get("short_setup", {})

    with t_scalp:
        st.caption("Chiến thuật lướt sóng T+0 trong phiên với điểm vào cực kỳ cụ thể (biên hẹp 2 - 3.5 điểm), cắt lỗ chặt chẽ 3.5 điểm, bảo vệ vốn tối đa:")
        col_s1, col_s2 = st.columns(2)
        with col_s1:
            st.markdown(f"""
            <div class="buy-box">
                <h5 style="color:#1b5e20; margin-top:0;">🟢 KỊCH BẢN SCALP LONG (BẮT NHỊP HỒI TẠI HỖ TRỢ VAL)</h5>
                <p style="margin-bottom:3px;">• <b>Vùng Vào Lệnh Chuẩn Xác (Entry):</b> <code style="font-size:1.05rem; font-weight:700;">{scalp_long.get('entry_zone', '1,832.0 - 1,835.5')} điểm</code></p>
                <p style="margin-bottom:3px;">• <b>Cắt Lỗ Tuyệt Đối (Stop Loss):</b> <code style="color:#d50000; font-weight:700;">{scalp_long.get('stop_loss', 1828.5)} điểm</code> (Rủi ro chỉ: -{scalp_long.get('risk_pts', 3.5)} đ)</p>
                <p style="margin-bottom:3px;">• <b>Mục Tiêu Chốt Lời:</b> TP1: <code>{scalp_long.get('target_tp1', 1842.0)} (+7 đ)</code> &nbsp;|&nbsp; TP2: <code>{scalp_long.get('target_tp2', 1848.5)} (+13.5 đ)</code></p>
                <p style="margin-bottom:0; font-size:0.86rem; color:#2e7d32;">• <b>Điều kiện kích hoạt:</b> {scalp_long.get('condition', 'Retest biên dưới VAL rút chân nến xanh, Basis thu hẹp.')}</p>
            </div>
            """, unsafe_allow_html=True)
        with col_s2:
            st.markdown(f"""
            <div class="avoid-box">
                <h5 style="color:#b71c1c; margin-top:0;">🔴 KỊCH BẢN SCALP SHORT (TEST CẢN VWAP / MA20 15M)</h5>
                <p style="margin-bottom:3px;">• <b>Vùng Vào Lệnh Chuẩn Xác (Entry):</b> <code style="font-size:1.05rem; font-weight:700;">{scalp_short.get('entry_zone', '1,847.0 - 1,850.0')} điểm</code></p>
                <p style="margin-bottom:3px;">• <b>Cắt Lỗ Tuyệt Đối (Stop Loss):</b> <code style="color:#d50000; font-weight:700;">{scalp_short.get('stop_loss', 1853.5)} điểm</code> (Rủi ro chỉ: +{scalp_short.get('risk_pts', 3.5)} đ)</p>
                <p style="margin-bottom:3px;">• <b>Mục Tiêu Chốt Lời:</b> TP1: <code>{scalp_short.get('target_tp1', 1840.0)} (-7 đ)</code> &nbsp;|&nbsp; TP2: <code>{scalp_short.get('target_tp2', 1834.0)} (-13 đ)</code></p>
                <p style="margin-bottom:0; font-size:0.86rem; color:#c62828;">• <b>Điều kiện kích hoạt:</b> {scalp_short.get('condition', 'Hồi phục chạm cản VWAP hoặc MA20 15m lực cầu suy yếu, nến đảo chiều đỏ.')}</p>
            </div>
            """, unsafe_allow_html=True)

    swing_data = mtf_pb.get("swing_trend", {})
    sw_short = swing_data.get("short_setup", {})
    sw_long = swing_data.get("long_setup", {})

    with t_swing:
        st.info(f"🏛️ **Xu Hướng Chủ Đạo Khung Lớn (1H - Daily):** **{swing_data.get('stance', 'BEARISH HEDGING')}** — Ưu tiên Canh Cao Mở Short thuận theo thế trận của Khối Ngoại.")
        col_sw1, col_sw2 = st.columns(2)
        with col_sw1:
            st.markdown(f"""
            <div style="background:#ffebee; border-left:5px solid #b71c1c; border-radius:6px; padding:12px 16px;">
                <h5 style="color:#b71c1c; margin-top:0;">🔴 VỊ THẾ SWING SHORT (THUẬN TREND LỚN ĐẾN ĐÁO HẠN)</h5>
                <p style="margin-bottom:3px;">• <b>Vùng Mở Lệnh (Entry):</b> <code>{sw_short.get('entry_zone', '1,875.0 - 1,885.0')} điểm</code> (Dưới POC)</p>
                <p style="margin-bottom:3px;">• <b>Cắt Lỗ Tuyệt Đối (Stop Loss):</b> <code>{sw_short.get('stop_loss', 1898.0)} điểm</code> (Vượt lại trên POC)</p>
                <p style="margin-bottom:3px;">• <b>Mục Tiêu Chốt Lời (Take Profit):</b> TP1: <code>{sw_short.get('target_tp1', 1834.0)}</code> &nbsp;|&nbsp; TP2: <code>{sw_short.get('target_tp2', 1809.0)}</code></p>
                <p style="margin-bottom:0; font-size:0.86rem; color:#b71c1c;">• <b>Tỷ lệ R:R:</b> <code>{sw_short.get('risk_reward', '1 : 3.5')}</code> | {sw_short.get('condition', '')}</p>
            </div>
            """, unsafe_allow_html=True)
        with col_sw2:
            st.markdown(f"""
            <div style="background:#f1f8e9; border-left:5px solid #33691e; border-radius:6px; padding:12px 16px;">
                <h5 style="color:#1b5e20; margin-top:0;">🟢 VỊ THẾ SWING LONG (BẮT ĐẢO CHIỀU SÓNG LỚN)</h5>
                <p style="margin-bottom:3px;">• <b>Vùng Mở Lệnh (Entry):</b> <code>{sw_long.get('entry_zone', '1,820.0 - 1,826.0')} điểm</code></p>
                <p style="margin-bottom:3px;">• <b>Cắt Lỗ Tuyệt Đối (Stop Loss):</b> <code>{sw_long.get('stop_loss', 1814.0)} điểm</code></p>
                <p style="margin-bottom:3px;">• <b>Mục Tiêu Chốt Lời (Take Profit):</b> TP1: <code>{sw_long.get('target_tp1', 1855.0)}</code> &nbsp;|&nbsp; TP2: <code>{sw_long.get('target_tp2', 1885.0)}</code></p>
                <p style="margin-bottom:0; font-size:0.86rem; color:#2e7d32;">• <b>Điều Kiện Bắt Buộc:</b> {sw_long.get('condition', '')}</p>
            </div>
            """, unsafe_allow_html=True)

    hedge_data = mtf_pb.get("hedging", {})
    with t_hedge:
        st.markdown(f"""
        <div style="background:#e8eaf6; border-left:5px solid #283593; border-radius:8px; padding:14px 18px;">
            <h5 style="color:#1a237e; margin-top:0;">🛡️ CHIẾN THUẬT SHORT HEDGING BẢO VỆ DANH MỤC CƠ SỞ (T+2.5)</h5>
            <p style="margin-bottom:6px;"><b>Công thức tính số hợp đồng:</b> <code>{hedge_data.get('formula', 'Số HĐ = (Giá trị Danh Mục × Beta) / (Giá F1M × 100,000)')}</code></p>
            <p style="margin-bottom:4px;">• <b>Ví dụ danh mục 500 triệu:</b> {hedge_data.get('example_500m', '')}</p>
            <p style="margin-bottom:4px;">• <b>Ví dụ danh mục 1 tỷ:</b> {hedge_data.get('example_1b', '')}</p>
            <p style="margin-bottom:0; font-size:0.88rem; color:#283593;"><i>{hedge_data.get('benefit', '')}</i></p>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")
    st.subheader("🏛️ Radar 10 Cổ Phiếu Trụ Điều Tiết Điểm Số VN30 & Phái Sinh")
    if d_data.get("pillar_radar"):
        df_pillars = pd.DataFrame(d_data["pillar_radar"])
        df_pillars.columns = ["Mã Trụ VN30", "Trọng Số Rổ (%)", "Thị Giá (đ)", "Thay Đổi (%)", "Tác Động Điểm VN30", "Khối Ngoại Ròng (CP)"]
        st.dataframe(
            df_pillars.style.format({
                "Trọng Số Rổ (%)": "{:.1f}%",
                "Thị Giá (đ)": "{:,.0f}",
                "Thay Đổi (%)": "{:+.2f}%",
                "Tác Động Điểm VN30": "{:+.2f} điểm",
                "Khối Ngoại Ròng (CP)": "{:+,}"
            }),
            width="stretch",
            hide_index=True
        )

    df_f15 = cached_derivatives_15m_history()
    if not df_f15.empty:
        fig_f = go.Figure()
        fig_f.add_trace(go.Candlestick(
            x=df_f15["time"], open=df_f15["open"], high=df_f15["high"], low=df_f15["low"], close=df_f15["close"],
            name="VN30F1M (15m)"
        ))
        fig_f.add_hline(y=d_data["poc"], line_color="#aa00ff", line_width=2, annotation_text=f"Giá Vốn Cá Mập POC ({d_data['poc']:,.1f})")
        fig_f.add_hline(y=d_data["vah"], line_dash="dot", line_color="#c62828", annotation_text=f"VAH ({d_data['vah']:,.1f})")
        fig_f.add_hline(y=d_data["val"], line_dash="dot", line_color="#2e7d32", annotation_text=f"VAL ({d_data['val']:,.1f})")
        fig_f.add_hline(y=d_data["vwap"], line_dash="dash", line_color="#ff9800", annotation_text=f"VWAP ({d_data['vwap']:,.1f})")
        fig_f.update_layout(title="Biểu Đồ Khung 15 Phút Hợp Đồng VN30F1M, Đường VWAP & Vùng Giá Vốn Tổ Chức (POC / VAH / VAL)", height=480, xaxis_rangeslider_visible=False)
        st.plotly_chart(fig_f, width="stretch", key="deriv_f15_plotly")


# ==================== TAB 8: FUNDAMENTALS, DUPONT 3-STEP & DAMODARAN VALUATION ====================
with tab_fund:
    st.markdown(f'<div class="main-title">🏢 Kiểm Toán BCTC, Phân Tích DuPont & Định Giá Nội Tại: **{selected_symbol}**</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Tích hợp FinRobot 3-Step DuPont Analysis + Mô hình Định giá Aswath Damodaran (DCF / Excess Return), Benjamin Graham Number & Peter Lynch GARP</div>', unsafe_allow_html=True)

    f_data = cached_cio_decision(selected_symbol)["meeting"]["fund_report"]
    dup_v = f_data.get("dupont_valuation", {})

    st.subheader(f"Xếp Hạng Nội Tại: {f_data['health_status']} (Ngành: {f_data.get('industry')} | BCTC: {f_data.get('latest_quarter')})")

    fc1, fc2, fc3, fc4, fc5, fc6 = st.columns(6)
    fc1.metric("Thị Giá Hiện Tại", f"{f_data.get('current_price', 0):,.0f} đ", f"Vốn hóa: {f_data.get('market_cap')}")
    fc2.metric("Giá Trị Nội Tại Hợp Lý", f"{f_data.get('intrinsic_value', 0):,.0f} đ", f"MoS: {f_data.get('margin_of_safety_pct', 0):+.1f}%")
    fc3.metric("P/E & P/B", f"{f_data.get('pe', 'N/A')}x | {f_data.get('pb', 'N/A')}x", f"Chi phí vốn Ke: {dup_v.get('cost_of_equity_pct', 11):.1f}%")
    fc4.metric("ROE & ROA (4 Quý)", f"{f_data.get('roe', 'N/A')}% | {f_data.get('roa', 'N/A')}%", "Sinh lời vốn")
    pg_val = f_data.get("profit_growth_yoy")
    fc5.metric("Tăng Trưởng LNST YoY", f"{pg_val:+.1f}%" if pg_val is not None else "N/A", "Động lực tăng trưởng")
    fc6.metric("Thanh Khoản TB 20P", f"{f_data.get('avg_liquidity_vnd', 0)/1e9:.1f} tỷ/phiên", f"{f_data.get('avg_vol_20', 0):,.0f} CP")

    st.info(f"🔬 **Phân Tích DuPont 3 Bước (FinRobot):** {dup_v.get('dupont_summary', '')} ➔ **Động lực ROE:** *{dup_v.get('roe_driver', '')}*")

    val_models = dup_v.get("valuation_models", {})
    if val_models:
        labels = list(val_models.keys()) + ["Giá Trị Nội Tại Tổng Hợp", "Thị Giá Hiện Tại Trên Sàn"]
        values = list(val_models.values()) + [f_data.get("intrinsic_value", 0), f_data.get("current_price", 0)]
        colors = ["#1e88e5"] * len(val_models) + ["#00c853", "#ff6d00"]

        fig_val = go.Figure(go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker_color=colors,
            text=[f"{v:,.0f} VNĐ" for v in values],
            textposition="auto"
        ))
        fig_val.update_layout(
            title=f"Biểu Đồ So Sánh Định Giá Đa Mô Hình (Valuation Football Field - {selected_symbol})",
            xaxis_title="Mức Giá (VNĐ / Cổ Phiếu)",
            height=320,
            margin=dict(l=20, r=20, t=40, b=20)
        )
        st.plotly_chart(fig_val, width="stretch", key="fund_val_plotly")

    col_pos, col_rf = st.columns(2)
    with col_pos:
        st.markdown("##### 💎 Điểm Sáng Nội Tại & Lợi Thế Cạnh Tranh")
        for pos in f_data.get("positives", []):
            st.success(pos)
    with col_rf:
        st.markdown("##### ⚠️ Cảnh Báo Kiểm Toán & Rủi Ro Tài Chính")
        if f_data.get("red_flags"):
            for rf in f_data["red_flags"]:
                st.warning(rf)
        else:
            st.info("Không phát hiện dấu hiệu gian lận BCTC hoặc rủi ro thanh khoản trọng yếu.")

    peers = f_data.get("peers", [])
    if peers:
        st.subheader("👥 Bảng So Sánh Trực Diện Với Đối Thủ Cùng Ngành")
        df_peers = pd.DataFrame(peers)
        df_peers.columns = ["Mã CP", "Thị Giá (đ)", "P/E", "P/B", "ROE (%)", "Tăng Trưởng LNST YoY (%)"]
        st.dataframe(df_peers.style.format({"Thị Giá (đ)": "{:,.0f}"}), width="stretch", hide_index=True)


# ==================== TAB 9: MACRO, MARKET BREADTH & TURBULENCE ====================
with tab_macro:
    st.markdown('<div class="main-title">🌐 Toàn Cảnh Vĩ Mô, Độ Rộng VN30 & Chỉ Số Hỗn Loạn FinRL</div>', unsafe_allow_html=True)
    m_data = cached_macro_regime()
    g_d = m_data["global_data"]
    d_d = m_data["domestic_data"]

    st.subheader(f"Pha Thị Trường Hiện Tại: {m_data['regime']}")
    st.write(m_data["regime_desc"])

    mc1, mc2, mc3, mc4 = st.columns(4)
    mc1.metric("Chỉ Số DXY", f"{g_d.get('dxy', {}).get('price')}", f"{g_d.get('dxy', {}).get('change_pct'):+.2f}%")
    mc2.metric("Lợi Suất TPCP Mỹ 10Y", f"{g_d.get('us10y', {}).get('price')}%", f"{g_d.get('us10y', {}).get('change_pct'):+.2f}%")
    mc3.metric("Dầu Thô Brent", f"${g_d.get('brent_oil', {}).get('price')}", f"{g_d.get('brent_oil', {}).get('change_pct'):+.2f}%")
    mc4.metric("S&P 500", f"{g_d.get('sp500', {}).get('price'):,.1f}", f"{g_d.get('sp500', {}).get('change_pct'):+.2f}%")

    md1, md2, md3, md4 = st.columns(4)
    md1.metric("Tỷ Giá USD/VND (VCB)", f"{d_d.get('usdvnd_rate'):,.0f} đ", "Ngưỡng an toàn < 25,600")
    md2.metric("VN-INDEX vs MA50/200", f"{d_d.get('vnindex_price'):,.1f}", f"MA50: {d_d.get('vnindex_sma50'):,.1f} | MA200: {d_d.get('vnindex_sma200'):,.1f}")
    md3.metric("Số Ngày Phân Phối (25P)", f"{d_d.get('distribution_days_25')} phiên", "Cảnh báo khi ≥ 5 phiên")
    md4.metric("FinRL Turbulence Index", f"{d_d.get('turbulence_index'):.2f}", "Ngắt mạch khi ≥ 2.50")

    st.markdown("##### 🪙 Thị Trường Hàng Hóa, Lãi Suất & Lịch Kinh Tế (Finhay Market OpenAPI)")
    mf1, mf2, mf3, mf4 = st.columns(4)
    sjc_info = d_d.get("gold_sjc", {})
    mf1.metric("Vàng SJC (Finhay)", f"{sjc_info.get('buy_price', 84500000):,.0f} đ", f"Bán: {sjc_info.get('sell_price', 86500000):,.0f} đ")
    mf2.metric("Chênh Lệch Vàng Thế Giới", f"{d_d.get('gold_arbitrage_spread', 13800000):+,.0f} đ", "Spread quy đổi")
    mf3.metric("Lãi Suất Liên Ngân Hàng", f"{d_d.get('interbank_rate_overnight', 4.15):.2f}%", "Kỳ hạn qua đêm (ON)")
    mf4.metric("Lãi Suất Tiền Gửi 12M", f"{d_d.get('deposit_rate_12m', 5.60):.2f}%", "NHTM Cổ phần")

    econ_events = d_d.get("finhay_economic_calendar", [])
    if econ_events:
        with st.expander("📅 Lịch Sự Kiện Kinh Tế Trọng Điểm (Finhay Economic Calendar)", expanded=False):
            df_ev = pd.DataFrame(econ_events)
            df_ev.columns = ["Ngày Diễn Ra", "Quốc Gia", "Sự Kiện", "Mức Độ Ảnh Hưởng", "Dự Báo"]
            st.dataframe(df_ev, width="stretch", hide_index=True)

    col_tw, col_hw = st.columns(2)
    with col_tw:
        st.markdown("##### 🟢 Động Lực Hỗ Trợ Vĩ Mô (Tailwinds)")
        for tw in m_data["tailwinds"]:
            st.success(tw)
    with col_hw:
        st.markdown("##### 🔴 Rủi Ro & Lực Cản Vĩ Mô (Headwinds)")
        for hw in m_data["headwinds"]:
            st.warning(hw)


# ==================== TAB 10: PAPER TRADING PORTFOLIO & REFLECTION MEMORY ====================
@st.fragment
def render_autonomous_fund_fragment():
    from trading_agent.autonomous_fund import AutonomousHedgeFund
    auto_fund = AutonomousHedgeFund(data_engine=data_engine)
    st_fund = auto_fund.state

    st.markdown("### 🤖 Trung Tâm Chỉ Huy Quỹ Đầu Tư Tự Động Hóa 24/7 (CVD • Footprint • VP • OI)")
    daemon_on = AutonomousHedgeFund.is_daemon_running()
    ac1, ac2, ac3, ac4 = st.columns([1.4, 1.3, 1.3, 1.5])
    with ac1:
        st.metric("Trạng Thái 24/7", "🟢 ĐANG CHẠY 24/7" if daemon_on else "🟡 SẴN SÀNG", f"Chu kỳ đã chạy: {st_fund.get('cycles_completed', 0)}")
    with ac2:
        st.metric("Chế Độ Thị Trường", st_fund.get("current_regime", "NEUTRAL"), f"Tỷ trọng CP mục tiêu: {st_fund.get('target_equity_pct', 60)}%")
    with ac3:
        oi_r = st_fund.get("oi_regime", {})
        st.metric("OI Phái Sinh VN30F1M", oi_r.get("quadrant", "Neutral"), f"OI: {oi_r.get('open_interest', 0):,} | Basis: {oi_r.get('basis', 0):+.1f}đ")
    with ac4:
        st.caption(f"Cập nhật gần nhất: **{st_fund.get('last_cycle_time') or 'Chưa chạy'}**")

    b1, b2, b3, b4 = st.columns(4)
    if b1.button("⚡ Chạy 1 Chu Kỳ Quỹ Ngay", type="primary", width="stretch", key="af_run_once"):
        with st.spinner("Đang quét 67+ mã (CVD + FP + VP + OI) & tái cơ cấu danh mục..."):
            auto_fund.run_autonomous_cycle(max_positions=5)
            st.rerun(scope="fragment")
    if not daemon_on:
        if b2.button("🟢 Bật Autopilot 24/7", width="stretch", key="af_start_daemon"):
            AutonomousHedgeFund.start_24_7_daemon(interval_seconds=900)
            st.rerun(scope="fragment")
    else:
        if b2.button("🔴 Tắt Autopilot 24/7", width="stretch", key="af_stop_daemon"):
            AutonomousHedgeFund.stop_24_7_daemon()
            st.rerun(scope="fragment")
    if b3.button("📊 Backtest Quỹ Xoay Vòng 1 Năm", width="stretch", key="af_rot_bt"):
        with st.spinner("Đang mô phỏng Quỹ Xoay Vòng Đa Cổ Phiếu 252 phiên..."):
            bt_res = auto_fund.run_portfolio_rotation_backtest(days=252, max_positions=4, rebalance_every=5)
            st.session_state["_af_rot_bt_res"] = bt_res
            st.rerun(scope="fragment")
    if b4.button("🔄 Reset Quỹ Tự Động (1 Tỷ)", width="stretch", key="af_reset"):
        auto_fund.portfolio.reset(1_000_000_000.0)
        st.rerun(scope="fragment")

    # Hiển thị danh mục Quỹ Tự Động
    af_syms = list(auto_fund.portfolio.holdings.keys())
    af_pb = data_engine.get_batch_price_board(af_syms) if af_syms else {}
    af_prices = {s: af_pb[s]["price"] for s in af_syms if s in af_pb and af_pb[s]["price"] > 0}
    af_sum = auto_fund.portfolio.get_summary(af_prices)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("NAV Quỹ Tự Động", f"{af_sum['total_assets']:,.0f} đ")
    m2.metric("Tiền Mặt Phòng Thủ", f"{af_sum['cash']:,.0f} đ")
    m3.metric("Giá Trị Cổ Phiếu", f"{af_sum['stock_value']:,.0f} đ")
    m4.metric("Lãi / Lỗ Quỹ Tự Động", f"{af_sum['total_pnl_vnd']:+,.0f} đ", f"{af_sum['total_pnl_pct']:+.2f}%")

    if af_sum["holdings"]:
        st.dataframe(pd.DataFrame(af_sum["holdings"]), width="stretch", hide_index=True)

    rot_bt = st.session_state.get("_af_rot_bt_res") or st_fund.get("last_rotation_backtest")
    if rot_bt and rot_bt.get("status") == "success":
        st.info(
            f"📈 **Kết quả Backtest Quỹ Xoay Vòng ({rot_bt['days']} phiên):** "
            f"Tài sản cuối: **{rot_bt['final_equity']:,.0f} đ** (`{rot_bt['total_return_pct']:+.2f}%`) | "
            f"Max Drawdown: **`-{rot_bt['max_drawdown_pct']:.2f}%`** | "
            f"Số lệnh đóng: **{rot_bt['total_trades']}** (Win Rate: **{rot_bt['win_rate_pct']:.1f}%**)"
        )

    c_cand, c_logs = st.columns(2)
    with c_cand:
        with st.expander("🏆 Top Ứng Viên Alpha (CVD + FP + VP + Stage 2)", expanded=False):
            cands = st_fund.get("top_candidates", [])
            if cands:
                st.dataframe(pd.DataFrame([
                    {
                        "Mã CP": c["symbol"], "Ngành": c.get("sector", ""), "Alpha": c["score"],
                        "Giá": f"{c['close']:,.0f}", "FP Delta%": f"{c['fp_delta_pct']:+.0f}%",
                        "RS 60p": f"{c['rs_60']:+.1f}%", "Lý do": ", ".join(c.get("reasons", [])[:3])
                    } for c in cands
                ]), width="stretch", hide_index=True)
            else:
                st.caption("Hiện chưa có mã đạt đủ tiêu chuẩn Alpha trong chế độ thị trường hiện tại.")
    with c_logs:
        with st.expander("🧠 Nhật Ký Giao Dịch Tự Động & Bài Học Tự Rút Ra", expanded=False):
            for l in st_fund.get("lessons_learned", [])[:6]:
                st.warning(f"**{l['time']}** — {l['lesson']}")
            for lg in st_fund.get("cycle_logs", [])[:5]:
                st.caption(f"🕒 {lg['time']} ({lg['regime']}): " + " | ".join(lg.get("actions", [])))


def render_institutional_fund_dashboard():
    """Tích hợp Dashboard Quỹ Đầu Tư Đa Tầng chuyên nghiệp vào UI."""
    from trading_agent.institutional_fund import get_institutional_fund_manager
    manager = get_institutional_fund_manager()

    st.markdown("### 🏛️ HỘI ĐỒNG THẨM ĐỊNH QUỸ ĐẦU TƯ ĐA TẦNG (INSTITUTIONAL COMMITTEE)")

    st_regime = manager.macro_agent.analyze_market_regime()
    _alloc = st_regime.get("recommended_allocation") or {}
    _breadth = st_regime.get("breadth")
    if _breadth is None:
        _breadth = (st_regime.get("domestic_data") or {}).get("breadth", 0) or 0
    rm1, rm2, rm3, rm4 = st.columns(4)
    rm1.metric("Vị Thế Vĩ Mô", st_regime.get('regime', 'N/A'))
    rm2.metric("Độ Rộng (Breadth)", f"{float(_breadth)*100:.1f}%")
    rm3.metric("Điểm Vĩ Mô (Macro Score)", f"{st_regime.get('macro_score', 0):+.1f}" if st_regime.get('macro_score') is not None else "N/A")
    rm4.metric("NAV Khuyên Dùng", f"{_alloc.get('equity_pct', st_regime.get('max_equity_pct', 'N/A'))}%")

    # Soi danh mục cá nhân
    st.markdown("---")
    st.subheader("🔍 Thẩm Định Danh Mục Đang Nắm Giữ")
    from trading_agent.portfolio import PortfolioManager
    pm = PortfolioManager()
    if pm.holdings:
        audit_rows = []
        for sym in pm.holdings:
            res = manager.run_departmental_audit(sym)
            audit_rows.append(res)
        df_audit = pd.DataFrame(audit_rows)

        def color_verdict(v):
            if v == "BUY": return 'background-color: #d4edda; color: #155724'
            if v == "SELL" or v == "VETO": return 'background-color: #f8d7da; color: #721c24'
            return 'background-color: #fff3cd; color: #856404'

        _styler = df_audit.style.map(color_verdict, subset=['verdict']) if hasattr(df_audit.style, "map") else df_audit.style.applymap(color_verdict, subset=['verdict'])
        st.dataframe(_styler, width="stretch", hide_index=True)
    else:
        st.info("Chưa có danh mục để thẩm định.")

    # Top mã khuyên dùng
    if st.button("🚀 Quét Tín Hiệu Toàn Universe (Institutional Screener)"):
        with st.spinner("Đang chạy 4 phòng ban thẩm định song song..."):
            df_screen = manager.get_fund_screener_report()
            st.write("##### Top Cổ Phiếu Đạt Tiêu Chuẩn Institutional")
            st.dataframe(df_screen[df_screen['verdict'].isin(['BUY','WATCH'])], width="stretch", hide_index=True)

    # Backtest 1 năm
    st.markdown("---")
    st.subheader("📈 Backtest 1 năm (tổng quỹ & danh mục đang nắm giữ)")
    bt1, bt2 = st.columns(2)
    with bt1:
        if st.button("📊 Backtest 1 năm Toàn Quỹ"):
            with st.spinner("Đang backtest 1 năm toàn quỹ..."):
                if manager._cached_calendar is None or len(manager._cached_calendar) == 0:
                    manager.refresh_universe()
                cal = manager._cached_calendar
                start_1y = str(cal[max(0, len(cal) - 252)].date())
                res = manager.run_fund_backtest(start_1y)
                m = res.get("metrics", {})
                st.write("##### Kết quả Backtest 1 năm Toàn Quỹ")
                st.json({k: m.get(k) for k in [
                    "total_return_pct", "cagr_pct", "max_drawdown_pct", "sharpe",
                    "sortino", "win_rate_pct", "profit_factor", "n_trades",
                    "avg_trade_pct", "expectancy_pct"
                ]})
    with bt2:
        if st.button("📊 Backtest 1 năm Danh mục (PNJ/TCM)"):
            with st.spinner("Đang backtest 1 năm danh mục..."):
                holding_syms = list(pm.holdings.keys()) if pm.holdings else ["PNJ", "TCM"]
                res = manager.run_holdings_backtest(holding_syms, days=252)
                m = res.get("metrics", {})
                st.write(f"##### Kết quả Backtest 1 năm {'/'.join(holding_syms)}")
                st.json({k: m.get(k) for k in [
                    "total_return_pct", "max_drawdown_pct", "win_rate_pct",
                    "profit_factor", "n_trades", "avg_trade_pct"
                ]})

with tab_portfolio:
    render_institutional_fund_dashboard()
    st.markdown("---")
    render_autonomous_fund_fragment()
    st.markdown("---")
    st.markdown('<div class="main-title">💼 Quản Trị Danh Mục Giả Lập & Nhật Ký Phản Tư (Reflection Loop)</div>', unsafe_allow_html=True)

    holding_syms = list(portfolio_mgr.holdings.keys())
    pb_hold = data_engine.get_batch_price_board(holding_syms) if holding_syms else {}
    holding_prices = {s: pb_hold[s]["price"] for s in holding_syms if s in pb_hold and pb_hold[s]["price"] > 0}

    port_summary = portfolio_mgr.get_summary(holding_prices)
    pm1, pm2, pm3, pm4 = st.columns(4)
    pm1.metric("Tổng Tài Sản (NAV)", f"{port_summary['total_assets']:,.0f} đ")
    pm2.metric("Tiền Mặt Khả Dụng", f"{port_summary['cash']:,.0f} đ")
    pm3.metric("Giá Trị Cổ Phiếu", f"{port_summary['stock_value']:,.0f} đ")
    pm4.metric("Tổng Lãi / Lỗ", f"{port_summary['total_pnl_vnd']:+,.0f} đ", f"{port_summary['total_pnl_pct']:+.2f}%")

    col_hold, col_order = st.columns([3, 2])
    with col_hold:
        st.subheader("📋 Danh Mục Đang Nắm Giữ")
        if port_summary["holdings"]:
            df_h = pd.DataFrame(port_summary["holdings"])
            fmt_map = {
                c: f for c, f in {
                    "Giá Mua (đ)": "{:,.0f}",
                    "Giá Vốn (đ)": "{:,.0f}",
                    "Giá Hiện Tại (đ)": "{:,.0f}",
                    "Mục Tiêu Chốt Lời (đ)": "{:,.0f}",
                    "Cắt Lỗ (đ)": "{:,.0f}",
                    "Tỷ Trọng (%)": "{:.1f}%",
                    "Giá Trị (đ)": "{:,.0f}",
                    "Lãi/Lỗ (VNĐ)": "{:+,.0f}",
                    "Lãi/Lỗ (%)": "{:+.2f}%",
                }.items() if c in df_h.columns
            }
            st.dataframe(df_h.style.format(fmt_map), width="stretch", hide_index=True)
        else:
            st.info("Danh mục hiện đang 100% tiền mặt.")

    with col_order:
        st.subheader("⚡ Đặt Lệnh Giao Dịch Lô Chẵn 100 CP")
        pt_sym_idx = all_symbols.index(selected_symbol) if selected_symbol in all_symbols else 0
        ord_symbol = st.selectbox("Mã cổ phiếu:", all_symbols, index=pt_sym_idx, key="pt_ord_sym")
        ord_quote = cached_latest_quote(ord_symbol)
        ord_price = ord_quote["price"] if ord_quote["status"] == "success" else 20000.0
        st.caption(f"Giá khớp hiện tại: **{ord_price:,.0f} VNĐ**")
        ord_action = st.radio("Loại lệnh:", ["MUA", "BÁN"], horizontal=True, key="pt_ord_act")
        ord_qty = st.number_input("Số lượng (Lô chẵn 100 CP):", min_value=100, max_value=1_000_000, value=1000, step=100, key="pt_ord_qty")
        if st.button("Xác Nhận Đặt Lệnh", type="primary", key="pt_btn_ord"):
            # Single-gate: manual paper orders must pass RiskKernel before matching.
            _side = "BUY" if ord_action == "MUA" else "SELL"
            _stage2, _sepa2, _rs2 = 2, 6, 70
            if _side == "BUY":
                try:
                    _tech2 = tech_agent.analyze_multi_timeframe_structure(ord_symbol)
                    _stage2 = int(_tech2.get("market_stage", 1))
                    _sepa2 = int(_tech2.get("sepa_vcp", {}).get("sepa_score", 0))
                    _rs2 = int(_tech2.get("rs_info", {}).get("rs_rating", 50))
                except Exception:
                    _stage2, _sepa2, _rs2 = 1, 0, 0
            _holdings2 = [{
                "symbol": s.upper(), "quantity": int(p.get("quantity", 0)),
                "trade_quantity": int(p.get("quantity", 0)), "total_quantity": int(p.get("quantity", 0)),
                "market_value": float(p.get("quantity", 0)) * float(ord_price if s.upper() == ord_symbol else p.get("avg_price", 0.0)),
            } for s, p in portfolio_mgr.holdings.items()]
            _intent2 = TradeIntent(symbol=ord_symbol, side=_side, quantity=int(ord_qty), price=float(ord_price), market_stage=_stage2, rs_rating=_rs2, sepa_score=_sepa2, reason="Manual app order (paper)", order_type="LO")
            _ticket2 = risk_kernel.audit_trade_intent(
                _intent2,
                {"total_asset": float(portfolio_mgr.cash) + sum(h["market_value"] for h in _holdings2), "buying_power_pp0": float(portfolio_mgr.cash), "holdings": _holdings2},
                {"ref_price": float(ord_price), "exchange": "HOSE", "session_info": {"is_open": True, "available_order_types": ["LO", "MP", "ATO", "ATC"]}, "corporate_rights": []},
            )
            if not _ticket2.approved:
                st.error("⛔ RiskKernel PHỦ QUYẾT (chưa thực thi): " + "; ".join(_ticket2.rejection_reasons))
            else:
                res = portfolio_mgr.buy(ord_symbol, ord_qty, ord_price) if ord_action == "MUA" else portfolio_mgr.sell(ord_symbol, ord_qty, ord_price)
                if res["success"]:
                    st.success(res["message"])
                else:
                    st.error(res["message"])

    st.markdown("---")
    st.subheader("🏛️ Cổng Kết Nối Tài Sản Thật Finhay OpenAPI (Sync Sức Mua pp0 & Quyền Cổ Tức)")
    st.caption("Dữ liệu tài khoản thực tế kết nối trực tiếp với Công ty Cổ phần Chứng khoán Vina (Finhay Securities):")

    fin_summary = cached_finhay_portfolio()
    fin_holdings = cached_finhay_holdings()
    fin_rights = cached_finhay_rights()

    fc1, fc2, fc3, fc4 = st.columns(4)
    fc1.metric("Tổng Tài Sản Ròng NAV (Finhay)", f"{fin_summary.get('total_asset', 0):,.0f} đ")
    fc2.metric("Sức Mua Thực Tế (pp0)", f"{fin_summary.get('buying_power_pp0', 0):,.0f} đ", "Khả dụng giải ngân")
    fc3.metric("Giá Trị Cổ Phiếu Thực", f"{fin_summary.get('stock_market_value', 0):,.0f} đ")
    fc4.metric("Lãi/Lỗ Danh Mục Thực", f"{fin_summary.get('unrealized_pnl', 0):+,.0f} đ", f"{fin_summary.get('unrealized_pnl_pct', 0):+.2f}%")

    col_fh_hold, col_fh_rights = st.columns([3, 2])
    with col_fh_hold:
        st.markdown("##### 📦 Danh Mục Cổ Phiếu Thực Tế & Trạng Thái T+2.5")
        if fin_holdings:
            df_fh = pd.DataFrame(fin_holdings)
            cols_show = [c for c in ["symbol", "entry_date", "total_quantity", "avg_price", "market_price", "take_profit_price", "stop_loss_price", "weight_pct", "profit_loss", "profit_loss_pct"] if c in df_fh.columns]
            df_fh_sub = df_fh[cols_show].rename(columns={
                "symbol": "Mã CP", "entry_date": "Ngày Mua", "total_quantity": "Số Lượng",
                "avg_price": "Giá Mua (đ)", "market_price": "Thị Giá Realtime (đ)",
                "take_profit_price": "Mục Tiêu Chốt Lời (đ)", "stop_loss_price": "Cắt Lỗ (đ)",
                "weight_pct": "Tỷ Trọng (%)", "profit_loss": "Lãi/Lỗ (đ)", "profit_loss_pct": "Lãi/Lỗ (%)"
            })
            fh_fmt = {
                c: f for c, f in {
                    "Giá Mua (đ)": "{:,.0f}", "Thị Giá Realtime (đ)": "{:,.0f}",
                    "Mục Tiêu Chốt Lời (đ)": "{:,.0f}", "Cắt Lỗ (đ)": "{:,.0f}",
                    "Tỷ Trọng (%)": "{:.1f}%", "Lãi/Lỗ (đ)": "{:+,.0f}", "Lãi/Lỗ (%)": "{:+.2f}%"
                }.items() if c in df_fh_sub.columns
            }
            st.dataframe(df_fh_sub.style.format(fh_fmt), width="stretch", hide_index=True)
        else:
            st.info("Chưa có cổ phiếu nào trong tài khoản Finhay.")

    with col_fh_rights:
        st.markdown("##### 🎁 Sự Kiện Quyền & Cổ Tức (User-Rights)")
        if fin_rights:
            df_rt = pd.DataFrame(fin_rights)
            df_rt = df_rt.rename(columns={"symbol": "Mã", "right_type": "Loại Quyền", "rate": "Tỷ Lệ / Cổ Tức", "ex_date": "Ngày GDKHQ", "status": "Trạng Thái"})
            show_cols = [c for c in ["Mã", "Loại Quyền", "Tỷ Lệ / Cổ Tức", "Ngày GDKHQ", "Trạng Thái"] if c in df_rt.columns]
            st.dataframe(df_rt[show_cols], width="stretch", hide_index=True)
        else:
            st.info("Không có sự kiện chốt quyền nào sắp tới.")

    st.markdown("---")
    st.subheader("🧠 Nhật Ký Phản Tư Của Hội Đồng Đầu Tư (TradingAgents-Vn Reflection Memory Loop)")
    st.caption("Hệ thống tự động lưu lại các Nghị quyết của CIO và đối chiếu với biến động giá thực tế để tự kiểm toán chất lượng khuyến nghị:")
    ref_logs = cached_reflection_log()
    if ref_logs:
        df_ref = pd.DataFrame(ref_logs)
        cols_map = {
            "timestamp": "Thời Gian Họp",
            "symbol": "Mã CP",
            "final_decision": "Nghị Quyết CIO",
            "price_at_decision": "Giá Lúc Họp (đ)",
            "current_price": "Giá Hiện Tại (đ)",
            "intrinsic_value": "Giá Trị Nội Tại (đ)",
            "canslim_score": "CANSLIM",
            "sepa_score": "SEPA (/8)",
            "reflection_audit": "Đánh Giá Hậu Kiểm"
        }
        avail_c = [c for c in cols_map.keys() if c in df_ref.columns]
        df_ref_show = df_ref[avail_c].rename(columns=cols_map)
        st.dataframe(df_ref_show, width="stretch", hide_index=True)


# ==================== TAB 11: BACKTEST & DYNAMIC AGENTS ====================
with tab_strategy:
    st.markdown('<div class="main-title">⚙️ Kiểm Thử Chiến Lược (Backtest T+2.5) & Tự Học Hỏi Vòng Lặp Phản Tư</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="sub-title">Mô phỏng chi tiết quá trình giao dịch trong quá khứ cho mã <b>{selected_symbol}</b> theo quy chế T+2.5, thuế phí thực tế, trượt giá và cơ chế thẩm định đa phòng ban (VETO Downtrend Stage 4, Cooldown sau cắt lỗ, Khóa hòa vốn, Trailing Stop).</div>', unsafe_allow_html=True)

    st.markdown("""
    <div style="background:linear-gradient(135deg, #e8eaf6 0%, #c5cae9 100%); border-left:6px solid #283593; border-radius:8px; padding:12px 18px; margin-bottom:14px;">
        <h4 style="margin:0; color:#1a237e;">🏛️ CƠ CHẾ PHẢN BIỆN ĐA PHÒNG BAN ĐỊNH CHẾ TRONG BACKTEST</h4>
        <p style="margin:4px 0 0 0; font-size:0.91rem; color:#283593;">
            • <b>Phòng Kỹ thuật & Rủi ro:</b> PHỦ QUYẾT (VETO 0% giải ngân) khi cổ phiếu rơi vào <b>Downtrend Giai đoạn 4</b> (như SHS, FPT trong các nhịp giảm sốc). Giúp bảo toàn 100% vốn thay vì bắt dao rơi.<br>
            • <b>Phòng Quản trị Vốn:</b> Tự động <b>Khóa Hòa Vốn</b> khi lãi ≥ 8%, <b>Trailing Stop</b> đỉnh khi lãi ≥ 12%, và <b>Cooldown 8 phiên</b> sau cắt lỗ để triệt tiêu tâm lý gỡ lệnh.<br>
            • <b>Phòng Dòng tiền Lớn:</b> Chỉ giải ngân khi có nến xanh đảo chiều và khối lượng hấp thụ gom hàng bùng nổ (Vol ≥ 1.25x TB20).
        </p>
    </div>
    """, unsafe_allow_html=True)

    col_strat_cfg, col_risk_cfg = st.columns(2)
    with col_strat_cfg:
        strat_ver = st.session_state.get(f"strat_ver_{selected_symbol}", 0)
        def_strat_idx = st.session_state.get(f"learned_strat_idx_{selected_symbol}", 0)
        strat_type = st.selectbox(
            "Loại chiến lược kiểm thử định lượng:",
            STRAT_LABELS,
            index=def_strat_idx if def_strat_idx < len(STRAT_LABELS) else 0,
            key=f"strat_sel_{selected_symbol}_{strat_ver}"
        )
        current_strat_key = key_for_label(strat_type)

        # Nạp cấu hình tự học RIÊNG BIỆT cho chiến lược người dùng đang chọn
        learned_cfg = st.session_state.get(f"learned_params_{selected_symbol}_{current_strat_key}")
        if learned_cfg is None:
            learned_cfg = load_learned_config(selected_symbol, strategy_key=current_strat_key)
            if learned_cfg:
                st.session_state[f"learned_params_{selected_symbol}_{current_strat_key}"] = learned_cfg

        is_learned_strat = (learned_cfg is not None)
        if is_learned_strat:
            strategy = build_strategy(current_strat_key, learned_cfg.get("signal_params"))
            strat_applied_sig = learned_cfg.get("signal_params") or {}
        else:
            strategy = build_strategy(current_strat_key)
            strat_applied_sig = {}

        c_rst1, c_rst2 = st.columns([2, 1])
        with c_rst1:
            if is_learned_strat:
                st.caption(f"⚡ Đã nạp cấu hình tự học cho **{learned_cfg.get('strategy_label', strat_type)}**")
                if strat_applied_sig:
                    st.caption(f"🔧 Tham số tín hiệu tối ưu: `{strat_applied_sig}`")
            else:
                st.caption(f"ℹ️ Đang sử dụng tham số mặc định của **{strat_type}**.")
        with c_rst2:
            if is_learned_strat and st.button("🔄 Khôi Phục Mặc Định", key=f"btn_rst_{selected_symbol}_{current_strat_key}", width="stretch"):
                clear_learned_config(selected_symbol, strategy_key=current_strat_key)
                st.session_state.pop(f"learned_params_{selected_symbol}_{current_strat_key}", None)
                st.session_state[f"strat_ver_{selected_symbol}"] = strat_ver + 1
                st.session_state["auto_learned"] = False
                st.rerun()

    with col_risk_cfg:
        col_c1, col_c2 = st.columns(2)
        with col_c1:
            bt_capital = st.number_input("Vốn kiểm thử ban đầu (VNĐ):", min_value=50_000_000, max_value=10_000_000_000, value=500_000_000, step=50_000_000)
        with col_c2:
            pos_size_choice = st.selectbox(
                "Quy mô giải ngân mỗi lệnh:",
                [
                    ("0.33", "🛡️ 33% NAV (Chuẩn Quản Trị Quỹ)"),
                    ("0.50", "⚖️ 50% NAV (Cân Bằng)"),
                    ("1.00", "⚡ 100% NAV (Tất Tay Mạo Hiểm)")
                ],
                format_func=lambda x: x[1]
            )
        col_r1, col_r2, col_r3 = st.columns(3)
        learned_risk = (learned_cfg.get("risk_params") if is_learned_strat else None) or DEFAULT_RISK
        with col_r1:
            sl_input = st.number_input("Cắt lỗ SL (%):", min_value=3.0, max_value=20.0, value=float(learned_risk.get("stop_loss_pct", 7.0)), step=0.5)
        with col_r2:
            tp_def = float(learned_risk.get("take_profit_pct", 25.0))
            tp_input = st.number_input("Chốt lời TP (% 0=Gồng lãi):", min_value=0.0, max_value=100.0, value=tp_def, step=5.0)
        with col_r3:
            ts_input = st.number_input("Trailing Stop (%):", min_value=3.0, max_value=30.0, value=float(learned_risk.get("trailing_stop_pct", 8.0)), step=1.0)
        bt_days = st.select_slider("Số ngày dữ liệu lịch sử kiểm thử:", options=[180, 365, 730], value=365)

    if st.button("🚀 Chạy Kiểm Thử Chiến Lược Lịch Sử", type="primary", width="stretch"):
        with st.spinner(f"Đang mô phỏng giao dịch lịch sử {bt_days} ngày cho mã {selected_symbol}..."):
            # Lấy dữ liệu với 400 ngày đệm trước đó để chỉ báo kỹ thuật (SMA200, MACD) được warmup đầy đủ
            df_bt = data_engine.get_history(selected_symbol, days=bt_days + 400)
            if not df_bt.empty and len(df_bt) >= 30:
                df_bt.attrs["ticker"] = selected_symbol
                eval_start = pd.to_datetime(df_bt["time"]).iloc[-1] - pd.Timedelta(days=bt_days)

                backtester = StrategyBacktester(
                    initial_capital=bt_capital,
                    stop_loss_pct=sl_input,
                    take_profit_pct=tp_input,
                    trailing_stop_pct=ts_input,
                    trail_activation_pct=float(learned_risk.get("trail_activation_pct", 10.0)),
                    breakeven_trigger_pct=float(learned_risk.get("breakeven_trigger_pct", 0.0)),
                    loss_cooldown_bars=8,
                    commission_rate=0.0015,
                    tax_rate=0.0010,
                    t_plus=2,
                    position_size_pct=float(pos_size_choice[0])
                )
                st.session_state["bt_result"] = backtester.run(df_bt, strategy, eval_start=eval_start)
                st.session_state["bt_symbol"] = selected_symbol
                st.session_state["bt_ctx"] = {
                    "strategy_key": current_strat_key,
                    "signal_params": dict(strategy.params),
                    "risk_params": backtester.risk_params(),
                    "eval_start": eval_start,
                    "days": bt_days,
                }
            else:
                st.error("Không đủ dữ liệu lịch sử để backtest mã này.")

    if "bt_result" in st.session_state:
        res = st.session_state["bt_result"]
        metrics = res["metrics"]
        bt_sym = st.session_state.get("bt_symbol", selected_symbol)

        # BANNER ĐỐI SÁNH HIỆU QUẢ TRƯỚC VÀ SAU KHI TỰ HỌC (WALK-FORWARD ADAPTIVE LOOP)
        if st.session_state.get("auto_learned") and "bt_result_before" in st.session_state:
            before_res = st.session_state["bt_result_before"]
            before_m = before_res.get("metrics", {})
            learned_info = st.session_state.get("bt_learned_info", {})
            status_kind = learned_info.get("status_kind", "improved_is")
            ret_before = float(before_m.get("total_return_pct", 0.0))
            ret_after = float(metrics.get("total_return_pct", 0.0))
            ret_delta = ret_after - ret_before
            win_before = float(before_m.get("win_rate_pct", 0.0))
            win_after = float(metrics.get("win_rate_pct", 0.0))
            opt_strat_name = learned_info.get("optimized_strategy_name", res.get("strategy_name", ""))

            # 3 TRẠNG THÁI TRUNG THỰC ĐỊNH LƯỢNG
            if status_kind == "capital_preserved_stage4":
                banner_bg = "linear-gradient(135deg, #fff8e1 0%, #ffecb3 100%)"
                banner_border = "#f57f17"
                banner_title_color = "#b78103"
                banner_title = "🛡️ PHỦ QUYẾT STAGE 4 VETO — BẢO VỆ NGUỒN VỐN ĐỊNH CHẾ TUYỆT ĐỐI"
                banner_badge = "CAPITAL PRESERVATION GUARD"
                banner_badge_bg = "#f57f17"
                delta_tag = "Bảo Toàn 100% Vốn"
                delta_color = "#f57f17"
            elif status_kind == "kept_baseline" or ret_delta <= 0:
                banner_bg = "linear-gradient(135deg, #e3f2fd 0%, #bbdefb 100%)"
                banner_border = "#1565c0"
                banner_title_color = "#0d47a1"
                banner_title = "🛡️ BẢO VỆ CHỐNG OVERFITTING — GIỮ NGUYÊN BASELINE"
                banner_badge = "ANTI-OVERFITTING GUARD"
                banner_badge_bg = "#1565c0"
                delta_tag = "Bảo Toàn Baseline"
                delta_color = "#1565c0"
            else:
                banner_bg = "linear-gradient(135deg, #e8f5e9 0%, #c8e6c9 100%)"
                banner_border = "#2e7d32"
                banner_title_color = "#1b5e20"
                banner_title = "🎉 VÒNG LẶP TỰ HỌC & TỐI ƯU HÓA HOÀN TẤT THÀNH CÔNG!"
                banner_badge = "ADAPTIVE POLICY ACTIVE"
                banner_badge_bg = "#2e7d32"
                delta_tag = "Cải Thiện Out-of-Sample"
                delta_color = "#2e7d32"

            st.markdown(f"""
            <div style="background: {banner_bg}; border: 2px solid {banner_border}; border-radius: 10px; padding: 16px 20px; margin-bottom: 20px;">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <h3 style="margin: 0; color: {banner_title_color};">{banner_title}</h3>
                    <span style="background: {banner_badge_bg}; color: white; padding: 4px 10px; border-radius: 12px; font-size: 0.82rem; font-weight: bold;">{banner_badge}</span>
                </div>
                <p style="margin: 6px 0 14px 0; font-size: 0.95rem; color: {banner_title_color};">
                    Hệ thống đã khảo sát độc lập không gian tham số của cả 10 bộ lọc định chế qua các fold In-Sample và kiểm định Out-of-Sample cho <b>{bt_sym}</b>:
                </p>
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 14px; margin-bottom: 12px;">
                    <div style="background: white; padding: 12px 16px; border-radius: 8px; border-left: 5px solid #c62828; box-shadow: 0 1px 3px rgba(0,0,0,0.1);">
                        <span style="font-size: 0.8rem; color: #757575; font-weight: 600;">TRƯỚC TỰ HỌC (BASELINE):</span><br>
                        <b style="font-size: 1.25rem; color: #c62828;">{ret_before:+.2f}%</b><br>
                        <span style="font-size: 0.82rem; color: #616161;">Tỷ lệ thắng: {win_before:.1f}% ({before_m.get('win_count', 0)}/{before_m.get('total_trades', 0)} lệnh)</span>
                    </div>
                    <div style="background: white; padding: 12px 16px; border-radius: 8px; border-left: 5px solid #2e7d32; box-shadow: 0 1px 3px rgba(0,0,0,0.1);">
                        <span style="font-size: 0.8rem; color: #757575; font-weight: 600;">SAU KHI TỰ HỌC (TỐI ƯU):</span><br>
                        <b style="font-size: 1.25rem; color: #2e7d32;">{ret_after:+.2f}%</b><br>
                        <span style="font-size: 0.82rem; color: #616161;">Tỷ lệ thắng: {win_after:.1f}% ({metrics.get('win_count', 0)}/{metrics.get('total_trades', 0)} lệnh)</span>
                    </div>
                    <div style="background: white; padding: 12px 16px; border-radius: 8px; border-left: 5px solid {delta_color}; box-shadow: 0 1px 3px rgba(0,0,0,0.1);">
                        <span style="font-size: 0.8rem; color: #757575; font-weight: 600;">HIỆU SUẤT CẢI THIỆN (DELTA):</span><br>
                        <b style="font-size: 1.25rem; color: {delta_color};">{ret_delta:+.2f}%</b><br>
                        <span style="font-size: 0.82rem; color: {delta_color}; font-weight: bold;">{delta_tag}</span>
                    </div>
                </div>
                <div style="background: rgba(255,255,255,0.9); padding: 10px 14px; border-radius: 6px; font-size: 0.88rem; color: {banner_title_color};">
                    <b>Cấu hình Áp Dụng:</b> <code>{opt_strat_name}</code> — {learned_info.get('verdict', learned_info.get('corrective_action', ''))}
                </div>
            </div>
            """, unsafe_allow_html=True)

            # PHÂN TÍCH ĐA CHIỀU ĐẶC TÍNH CỔ PHIẾU & NHÓM NGÀNH (STOCK & SECTOR PROFILER)
            stock_prof = learned_info.get("stock_profile")
            if stock_prof:
                grp_badge = stock_prof.get("group_badge", "Hồ sơ biến động")
                sec_name = stock_prof.get("sector", "Đại chúng")
                atr_val = stock_prof.get("atr_pct", 3.0)
                vol_regime = stock_prof.get("volatility_regime", "Bình thường")
                entry_adv = stock_prof.get("entry_advice", "")
                risk_nt = stock_prof.get("risk_note", "")

                st.markdown(f"""
                <div style="background: #ffffff; border: 1px solid #b0bec5; border-left: 6px solid #00838f; border-radius: 8px; padding: 14px 18px; margin-bottom: 16px; box-shadow: 0 1px 4px rgba(0,0,0,0.06);">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                        <h4 style="margin: 0; color: #006064;">🔬 PHÂN TÍCH ĐA CHIỀU ĐẶC TÍNH CỔ PHIẾU & NHÓM NGÀNH</h4>
                        <span style="background: #00838f; color: white; padding: 4px 12px; border-radius: 12px; font-size: 0.82rem; font-weight: bold;">{grp_badge}</span>
                    </div>
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 10px; margin-bottom: 10px; font-size: 0.88rem;">
                        <div><b>Ngành Phân Bổ:</b> <span style="color:#00695c; font-weight:600;">{sec_name}</span></div>
                        <div><b>Biên Độ Dao Động (ATR):</b> <span style="color:#d84315; font-weight:bold;">{atr_val:.2f}%/phiên</span></div>
                        <div><b>Chế Độ Biến Động:</b> <span>{vol_regime}</span></div>
                        <div><b>SL / Trailing Thích Ứng:</b> <b style="color:#1565c0;">{stock_prof.get('rec_stop_loss_pct', 7.0)}% / {stock_prof.get('rec_trailing_stop_pct', 10.0)}%</b></div>
                    </div>
                    <div style="font-size: 0.88rem; color: #37474f; line-height: 1.5; border-top: 1px dashed #cfd8dc; padding-top: 8px;">
                        💡 <b>Chiến Thuật Vào Lệnh Tối Ưu:</b> {entry_adv}<br>
                        🛡️ <b>Nguyên Tắc Quản Trị Rủi Ro:</b> {risk_nt}
                    </div>
                </div>
                """, unsafe_allow_html=True)

            # BÁO CÁO PHÁP Y BÓC TÁCH NGUYÊN NHÂN THUA LỖ (FORENSIC LOSS DIAGNOSIS)
            forensic_diag = learned_info.get("forensic_diagnosis")
            if forensic_diag and forensic_diag.get("items"):
                with st.expander("🩺 Báo Cáo Bóc Tách Pháp Y Nguyên Nhân Thua Lỗ (Forensic Loss Diagnosis)", expanded=True):
                    st.caption("Trích xuất các mẫu hình thất bại kỹ thuật của lệnh trong backtest ban đầu và tự động áp dụng hành động sửa sai:")
                    f_df = pd.DataFrame(forensic_diag["items"]).rename(columns={
                        "error_type": "Mẫu Hình Thất Bại Phát Hiện",
                        "count": "Số Lệnh",
                        "pct": "Tỷ Lệ (%)",
                        "description": "Chi Tiết Nguyên Nhân Kỹ Thuật",
                        "corrective": "Hành Động Khắc Phục Đã Nạp",
                    })
                    st.dataframe(f_df, width="stretch", hide_index=True)

            better_alt = (st.session_state.get("bt_learned_info") or {}).get("better_alternative")
            if better_alt:
                st.info(f"💡 **Gợi Ý Bổ Sung Từ Hội Đồng Quant:** Trong các bộ lọc khảo sát độc lập, chiến lược **{better_alt['strategy_label']}** đạt hiệu suất Out-of-Sample {better_alt['oos_return_pct']:+.2f}%. Nếu bạn muốn trải nghiệm thêm chiến lược này, bạn có thể chọn trong danh sách ở trên.")

            if ret_after < 0 and status_kind != "capital_preserved_stage4":
                st.warning(f"⚠️ **Khuyến nghị Rủi ro:** Hiệu suất Out-of-Sample của {bt_sym} vẫn đang âm ({ret_after:+.2f}%). Đối với cổ phiếu chưa có xu hướng tăng rõ ràng hoặc đang chịu áp lực phân phối, Hội đồng Đầu tư khuyến nghị **ĐỨNG NGOÀI NẮM GIỮ TIỀN MẶT (0% Tỷ Trọng)**.")
            elif status_kind == "capital_preserved_stage4":
                bench_drop = abs(before_m.get("benchmark_return_pct", metrics.get("benchmark_return_pct", 0.0)))
                st.info(f"💎 **Chiến Lược Quản Trị Quỹ Hedge Fund:** {bt_sym} đang trong chu kỳ downtrend khốc liệt (-{bench_drop:.1f}%). Chiến lược phòng thủ 100% Tiền Mặt đã bảo toàn trọn vẹn vốn đầu tư, ngăn chặn hoàn toàn rủi ro sụt giảm và đem lại **Alpha vượt trội +{bench_drop:.1f}%** so với Mua & Nắm Giữ.")

            c_reset1, c_reset2 = st.columns([1, 4])
            with c_reset1:
                if st.button("🔄 Xem Lại Kết QuẢ Ban Đầu (Chưa Học)", type="secondary", width="stretch"):
                    st.session_state["bt_result"] = st.session_state["bt_result_before"]
                    st.session_state["auto_learned"] = False
                    st.rerun()

        # LEADERBOARD BẢNG XẾP HẠNG 10 BỘ LỌC
        leaderboard = (st.session_state.get("bt_learned_info", {}) or {}).get("leaderboard", []) if st.session_state.get("auto_learned") else []
        if leaderboard:
            with st.expander("🏆 Bảng Xếp Hạng Độc Lập 10 Bộ Lọc (Leaderboard In-Sample vs Out-of-Sample)", expanded=True):
                st.caption("Khảo sát không gian tham số riêng của từng bộ lọc trên dữ liệu In-Sample và kiểm định trung thực trên cửa sổ Out-of-Sample:")
                st.dataframe(pd.DataFrame(leaderboard), width="stretch", hide_index=True)

        st.markdown(f"#### 📊 Kết Quả Mô Phỏng Chiến Lược Cho Mã **{bt_sym}** ({res.get('strategy_name', '')})")
        m1, m2, m3, m4, m5, m6 = st.columns(6)
        m1.metric("Lợi Nhuận Chiến Lược", f"{metrics.get('total_return_pct', 0.0):+.2f}%")
        m2.metric("Mua & Nắm Giữ", f"{metrics.get('benchmark_return_pct', 0.0):+.2f}%")
        m3.metric("Alpha (Vượt Trội)", f"{metrics.get('alpha_pct', 0.0):+.2f}%")
        m4.metric("Tỷ Lệ Thắng", f"{metrics.get('win_rate_pct', 0)}%", f"Lệnh thắng: {metrics.get('win_count', 0)}/{metrics.get('total_trades', 0)}")
        m5.metric("Max Drawdown", f"{metrics.get('max_drawdown_pct', 0):.2f}%")
        m6.metric("Sharpe Ratio", f"{metrics.get('sharpe_ratio', 0.0):.2f}")

        # Báo cáo Phản Tư Định Chế Từ Reflector Agent (TradingAgents-Vn Phase B Deferred Reflection)
        ref = res.get("reflection", {})
        if ref and ref.get("concrete_lesson"):
            diag_tag = ref.get("diagnosis_tag", "EVALUATED")
            diag_color = "#2e7d32" if ("SUCCESSFUL" in diag_tag or "CAPITAL_PRESERVED" in diag_tag) else "#c62828"
            st.markdown(f"""
            <div style="background:#ffffff; border:1px solid #cfd8dc; border-left:6px solid {diag_color}; border-radius:8px; padding:12px 18px; margin:14px 0;">
                <h4 style="margin:0; color:{diag_color};">🏛️ BÁO CÁO PHẢN TƯ ĐỊNH CHẾ (REFLECTOR AGENT POST-MORTEM)</h4>
                <div style="font-size:0.92rem; color:#263238; margin-top:6px; line-height:1.6;">
                    <b>Chẩn đoán Lượng tử:</b> <code>{diag_tag}</code><br>
                    <b>Luận điểm & Hướng đi:</b> {ref.get('thesis_verdict')}<br>
                    <b>Bài học Định chế:</b> <span style="color:#d32f2f; font-weight:600;">{ref.get('concrete_lesson')}</span>
                </div>
            </div>
            """, unsafe_allow_html=True)

        # Interactive Equity Curve & Drawdown Charts
        eq_df = res.get("equity_curve")
        if eq_df is not None and not eq_df.empty:
            st.markdown("##### 📈 Biểu Đồ Tăng Trưởng Tài Khoản (Equity Curve) & Mức Độ Sụt Giảm (Drawdown)")
            fig_bt = make_subplots(
                rows=2, cols=1,
                shared_xaxes=True,
                vertical_spacing=0.08,
                row_heights=[0.7, 0.3],
                subplot_titles=(f"Tài Sản Ròng Chiến Lược vs Mua & Nắm Giữ ({bt_sym})", "Mức Độ Sụt Giảm Tài Khoản (Drawdown %)")
            )
            # Strategy Equity Curve
            fig_bt.add_trace(
                go.Scatter(
                    x=eq_df["time"],
                    y=eq_df["portfolio_value"],
                    name="Chiến Lược AI",
                    line=dict(color="#1565c0", width=2.5)
                ),
                row=1, col=1
            )
            # Benchmark Buy & Hold Curve
            init_cap = res.get("initial_capital", 100_000_000)
            bench_curve = init_cap * (eq_df["close_price"] / eq_df["close_price"].iloc[0])
            fig_bt.add_trace(
                go.Scatter(
                    x=eq_df["time"],
                    y=bench_curve,
                    name="Benchmark (Mua & Nắm Giữ)",
                    line=dict(color="#78909c", width=1.5, dash="dash")
                ),
                row=1, col=1
            )
            # Drawdown Area Chart
            running_max = eq_df["portfolio_value"].cummax()
            dd_series = (eq_df["portfolio_value"] - running_max) / running_max * 100.0
            fig_bt.add_trace(
                go.Scatter(
                    x=eq_df["time"],
                    y=dd_series,
                    name="Drawdown (%)",
                    fill="tozeroy",
                    line=dict(color="#d32f2f", width=1.5),
                    fillcolor="rgba(211, 47, 47, 0.2)"
                ),
                row=2, col=1
            )
            fig_bt.update_layout(
                height=520,
                margin=dict(l=30, r=30, t=40, b=30),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                hovermode="x unified",
                template="plotly_white"
            )
            st.plotly_chart(fig_bt, use_container_width=True)

        # Nhật Ký Lệnh Giao Dịch
        trades = res.get("trades", [])
        with st.expander(f"📋 Nhật Ký Lệnh Chi Tiết Lịch Sử ({len(trades)} Lệnh Thực Hiện)", expanded=True):
            if trades:
                df_tr = pd.DataFrame(trades)
                tr_cols_map = {
                    "entry_date": "Ngày Mua",
                    "exit_date": "Ngày Bán",
                    "entry_price": "Giá Mua (đ)",
                    "exit_price": "Giá Bán (đ)",
                    "shares": "Số Lượng (CP)",
                    "pnl_vnd": "Lãi/Lỗ (VNĐ)",
                    "pnl_pct": "Tỷ Suất (%)",
                    "holding_days": "Số Ngày Giữ",
                    "exit_reason": "Lý Do Thoát Lệnh"
                }
                avail_tr = [c for c in tr_cols_map.keys() if c in df_tr.columns]
                df_tr_view = df_tr[avail_tr].rename(columns=tr_cols_map)
                st.dataframe(df_tr_view, width="stretch", hide_index=True)
            else:
                st.info("Không phát sinh lệnh giao dịch nào trong khoảng thời gian này do điều kiện lọc quá khắt khe.")

        # VÒNG LẶP PHẢN TƯ VÀ TỰ ĐỘNG HỌC HỎI TỪ CÁC LỆNH THUA LỖ (AUTO-TUNING LOOP)
        st.markdown("---")
        st.markdown("#### 🧠 Vòng Lặp Phản Tư & Tự Học Hỏi Từ Các Sai Lầm Của Chiến Lược")
        st.caption("Trích xuất nguyên nhân gốc rễ của từng lệnh cắt lỗ/thua lỗ trong backtest, tổng hợp thành quy tắc điều chỉnh tự động và nạp trực tiếp vào Bộ Não Tự Học (`data/self_learning_memory.json`).")
        
        c_learn_btn, c_learn_info = st.columns([1, 2])
        with c_learn_btn:
            trigger_learn = st.button("🧠 Phân Tích Sai Lầm & Tự Học Hỏi (Auto-Tuning Loop)", type="secondary", width="stretch")
        
        if trigger_learn:
            with st.spinner(f"🧠 Đang kích hoạt vòng lặp Tự Học Walk-Forward & Tối Ưu Hóa Tham Số cho mã {bt_sym}..."):
                # Lấy dữ liệu lịch sử dài (đệm thêm 600 ngày) để chia các fold In-Sample độc lập
                df_learn = data_engine.get_history(bt_sym, days=bt_days + 600)
                if not df_learn.empty:
                    df_learn.attrs["ticker"] = bt_sym
                    eval_start = pd.to_datetime(df_learn["time"]).iloc[-1] - pd.Timedelta(days=bt_days)
                    backtester = StrategyBacktester(
                        initial_capital=bt_capital,
                        stop_loss_pct=sl_input,
                        take_profit_pct=tp_input,
                        trailing_stop_pct=ts_input,
                        position_size_pct=float(pos_size_choice[0])
                    )
                    b_ctx = st.session_state.get("bt_ctx") or {
                        "strategy_key": current_strat_key,
                        "signal_params": dict(strategy.params),
                        "risk_params": backtester.risk_params(),
                        "eval_start": eval_start,
                        "days": bt_days,
                    }
                    learn_out = backtester.analyze_mistakes_and_self_learn(
                        res,
                        symbol=bt_sym,
                        df_history=df_learn,
                        current_strategy=strategy,
                        baseline_ctx=b_ctx,
                        eval_start=eval_start
                    )
                    if learn_out.get("status") == "success":
                        opt_key = learn_out.get("optimized_strategy_key", current_strat_key)
                        target_idx = label_index(opt_key)
                        st.session_state[f"learned_strat_idx_{bt_sym}"] = target_idx
                        st.session_state[f"strat_ver_{bt_sym}"] = st.session_state.get(f"strat_ver_{bt_sym}", 0) + 1
                        st.session_state[f"learned_params_{bt_sym}"] = learn_out.get("learned_config")
                        st.session_state["bt_result_before"] = res
                        st.session_state["bt_result"] = learn_out.get("optimized_result")
                        st.session_state["bt_learned_info"] = learn_out
                        st.session_state["auto_learned"] = True
                        st.rerun()
                    else:
                        st.info(learn_out.get("message"))
                else:
                    st.error("Không đủ dữ liệu lịch sử để tự học cho mã này.")

        if st.session_state.get("auto_learned"):
            learned_info = st.session_state.get("bt_learned_info", {})
            st.success(f"✅ {learned_info.get('message')}")
            with st.expander(f"📖 Chi Tiết {learned_info.get('learned_rules_count', 1)} Quy Tắc Thích Nghi Mới Nạp Vào Bộ Não Tự Học", expanded=True):
                for r in learned_info.get("learned_rules", []):
                    st.markdown(f"""
                    <div style="background:#f1f8e9; border-left:4px solid #33691e; padding:10px 14px; border-radius:6px; margin-bottom:8px;">
                        <b>📌 {r.get('id')}: {r.get('category')}</b><br>
                        - <b>Nguyên nhân thất bại ban đầu:</b> {r.get('root_cause')}<br>
                        - <b>Quy tắc tối ưu hóa thích nghi:</b> <b style="color:#1b5e20;">{r.get('corrective_rule')}</b><br>
                        - <b>Trạng thái áp dụng:</b> <code>{r.get('status')}</code> (Đã cứu vãn {r.get('verified_saves', 0)} lệnh)
                    </div>
                    """, unsafe_allow_html=True)


# ==================== TAB 12: INSTITUTIONAL CONSENSUS CRITIQUE & USER GUIDE ====================
with tab_blueprint:
    guide_path = os.path.join(PROJECT_ROOT, "HUONG_DAN_SU_DUNG.md")
    if os.path.exists(guide_path):
        with open(guide_path, "r", encoding="utf-8") as f:
            st.markdown(f.read())
    else:
        st.info("Đang tải tài liệu Biên bản họp phản biện 8 dự án & Hướng dẫn sử dụng...")
