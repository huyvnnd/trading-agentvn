# PROJECT CONSTITUTION & AGENTS OPERATIONAL PROTOCOL (SPEC-KIT SDD)

Project: **Vietnam Quantitative Multi-Agent Hedge Fund & Algorithmic Trading Platform**
Architecture Framework: **Specification-Driven Development (github/spec-kit)**

---

## 🏛️ SECTION 1: CORE SPEC-DRIVEN DEVELOPMENT (SDD) PRINCIPLES

1. **The Power Inversion**: Code serves specifications; specifications do not serve code. All trading strategies, data models, agent behaviors, and UI dashboards must be backed by living, executable specifications.
2. **Intent-First & No Vibe Coding**: Never write ad-hoc trading logic or speculative algorithms without formal definitions of mathematical formulas, edge cases (e.g. T+2.5, floor/ceiling price limits, zero-liquidity), and acceptance criteria.
3. **Structured 6-Phase Lifecycle**:
   - `Constitution`: Capital preservation first, strict risk limits, zero tolerance for contradictions.
   - `Specify`: User stories prioritized by P1 (Core MVP), P2 (Enhancements), P3 (Advanced).
   - `Clarify`: Active clarification of ambiguities, risk thresholds, and market regimes.
   - `Plan`: Architectural blueprint with data models, calculation engines, and visual contracts.
   - `Tasks`: Atomic task breakdown (`T001...`) with parallelization markers `[P]`.
   - `Implement & Verify`: Deterministic verification with test scripts before reporting completion.

---

## 🛡️ SECTION 2: INSTITUTIONAL TRADING INVARIANTS & CONSTITUTIONAL RULES

1. **Capital Preservation Non-Negotiable**:
   - Stage 4 Downtrend stocks (Stan Weinstein & Mark Minervini) are strictly VETOED (0% allocation).
   - Under no circumstances can a Stage 1 (Accumulation / Base) or Stage 4 stock be recommended under "Top Cổ Phiếu Chuẩn Điểm Mua Stage 2".
2. **Three-Tier Institutional Separation**:
   - 🟢 **Tier 1 (Approved Stage 2 Buys)**: Stage 2 + SEPA ≥ 5/8 + RS ≥ 65 + Score ≥ 35 + CIO Approval.
   - 🟡 **Tier 2 (Watchlist)**: Stage 1 accumulation or pullback at POC support (e.g., NKG, TPB, VJC). Allocation 0% NAV.
   - ⛔ **Tier 3 (Avoid / Veto)**: Stage 4 Downtrend & High Risk.
3. **Bidirectional Consistency**:
   - The Screener, the CIO Agent, the Risk Agent, and the AI Chat must maintain 100% mutual consensus. No contradictory verdicts are permitted.
4. **Vietnam Market Invariants**:
   - Account for settlement cycle $T+2.5$, price limits ($\pm 7\%$ HOSE, $\pm 10\%$ HNX, $\pm 15\%$ UPCOM), round-lot 100 shares, and foreign investor cashflow.
5. **Self-Learning Reflection Loop**:
   - All recommendation outcomes and user corrections must be recorded in `data/reflection_memory.json` and `data/self_learning_memory.json` to continuously refine parameters.

---

## 🚀 SECTION 3: MANDATORY LITELLM PRIORITY & UNCONDITIONAL AUTO-CASCADE PROTOCOL

### 🔴 QUY TẮC MẶC ĐỊNH BẮT BUỘC 100% (ZERO-TOUCH UNCONDITIONAL DEFAULT):
1. **Mặc định tự động vĩnh viễn — Người dùng KHÔNG CẦN NHẬP LỆNH XÁC NHẬN**:
   - Trong **MỌI PHIÊN CHAT MỚI HOẶC CŨ CỦA DỰ ÁN TRADING**:
   👉 **Người dùng KHÔNG CẦN GÕ "Ưu tiên LiteLLM" hay bất kỳ câu lệnh kích hoạt nào**.
   👉 **Hệ thống MẶC ĐỊNH 100% NGAY TỪ LƯỢT CHAT ĐẦU TIÊN VÀ XUYÊN SUỐT TOÀN BỘ PHIÊN**: Đối với mọi tác vụ phân tích cổ phiếu, chạy backtest, viết mã, sửa file, giải thuật:
      Agent **BẮT BUỘC PHẢI GỌI CÔNG CỤ MCP**:
      - `ServerName`: `"litellm-gateway"`
      - `ToolName`: `"query_extended_model"`
      - `model`: `"claude"` (ưu tiên cao nhất, tự động cascade)
      - `prompt`: Yêu cầu kỹ thuật, phân tích cổ phiếu, backtest hoặc đoạn code cần xử lý.
   👉 **TUYỆT ĐỐI CẤM TỰ Ý DÙNG GEMINI MẶC ĐỊNH ĐỂ SUY LUẬN HOẶC SINH MÃ**.

2. **Thứ tự chuyển tiếp đa tầng bắt buộc (Strict Cascade Order)**:
   - 👉 **Ưu tiên số 1**: `claude` (Claude Sonnet 5.5 / 3.5).
   - 👉 Nếu Claude hết hạn ngạch hoặc cạn số dư (HTTP 402/429): Tự động chuyển tiếp sang `deepseek` (DeepSeek-V4.1 / DeepSeek-R1).
   - 👉 Nếu DeepSeek hết hạn ngạch: Tự động chuyển tiếp sang `gpt-4o` -> `gpt-4o-mini` -> `llama` -> các free models của OpenRouter / GitHub Models.
   - 👉 **CHỈ KHI VÀ CHỈ KHI TẤT CẢ CÁC MÔ HÌNH CỦA LITELLM ĐỀU BỊ HẾT HẠN HOẶC CỔNG LITELLM GATEWAY BỊ SẬP HOÀN TOÀN (OFFLINE)**: Agent mới được phép chuyển về mô hình mặc định của Antigravity và phải thông báo rõ sự cố cho người dùng.

3. **Quy trình triển khai tác vụ (Workflow Execution)**:
   - Khi có bất kỳ yêu cầu lập trình/phân tích nào:
     - **Bước 1**: Gọi MCP `litellm-gateway -> query_extended_model` (model `"claude"` hoặc fallback) để LiteLLM suy luận và sinh code hoàn chỉnh.
     - **Bước 2**: Nhận kết quả từ LiteLLM và dùng các công cụ `edit_file`, `write_file`, `run_command` để áp dụng code vào project.
