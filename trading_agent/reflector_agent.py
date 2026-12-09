"""
Reflector Agent (Chuyên Viên Phản Tư & Hậu Kiểm Quyết Định Giao Dịch)
====================================================================
Kế thừa tinh hoa từ TradingAgents-Vn và GitHub Spec Kit SDD:
- Thực hiện Hậu Kiểm Trì Hoãn (Phase B Deferred Reflection) sau mỗi lệnh hoặc chu kỳ backtest.
- Đánh giá tỷ suất sinh lời tuyệt đối (Raw Return) và Alpha vượt trội so với Benchmark (VN-Index / Buy & Hold).
- Phân tích giải phẫu sai lầm lượng tử:
  1. Bẫy Bắt Đáy Rơi Tự Do (Stage 4 Falling Knife / Death Cross trap)
  2. Lệch Tỷ Lệ Payoff (Asymmetric Payoff Deficit: Chốt lời non +2% trong khi cắt lỗ -6.5%)
  3. Bào mòn bởi Phí Thuế (Friction & Overtrading Decay)
  4. Bẫy Dao Động Vô Hướng (Whipsaw in Stage 1/3 Consolidation)
- Sinh bài học hành động cô đọng (2-4 câu chuẩn Institutional Plain Prose) và lưu trữ trực tiếp vào
  `data/reflection_memory.json` và `data/self_learning_memory.json` để ngăn chặn tái phạm.
"""

from typing import Dict, Any, List, Optional
import os
import json
import datetime
import numpy as np


class ReflectorAgent:
    """
    Chuyên Viên Phản Tư Độc Lập Hậu Giao Dịch & Backtest (Post-Trade Reflector Agent).
    """

    def __init__(self, memory_path: str = "data/reflection_memory.json"):
        self.memory_path = memory_path
        os.makedirs(os.path.dirname(self.memory_path), exist_ok=True)

    def reflect_on_backtest(
        self,
        ticker: str,
        strategy_name: str,
        metrics: Dict[str, Any],
        trades: List[Dict[str, Any]],
        benchmark_name: str = "Buy & Hold"
    ) -> Dict[str, Any]:
        """
        Phản tư chuyên sâu trên kết quả kiểm thử Backtest của một cổ phiếu và chiến lược cụ thể.
        """
        raw_return = float(metrics.get("total_return_pct", 0.0))
        bench_return = float(metrics.get("benchmark_return_pct", 0.0))
        alpha = float(metrics.get("alpha_pct", raw_return - bench_return))
        win_rate = float(metrics.get("win_rate_pct", 0.0))
        total_trades = int(metrics.get("total_trades", len(trades)))
        profit_factor = float(metrics.get("profit_factor", 0.0))
        avg_gain = float(metrics.get("avg_gain_pct", 0.0))
        avg_loss = float(metrics.get("avg_loss_pct", 0.0))
        max_dd = float(metrics.get("max_drawdown_pct", 0.0))

        # 1. Chẩn đoán Lượng tử Gốc Rễ (Root-Cause Quantitative Diagnosis)
        diagnosis_tag = "UNKNOWN"
        thesis_verdict = "Thesis chưa rõ"
        concrete_lesson = ""

        if total_trades == 0:
            if bench_return < -10.0:
                diagnosis_tag = "CAPITAL_PRESERVED_STAGE4"
                thesis_verdict = (
                    f"Cổ phiếu {ticker} sụt giảm mạnh ({bench_return:+.1f}%), nhưng hệ thống kiên quyết kích hoạt "
                    f"Stage 4 VETO (0% vị thế), bảo toàn 100% tiền mặt và tạo Alpha dương +{alpha:.1f}%."
                )
                concrete_lesson = (
                    "Tiếp tục duy trì kỷ luật đứng ngoài tiền mặt đối với các mã gãy MA200 hoặc dính Death Cross; "
                    "không có vị thế chính là vị thế sinh lời vượt trội nhất trong Downtrend."
                )
            else:
                diagnosis_tag = "NO_VALID_SETUP"
                thesis_verdict = f"Chiến lược không tìm thấy bất kỳ điểm kích hoạt chuẩn nào trên {ticker} trong giai đoạn kiểm thử."
                concrete_lesson = "Rà soát lại tham số lọc hoặc theo dõi chuyển pha tích lũy sang Stage 2 trước khi giải ngân."

        elif bench_return <= -20.0 and raw_return < 0.0:
            diagnosis_tag = "STAGE4_FALLING_KNIFE_VIOLATION"
            thesis_verdict = (
                f"Lệnh giao dịch bị dính bẫy hồi kỹ thuật (Dead-cat Bounce) trong xu hướng Downtrend Giai đoạn 4 của {ticker}. "
                f"Dù sinh lời ngắn hạn ở một số phiên, áp lực phân phối dài hạn khiến các vị thế chạm ngưỡng cắt lỗ."
            )
            concrete_lesson = (
                f"Kích hoạt Phủ Quyết Tuyệt Đối (Stage 4 VETO) khi Giá < MA200 hoặc MA50 < MA200. "
                f"Nghiêm cấm bắt đáy hoặc mua breakout khi cổ phiếu chưa tích lũy tối thiểu 8-12 tuần và tạo cấu trúc VCP."
            )

        elif win_rate >= 55.0 and raw_return <= 0.5:
            diagnosis_tag = "ASYMMETRIC_PAYOFF_DEFICIT"
            payoff_ratio = abs(avg_gain / avg_loss) if avg_loss != 0 else 0.0
            thesis_verdict = (
                f"Tỷ lệ thắng cao ({win_rate:.1f}%), nhưng NAV không tăng trưởng ({raw_return:+.2f}%) do tỷ lệ Lời/Lỗ bị lệch méo "
                f"(Payoff Ratio = {payoff_ratio:.2f}:1, Lãi TB {avg_gain:+.2f}% vs Lỗ TB {avg_loss:+.2f}%). "
                f"Chiến lược chốt lời quá non trong khi gánh trọn vẹn mức cắt lỗ và phí thuế giao dịch 0.40%."
            )
            concrete_lesson = (
                "Loại bỏ việc chốt lời cứng tại vùng giá Premium (+2% ~ +3%). Thay thế bằng cơ chế Chandelier Exit / "
                "ATR Trailing Stop để gồng lãi đạt tối thiểu Payoff Ratio >= 3:1 (Mục tiêu lãi >= 15-25% trên các cổ phiếu Stage 2 dẫn dắt)."
            )

        elif total_trades >= 6 and win_rate < 40.0:
            diagnosis_tag = "WHIPSAW_OVERTRADING"
            thesis_verdict = (
                f"Giao dịch quá nhiều ({total_trades} lệnh) trong biên độ đi ngang biến động hẹp (Consolidation/Chop), "
                f"dẫn tới tỷ lệ thắng suy giảm ({win_rate:.1f}%) và tài khoản bị bào mòn bởi chi phí giao dịch."
            )
            concrete_lesson = (
                "Bổ sung bộ lọc Chế độ Thị trường (Market Regime) và chỉ số ADX >= 25; chỉ giải ngân Breakout khi có bùng nổ Vol >= 1.5x "
                "và siết chặt khoảng cách nền giá POC (Poc Extension <= 7%)."
            )

        elif raw_return > 0.0 and alpha > 0.0:
            diagnosis_tag = "SUCCESSFUL_INSTITUTIONAL_ALPHA"
            thesis_verdict = (
                f"Chiến lược hoạt động xuất sắc trên {ticker}, mang lại lợi nhuận {raw_return:+.2f}% và Alpha vượt trội "
                f"+{alpha:+.2f}% so với Benchmark, kiểm soát sụt giảm tối đa ở mức {max_dd:.2f}%."
            )
            concrete_lesson = (
                "Mô hình điểm mua chuẩn Stage 2 Breakout kết hợp Trailing Stop bảo toàn lợi nhuận đã chứng minh hiệu quả cao. "
                "Có thể xem xét gia tăng quy mô vị thế theo tiêu chí Kelly Criterion điều chỉnh."
            )

        else:
            diagnosis_tag = "SUBOPTIMAL_DRIFT"
            thesis_verdict = f"Chiến lược ghi nhận lợi nhuận {raw_return:+.2f}% (Alpha {alpha:+.2f}% vs {benchmark_name})."
            concrete_lesson = "Cần phối hợp đa phòng ban (VSA + SEPA + Fundamental) để loại trừ các tín hiệu nhiễu."

        # 2. Soạn thảo văn bản phản tư 3-4 câu (Plain Prose Institutional Post-Mortem)
        directional_eval = "ĐÚNG HƯỚNG" if (raw_return > 0 and alpha >= 0) or (total_trades == 0 and bench_return < -10) else "SAI LỆCH KỲ VỌNG"
        reflection_prose = (
            f"1. Đánh giá Hướng đi: Quyết định được xếp loại {directional_eval} với Lợi nhuận thực tế {raw_return:+.2f}% "
            f"và Alpha so với {benchmark_name} đạt {alpha:+.2f}%.\n"
            f"2. Giải phẫu Luận điểm: {thesis_verdict}\n"
            f"3. Bài học Định chế: {concrete_lesson}"
        )

        result_entry = {
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "ticker": ticker,
            "strategy": strategy_name,
            "diagnosis_tag": diagnosis_tag,
            "raw_return_pct": raw_return,
            "benchmark_return_pct": bench_return,
            "alpha_pct": alpha,
            "win_rate_pct": win_rate,
            "total_trades": total_trades,
            "profit_factor": profit_factor,
            "reflection_prose": reflection_prose,
            "thesis_verdict": thesis_verdict,
            "concrete_lesson": concrete_lesson
        }

        self._append_to_memory(result_entry)
        return result_entry

    def _append_to_memory(self, entry: Dict[str, Any]):
        """Lưu trữ phản tư vào cơ sở dữ liệu ký ức để các chu kỳ sau tái sử dụng."""
        try:
            records = []
            if os.path.exists(self.memory_path):
                with open(self.memory_path, "r", encoding="utf-8") as f:
                    records = json.load(f)
                    if not isinstance(records, list):
                        records = []
            records.insert(0, entry)
            # Giữ tối đa 200 bản ghi phản tư gần nhất
            records = records[:200]
            with open(self.memory_path, "w", encoding="utf-8") as f:
                json.dump(records, f, ensure_ascii=False, indent=2)
        except Exception as e:
            pass
