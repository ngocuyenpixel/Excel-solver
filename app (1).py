"""
app.py - Website "Gia sư Excel AI" (Streamlit).

Sinh viên tải file Excel bài tập lên (hoặc chỉ gõ đề bài), rồi trò chuyện với gia sư AI.
Khóa API và mật khẩu được đặt trong mục Secrets của Streamlit, KHÔNG ghi vào code.
"""

import os

import streamlit as st

from ai_tutor import MODEL_MAC_DINH, hoi_gia_su
from excel_reader import doc_file_excel

SO_CAU_HOI_TOI_DA = 30   # giới hạn mỗi phiên để tránh tốn tiền ngoài ý muốn

st.set_page_config(page_title="Gia sư Excel AI", page_icon="📊", layout="centered")


def lay_bi_mat(ten):
    """Lấy giá trị từ Streamlit Secrets, nếu không có thì thử biến môi trường."""
    try:
        return str(st.secrets[ten])
    except Exception:  # noqa: BLE001
        return os.environ.get(ten, "")


# -------------------------------------------------------- MẬT KHẨU (nếu có đặt)
mat_khau = lay_bi_mat("APP_PASSWORD")
if mat_khau and not st.session_state.get("da_dang_nhap"):
    st.title("📊 Gia sư Excel AI")
    nhap = st.text_input("Nhập mật khẩu để sử dụng", type="password")
    if nhap:
        if nhap == mat_khau:
            st.session_state["da_dang_nhap"] = True
            st.rerun()
        else:
            st.error("Sai mật khẩu.")
    st.stop()

api_key = lay_bi_mat("ANTHROPIC_API_KEY")
if not api_key:
    st.title("📊 Gia sư Excel AI")
    st.error("Chưa cài khóa API. Hãy thêm ANTHROPIC_API_KEY vào mục Secrets (xem HUONG_DAN.md).")
    st.stop()

model = lay_bi_mat("MODEL") or MODEL_MAC_DINH

# Import muộn để màn hình báo lỗi ở trên hiện được ngay cả khi thiếu thư viện
import anthropic  # noqa: E402

client = anthropic.Anthropic(api_key=api_key)

# ------------------------------------------------------------- TRẠNG THÁI
st.session_state.setdefault("api_tin_nhan", [])   # lịch sử theo định dạng API
st.session_state.setdefault("hien_thi", [])       # lịch sử để vẽ lên màn hình
st.session_state.setdefault("file_info", None)    # nội dung file Excel đã đọc


def bat_dau_lai():
    st.session_state["api_tin_nhan"] = []
    st.session_state["hien_thi"] = []


# ---------------------------------------------------------------- THANH BÊN
with st.sidebar:
    st.header("📁 File bài tập")
    file = st.file_uploader("Tải file Excel (.xlsx, .xlsm)", type=["xlsx", "xlsm"])
    st.caption("File .xls cũ: mở bằng Excel, chọn Save As > .xlsx rồi tải lại.")
    if st.button("🔄 Bắt đầu cuộc trò chuyện mới"):
        bat_dau_lai()
        st.rerun()

if file is not None:
    dau_vet = (file.name, file.size)
    if not st.session_state["file_info"] or st.session_state["file_info"]["dau_vet"] != dau_vet:
        try:
            thong_tin = doc_file_excel(file.getvalue())
            thong_tin["dau_vet"] = dau_vet
            st.session_state["file_info"] = thong_tin
            bat_dau_lai()            # file mới thì bắt đầu hội thoại mới
        except Exception as loi:  # noqa: BLE001
            st.session_state["file_info"] = None
            st.sidebar.error(f"Không đọc được file: {loi}")
else:
    st.session_state["file_info"] = None

thong_tin = st.session_state["file_info"]

# ---------------------------------------------------------------- GIAO DIỆN
st.title("📊 Gia sư Excel AI")
st.write(
    "Tải file bài tập Excel lên (hoặc gõ thẳng đề bài). Gia sư sẽ **đọc hiểu đề**, "
    "**hướng dẫn từng bước thao tác trên Excel** và giải thích vì sao làm vậy."
)

if thong_tin:
    for ghi_chu in thong_tin["ghi_chu"]:
        st.warning(ghi_chu)
    with st.expander(f"Gia sư đã đọc file ({thong_tin['so_sheet']} sheet)"):
        st.text(thong_tin["van_ban"][:6000] + ("\n..." if len(thong_tin["van_ban"]) > 6000 else ""))

for tin in st.session_state["hien_thi"]:
    with st.chat_message(tin["vai"]):
        st.markdown(tin["noi_dung"])

cau_hoi = None
if thong_tin and not st.session_state["hien_thi"]:
    if st.button("🔍 Phân tích bài tập này và hướng dẫn giải", type="primary"):
        cau_hoi = ("Hãy đọc file Excel của tôi, cho biết đề bài yêu cầu gì, "
                   "rồi hướng dẫn tôi giải từng bước trên Excel.")

go = st.chat_input("Hỏi gia sư (ví dụ: ý b làm thế nào? / tại sao công thức này sai?)")
cau_hoi = cau_hoi or go

if cau_hoi:
    so_da_hoi = sum(1 for t in st.session_state["hien_thi"] if t["vai"] == "user")
    if so_da_hoi >= SO_CAU_HOI_TOI_DA:
        st.warning("Cuộc trò chuyện này đã dài. Hãy bấm 'Bắt đầu cuộc trò chuyện mới' ở thanh bên.")
        st.stop()

    with st.chat_message("user"):
        st.markdown(cau_hoi)
    st.session_state["hien_thi"].append({"vai": "user", "noi_dung": cau_hoi})

    ban_sao = list(st.session_state["api_tin_nhan"])   # để khôi phục nếu lỗi giữa chừng
    st.session_state["api_tin_nhan"].append({"role": "user", "content": cau_hoi})

    with st.chat_message("assistant"):
        with st.spinner("Gia sư đang đọc và suy nghĩ..."):
            try:
                tra_loi = hoi_gia_su(
                    client, model, st.session_state["api_tin_nhan"],
                    noi_dung_file=thong_tin["van_ban"] if thong_tin else "",
                )
            except anthropic.AuthenticationError:
                tra_loi = "⚠️ Khóa API không hợp lệ. Hãy kiểm tra lại mục Secrets."
                st.session_state["api_tin_nhan"] = ban_sao
            except anthropic.RateLimitError:
                tra_loi = "⚠️ Đang quá tải hoặc hết hạn mức. Hãy thử lại sau ít phút."
                st.session_state["api_tin_nhan"] = ban_sao
            except anthropic.APIError as loi:
                tra_loi = f"⚠️ Lỗi khi gọi AI: {loi}"
                st.session_state["api_tin_nhan"] = ban_sao
        st.markdown(tra_loi)
    st.session_state["hien_thi"].append({"vai": "assistant", "noi_dung": tra_loi})
