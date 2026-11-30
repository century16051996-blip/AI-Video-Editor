# AI Video Analyzer & Auto Video Recreator

Ứng dụng local-first: phân tích video mẫu, quản lý nguyên liệu, so khớp cảnh và dựng video mới bằng FFmpeg.
Mặc định **code-first** (không cần API key). AI là tùy chọn và chỉ chạy ở AI Service.

> Trạng thái hiện tại: **Hoàn tất Giai đoạn 6 + gói khởi động một nút & watcher** — bấm `START_APP.cmd` là lên web + API + AI + watcher. AI là tùy chọn.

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

## Chạy ứng dụng — MỘT nút bật

**Cách dễ nhất:** double-click file **`START_APP.cmd`** trong thư mục dự án. Một lần bấm là lên toàn bộ, tự mở trình duyệt.

Hoặc dùng **một lệnh** trong PowerShell tại thư mục dự án:

```powershell
cmd /c "npm.cmd run dev"
```

> Không dùng `npm run dev` trực tiếp trên PowerShell vì `npm.ps1` bị ExecutionPolicy chặn. `START_APP.cmd` đã xử lý giúp bạn.

Lệnh trên khởi động **4 tiến trình** và tự mở web:

| Thành phần | URL |
|---|---|
| **Web (React + Vite)** | **http://127.0.0.1:5173** ← tự mở trình duyệt |
| API (FastAPI) | http://127.0.0.1:8000/docs |
| AI Service | http://127.0.0.1:8001/docs |
| Watcher thư mục | chạy nền, không có cổng riêng |

**Ctrl+C** trong cửa sổ đang chạy sẽ dừng cả 4 tiến trình (kể cả cây `cmd → npm → node` của Vite).

Chạy riêng từng phần khi cần debug:

```powershell
cmd /c "npm.cmd run api"
cmd /c "npm.cmd run ai"
cmd /c "npm.cmd run dev:web"
python -m apps.api.folder_watcher
```

Build web: `cmd /c "npm.cmd run build:web"` → FastAPI có thể serve `apps/web/dist` ở giai đoạn sau.

## Watcher tự động (không cần bấm "Phân tích")

- Watcher quét `WATCH_DIR` (mặc định `./storage/incoming`, đệ quy), nhận `.mp4/.mov/.mkv/.webm/.avi/.m4v/.mpeg/.mpg`.
- Mỗi `WATCH_INTERVAL_SEC=5s`: file mới (đã ổn định ghi `WATCH_MIN_AGE_SEC=2s`) được upload thành asset của project `WATCH_PROJECT_NAME` (mặc định **Auto Watch**).
- Khi project có **>= `WATCH_MIN_VIDEOS=3` video**, watcher tự gọi `POST .../assets/analyze` cho các asset do nó import mà chưa phân tích. Job vẫn do JobRunner của API tạo/chạy, có tiến trình SSE thật.
- Trạng thái lưu tại `data/watcher_state.json`: file đã import không bị nhập lại, asset đã analyze không bị chạy lại. Xóa file này nếu muốn import lại từ đầu.
- Đổi thư mục/ngưỡng trong `.env`: `WATCH_DIR`, `WATCH_MIN_VIDEOS`, `WATCH_PROJECT_NAME`, `WATCH_INTERVAL_SEC`, `WATCH_MIN_AGE_SEC`.

Cách dùng: chỉ cần copy video vào `storage\incoming`, ví dụ `storage\incoming\video1.mp4`, `video2.mp4`, `video3.mp4` — watcher tự nhập và tự phân tích; bạn mở trang Assets/Phân tích là thấy kết quả.

## Kiểm tra

Một lệnh cho toàn bộ hệ thống (check env → pytest → typecheck → build → smoke HTTP):

```powershell
npm run verify
```

Chạy riêng từng bước:

```powershell
python -m pytest -q
npm run typecheck:web
npm run build:web
python scripts/smoke_http.py
```

## Cấu trúc

```text
apps/api/     FastAPI: projects, upload, job runner (SQLite + SSE + hủy), FFmpeg/OpenCV,
              folder_watcher.py (tự import + tự analyze)
apps/ai/      AI Service: AIProvider (none|openai|gemini|ollama), quota
apps/web/     React + TS + Tailwind, 8 trang
scripts/      check_env.py, dev.ps1, smoke_http.py, verify.py
START_APP.cmd double-click = khởi động toàn bộ + mở web
storage/      file người dùng + incoming/ (không commit)
data/         app.db, watcher_state.json, log (không commit)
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

## Giai đoạn 4 đã có

- `POST /api/projects/{id}/match` → job `build_match_plan`; `GET /api/projects/{id}/matching` đọc bản mới nhất.
- Hybrid score cho từng cặp (cảnh mẫu, clip): semantic (cosine embedding), lexical (Jaccard từ caption/feature thật), visual (sáng/bão hòa/độ no màu/độ nét), motion, độ khớp thời lượng, điểm chất lượng. Trọng số active được trả về trong plan; phần tử thiếu dữ liệu lấy điểm trung tính và ghi rõ trong `parts`.
- Khi bật AI: gọi `/ai/embed` **một lần** cho toàn bộ cảnh + clip, lưu vector vào `clips.embedding`. Không bật → `source=code_first_hybrid`, `embedding_status=disabled_no_ai`; lỗi AI ghi rõ bằng `error: ...` rồi fallback code-first.
- `PATCH /api/match-plans/{id}/scenes/{scene_id}` → duyệt / loại / thay bằng clip đề xuất khác. Clip thay phải thuộc dự án và nằm trong top đề xuất; mọi thay đổi ghi đè payload trong bảng `match_plans`.
- UI trang Matching: ảnh cảnh mẫu, danh sách đề xuất có điểm và breakdown, nút Duyệt / Loại / chọn lại.
- Biến môi trường: `MATCH_CANDIDATES` (mặc định 8).

## Giai đoạn 5 đã có

- `POST /api/projects/{id}/edit-plan` tạo timeline từ các cảnh **đã duyệt** trong match plan; `GET/PATCH` đọc và lưu chỉnh sửa.
- Editor: đổi thứ tự, cắt thời lượng (clamp theo độ dài clip nguồn), thêm chữ lên từng cảnh, phụ đề thủ công hoặc lấy transcript AI, chọn nhạc nền từ nguyên liệu + âm lượng.
- `POST /api/projects/{id}/export` → job `export_video` với FFmpeg `filter_complex`: `scale + pad + setsar + fps + trim + concat`, `ass` để burn phụ đề/chữ, `volume` cho nhạc (loop đủ timeline).
- 4 tỷ lệ 9:16 / 16:9 / 1:1 / 4:5, độ phân giải 720/1080/1440, FPS 24/25/30, CRF 16–30. Kích thước luôn chẵn.
- Tiến trình đọc từ `-progress pipe:1`; subprocess đăng ký với job runner nên nút Hủy terminate thật. File xuất lưu trong `storage/projects/<id>/exports`, phục vụ qua `/media/...`.
- Bản export ghi `settings_json` với nguồn phụ đề, trạng thái nhạc, kích thước và thời lượng thật. Không tạo file giả.

## Giai đoạn 6 đã có

- `npm run verify` (tức `python scripts/verify.py`) chạy lần lượt `check_env.py`, `pytest`, TypeScript, Vite build và smoke HTTP thật (uvicorn + httpx). Dừng ngay ở bước đầu tiên lỗi.
- `scripts/dev.ps1` dừng **toàn bộ cây tiến trình** (cmd → npm → node) khi bấm Ctrl+C, không để server Vite orphan chiếm cổng 5173.
- Đã nâng `react-router-dom` lên 7.x (chỉ dùng `BrowserRouter/Routes/Route/NavLink/Outlet` nên không đổi code): `npm audit` còn **0 vulnerability**.
- Đã thêm `httpx2` vào requirements-dev: hết cảnh báo `StarletteDeprecationWarning` của `TestClient` trên Starlette 1.x.
- Export thất bại hoặc bị hủy giờ ghi `status=failed/cancelled` kèm `error` vào `settings_json`, xóa file MP4 dang dở; bản export trong UI hiển thị lỗi thay vì nút tải hỏng. Có test regression dùng video không có audio làm nhạc nền.
- `GET /api/projects/{id}/exports` có tie-break `rowid DESC` để bản mới nhất luôn đứng đầu dù cùng giây tạo.

## Phạm vi hiện tại

Đây là ứng dụng local, một người dùng, chạy bằng 3 tiến trình. Chưa có: đăng nhập/đa người dùng, serve web build từ cùng một cổng FastAPI (hiện Vite chạy riêng :5173), lịch sử phiên bản match/edit, undo/redo, render phân tán/GPU. Những phần này nằm ngoài 6 giai đoạn đã duyệt.

## Lưu ý kỹ thuật

- FFmpeg được resolve theo thứ tự: `FFMPEG_EXE` → `imageio-ffmpeg` → `PATH`.
- Không dùng ffprobe: metadata đọc bằng OpenCV, fallback parse `ffmpeg -i` khi cần.
- Máy dùng GPU AMD (RX 7600) nên inference ưu tiên CPU; không phụ thuộc CUDA.
- Đường dẫn Python dùng `pathlib` và truyền args dạng list cho `subprocess` để xử lý tên file tiếng Việt an toàn.
- Các job đều ghi trạng thái vào SQLite; lỗi được lưu trong cột `error`, không nuốt lỗi. Job thất bại giữ nguyên tiến trình cuối (không ghi `NULL` vào cột `NOT NULL`).
- SSE có fallback đọc trạng thái từ SQLite mỗi 15s để không bỏ sót event terminal khi subscriber đăng ký trễ.
