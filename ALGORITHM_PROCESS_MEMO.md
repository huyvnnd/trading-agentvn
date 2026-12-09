# BÁO CÁO QUY TRÌNH THUẬT TOÁN ỨNG DỤNG TRADING AGENT

Ngày lập: 2026-12-07. Phạm vi: toàn bộ package `trading_agent/`.

## 1. Kiến trúc tổng quan
- CLI (`cli.py`): start/stop/restart/status/scan/analyze/verify; chạy Streamlit app (`app.py`) daemon.
- Data layer (`data_engine.py`): DataEngine lấy dữ liệu giá/VNIndex, cache pkl.
- Screener layer: `screener.py` (StockScreener), `vsa_smc_screener.py` (VSASMCScreener three-tier).
- Agent layer: Fundamental, Technical, TechnicalStructure, Macro, Sentiment, Derivatives, OrderFlow, CIO, Risk, Reflector, SelfLearning, AdaptiveOptimizer.
- Quant/Portfolio: `quant_engine.py`, `quant_portfolio_engine.py`, `strategy_engine.py`, `adaptive_optimizer.py`.
- Execution/Risk: `risk_kernel.py`, `risk_agent.py`, `portfolio.py`, `position_doctor.py`.
- UI: `app.py` Streamlit fragments, chart builder, cached loaders.

## 2. Quy trình dữ liệu
1. DataEngine tải lịch sử giá, chỉ số, VNIndex, cache `data/market_cache.pkl`, `screener_master_cache.pkl`, `vsa_smc_cache.pkl`.
2. Tính toán chỉ báo: SMA20/50/200, RSI, MACD, Bollinger, ATR, Volume Profile, POC, VSA/SMC.
3. Cache theo schema version; refresh theo phiên.

## 3. Quy trình sàng lọc (Screener)
- `StockScreener.scan_symbols(criteria)`: lọc theo bottom_fishing/sepa_vcp/avoid_stage4.
- `VSASMCScreener.scan_three_tier_universe()`:
  - Tier 1 (Mua): Stage 2 + SEPA≥5/8 + RS≥65 + Score≥35 + CIO approve.
  - Tier 2 (Watchlist): Stage 1 tích lũy / pullback POC, allocation 0%.
  - Tier 3 (Veto): Stage 4 downtrend, cấm mua.
- Weinstein/Minervini stage detection: Stage 4 nếu Giá < MA50 < MA200.

## 4. Quy trình hội đồng CIO
- `CIOAgent.evaluate_and_decide(symbol)`:
  - Thu thập tín hiệu kỹ thuật/cơ bản/vĩ mô/tâm lý/SMC.
  - DebateEngine tổng hợp ý kiến 9 chuyên gia.
  - Quyết định cuối: APPROVE/WATCH/VETO, conviction score, allocation %, action plan.
  - Ràng buộc: Stage 4 → VETO 0% NAV.

## 5. Quy trình rủi ro & thực thi
- RiskAgent/RiskKernel kiểm tra invariants: T+2.5, price limits, round-lot 100, foreign flow, Stage 4 veto.
- PositionDoctor theo dõi vị thế, cảnh báo cắt lỗ/trung bình giá.
- PortfolioManager quản lý NAV, tỷ trọng, P&L.

## 6. Quy trình chiến lược & backtest
- `strategy_engine.py`: BaseStrategy + nhiều chiến lược (SMA, RSI, MACD, Bollinger, Breakout Volume, VSA/SMC, Minervini VCP, Stage2 Trend Rider, Bottom Fishing, Adaptive SuperTrend, Institutional Smart Money, Dual Momentum, SMC OB/FVG, Liquidity Sweep CHoCH, Whale OrderFlow).
- StrategyBacktester: chạy backtest, metrics.
- `quant_portfolio_engine.py`: chuẩn bị features, regime, signals, portfolio run, screening latest, walk-forward.
- `adaptive_optimizer.py`: profiling cổ phiếu, grid search, folds, lưu config đã học.

## 7. Quy trình tự học & phản tư
- ReflectorAgent ghi bài học vào `data/reflection_memory.json`.
- SelfLearningEngine cập nhật tham số từ outcome.
- AdaptiveOptimizer lưu config per symbol.

## 8. Quy trình dashboard/UI
- `app.py`: Streamlit, cached loaders, fragments (chat orchestrator, autonomous fund, institutional fund).
- ChartBuilder: biểu đồ kỹ thuật tương tác.
- AlertEngine: email/Gmail alerts.

## 9. Quy trình autonomous/institutional fund
- AutonomousHedgeFund: điều phối quỹ tự động.
- InstitutionalFundManager: quản lý quỹ tổ chức, NAV, phân bổ.
- FinhayBridge: kết nối Finhay.

## 10. Quy trình macro/sentiment/derivatives
- MacroAgent: regime vĩ mô.
- SentimentAgent: tâm lý thị trường.
- DerivativesAgent: phái sinh VN30F1M.
- OrderFlowEngine: dòng tiền order flow.

## 11. Quy trình SMC/VSA core
- `smc_core.py`: SmartMoneyConcepts (order blocks, FVG, liquidity, CHoCH/BOS).
- `technical_structure_agent.py`: cấu trúc kỹ thuật.
- `technical_analysis.py`: chỉ báo kỹ thuật.

## 12. Quy trình verification
- `cli.py verify` → `verify_system.py`.
- qa-verify-gate (nếu có) cho lint/typecheck.

## 13. Invariants bất biến
- Capital preservation first.
- Stage 4 veto 0%.
- Bidirectional consistency giữa Screener/CIO/Risk/Chat.
- Vietnam market invariants: T+2.5, price limits, round-lot 100, foreign flow.

## 14. Ghi chú hiệu suất
- Hệ thống có thể cho kết quả âm trong giai đoạn downtrend; tuân thủ Stage 4 veto và cắt lỗ; không bình quân giá xuống.