# Rà soát retro và độ chính xác file in · 21/12/2026

Phạm vi gồm tất cả 30 tệp retro có sẵn trong `output/` trước đợt sửa, tính cả hai bản CLI nằm trong `logs/`. Có 54 dòng action, gồm các dòng lặp giữa những vòng chạy. Danh mục bên dưới giữ thứ tự action bên trong mỗi tệp. Các tệp tạo khi kiểm thử đợt này nằm ngoài danh mục đầu vào.

| Mục | Action được trích từ retro | Xử lý trong đợt này |
| --- | --- | --- |
| 01 | Ghi vị trí tia đo ngắn và đánh dấu hai mặt chung cạnh. | Đã có trong `wall_thickness_approx.shortest`, có test cho tọa độ, mặt nguồn và mặt trúng. |
| 02 | Khai báo và đo các lát cắt lòng xuyên. | Đã có `cavity_sections`, test cho lát ở đáy, thiếu lòng, điểm sát biên và sai kích thước. |
| 03 | Bổ sung các kích thước vật lý trước khi chốt file. | Kiểm tra đích hữu hạn và dương, hợp nhất cờ CLI với spec, giữ DRAFT khi thiếu trục và chỉ rõ trục còn thiếu trong retro. Kích thước thực tế của các job cũ vẫn theo chủ mẫu. |
| 04 | Giảm phân đoạn và kiểm tra các vùng tự giao. | Tách lỗi phát hiện giao khỏi trường hợp vượt ngân sách. Khi phát hiện giao, lưu cặp mặt và tâm từng mặt theo mm để sửa nguồn. Bản mascot cuối trong nhóm đã có lần kiểm tra hình học đạt theo retro. |
| 05 | Chuẩn bị sáu góc và ảnh gốc để đối chiếu. | Tạo prompt bàn giao có đủ ảnh cho chế độ script khi dùng IDE và liên kết preview từ report. Review thực tế của từng mẫu cần người hoặc agent xem ảnh gốc. |
| 06 | Tăng độ dày thành hoặc sửa chi tiết mảnh. | Retro lấy ngưỡng riêng của wall và feature từ profile và hướng người sửa kiểm tra tia đo theo part. Độ dày của khớp SpinBic vẫn phụ thuộc coupon, vật liệu và lực gài. |
| 07 | Thử đổi hướng in hoặc thêm giằng 45°. | Đã có gợi ý hướng trên từng part và benchmark ghế có giằng. Việc đổi hướng hoặc hình học của một mẫu cần giữ chức năng, mặt lắp và dung sai. |
| 08 | Xác nhận Mascot rộng 45 mm, sâu 20 mm. | Chờ xác nhận số đo. Review hình ảnh và trạng thái DRAFT được giữ riêng. |
| 09 | Cập nhật thông số khoen và đầu ren Flower, kiểm lại khe. | Chờ có phụ kiện và số đo, sau đó mới chạy lại `check_guides.py` ở job mới. |
| 10 | Báo tam giác trùng ngược winding với tọa độ trong Flower. | Thêm kiểm tra tất định `coincident_triangles` cho từng mesh và test ca hai tam giác trùng, ngược winding, dùng chung đỉnh. Chạy lại Flower từ blend gốc để kiểm tra mẫu đối chứng. |
| 11 | Giữ đỉnh rãnh SpinBic dưới chân bệ và sửa đường ráp. | Retro ghi lỗi ở vòng đầu. Bản SpinBic cuối ghi các chi tiết đã kín. Các chẩn đoán mặt và kiểm tra manifold hỗ trợ lỗi cùng loại trong job mới. |
| 12 | Chọn bán kính trong khớp theo độ đàn hồi và lực gài. | Chờ in và thử coupon. |
| 13 | Cập nhật khe và trục theo độ rơ và trọng tâm. | Chờ đo độ rơ và cân phôi thực. |
| 14 | Lưu kết quả bù khe J3, vật liệu và độ bù mỗi mặt. | Chờ in vòng thử. Ghi kết quả thử riêng với đường bao STL nguồn khi có dữ liệu. |
| 15 | Hạ toàn bộ bo lỗ đẩy Nokia J3 xuống mặt tỳ. | Retro ghi đã sửa trong `shape` và đã kiểm lại lát cắt, đường đưa phôi trên A1. Việc thử lắp vẫn còn. |
| 16 | Đối chiếu kích thước theo spec ở benchmark mesh lỗi. | Giữ fixture âm. Kiểm tra kích thước từ bounds chưa làm tròn và chặn spec lỗi. Sửa hình theo số đo là quyết định của từng generator. |
| 17 | Đặt min Z về 0 và apply transform. | Đã có `center_and_ground` và kiểm tra transforms/Z. Benchmark vẫn phải phát hiện part lỗi có chủ đích. |
| 18 | Kiểm tra kín lưới sau Boolean EXACT. | Harness đã kiểm tra manifold trên lưới đã đánh giá. Báo rõ file của job FAIL là bằng chứng chẩn đoán. Giữ ca âm để bắt hồi quy. |

Kiểm tra file xuất được tăng cường cùng đợt này. STL và các 3MF dùng cùng lưới tam giác đã đánh giá theo mm. STL được so từng tam giác theo vị trí và winding rồi nhập lại trong Blender. 3MF hình học kiểm tra tọa độ, thứ tự đỉnh và các part được đưa vào bàn. Dự án A1 kiểm tra thêm transform của assembly, part và màu từng mặt. Khi round-trip thất bại, file xuất liên quan nằm trong `logs/rejected_exports/`.

## Danh mục action theo tệp

| Tệp | Mục action theo thứ tự |
| --- | --- |
| [20261218_002804_nokia_j23_742a49](../output/20261218_002804_nokia_j23_742a49/retro.md) | 01 |
| [20261218_003324_j23_fit_ring_45a626](../output/20261218_003324_j23_fit_ring_45a626/retro.md) | 02 |
| [20261218_110903_well-played-mascot_76d6](../output/20261218_110903_well-played-mascot_76d6/retro.md) | 03 |
| [20261218_111402_generate_2025](../output/20261218_111402_generate_2025/retro.md) | 04, 05, 03 |
| [20261218_111549_generate_9019](../output/20261218_111549_generate_9019/retro.md) | 03 |
| [20261218_111752_generate_b62f](../output/20261218_111752_generate_b62f/retro.md) | 04, 06, 07, 05, 03 |
| [20261218_112021_generate_5a63](../output/20261218_112021_generate_5a63/retro.md) | 04, 05, 03 |
| [20261218_112215_generate_1ca1](../output/20261218_112215_generate_1ca1/retro.md) | 04, 05, 03 |
| [20261218_112359_generate_4167](../output/20261218_112359_generate_4167/retro.md) | 03, 08 |
| [20261218_162941_flower-draft_b6d4](../output/20261218_162941_flower-draft_b6d4/retro.md) | 09, 10 |
| [20261219_140216_spin-j23-unbranded_278e](../output/20261219_140216_spin-j23-unbranded_278e/retro.md) | 03, 11 |
| [20261219_140728_spinbic-coupon-draft_7113](../output/20261219_140728_spinbic-coupon-draft_7113/retro.md) | 06, 06, 07, 05, 03 |
| [20261219_140728_spinbic-draft_80b6](../output/20261219_140728_spinbic-draft_80b6/retro.md) | 06, 06, 07, 05, 03 |
| [20261219_140836_spinbic-coupon-draft_0e9a/logs](../output/20261219_140836_spinbic-coupon-draft_0e9a/logs/retro_cli.md) | 06, 05, 03 |
| [20261219_140836_spinbic-coupon-draft_0e9a](../output/20261219_140836_spinbic-coupon-draft_0e9a/retro.md) | 12, 13 |
| [20261219_140836_spinbic-draft_a8c8/logs](../output/20261219_140836_spinbic-draft_a8c8/logs/retro_cli.md) | 06, 05, 03 |
| [20261219_140836_spinbic-draft_a8c8](../output/20261219_140836_spinbic-draft_a8c8/retro.md) | 12, 13 |
| [20261220_204328_bic_j3_cavity_97feca](../output/20261220_204328_bic_j3_cavity_97feca/retro.md) | 14 |
| [20261220_205608_nokia_j3_24df0d](../output/20261220_205608_nokia_j3_24df0d/retro.md) | 15, 14 |
| [20261218_005107_bench01_cube20_02ab](../output/benchmarks/20261218_005107_bench01_cube20_02ab/retro.md) | Không có action |
| [20261218_005108_bench02_keychain50_e5b9](../output/benchmarks/20261218_005108_bench02_keychain50_e5b9/retro.md) | Không có action |
| [20261218_005110_bench03_chair_1ff3](../output/benchmarks/20261218_005110_bench03_chair_1ff3/retro.md) | 07 |
| [20261218_005111_bench04_mascot_e3ee](../output/benchmarks/20261218_005111_bench04_mascot_e3ee/retro.md) | 03 |
| [20261218_005112_bench05_plate_hole_6cee](../output/benchmarks/20261218_005112_bench05_plate_hole_6cee/retro.md) | Không có action |
| [20261218_005113_bench06_invalid_mesh_f126](../output/benchmarks/20261218_005113_bench06_invalid_mesh_f126/retro.md) | 16, 17, 18, 03 |
| [20261218_005114_bench07_unit_regression_4264](../output/benchmarks/20261218_005114_bench07_unit_regression_4264/retro.md) | Không có action |
| [20261218_005115_bench08_multipart_3mf_b032](../output/benchmarks/20261218_005115_bench08_multipart_3mf_b032/retro.md) | Không có action |
| [20261218_005116_chair_braced_2645](../output/benchmarks/20261218_005116_chair_braced_2645/retro.md) | Không có action |
| [20261218_005118_cli_validate_only_4211](../output/benchmarks/20261218_005118_cli_validate_only_4211/retro.md) | Không có action |
| [20261218_005119_cli_plan_only_b8d2](../output/benchmarks/20261218_005119_cli_plan_only_b8d2/retro.md) | 03 |

## Kết quả kiểm thử

- Bộ benchmark đạt 8/8, cùng unit test và các chế độ CLI. [Kết quả lần chạy](../output/benchmarks/20261221_retro_print_accuracy_benchmark_report.md). Ca mesh lỗi vẫn trả FAIL. Hai ca mới xác nhận file bị sửa winding hoặc build transform bị từ chối, và tam giác trùng ngược winding được báo theo tọa độ.
- Đối chứng Flower từ [baseline](../output/20261221_103515_retro-baseline-flower_b7c9/validation.json) và [bản chạy lại](../output/20261221_103759_retro-candidate-flower_ceed/validation.json), vòng thử J23 từ [baseline](../output/20261221_103515_retro-baseline-fit-ring_a5e2/validation.json) và [bản chạy lại](../output/20261221_103759_retro-candidate-fit-ring_162a/validation.json). Cùng blend nguồn, profile, kích thước mục tiêu và độ phân giải. So trực tiếp các check vì job nguồn không có silhouette định lượng. Không mất check PASS, không đổi kích thước bao, số tam giác hay trạng thái. Baseline dùng source tại `415ccfe` với chỉnh sửa tương thích Blender đang có trong checkout.
- Bambu Studio 02.08.02.61 đọc đủ 49.518 mặt trong cả bốn định dạng xuất của Flower, 2.028 mặt của STL vòng thử J23 và 58.080 mặt của A1 coupon SpinBic. Đã kiểm tra đọc file qua CLI. Flower và coupon SpinBic vẫn cần review, gồm cảnh báo hướng in hoặc độ dày thành. Chưa slice hay in thử các mẫu này.

## Đưa bài học vào workflow cho job sau

- [Quy trình chạy job](../prompt.md#workflow-cho-job-in-moi-va-vong-sua) được liên kết từ AGENTS.md. Prompt sinh bởi CLI đưa các phép đo lòng kín, điểm kiểm tra sau Boolean/bevel/remesh và cách đọc chẩn đoán theo part vào bước dựng. [Skill kiểm tra lưới](../.agents/skills/mesh-printability-validation/SKILL.md).
- Bàn giao IDE chạy `--script` với profile và spec đã chọn. Test đặt một `model.blend` cũ cạnh source và xác nhận CLI chạy source trong job mới, có prompt đối chiếu sáu ảnh. Test với adapter mô phỏng xác nhận lỗi kích thước ở vòng đầu đi vào prompt sửa và vòng kế tiếp đạt kích thước đích.
- Chạy lại cùng mẫu [Flower](../output/20261221_104641_workflow-check-flower_21c9/validation.json) và [vòng J23](../output/20261221_104641_workflow-check-fit-ring_9847/validation.json) với cùng profile, blend và độ phân giải. Cả hai giữ nguyên các kết quả kiểm tra, kích thước, số tam giác và trạng thái so với lần chạy trước. Phép thử adapter mô phỏng dùng hình học tạo sẵn để kiểm tra luồng sửa. [Kết quả benchmark lần cập nhật workflow](../output/benchmarks/20261221_workflow_benchmark_report.md).

## Một project Bambu A1 cho mỗi job mới

- Ba file model được xuất là `model.blend`, `model.stl` và `model-bambu-a1.3mf`. Job một màu và nhiều màu dùng cùng đường xuất. Bằng chứng kiểm tra nằm trong report, validation, previews và logs.
- Studio 02.08.02.61 mở lại project và đọc đúng số mặt của [mẫu một màu](../output/20261221_105339_a1-only-mono_386d/logs/studio-open.log), [hai part hai màu](../output/20261221_105339_a1-only-two-part_ad9a/logs/studio-open.log) và [Flower](../output/20261221_105339_a1-only-flower_1262/logs/studio-open.log). Slice trực tiếp cả ba project xác nhận A1 0,4 mm, lớp 0,20 mm, Generic PETG, Textured PEI Plate và nhiệt đầu phun 255°C theo preset cài sẵn. Toolpath dùng đủ màu có trên mỗi mẫu.
- Mẫu một màu và hai part slice sạch. Flower slice xong, có cảnh báo vùng nhô cần support và giữ trạng thái NEEDS_REVIEW. [Kết quả Flower](../output/20261221_105339_a1-only-flower_1262/logs/studio.json).
- Bộ benchmark đạt 8/8 và unit test đạt. Ca hồi quy kiểm tra chỉ có một project 3MF, phát hiện khi Studio dùng sai nhiệt độ và khi một màu không có đường in. [Kết quả benchmark](../output/benchmarks/20261221_a1_single_project_benchmark_report.md).
