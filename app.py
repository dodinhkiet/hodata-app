"""
app.py — Hệ thống Gợi ý Sản phẩm & Tối ưu Tồn kho
Công ty Cổ phần Đồng Tâm Hodata
"""

import streamlit as st
import pandas as pd
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'modules'))

from data_loader import load_data, load_uploaded_data, get_overview_stats
from recommendation import build_models
from inventory import build_abcxyz, calculate_safety_stock_rop
from forecast import evaluate_models, forecast_next_week

# ==========================================
# CẤU HÌNH TRANG
# ==========================================
st.set_page_config(
    page_title="Hodata - Gợi ý SP & Tối ưu Tồn kho",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==========================================
# CUSTOM CSS
# ==========================================
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@300;400;500;600;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Be Vietnam Pro', sans-serif;
    }
    
    .main-header {
        background: linear-gradient(135deg, #1e3a5f 0%, #2d5f8a 50%, #3a7bc8 100%);
        padding: 1.5rem 2rem;
        border-radius: 12px;
        margin-bottom: 1.5rem;
        color: white;
    }
    .main-header h1 {
        margin: 0;
        font-size: 1.6rem;
        font-weight: 700;
        letter-spacing: -0.5px;
    }
    .main-header p {
        margin: 0.3rem 0 0 0;
        font-size: 0.85rem;
        opacity: 0.85;
    }
    
    .kpi-card {
        background: white;
        border-radius: 10px;
        padding: 1.2rem 1rem;
        border-left: 4px solid #2d5f8a;
        box-shadow: 0 1px 3px rgba(0,0,0,0.08);
        text-align: center;
    }
    .kpi-card .kpi-value {
        font-size: 1.5rem;
        font-weight: 700;
        color: #1e3a5f;
        margin: 0.3rem 0;
    }
    .kpi-card .kpi-label {
        font-size: 0.75rem;
        color: #6b7280;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #f8fafc 0%, #e2e8f0 100%);
    }
    
    .alert-red { border-left-color: #ef4444 !important; }
    .alert-orange { border-left-color: #f59e0b !important; }
    .alert-green { border-left-color: #10b981 !important; }
    .alert-blue { border-left-color: #3b82f6 !important; }
    
    .data-info {
        background: #f0f9ff;
        border: 1px solid #bae6fd;
        border-radius: 8px;
        padding: 0.6rem 1rem;
        font-size: 0.8rem;
        color: #0369a1;
        margin-bottom: 1rem;
    }
    
    footer {visibility: hidden;}
    
    .stTabs [data-baseweb="tab-list"] { gap: 8px; }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px 8px 0 0;
        padding: 8px 20px;
        font-weight: 500;
    }
</style>
""", unsafe_allow_html=True)


# ==========================================
# SESSION STATE
# ==========================================
def init_session_state():
    defaults = {
        'data': None, 'models': None, 'abcxyz': None,
        'df_rop': None, 'forecast_summary': None,
        'best_models': None, 'df_forecast': None,
        'data_loaded': False
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def load_and_process(data):
    with st.spinner("Đang xây dựng mô hình gợi ý sản phẩm..."):
        st.session_state.models = build_models(data)
    with st.spinner("Đang phân loại ABC-XYZ..."):
        st.session_state.abcxyz = build_abcxyz(data)
    with st.spinner("Đang tính Safety Stock & ROP..."):
        st.session_state.df_rop = calculate_safety_stock_rop(data, st.session_state.abcxyz)
    with st.spinner("Đang đánh giá mô hình dự báo..."):
        st.session_state.forecast_summary, st.session_state.best_models = evaluate_models(
            data, st.session_state.abcxyz
        )
    with st.spinner("Đang dự báo tuần tiếp theo..."):
        st.session_state.df_forecast = forecast_next_week(
            data, st.session_state.abcxyz, st.session_state.best_models
        )
    st.session_state.data = data
    st.session_state.data_loaded = True


# ==========================================
# SIDEBAR
# ==========================================
def render_sidebar():
    with st.sidebar:
        # Logo
        logo_path = os.path.join(os.path.dirname(__file__), 'assets', 'logo.jpg')
        if os.path.exists(logo_path):
            st.image(logo_path, use_container_width=True)
        
        st.markdown("""
        <div style="text-align: center; padding: 0 0 0.5rem 0;">
            <h1 style="margin: 0; font-size: 1rem; color: #1e3a5f;">ĐỒNG TÂM HODATA</h1>
            <p style="font-size: 0.65rem; color: #64748b; margin: 0;">
                Gợi ý Sản phẩm & Tối ưu Tồn kho
            </p>
        </div>
        """, unsafe_allow_html=True)

        st.divider()

        # Upload
        st.markdown("##### 📂 Dữ liệu")
        uploaded_file = st.file_uploader(
            "Upload file Excel đã xử lý",
            type=['xlsx'],
            help="File cần có 3 sheet: Ban_Hang, Danh_Muc_SP, Ton_Kho"
        )

        if uploaded_file is not None:
            data, msg = load_uploaded_data(uploaded_file)
            if data is not None:
                load_and_process(data)
                st.success("Đã cập nhật dữ liệu!")
            else:
                st.error(msg)

        if not st.session_state.data_loaded:
            default_path = os.path.join(os.path.dirname(__file__), 'data', 'Du_lieu_da_xu_ly.xlsx')
            if os.path.exists(default_path):
                data = load_data(default_path)
                load_and_process(data)
            else:
                st.warning("Không tìm thấy file dữ liệu. Vui lòng upload.")
                return None

        if st.session_state.data_loaded:
            stats = get_overview_stats(st.session_state.data)
            st.markdown(f"""
            <div class="data-info">
                📅 <strong>Dữ liệu:</strong> {stats['date_min'].strftime('%m/%Y')} – {stats['date_max'].strftime('%m/%Y')}<br>
                📊 {stats['total_orders']:,} đơn | {stats['total_sku']:,} SKU
            </div>
            """, unsafe_allow_html=True)

        st.divider()

        st.markdown("##### 🧭 Điều hướng")
        page = st.radio(
            "Chọn trang:",
            ["🏠 Tổng quan", "🔄 Gợi ý sản phẩm", "📦 Quản lý tồn kho", "ℹ️ Giới thiệu"],
            label_visibility="collapsed"
        )
        return page
    return None


def render_no_data():
    st.markdown("""
    <div class="main-header">
        <h1>📦 Hệ thống Gợi ý Sản phẩm & Tối ưu Tồn kho</h1>
        <p>Công ty Cổ phần Đồng Tâm Hodata</p>
    </div>
    """, unsafe_allow_html=True)
    st.info("👈 Vui lòng upload file dữ liệu Excel ở thanh bên trái để bắt đầu.")


# ==========================================
# MAIN
# ==========================================
def main():
    init_session_state()
    page = render_sidebar()

    if not st.session_state.data_loaded:
        render_no_data()
        return

    if page == "🏠 Tổng quan":
        from views.page_tong_quan import render as render_page
        render_page(st.session_state.data)
    elif page == "🔄 Gợi ý sản phẩm":
        from views.page_goi_y import render as render_page
        render_page(st.session_state.data, st.session_state.models)
    elif page == "📦 Quản lý tồn kho":
        from views.page_ton_kho import render as render_page
        render_page(
            st.session_state.data, st.session_state.abcxyz,
            st.session_state.df_rop, st.session_state.forecast_summary,
            st.session_state.best_models, st.session_state.df_forecast
        )
    elif page == "ℹ️ Giới thiệu":
        from views.page_gioi_thieu import render as render_page
        render_page()


if __name__ == "__main__":
    main()