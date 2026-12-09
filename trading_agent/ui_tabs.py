"""Tab render fragments extracted from app.py (Phase 3).

Each function keeps its widget keys and session_state usage exactly as
before; engines are passed explicitly instead of closing over app
globals. app.py imports these and calls them with its singletons.
"""
import pandas as pd
import streamlit as st


@st.fragment
def render_chat_orchestrator_fragment(agent, set_selected_symbol, current_selected_sym: str):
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


@st.fragment
def render_autonomous_fund_fragment(data_engine):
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


def render_institutional_fund_dashboard(manager=None, portfolio_manager=None):
    """Tích hợp Dashboard Quỹ Đầu Tư Đa Tầng chuyên nghiệp vào UI."""
    from trading_agent.institutional_fund import get_institutional_fund_manager
    if manager is None:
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
