# AI Video Analyzer & Auto Video Recreator

Ứng dụng local-first: phân tích video mẫu, quản lý nguyên liệu, so khớp cảnh và dựng video mới bằng FFmpeg.
Mặc định **code-first** (không cần API key). AI là tùy chọn và chỉ chạy ở AI Service.

> Trạng thái hiện tại: **Giai đoạn 1** — khung dự án, backend, AI Service, giao diện cơ bản và job đọc metadata thật.

## Yêu cầu

- Python >= 3.10 (đã kiểm tra với 3.12.9)
- Node.js >= 18 (đã kiểm tra với v26.13.1)
- Git (để quản lý phiên bản)

Không cần cài FFmpeg thủ công: dùng binary đi kèm `imageio-ffmpeg`.

## Cài đặt

```powershell
python -m pip install -r requirements.txt -r requirements-dev.txt
cmd /c "npm.cmd --prefix apps/web install"
python scripts/check_env.py
```

`check_env.py` sẽ tự tạo `.env` từ `.env.example` nếu chưa có. **Không commit `.env`.**

> Trên PowerShell, dùng `npm.cmd` (hoặc `cmd /c "npm.cmd ..."`). `npm.ps1` có thể bị chặn bởi ExecutionPolicy.

## Chạy ứng dụng

```powershell
npm run dev
```

Lệnh trên khởi động 3 tiến trình:

| Thành phần | URL |
|---|---|
| Web (React + Vite) | http://127.0.0.1:5173 |
| API (FastAPI) | http://127.0.0.1:8000/docs |
| AI Service | http://127.0.0.1:8001/docs |

Chạy riêng từng phần:

```powershell
npm run api
npm run ai
npm run dev:web
```

Build web: `npm run build:web` → FastAPI có thể serve `apps/web/dist` ở giai đoạn sau.

## Kiểm tra

```powershell
python -m pytest -q
npm run typecheck:web
npm run build:web
```

## Cấu trúc

```text
apps/api/     FastAPI: projects, upload, job runner (SQLite + SSE + hủy), FFmpeg/OpenCV
apps/ai/      AI Service: AIProvider (none|openai|gemini|ollama), quota
apps/web/     React + TS + Tailwind, 8 trang
scripts/      check_env.py, dev.ps1
storage/      file người dùng (không commit)
data/         app.db, log (không commit)
```

## Cấu hình AI

Mặc định `AI_PROVIDER=none`. Để bật cloud AI, sửa `.env`:

```env
AI_PROVIDER=openai          # hoặc gemini | ollama
AI_API_KEY=sk-...           # chỉ nằm ở backend
AI_MODEL_CAPTION=gpt-4o-mini
AI_MAX_TOKENS_PER_CALL=1500
AI_DRY_RUN=false
```

API key **không bao giờ** được gửi xuống frontend. Endpoint `/health` của AI Service chỉ trả trạng thái `api_key_present` (boolean).

## Giai đoạn 1 đã có

- Tạo/sửa/xem project; upload video mẫu và nhiều nguyên liệu theo chunk 1 MB.
- Job `probe_video`: tính SHA-256 và đọc fps / số frame / kích thước / thời lượng bằng OpenCV — dữ liệu thật, không giả lập.
- Tiến trình SSE realtime + nút hủy job (terminate subprocess khi có).
- Giao diện dark 8 trang; Dashboard và Assets dùng dữ liệu thật từ API; các trang còn lại hiển thị trạng thái "chưa triển khai" trung thực.
- AI Service với provider abstraction; mặc định không gọi AI.

## Chưa có (các giai đoạn sau)

| GĐ | Nội dung |
|---|---|
| 2 | Analyzer: phát hiện cảnh, storyboard, giai đoạn Hook/CTA, âm thanh |
| 3 | Asset Manager: tách cảnh, thumbnail, tìm kiếm, yêu thích |
| 4 | AI Matching: embedding + hybrid scoring + duyệt/thay cảnh |
| 5 | Editor + Export: FFmpeg filter_complex, proxy, phụ đề, nhạc, 4 tỷ lệ |
| 6 | Test toàn hệ thống, tối ưu, hoàn thiện tài liệu |

## Lưu ý kỹ thuật

- FFmpeg được resolve theo thứ tự: `FFMPEG_EXE` → `imageio-ffmpeg` → `PATH`.
- Không dùng ffprobe: metadata đọc bằng OpenCV, fallback parse `ffmpeg -i` khi cần.
- Máy dùng GPU AMD (RX 7600) nên inference ưu tiên CPU; không phụ thuộc CUDA.
- Đường dẫn Python dùng `pathlib` và truyền args dạng list cho `subprocess` để xử lý tên file tiếng Việt an toàn.
- Các job đều ghi trạng thái vào SQLite; lỗi được lưu trong cột `error`, không nuốt lỗi.
