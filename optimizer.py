"""
optimizer.py - Bộ giải quy hoạch tuyến tính / nguyên TỔNG QUÁT.

AI đọc đề bài rồi mô tả bài toán dưới dạng dữ liệu; file này giải bằng SciPy
(chính xác, không "tính nhẩm"). Hỗ trợ: max/min, ràng buộc <=, >=, =,
cận biến, biến nguyên. Với bài liên tục còn trả giá ẩn và chi phí quy giảm.
"""

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp

EPS = 1e-7


def _r(v):
    return round(float(v), 6) + 0.0   # +0.0 để tránh hiện -0.0


def giai_toi_uu(sense, variables, objective, constraints):
    """
    sense        : "max" hoặc "min"
    variables    : [{"name": str, "lower": số (mặc định 0), "upper": số hoặc None, "integer": bool}]
    objective    : [hệ số hàm mục tiêu cho từng biến]
    constraints  : [{"name": str, "coefficients": [..], "operator": "<="|">="|"=", "rhs": số}]
    """
    n = len(variables)
    if sense not in ("max", "min"):
        return {"status": "error", "message": "sense phải là 'max' hoặc 'min'."}
    if n == 0 or len(objective) != n:
        return {"status": "error", "message": "Số hệ số hàm mục tiêu phải bằng số biến."}
    for ct in constraints:
        if len(ct.get("coefficients", [])) != n:
            return {"status": "error",
                    "message": f"Ràng buộc '{ct.get('name')}' có số hệ số khác số biến ({n})."}
        if ct.get("operator") not in ("<=", ">=", "="):
            return {"status": "error",
                    "message": f"Ràng buộc '{ct.get('name')}' có operator không hợp lệ."}

    dau = -1.0 if sense == "max" else 1.0      # linprog/milp luôn cực tiểu hóa
    c = dau * np.array(objective, dtype=float)
    lb = np.array([v.get("lower", 0) if v.get("lower") is not None else 0 for v in variables], dtype=float)
    ub = np.array([np.inf if v.get("upper") is None else v["upper"] for v in variables], dtype=float)
    nguyen = np.array([1 if v.get("integer") else 0 for v in variables])
    co_nguyen = bool(nguyen.any())

    A = np.array([ct["coefficients"] for ct in constraints], dtype=float).reshape(len(constraints), n)
    rhs = np.array([ct["rhs"] for ct in constraints], dtype=float)
    toan_tu = [ct["operator"] for ct in constraints]

    if co_nguyen:
        can_duoi = np.array([r if t in (">=", "=") else -np.inf for t, r in zip(toan_tu, rhs)])
        can_tren = np.array([r if t in ("<=", "=") else np.inf for t, r in zip(toan_tu, rhs)])
        kwargs = {}
        if len(constraints):
            kwargs["constraints"] = LinearConstraint(A, can_duoi, can_tren)
        res = milp(c=c, integrality=nguyen, bounds=Bounds(lb, ub), **kwargs)
    else:
        hang_ub = [i for i, t in enumerate(toan_tu) if t in ("<=", ">=")]
        hang_eq = [i for i, t in enumerate(toan_tu) if t == "="]
        A_ub = np.array([A[i] if toan_tu[i] == "<=" else -A[i] for i in hang_ub]).reshape(len(hang_ub), n)
        b_ub = np.array([rhs[i] if toan_tu[i] == "<=" else -rhs[i] for i in hang_ub])
        res = linprog(
            c,
            A_ub=A_ub if len(hang_ub) else None, b_ub=b_ub if len(hang_ub) else None,
            A_eq=A[hang_eq] if len(hang_eq) else None, b_eq=rhs[hang_eq] if len(hang_eq) else None,
            bounds=list(zip(lb, [None if np.isinf(u) else u for u in ub])),
            method="highs",
        )

    if res.status != 0:
        ten = {2: "infeasible", 3: "unbounded"}.get(res.status, "error")
        gioi_thieu = {
            "infeasible": "Không có phương án nào thỏa mọi ràng buộc (vô nghiệm).",
            "unbounded": "Hàm mục tiêu có thể tăng/giảm vô hạn (không giới hạn); có thể thiếu ràng buộc.",
        }.get(ten, str(res.message))
        return {"status": ten, "message": gioi_thieu}

    x = np.array(res.x, dtype=float)
    if co_nguyen:
        x = np.where(nguyen == 1, np.round(x), x)
    x = np.where(np.abs(x) < 1e-9, 0.0, x)
    z = float(np.array(objective, dtype=float) @ x)
    hoat_dong = A @ x if len(constraints) else np.array([])

    # Phân tích độ nhạy (chỉ có nghĩa với bài toán liên tục)
    gia_an = [None] * len(constraints)
    chi_phi_quy_giam = [None] * n
    if not co_nguyen:
        if len(constraints):
            for k, i in enumerate(hang_ub):
                m = res.ineqlin.marginals[k]
                gia_an[i] = dau * m if toan_tu[i] == "<=" else -dau * m
            for k, i in enumerate(hang_eq):
                gia_an[i] = dau * res.eqlin.marginals[k]
        chi_phi_quy_giam = list(dau * (res.lower.marginals + res.upper.marginals))

    ds_bien = []
    for i, v in enumerate(variables):
        ds_bien.append({
            "name": v.get("name", f"x{i+1}"),
            "value": _r(x[i]),
            "reduced_cost": None if chi_phi_quy_giam[i] is None else _r(chi_phi_quy_giam[i]),
        })

    ds_rb = []
    for i, ct in enumerate(constraints):
        t = ct["operator"]
        du = rhs[i] - hoat_dong[i] if t == "<=" else hoat_dong[i] - rhs[i] if t == ">=" else 0.0
        ds_rb.append({
            "name": ct.get("name", f"rb{i+1}"),
            "operator": t,
            "activity": _r(hoat_dong[i]),
            "rhs": _r(rhs[i]),
            "slack": _r(du),
            "binding": bool(abs(du) < EPS),
            "shadow_price": None if gia_an[i] is None else _r(gia_an[i]),
        })

    ket_qua = {
        "status": "optimal",
        "sense": sense,
        "objective_value": _r(z),
        "variables": ds_bien,
        "constraints": ds_rb,
    }
    if co_nguyen:
        ket_qua["note"] = "Bài toán có biến nguyên nên không có giá ẩn / chi phí quy giảm."
    return ket_qua
