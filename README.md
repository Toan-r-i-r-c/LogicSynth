# LogicSynth — Trình tổng hợp mạch logic tổ hợp (Đề tài 35)

Ứng dụng web và thư viện Python thuần (chỉ dùng thư viện chuẩn) hiện thực toàn bộ nội dung báo cáo **LogicSynth — Đề tài số 35, Học phần Toán rời rạc**.

## Tính năng chính

- **Đầu vào đa dạng**: Minterm / Maxterm (kèm Don't-care), Bảng chân lý tương tác (bấm đổi `0 → 1 → -`), Biểu thức logic (một hoặc nhiều đầu ra, hỗ trợ `¬ ! ' ∧ ∨ ⊕ → ↔ ↑ ↓`, viết liền `ab'c`), và tệp Espresso `.pla`.
- **Thuật toán lõi (`logicsynth/`)**:
  - `cube.py`, `boolfunc.py`: biểu diễn cube `(care, value)` và bảng chân lý `2ⁿ` bit bằng số nguyên lớn.
  - `parser.py`: bộ phân tích cú pháp đệ quy xuống LL(1), báo lỗi kèm vị trí, tính giá trị song song bit.
  - `qm.py`: Quine–McCluskey dùng bảng băm (Thuật toán 1, kỳ vọng `O(n·3ⁿ)`) kèm bản Thuật toán 6.1 để so sánh và bảng gộp từng bước.
  - `cover.py`: rút gọn bảng phủ (thiết yếu, cột trội, hàng bị trội), phương pháp Petrick liệt kê mọi dạng tối thiểu tương đương, Nhánh cận có chứng nhận (tập cột độc lập, đối ngẫu LP tham lam, cận Lagrange ở gốc), và tham lam Chvátal (`H(d)`).
  - `minimize.py`: tối thiểu hóa SOP, POS (De Morgan trên `f̄`), và nhiều đầu ra dùng chung cổng (MO-prime).
  - `netlist.py`: DAG cổng, ánh xạ công nghệ **AON / chỉ NAND / chỉ NOR**, tách cây cân bằng theo `max_fanin`, khử cặp đảo, băm cấu trúc, xóa cổng thừa, mô phỏng trễ đơn vị.
  - `verify.py`: kiểm chứng vét cạn song song bit trên toàn bộ `2ⁿ` tổ hợp.
  - `kmap.py`, `schematic.py`, `verilog.py`: sinh SVG bìa Karnaugh (tới 6 biến), sơ đồ mạch chuẩn ANSI/IEEE, và Verilog cấu trúc kèm testbench vét cạn.
  - `hazard.py`, `waveform.py`: phát hiện hazard tĩnh-1 (Định lý Eichelberger 2.10), tổng hợp SOP không chạy đua, mô phỏng và vẽ dạng sóng xung nhiễu.
- **Hình thức hóa Lean 4 (`lean/LogicSynth.lean`)**: chứng minh máy kiểm chứng các định lý ở Bảng 4.1 (không dùng Mathlib, không có `sorry`).
- **Giao diện web (`web/`)**: tự động phát hiện máy chủ **FastAPI**; khi triển khai tĩnh (GitHub Pages), tự động chạy chính mã Python lõi trong trình duyệt qua **Pyodide WebAssembly**.

## Cấu trúc thư mục

```text
logicsynth/       # Thư viện lõi Python thuần (stdlib only) + CLI
logicsynth_api/   # Lớp dịch vụ thuần dict→dict và REST API FastAPI
web/              # Giao diện web tĩnh (HTML/CSS/JS, 6 thẻ kết quả + Thực nghiệm + Lean 4)
lean/             # Hình thức hóa Lean 4 (LogicSynth.lean)
data/mcnc/        # Tệp mạch chuẩn MCNC mẫu (xor5.pla, rd53.pla)
tests/            # Bộ kiểm thử đơn vị, đối chứng vét cạn, thuộc tính và fuzz API
bench/            # Script chạy lại thực nghiệm (SEED = 20261216)
.github/workflows # CI tự động kiểm thử & triển khai GitHub Pages
```

## Cài đặt và chạy

### 1. Chạy cục bộ bằng FastAPI

```bash
pip install -r requirements.txt
uvicorn logicsynth_api.app:app --port 8000
# Mở http://localhost:8000
```

### 2. Chạy bằng Docker

```bash
docker build -t logicsynth .
docker run -p 8000:8000 logicsynth
```

### 3. Giao diện dòng lệnh (CLI)

```bash
python3 -m logicsynth.cli -n 4 -m 0,1,4-7,13-15
python3 -m logicsynth.cli -e "s = a^b^c; co = ab+ac+bc" --single-letter --library nor
python3 -m logicsynth.cli --pla data/mcnc/rd53.pla --verilog rd53.v --testbench tb_rd53.v
python3 -m logicsynth.cli -n 4 -m 1,3,5,7,9 -d 10-15 --form POS
```

### 4. Kiểm thử, thực nghiệm và Lean 4

```bash
make test    # Chạy bộ kiểm thử unittest
make bench   # Chạy benchmark bảng băm vs Thuật toán 6.1, kiểm chứng T_n và mạch MCNC
make lean    # Kiểm tra tệp lean/LogicSynth.lean (yêu cầu cài Lean 4 / lake)
```

## Triển khai GitHub Pages (miễn phí, không cần máy chủ)

Kho đã có sẵn workflow `.github/workflows/ci.yml`. Sau khi đẩy lên nhánh `main`, bật **Settings → Pages → Source: GitHub Actions** để triển khai bản web tĩnh chạy trực tiếp bằng Pyodide WASM.
