# AI Video Analyzer & Auto Video Recreator

Ứng dụng local-first: phân tích video mẫu, quản lý nguyên liệu, so khớp cảnh và dựng video mới bằng FFmpeg.
Mặc định **code-first** (không cần API key). AI là tùy chọn và chỉ chạy ở AI Service.

> Trạng thái hiện tại: **Giai đoạn 3** — đã có Asset Manager (tách cảnh, thumbnail, tìm kiếm, yêu thích, proxy xem trước). AI là tùy chọn.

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
- Giao diện dark 8 trang; Dashboard và Assets dùng dữ liệu thật từ API.
- AI Service với provider abstraction; mặc định không gọi AI.

## Giai đoạn 2 đã có

- `POST /api/projects/{id}/analyze` → job `analyze_reference`, lưu `analyses.payload_json` + `analysis.json`.
- Metadata: thời lượng, FPS, số frame, độ phân giải, tỷ lệ (OpenCV).
- Phát hiện cảnh: lấy mẫu 5 frame/giây, kết hợp khác biệt pixel + histogram, ngưỡng thích ứng, tối thiểu 0.6s/cảnh.
- Chuyển động camera: Lucas–Kanade trên ảnh 160×90 → `static / pan / tilt / zoom / camera_move`.
- Âm thanh: FFmpeg giải mã PCM mono 16 kHz theo file → RMS, im lặng, onset, BPM ước lượng, phân loại `speech_likely / music_likely / unknown` (chỉ là proxy).
- Storyboard + 6 giai đoạn: cảnh đầu = Hook, cảnh cuối = CTA, các cảnh giữa chia theo tỷ lệ; ưu tiên cảnh zoom/ít chuyển động cho "illustration" và năng lượng cao nhất cho "climax".
- Ảnh bằng chứng mỗi cảnh được lưu và phục vụ qua `/media/...`.
- AI (khi bật): Whisper transcript + VLM mô tả cảnh/đối tượng/hành động/chữ, tối đa `AI_MAX_CAPTIONS_PER_ANALYSIS` (mặc định 8) để tiết kiệm chi phí. Khi tắt, field AI ghi rõ `disabled_no_ai` — không hiển thị dữ liệu giả.
- Trang "Video mẫu & Phân tích" hiển thị storyboard, stage, ảnh cảnh và trạng thái nguồn.

## Giai đoạn 3 đã có

- `POST /api/projects/{id}/assets/analyze` → một job `analyze_asset` cho mỗi file nguyên liệu (hoặc chọn `asset_ids`).
- Tách cảnh bằng cùng bộ detector OpenCV; lưu từng đoạn vào bảng `clips` với thời điểm bắt đầu/kết thúc thật.
- Thumbnail JPEG cho từng clip, phục vụ qua `/media/projects/.../thumbs/...`.
- Feature heuristic từ ảnh thật: brightness/saturation/colorfulness/sharpness, chuyển động, `category`, `angle_proxy`, điểm chất lượng 0–1. Đây là **heuristic**, không phải nhận diện ngữ nghĩa.
- AI (khi bật): caption/objects/actions cho tối đa `AI_MAX_ASSET_CAPTIONS` (mặc định 20) clip/file; khi tắt ghi `disabled_no_ai`.
- `GET /api/projects/{id}/clips?search=&favorite=` — tìm theo tên file, caption hoặc feature; `PATCH /api/clips/{id}` — sửa caption / đánh dấu yêu thích.
- `POST /api/clips/{id}/proxy` → FFmpeg cắt đúng đoạn, scale 480p, libx264 ultrafast; tiến trình đọc từ `-progress pipe:1` và có nút hủy job.
- Migration SQLite tự động thêm `clips.proxy_path` và `clips.favorite` cho DB đã tồn tại từ GĐ1/GĐ2.

## Chưa có (các giai đoạn sau)

| GĐ | Nội dung |
|---|---|
| 4 | AI Matching: embedding + hybrid scoring + duyệt/thay cảnh |
| 5 | Editor + Export: FFmpeg filter_complex, proxy, phụ đề, nhạc, 4 tỷ lệ |
| 6 | Test toàn hệ thống, tối ưu, hoàn thiện tài liệu |

## Lưu ý kỹ thuật

- FFmpeg được resolve theo thứ tự: `FFMPEG_EXE` → `imageio-ffmpeg` → `PATH`.
- Không dùng ffprobe: metadata đọc bằng OpenCV, fallback parse `ffmpeg -i` khi cần.
- Máy dùng GPU AMD (RX 7600) nên inference ưu tiên CPU; không phụ thuộc CUDA.
- Đường dẫn Python dùng `pathlib` và truyền args dạng list cho `subprocess` để xử lý tên file tiếng Việt an toàn.
- Các job đều ghi trạng thái vào SQLite; lỗi được lưu trong cột `error`, không nuốt lỗi.
