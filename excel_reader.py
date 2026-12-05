"""
excel_reader.py - Đọc file Excel BẤT KỲ thành văn bản để AI hiểu.

Lấy: tên sheet, từng ô có dữ liệu (giá trị hoặc công thức kèm kết quả),
ô gộp, ghi chú (comment), cấu hình Solver đã lưu trong file, số biểu đồ/hình ảnh.
"""

import io

from openpyxl import load_workbook

TOI_DA_O_MOI_SHEET = 3000
TOI_DA_KY_TU = 80000


def _chuoi(v):
    """Hiển thị 1 giá trị ô gọn gàng."""
    if isinstance(v, str):
        v = v.replace("\n", " ⏎ ")
        return f'"{v}"'
    if isinstance(v, float):
        return f"{v:.10g}"
    return str(v)


def doc_file_excel(noi_dung_bytes):
    """Trả về dict: {'van_ban': str, 'ghi_chu': [str], 'so_sheet': int}."""
    wb_ct = load_workbook(io.BytesIO(noi_dung_bytes), data_only=False)
    wb_gt = load_workbook(io.BytesIO(noi_dung_bytes), data_only=True)

    dong_kq, ghi_chu = [], []
    tong_ky_tu = 0
    bi_cat = False

    for ws in wb_ct.worksheets:
        ws_gt = wb_gt[ws.title]
        trang_thai = "" if ws.sheet_state == "visible" else f" [{ws.sheet_state}]"
        dong_kq.append(f"=== SHEET: {ws.title}{trang_thai} (vùng dữ liệu {ws.dimensions}) ===")

        if ws.merged_cells.ranges:
            gop = ", ".join(str(r) for r in list(ws.merged_cells.ranges)[:30])
            dong_kq.append(f"Ô gộp: {gop}")

        so_o = 0
        chua_co_gia_tri = 0
        for hang in ws.iter_rows():
            cac_o = []
            for o in hang:
                if o.value is None:
                    continue
                so_o += 1
                if so_o > TOI_DA_O_MOI_SHEET:
                    break
                if isinstance(o.value, str) and o.value.startswith("="):
                    gt = ws_gt[o.coordinate].value
                    if gt is None:
                        chua_co_gia_tri += 1
                        cac_o.append(f"{o.coordinate}: {o.value} → (chưa có kết quả lưu)")
                    else:
                        cac_o.append(f"{o.coordinate}: {o.value} → {_chuoi(gt)}")
                else:
                    cac_o.append(f"{o.coordinate}: {_chuoi(o.value)}")
                if o.comment:
                    cac_o.append(f"[ghi chú tại {o.coordinate}: {o.comment.text.strip()}]")
            if cac_o:
                dong = " | ".join(cac_o)
                tong_ky_tu += len(dong)
                if tong_ky_tu > TOI_DA_KY_TU:
                    bi_cat = True
                    break
                dong_kq.append(dong)
            if so_o > TOI_DA_O_MOI_SHEET:
                bi_cat = True
                break
        if bi_cat:
            dong_kq.append("(... đã cắt bớt vì file quá lớn ...)")
            ghi_chu.append("File lớn nên chỉ đọc được phần đầu. Hãy tách bài tập thành file nhỏ hơn.")
            break

        if chua_co_gia_tri:
            ghi_chu.append(f"Sheet '{ws.title}' có {chua_co_gia_tri} công thức chưa có kết quả lưu sẵn "
                           "(hãy mở file bằng Excel và lưu lại để có kết quả).")
        n_bieu_do = len(getattr(ws, "_charts", []))
        n_hinh = len(getattr(ws, "_images", []))
        if n_bieu_do or n_hinh:
            dong_kq.append(f"(Sheet có {n_bieu_do} biểu đồ và {n_hinh} hình ảnh - AI KHÔNG đọc được nội dung này)")
            ghi_chu.append(f"Sheet '{ws.title}' có biểu đồ/hình ảnh mà Gia sư không đọc được.")

    # Cấu hình Solver đã lưu sẵn trong file (nếu sinh viên từng chạy Solver)
    solver = []
    try:
        for ten, dn in wb_ct.defined_names.items():
            if ten.lower().startswith("solver_"):
                solver.append(f"{ten} = {dn.attr_text}")
        for ws in wb_ct.worksheets:
            for ten, dn in ws.defined_names.items():
                if ten.lower().startswith("solver_"):
                    solver.append(f"[{ws.title}] {ten} = {dn.attr_text}")
    except Exception:  # noqa: BLE001 - phần phụ, lỗi cũng không sao
        pass
    if solver:
        dong_kq.append("=== CẤU HÌNH SOLVER ĐÃ LƯU TRONG FILE ===")
        dong_kq.extend(solver[:40])

    return {
        "van_ban": "\n".join(dong_kq),
        "ghi_chu": ghi_chu,
        "so_sheet": len(wb_ct.worksheets),
    }
