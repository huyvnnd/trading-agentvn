# Extended Models & Autonomous SOTA Auto-Sync Protocol

## 1. Bối cảnh & Mục đích
Người dùng đã thiết lập cổng **LiteLLM Gateway** nội bộ (`http://127.0.0.1:4000/v1`) kết hợp hệ thống **Đồng bộ SOTA Tự Động (Auto-Sync SOTA Engine)** và MCP Server `litellm-gateway`.
Hệ thống **TỰ ĐỘNG CẬP NHẬT PHIÊN BẢN MỚI NHẤT** khi nhà cung cấp phát hành:
- **Claude:** Luôn trỏ về bản mới nhất (`claude` -> Claude Sonnet 5.5, Claude Opus 5.5, Claude Haiku 5.5).
- **DeepSeek:** Luôn trỏ về bản mới nhất (`deepseek` -> DeepSeek V4.1 Flash, DeepSeek R1).
- **OpenAI:** Luôn trỏ về bản mới nhất (`gpt` -> GPT-4.1, GPT-4o, o3-mini).
- **Gemini & Llama:** Luôn trỏ về bản mới nhất (Gemini 2.5, Llama 4 Scout/Maverick).

## 2. Điều kiện Kích Hoạt Chuyển Tiếp Tự Động
Khi một trong các điều kiện sau xảy ra:
1. **Người dùng nhắc đến hoặc yêu cầu dùng Claude, GPT, DeepSeek:** (ví dụ: *"dùng Claude để code..."*, *"hỏi Claude..."*, *"dùng DeepSeek suy luận..."*).
2. **Hạn ngạch gói mặc định của Antigravity (Google AI Pro) bị giới hạn:** Đặc biệt khi hạn mức 5 giờ của Claude hoặc GPT về 0% (như trong cài đặt tài khoản), hoặc khi người dùng yêu cầu chuyển tiếp sang mô hình khác.
3. **Người dùng yêu cầu kiểm tra đối chiếu chéo (Cross-validation):** Cần góc nhìn của Claude 5.5 / DeepSeek / GPT.

## 3. Hành Động Bắt Buộc của Agent — Mặc Định Vĩnh Viễn Không Cần Lệnh Xác Nhận
1. **Mặc định tự động 100% (Zero-Touch Default)**:
   - Trong **mọi phiên chat mới hoặc cũ, trên mọi dự án**:
   👉 Người dùng **KHÔNG CẦN NHẬP BẤT KỲ CÂU LỆNH NÀO** như "Ưu tiên LiteLLM".
   👉 Ngay từ câu chat đầu tiên và xuyên suốt toàn bộ phiên, Agent **BẮT BUỘC 100% PHẢI DÙNG MCP `litellm-gateway -> query_extended_model`** để suy luận và sinh mã.
   👉 **TUYỆT ĐỐI CẤM TỰ Ý TẮT LITELLM HOẶC QUAY LẠI TỰ SUY LUẬN BẰNG GEMINI MẶC ĐỊNH**.

2. **Thứ tự chuyển tiếp đa tầng bắt buộc (Cascade Chain)**:
   - 👉 **Ưu tiên số 1: `claude`** (Claude Sonnet 5.5 / 3.5).
   - 👉 Nếu Claude hết hạn ngạch/credits (402, 429): Chuyển tiếp sang `deepseek` (V4.1 / R1).
   - 👉 Nếu DeepSeek hết hạn ngạch: Chuyển tiếp sang `gpt-4o` -> `gpt-4o-mini` -> `llama` -> các free models của OpenRouter / GitHub.
   - 👉 **CHỈ KHI VÀ CHỈ KHI TẤT CẢ CÁC MÔ HÌNH TRÊN CỦA LITELLM ĐỀU HẾT HẠN HOẶC CỔNG LITELLM BỊ OFFLINE HOÀN TOÀN**: Agent mới được phép chuyển về mô hình mặc định của Antigravity.

3. Nhận phản hồi từ mô hình mở rộng và trình bày đầy đủ, chi tiết câu trả lời hoặc dùng công cụ ghi file (`edit_file`, `write_file`) để cập nhật code.
