"""Plain (non-Streamlit) data-loader bodies extracted from app.py (Phase 3).

app.py keeps the @st.cache_data wrappers so cache keys/TTLs are unchanged;
these functions receive engines explicitly and are unit-testable headless.
"""
from __future__ import annotations


def load_cio_decision(cio_agent, symbol: str) -> dict:
    return cio_agent.evaluate_and_decide(symbol)


def load_finhay_portfolio(finhay_bridge) -> dict:
    return finhay_bridge.get_portfolio_summary()


def load_finhay_holdings(finhay_bridge) -> list:
    return finhay_bridge.get_stock_holdings()


def load_finhay_rights(finhay_bridge) -> list:
    return finhay_bridge.get_corporate_rights()


def load_macro_regime(macro_agent) -> dict:
    return macro_agent.analyze_market_regime()


def load_market_overview(data_engine) -> dict:
    return data_engine.get_market_overview()


def load_latest_quote(data_engine, symbol: str) -> dict:
    return data_engine.get_latest_quote(symbol)


def load_derivatives_overview(derivatives_agent) -> dict:
    return derivatives_agent.get_derivatives_overview()


def load_derivatives_15m_history(data_engine):
    return data_engine.get_history("VN30F1M", days=20, interval="15m")


def load_vsa_universe_scan(vsa_screener) -> tuple:
    return vsa_screener.scan_three_tier_universe()


def load_high_risk_bottom_scan(vsa_screener):
    return vsa_screener.scan_high_risk_bottom_fishing_universe()


def load_speculative_momentum_scan(vsa_screener):
    return vsa_screener.scan_speculative_momentum_universe()


def load_screener_scan(screener, criteria: str, vsa_scan: tuple = None,
                       high_risk_df=None, speculative_df=None):
    """Route a screener criteria name to the same source app.py used before."""
    if criteria in ("vsa_smc", "vsa_watchlist", "avoid_stage4"):
        if vsa_scan is None:
            raise ValueError(f"vsa_scan is required for criteria={criteria}")
        df_b, df_w, df_a = vsa_scan
        return {"vsa_smc": df_b, "vsa_watchlist": df_w, "avoid_stage4": df_a}[criteria]
    if criteria == "high_risk_bottom_fishing":
        if high_risk_df is None:
            raise ValueError("high_risk_df is required for criteria=high_risk_bottom_fishing")
        return high_risk_df
    if criteria == "speculative_momentum":
        if speculative_df is None:
            raise ValueError("speculative_df is required for criteria=speculative_momentum")
        return speculative_df
    return screener.scan_symbols(criteria=criteria)


def load_reflection_log(cio_agent, data_engine) -> list:
    return cio_agent.get_reflection_log(data_engine=data_engine)
