# INUT 3D Studio — Reusable Prompt Playbook (`prompt.md`)

Copy-paste các prompt dưới đây trực tiếp vào bất kỳ AI coding agent nào (Antigravity, Claude Code, Codex CLI, OpenCode, Cursor, Windsurf, GitHub Copilot...) khi mở workspace `inut-3d-studio`.

> **Quick Checklist trước khi chạy**
> 1. Bỏ ảnh tham khảo (`.png`, `.jpg`, `.svg`) vào thư mục `input/` (hoặc đính kèm ảnh trực tiếp trong chat).
> 2. Chọn prompt phù hợp bên dưới và thay đổi đường dẫn ảnh + kích thước (mm).
> 3. Sau khi có `model.stl` / `model.3mf`, luôn mở lại bằng **Bambu Studio** để kiểm tra toolpath, support, seam và in thử mẫu vật lý nếu cần lắp ghép.

### Chốt màu ngay khi nhận ảnh

Nếu ảnh còn hơn 4 màu chính sau khi gộp sắc độ gần nhau, hãy hỏi trước khi dựng. Ví dụ với Cầu Rồng, “Để giảm số lần đổi nhựa, mình đề xuất giữ xanh dương #0044CC, vàng #FFDD00, trắng #FFFFFF và đen #111111. Cam nhập vào vàng, xám nhập vào đen. Nền cờ đỏ có thể mất tương phản với sao vàng. Bạn muốn giữ 4 màu này, giữ toàn bộ màu gốc hay chọn 4 màu khác?”

Chờ câu trả lời. Ghi lựa chọn vào `print_palette`. CLI nhận `--palette four`, `--palette original` hoặc bốn mã HEX phân cách bằng dấu phẩy. Khi có nhiều màu, mở `model-bambu-a1.3mf` dưới dạng dự án hoặc nhập `model-color.3mf` để ghép màu thủ công. Kiểm tra lại vật liệu và preset.

---

## 1. Trọn gói từ ảnh tham khảo (Dùng nhiều nhất — Auto Workflow)

```text
Đọc AGENTS.md và các skill liên quan trong .agents/skills/.
Hãy dựng mô hình 3D in được trên Bambu Lab A1 (PETG, đầu phun 0.4mm) từ ảnh tham khảo: input/ref.png

Thông số:
- Tên job: sample_model
- Kích thước mong muốn: width=50mm (đổi hoặc bổ sung depth=...mm, height=...mm)
- Loại workflow: auto (tự phân loại relief_25d / hard_surface / organic / parametric)
- Ghi chú thêm: <mô tả thêm nếu có>

Quy trình bắt buộc:
1. Tạo thư mục job mới trong output/ (không ghi đè job cũ) và ghi specification.json (nêu rõ visible vs hidden geometry, observed vs inferred, assumptions, uncertainties).
2. Viết generate.py theo chuẩn hệ mm của repo (`setup_mm_scene()`, resting on Z=0, applied transforms).
3. Chạy `./scripts/generate.sh --script <job_dir>/generate.py --spec <job_dir>/specification.json --no-visual-review` để Blender tạo model.blend, model.stl, model.3mf, validation.json và 6 ảnh preview.
4. Tự mở 6 ảnh trong `<job_dir>/previews/` so với ảnh gốc `input/ref.png`. Nếu sai tỷ lệ, thiếu chi tiết hoặc lỗi mesh thì sửa `generate.py` (không sửa tay STL/3MF) và chạy lại (tối đa 3 vòng).
5. Báo cáo kết quả trung thực (PASS / NEEDS_REVIEW / FAIL), kích thước thực đo (mm), các kiểm tra deterministic vs approximate và lưu ý khi đưa vào Bambu Studio.
6. Tự động chạy skill `retro` (`.agents/skills/retro/SKILL.md`), cập nhật `<job_dir>/retro.md` và trả về đủ 3 mục: **Làm tốt**, **Chưa tốt / Vướng**, **Action: Sửa gì ở đâu trong source hiện tại**.
```

---

## 2. Móc khoá / Logo / Biển tên 2.5D (SVG hoặc PNG)

```text
Đọc AGENTS.md, dùng skill `image-analysis-spec` và `relief-25d-modeling`.
Tạo mô hình relief 2.5D từ file: input/logo.svg

Thông số:
- Tên job: keychain_logo
- Chiều rộng tổng (width): 50mm
- Độ dày đế (base): 3.0mm
- Chiều cao phần nổi (relief): 1.2mm (tổng 4.2mm)
- Lỗ móc khoá: đường kính 5.0mm ở góc trái (cách mép >= 2.0mm)

Yêu cầu:
- Ưu tiên giữ đúng contour kín từ SVG (`import_svg_extruded`), không vẽ ước lượng sơ sài.
- Đảm bảo thành mỏng/nét nổi >= 0.8mm cho đầu phun 0.4mm PETG.
- Chạy pipeline Blender validate + xuất STL/3MF + render 6 góc, tự soi ảnh preview so với file gốc rồi báo cáo.
```

---

## 3. Đồ kỹ thuật / Tấm gá / Ngàm có kích thước chính xác (Parametric)

```text
Đọc AGENTS.md và dùng skill `parametric-modeling`.
Tạo chi tiết kỹ thuật PETG (Bambu Lab A1, nozzle 0.4mm) với toàn bộ kích thước đặt thành hằng số dễ sửa ở đầu file `generate.py`:

Thông số:
- Tên job: mounting_plate
- Kích thước ngoài: 80 x 40 x 4.0 mm, bo góc R=4.0 mm
- Lỗ giữa: đường kính 16.0 mm xuyên suốt
- 4 lỗ bắt vít M4: đường kính 4.3 mm (đã cộng clearance PETG), tâm cách mép 8.0 mm
- Yêu cầu thành xung quanh lỗ >= 2.0 mm, không overhang

Quy trình:
- Viết `generate.py` dùng Boolean `solver='EXACT'` với cutter xuyên dư để tránh Z-fighting.
- Chạy `./scripts/generate.sh --script ... --width 80 --depth 40 --height 4 --type parametric --no-visual-review`.
- Kiểm tra 6 góc preview, xác nhận kích thước đo thực tế và export STL/3MF round-trip PASS.
```

---

## 4. Đồ vật hình khối / Hộp / Giá đỡ / Nội thất mini (Hard-Surface)

```text
Đọc AGENTS.md, dùng skill `image-analysis-spec` và `hard-surface-modeling`.
Dựng mô hình hard-surface từ các ảnh tham khảo: input/front.png input/side.png

Thông số:
- Tên job: stand_holder
- Kích thước mong muốn: width=60mm, depth=45mm, height=75mm
- Vật liệu: PETG trên Bambu Lab A1 (0.4mm nozzle)

Yêu cầu:
- Độ dày thành/chân tối thiểu >= 2.0mm, ưu tiên vát cạnh 45° thay vì overhang phẳng.
- Các khối nối chồng nhẹ (~0.3-0.5mm) trước khi Boolean UNION `EXACT` để thành 1 khối manifold kín duy nhất.
- Đáy phẳng bám bàn tại Z=0.
- Chạy pipeline Blender validate + render 6 góc, tự soi preview đối chiếu ảnh gốc (sửa `generate.py` tối đa 3 vòng nếu cần) và báo cáo các cảnh báo overhang trung thực cho Bambu Studio.
```

---

## 5. Nhân vật / Mascot / Figurine (Organic)

```text
Đọc AGENTS.md, dùng skill `image-analysis-spec` và `organic-approximation`.
Dựng mô hình organic từ ảnh tham khảo: input/mascot_front.png

Thông số:
- Tên job: cute_mascot
- Chiều cao mong muốn (height): 65mm

Yêu cầu:
- Ghi rõ trong `specification.json` và báo cáo: chi tiết nào quan sát được từ ảnh (`observed_features`), chi tiết nào suy luận (`inferred_features` như lưng/mặt sau/đáy).
- Không tuyên bố là neural image-to-3D reconstruction.
- Dùng Voxel Remesh ở độ phân giải hợp lý (giữ số tam giác < 40,000 để chạy exact self-intersection check mượt trên Apple Silicon 16GB).
- Cắt phẳng đáy tại Z=0 để bám bàn in PETG chắc chắn.
- Chạy pipeline Blender, tự soi 6 góc preview so với ảnh gốc (tối đa 3 vòng chỉnh `generate.py`), báo cáo trung thực mọi overhang cần support.
```

---

## 6. Mô hình nhiều chi tiết / nhiều màu (Multi-Part 3MF)

```text
Đọc AGENTS.md và các skill liên quan trong .agents/skills/.
Tạo mô hình tách thành nhiều object riêng biệt để xuất file `model.3mf` (geometry-only, nhiều `<object>`):

Thông số:
- Tên job: multipart_badge
- Part 1 (`Base_Plate`): đế màu tối, 60 x 36 x 3.0 mm
- Part 2 (`Accent_Logo`): chữ/huy hiệu nổi màu cam, đặt tách biệt rõ ràng (hoặc nằm cạnh nhau trên Z=0 với khe hở >= 3mm / clearance lắp ghép 0.3mm cho PETG, không xuyên cắt nhau)

Yêu cầu:
- Khai báo `"multi_part": true` và danh sách `parts` trong `specification.json`.
- Gán material khác màu cho từng part để dễ nhìn trong ảnh Workbench preview.
- Chạy pipeline Blender và xác nhận `model.3mf` có đúng số `<object>` và `<build><item>`, không piercing overlap.
```

---

## 7. Chỉ phân tích & lên kế hoạch trước (Plan-Only)

```text
Đọc AGENTS.md và dùng skill `image-analysis-spec`.
Phân tích ảnh input/ref.png, phân loại workflow phù hợp, tách danh sách bộ phận (parts), liệt kê chi tiết nhìn thấy vs bị khuất và hỏi lại tôi các kích thước còn thiếu.
Ghi nháp vào thư mục job mới trong `output/` (`specification.json` với `draft_mode: true` nếu thiếu kích thước). Chưa cần viết `generate.py` hay chạy Blender vội.
```

---

## 8. Sửa lại model sau khi xem 6 ảnh preview (Iterate)

```text
Đọc lại job tại `output/<tên_job_folder>/` (`specification.json`, `generate.py`, `validation.json`) và xem 6 ảnh trong `previews/`.
Chỉnh sửa trực tiếp trong `generate.py` (tuyệt đối không sửa tay file `.stl` hay `.3mf`):
- <Yêu cầu sửa 1, ví dụ: tăng độ dày đế từ 3mm lên 4mm>
- <Yêu cầu sửa 2, ví dụ: bo tròn cạnh trên 0.8mm>
- <Yêu cầu sửa 3, ví dụ: tăng đường kính lỗ từ 4.0mm lên 4.5mm>

Sau khi sửa, chạy lại `./scripts/generate.sh --script <path_to_generate.py> --spec <path_to_spec.json> --no-visual-review` để tạo job mới (không ghi đè job cũ), mở lại 6 ảnh preview xác nhận thay đổi và báo cáo kết quả.
```

---

## 9. Quy trình Hybrid: Tạo khung tự động bằng CLI rồi giao cho Agent

Bước 1 — Chạy lệnh tạo job + prompt pack:
```bash
./scripts/generate.sh input/ref.png --name ten_san_pham --width 50 --agent none
```

Bước 2 — Dán prompt ngắn này vào bất kỳ AI coding agent nào:
```text
Đọc và thực hiện theo `output/<job_id>/prompts/01_spec.md` và `output/<job_id>/prompts/02_generate_iter1.md`.
Sau khi viết xong `specification.json` và `generate.py`, chạy `./scripts/generate.sh --validate-only output/<job_id>`, mở 6 ảnh preview kiểm tra so với ảnh gốc và sửa `generate.py` tối đa 3 vòng nếu cần.
Cuối cùng chạy skill `retro` (`.agents/skills/retro/SKILL.md`) để xuất 3 mục: Làm tốt, Chưa tốt / Vướng, Action: Sửa gì ở đâu trong source hiện tại.
```

---

## 10. Chạy riêng skill `retro` cho một job vừa làm xong

```text
Dùng skill `retro` (`.agents/skills/retro/SKILL.md`) để review lại job `output/<tên_job_folder>/`.
Cập nhật `<job_dir>/retro.md` và trả về rõ ràng 3 mục:
1. Làm tốt
2. Chưa tốt / Vướng (kèm root cause)
3. Action: Sửa gì ở đâu trong source hiện tại (ghi rõ đường dẫn file, sửa gì, phân loại `safe-fix` hay `proposal-needs-regression`).
```
