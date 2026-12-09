"""
Deterministic Pre-Trade Risk Kernel (Pure Python Invariant Engine).
Bảo vệ 7 Bất Biến Rủi Ro Bắt Buộc (7 Mandatory Institutional Invariants)
trước khi bất kỳ lệnh nào được ký vé và gửi sang Cổng Thực Thi (Execution Gateway).

Nguyên tắc vàng:
1. AI chỉ được đề xuất TradeIntent (Ý định giao dịch).
2. Risk Kernel bằng Python thuần túy (không qua LLM) có quyền phủ quyết tối cao (Absolute Veto).
3. Chỉ khi 100% các bất biến đạt chuẩn (PASS), vé thực thi có chữ ký (SignedExecutionTicket) mới được phát hành.
"""

import os
import time
import hashlib
from datetime import datetime
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any


@dataclass
class TradeIntent:
    symbol: str
    side: str  # "BUY" or "SELL"
    quantity: int
    price: float
    order_type: str = "LO"  # "LO", "MP", "ATO", "ATC"
    strategy_id: str = "STAGE2_SEPA"
    market_stage: int = 2  # Stan Weinstein Stage: 1=Base, 2=Uptrend, 3=Top, 4=Downtrend
    rs_rating: int = 70
    sepa_score: int = 6
    reason: str = ""
    stop_loss_price: Optional[float] = None
    target_price: Optional[float] = None
    urgency: str = "NORMAL"


@dataclass
class InvariantResult:
    invariant_id: str
    name: str
    passed: bool
    details: str
    severity: str = "CRITICAL"  # "CRITICAL", "WARNING"


@dataclass
class ExecutionTicket:
    ticket_id: str
    intent: TradeIntent
    approved: bool
    status: str  # "APPROVED", "REJECTED"
    invariants_checked: List[InvariantResult] = field(default_factory=list)
    rejection_reasons: List[str] = field(default_factory=list)
    approved_quantity: int = 0
    estimated_cost: float = 0.0
    estimated_fee: float = 0.0
    signature: str = ""
    created_at: str = ""
    expires_at: str = ""  # TTL 60 seconds
    audit_hash: str = ""


class RiskKernel:
    def __init__(self, commission_rate: float = 0.0015, tax_sell_rate: float = 0.001, max_stock_weight_pct: float = 15.0):
        self.commission_rate = commission_rate
        self.tax_sell_rate = tax_sell_rate
        self.max_stock_weight_pct = max_stock_weight_pct  # Max 15% NAV per stock
        self.recent_orders: List[Dict[str, Any]] = []  # For Duplicate Guard (5 min sliding window)
        self.secret_seed = os.getenv("RISK_KERNEL_SECRET") or "institutional-risk-kernel-2026-sdd-dev-only"

    def audit_trade_intent(
        self,
        intent: TradeIntent,
        portfolio_state: Dict[str, Any],
        market_state: Dict[str, Any]
    ) -> ExecutionTicket:
        """Thẩm định toàn diện TradeIntent qua 7 Bất biến cứng và phát hành vé thực thi."""
        now = datetime.now()
        timestamp_str = now.strftime("%Y-%m-%d %H:%M:%S")
        ticket_id = f"TICK-{int(now.timestamp())}-{intent.symbol}-{intent.side}"

        invariants: List[InvariantResult] = []
        rejection_reasons: List[str] = []

        symbol = intent.symbol.strip().upper()
        side = intent.side.strip().upper()
        qty = intent.quantity
        price = intent.price
        order_type = intent.order_type.strip().upper()

        nav_total = float(portfolio_state.get("total_asset", 1_000_000_000.0))
        pp0 = float(portfolio_state.get("buying_power_pp0", portfolio_state.get("cash_balance", 0.0)))
        holdings = portfolio_state.get("holdings", [])

        # Format holdings into dictionary lookup
        holdings_dict = {}
        for h in holdings:
            s = h.get("symbol", "").upper()
            holdings_dict[s] = h

        # -------------------------------------------------------------
        # BẤT BIẾN 1: BẢO TOÀN VỐN (CAPITAL PRESERVATION)
        # -------------------------------------------------------------
        # Không mua cổ phiếu Stage 4 Downtrend hoặc SEPA < 5/8 (nếu là lệnh MUA)
        inv1_passed = True
        inv1_msg = "Thỏa mãn tiêu chuẩn bảo toàn vốn tổ chức."
        if side == "BUY":
            if intent.market_stage == 4:
                inv1_passed = False
                inv1_msg = f"VI PHẠM BẤT BIẾN VỐN: Cấm mua cổ phiếu {symbol} đang trong Downtrend Giai đoạn 4!"
            elif intent.market_stage != 2:
                inv1_passed = False
                inv1_msg = f"VI PHẠM BẤT BIẾN VỐN: Chỉ mua mã Stage 2 (hiện Stage {intent.market_stage}); Stage 1/3/4 thuộc Watchlist/Veto, không giải ngân qua cổng này."
            elif intent.sepa_score < 5:
                inv1_passed = False
                inv1_msg = f"VI PHẠM BẤT BIẾN VỐN: Điểm SEPA ({intent.sepa_score}/8) dưới chuẩn tối thiểu 5/8 dù Stage = 2."
            else:
                # Kiểm tra tỷ trọng danh mục sau khi mua
                current_val = holdings_dict.get(symbol, {}).get("market_value", 0.0)
                new_val = current_val + (qty * price)
                new_weight = (new_val / nav_total) * 100.0 if nav_total > 0 else 100.0
                if new_weight > self.max_stock_weight_pct:
                    inv1_passed = False
                    inv1_msg = f"VI PHẠM TỶ TRỌNG: Tỷ trọng {symbol} sau mua ({new_weight:.1f}%) vượt ngưỡng tối đa {self.max_stock_weight_pct}% NAV!"

        invariants.append(InvariantResult("I1_CAPITAL_PRESERVATION", "Bảo Toàn Vốn & Tỷ Trọng Danh Mục", inv1_passed, inv1_msg))
        if not inv1_passed:
            rejection_reasons.append(inv1_msg)

        # -------------------------------------------------------------
        # BẤT BIẾN 2: CHU KỲ THANH TOÁN T+2.5 & CỔ PHIẾU KHẢ DỤNG
        # -------------------------------------------------------------
        # Lệnh BÁN chỉ được thực hiện trên số cổ phiếu đã về và khả dụng (trade_quantity)
        inv2_passed = True
        inv2_msg = "Kiểm tra chu kỳ thanh toán T+2.5 hợp lệ."
        if side == "SELL":
            holding_info = holdings_dict.get(symbol, {})
            trade_qty = int(holding_info.get("trade_quantity", holding_info.get("quantity", 0)))
            total_qty = int(holding_info.get("total_quantity", holding_info.get("quantity", 0)))
            if qty > trade_qty:
                inv2_passed = False
                inv2_msg = (
                    f"VI PHẠM BẤT BIẾN T+2.5: Đặt bán {qty:,} CP nhưng chỉ có {trade_qty:,} CP khả dụng "
                    f"(Tổng nắm giữ: {total_qty:,} CP, phần còn lại đang chờ về T+1/T+2). Cấm bán khống!"
                )
            elif trade_qty <= 0:
                inv2_passed = False
                inv2_msg = f"VI PHẠM BẤT BIẾN T+2.5: Không sở hữu cổ phiếu {symbol} khả dụng để bán."

        invariants.append(InvariantResult("I2_SETTLEMENT_T25", "Chu Kỳ Thanh Toán T+2.5 & Khả Dụng", inv2_passed, inv2_msg))
        if not inv2_passed:
            rejection_reasons.append(inv2_msg)

        # -------------------------------------------------------------
        # BẤT BIẾN 3: BIÊN ĐỘ GIÁ & BƯỚC GIÁ (PRICE COLLAR & LOT SIZE)
        # -------------------------------------------------------------
        inv3_passed = True
        inv3_msg = "Giá đặt và khối lượng nằm trong biên độ quy định sàn."
        # Khối lượng phải là bội số của 100
        if qty <= 0 or qty % 100 != 0:
            inv3_passed = False
            inv3_msg = f"VI PHẠM QUY CHUẨN LÔ: Khối lượng ({qty:,}) phải là bội số của 100 CP (Lô chẵn sàn VN)."
        else:
            # Kiểm tra trần sàn
            ref_price = float(market_state.get("ref_price", price))
            exchange = market_state.get("exchange", "HOSE").upper()
            band_pct = 0.07 if exchange == "HOSE" else (0.10 if exchange == "HNX" else 0.15)
            floor_price = round(ref_price * (1.0 - band_pct), 0)
            ceil_price = round(ref_price * (1.0 + band_pct), 0)

            if price < floor_price or price > ceil_price:
                inv3_passed = False
                inv3_msg = (
                    f"VI PHẠM BIÊN ĐỘ GIÁ: Giá đặt {price:,.0f} đ nằm ngoài biên độ [{floor_price:,.0f} đ - {ceil_price:,.0f} đ] "
                    f"của sàn {exchange} (Biên độ ±{int(band_pct*100)}%)."
                )

        invariants.append(InvariantResult("I3_PRICE_COLLAR", "Biên Độ Trần/Sàn & Quy Chuẩn Lô 100", inv3_passed, inv3_msg))
        if not inv3_passed:
            rejection_reasons.append(inv3_msg)

        # -------------------------------------------------------------
        # BẤT BIẾN 4: SỨC MUA THỰC TẾ PP0 (REAL BUYING POWER)
        # -------------------------------------------------------------
        inv4_passed = True
        inv4_msg = "Sức mua pp0 đảm bảo đủ khả năng chi trả (gồm cả phí giao dịch)."
        est_cost = 0.0
        est_fee = 0.0

        if side == "BUY":
            gross = qty * price
            est_fee = gross * self.commission_rate
            est_cost = gross + est_fee
            if est_cost > pp0:
                inv4_passed = False
                inv4_msg = (
                    f"VI PHẠM SỨC MUA PP0: Tổng chi phí giải ngân {est_cost:,.0f} đ (gồm phí) "
                    f"vượt quá sức mua thực tế {pp0:,.0f} đ!"
                )
        else:
            gross = qty * price
            est_fee = gross * (self.commission_rate + self.tax_sell_rate)
            est_cost = gross - est_fee

        invariants.append(InvariantResult("I4_BUYING_POWER_PP0", "Sức Mua Khả Dụng pp0 & Ký Quỹ", inv4_passed, inv4_msg))
        if not inv4_passed:
            rejection_reasons.append(inv4_msg)

        # -------------------------------------------------------------
        # BẤT BIẾN 5: CHỐNG TRÙNG LỆNH (DUPLICATE ORDER GUARD - IDEMPOTENCY)
        # -------------------------------------------------------------
        inv5_passed = True
        inv5_msg = "Không phát hiện lệnh trùng lặp trong cửa sổ an toàn 5 phút."
        current_time = time.time()

        # Dọn dẹp cache lệnh cũ quá 5 phút (300s)
        self.recent_orders = [o for o in self.recent_orders if (current_time - o["timestamp"]) < 300]

        # Kiểm tra trùng cả 4 tiêu chí: Mã + Chiều + Khối lượng + Giá
        for prev in self.recent_orders:
            if (
                prev["symbol"] == symbol
                and prev["side"] == side
                and prev["quantity"] == qty
                and abs(prev["price"] - price) < 1.0
            ):
                inv5_passed = False
                inv5_msg = (
                    f"CẢNH BÁO TRÙNG LỆNH: Phát hiện lệnh tương tự ({side} {qty:,} {symbol} @ {price:,.0f}) "
                    f"đã gửi lúc {prev['time_str']} ({int(current_time - prev['timestamp'])}s trước). "
                    f"Chặn đặt đúp tự động!"
                )
                break

        invariants.append(InvariantResult("I5_DUPLICATE_GUARD", "Chống Trùng Lệnh (Idempotency Guard)", inv5_passed, inv5_msg))
        if not inv5_passed:
            rejection_reasons.append(inv5_msg)

        # -------------------------------------------------------------
        # BẤT BIẾN 6: PHIÊN GIAO DỊCH HỢP LỆ (MARKET SESSION COMPATIBILITY)
        # -------------------------------------------------------------
        session_info = market_state.get("session_info", {}) or {}
        # Legacy callers may omit is_open but provide available_order_types; only an
        # explicit is_open=False (or a wholly missing session) is fail-closed.
        is_open = session_info.get("is_open", True)
        avail_types = session_info.get("available_order_types") or []

        inv6_passed = True
        inv6_msg = f"Loại lệnh {order_type} hợp lệ trong phiên hiện tại."
        if not session_info:
            inv6_passed = False
            inv6_msg = "VI PHẠM PHIÊN GIAO DỊCH: Thiếu session_info (fail-closed); không ký vé khi chưa xác minh được phiên/order-type tại sàn."
        elif not is_open:
            inv6_passed = False
            inv6_msg = f"VI PHẠM PHIÊN GIAO DỊCH: Thị trường đang đóng cửa (is_open=False); loại lệnh {order_type} bị chặn."
        elif order_type not in avail_types:
            inv6_passed = False
            inv6_msg = (
                f"VI PHẠM PHIÊN GIAO DỊCH: Lệnh {order_type} không được hỗ trợ trong phiên {session_info.get('session', 'N/A')}. "
                f"Các lệnh được phép: {', '.join(avail_types)}."
            )

        invariants.append(InvariantResult("I6_MARKET_SESSION", "Tương Thích Phiên Thị Trường", inv6_passed, inv6_msg))
        if not inv6_passed:
            rejection_reasons.append(inv6_msg)

        # -------------------------------------------------------------
        # BẤT BIẾN 7: SỰ KIỆN QUYỀN & CỔ TỨC (CORPORATE ACTION INVARIANT)
        # -------------------------------------------------------------
        corp_rights = market_state.get("corporate_rights", [])
        inv7_passed = True
        inv7_msg = "Không có sự kiện chốt quyền bất lợi trong chu kỳ T+2.5."

        for right in corp_rights:
            if right.get("symbol", "").upper() == symbol:
                ex_date = right.get("ex_date", "")
                right_type = right.get("right_type", "Sự kiện quyền")
                # Warning
                inv7_msg = f"LƯU Ý QUYỀN CỔ PHIẾU: Mã {symbol} có {right_type} (GDKHQ ngày {ex_date}). Vốn có thể bị điều chỉnh thị giá."

        invariants.append(InvariantResult("I7_CORPORATE_ACTION", "Kiểm Tra Sự Kiện Quyền & Cổ Tức", inv7_passed, inv7_msg, "WARNING"))

        # -------------------------------------------------------------
        # TỔNG HỢP KẾT QUẢ & KÝ VÉ THỰC THI (SIGN EXECUTION TICKET)
        # -------------------------------------------------------------
        is_approved = len(rejection_reasons) == 0

        # Create crypto audit signature if approved
        signature = ""
        audit_hash = ""
        expires_at = ""

        if is_approved:
            # Ghi nhận vào sổ lệnh gần đây để bảo vệ chống trùng lệnh
            self.recent_orders.append({
                "symbol": symbol,
                "side": side,
                "quantity": qty,
                "price": price,
                "timestamp": current_time,
                "time_str": timestamp_str
            })

            # TTL 60 seconds
            expires_at = datetime.fromtimestamp(current_time + 60).strftime("%Y-%m-%d %H:%M:%S")
            raw_sign_payload = f"{ticket_id}:{symbol}:{side}:{qty}:{price}:{self.secret_seed}:{timestamp_str}"
            signature = hashlib.sha256(raw_sign_payload.encode("utf-8")).hexdigest()
            audit_hash = hashlib.sha256(f"{signature}:{timestamp_str}".encode("utf-8")).hexdigest()[:16]

        ticket = ExecutionTicket(
            ticket_id=ticket_id,
            intent=intent,
            approved=is_approved,
            status="APPROVED" if is_approved else "REJECTED",
            invariants_checked=invariants,
            rejection_reasons=rejection_reasons,
            approved_quantity=qty if is_approved else 0,
            estimated_cost=est_cost,
            estimated_fee=est_fee,
            signature=signature,
            created_at=timestamp_str,
            expires_at=expires_at,
            audit_hash=audit_hash
        )

        return ticket
