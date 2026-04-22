"""
data_loader.py — Đọc, validate và xử lý dữ liệu cho Streamlit App
Công ty Cổ phần Đồng Tâm Hodata
"""

import pandas as pd
import numpy as np
import streamlit as st

# ==========================================
# CẤU TRÚC FILE EXPECTED
# ==========================================
REQUIRED_SHEETS = ['Ban_Hang', 'Danh_Muc_SP', 'Ton_Kho']

REQUIRED_COLUMNS = {
    'Ban_Hang': [
        'Mã đơn hàng', 'Ngày tạo đơn', 'Tên khách hàng',
        'Tên sản phẩm', 'Số lượng sản phẩm', 'Giá sản phẩm',
        'Tổng tiền hàng', 'Mã SKU', 'Tháng', 'Năm', 'Lợi nhuận'
    ],
    'Danh_Muc_SP': [
        'Mã SKU', 'Tên sản phẩm', 'Nhãn hiệu', 'Giá bán',
        'Loại SP', 'Danh mục'
    ],
    'Ton_Kho': [
        'SKU', 'Tồn kho', 'Giá bán', 'Giá vốn', 'Giá trị tồn'
    ]
}


# ==========================================
# HÀM VALIDATE FILE
# ==========================================
def validate_file(uploaded_file):
    """
    Kiểm tra file Excel upload có đúng format không.
    Returns: (is_valid, error_message)
    """
    try:
        xls = pd.ExcelFile(uploaded_file)
    except Exception:
        return False, "Không thể đọc file. Vui lòng upload file Excel (.xlsx)"

    # Kiểm tra sheets
    missing_sheets = [s for s in REQUIRED_SHEETS if s not in xls.sheet_names]
    if missing_sheets:
        return False, f"Thiếu sheet: {', '.join(missing_sheets)}. File cần có 3 sheet: {', '.join(REQUIRED_SHEETS)}"

    # Kiểm tra cột trong từng sheet
    for sheet, required_cols in REQUIRED_COLUMNS.items():
        df = pd.read_excel(xls, sheet_name=sheet, nrows=0)
        missing_cols = [c for c in required_cols if c not in df.columns]
        if missing_cols:
            return False, f"Sheet '{sheet}' thiếu cột: {', '.join(missing_cols)}"

    return True, "OK"


# ==========================================
# HÀM ĐỌC DỮ LIỆU
# ==========================================
@st.cache_data
def load_data(file_path):
    """
    Đọc dữ liệu từ file Excel đã xử lý.
    Trả về dict chứa 3 DataFrame.
    """
    df_sales = pd.read_excel(file_path, sheet_name='Ban_Hang')
    df_catalog = pd.read_excel(file_path, sheet_name='Danh_Muc_SP')
    df_inventory = pd.read_excel(file_path, sheet_name='Ton_Kho')

    # Đảm bảo Ngày tạo đơn là datetime
    if not pd.api.types.is_datetime64_any_dtype(df_sales['Ngày tạo đơn']):
        df_sales['Ngày tạo đơn'] = pd.to_datetime(
            df_sales['Ngày tạo đơn'], format='%d/%m/%Y %H:%M', errors='coerce'
        )

    return {
        'sales': df_sales,
        'catalog': df_catalog,
        'inventory': df_inventory
    }


def load_uploaded_data(uploaded_file):
    """
    Đọc dữ liệu từ file upload (BytesIO).
    Validate trước khi đọc.
    """
    is_valid, msg = validate_file(uploaded_file)
    if not is_valid:
        return None, msg

    df_sales = pd.read_excel(uploaded_file, sheet_name='Ban_Hang')
    df_catalog = pd.read_excel(uploaded_file, sheet_name='Danh_Muc_SP')
    df_inventory = pd.read_excel(uploaded_file, sheet_name='Ton_Kho')

    if not pd.api.types.is_datetime64_any_dtype(df_sales['Ngày tạo đơn']):
        df_sales['Ngày tạo đơn'] = pd.to_datetime(
            df_sales['Ngày tạo đơn'], format='%d/%m/%Y %H:%M', errors='coerce'
        )

    data = {
        'sales': df_sales,
        'catalog': df_catalog,
        'inventory': df_inventory
    }

    return data, "OK"


# ==========================================
# HÀM TÍNH TOÁN CHỈ SỐ TỔNG QUAN
# ==========================================
def get_overview_stats(data):
    """Tính các KPI tổng quan từ dữ liệu."""
    df_sales = data['sales']
    df_catalog = data['catalog']
    df_inventory = data['inventory']

    stats = {
        'total_revenue': df_sales['Tổng tiền hàng'].sum(),
        'total_orders': df_sales['Mã đơn hàng'].nunique(),
        'total_customers': df_sales['Tên khách hàng'].nunique(),
        'total_sku': df_catalog['Mã SKU'].nunique(),
        'total_qty': df_sales['Số lượng sản phẩm'].sum(),
        'total_profit': df_sales['Lợi nhuận'].sum(),
        'avg_order_value': df_sales.groupby('Mã đơn hàng')['Tổng tiền hàng'].sum().mean(),
        'profit_margin': df_sales['Lợi nhuận'].sum() / df_sales['Tổng tiền hàng'].sum() * 100,
        'date_min': df_sales['Ngày tạo đơn'].min(),
        'date_max': df_sales['Ngày tạo đơn'].max(),
        'n_months': df_sales.groupby(['Năm', 'Tháng']).ngroups,
        'total_inventory_qty': df_inventory['Tồn kho'].sum(),
        'total_inventory_value': df_inventory['Giá trị tồn'].sum(),
        'sku_out_of_stock': (df_inventory['Tồn kho'] == 0).sum(),
    }

    return stats


# ==========================================
# HÀM LẤY DỮ LIỆU THEO BỘ LỌC
# ==========================================
def filter_sales(data, selected_month='Tất cả', selected_category='Tất cả'):
    """
    Lọc dữ liệu bán hàng theo tháng và danh mục.
    Trả về DataFrame đã lọc.
    """
    df = data['sales'].copy()
    df_catalog = data['catalog']

    # Merge danh mục vào sales
    if 'Danh mục' not in df.columns:
        df = df.merge(df_catalog[['Mã SKU', 'Danh mục']], on='Mã SKU', how='left')

    # Tạo cột Năm_Tháng
    if 'Năm_Tháng' not in df.columns:
        df['Năm_Tháng'] = df['Năm'].astype(str) + '-' + df['Tháng'].astype(str).str.zfill(2)

    # Lọc theo tháng
    if selected_month != 'Tất cả':
        df = df[df['Năm_Tháng'] == selected_month]

    # Lọc theo danh mục
    if selected_category != 'Tất cả':
        df = df[df['Danh mục'] == selected_category]

    return df


def get_month_options(data):
    """Lấy danh sách tháng có trong dữ liệu."""
    df = data['sales']
    months = df['Năm'].astype(str) + '-' + df['Tháng'].astype(str).str.zfill(2)
    return ['Tất cả'] + sorted(months.unique().tolist())


def get_category_options(data):
    """Lấy danh sách danh mục."""
    categories = data['catalog']['Danh mục'].unique().tolist()
    return ['Tất cả'] + sorted(categories)


# ==========================================
# HÀM TỔNG HỢP THEO THỜI GIAN
# ==========================================
def get_monthly_stats(data):
    """Tổng hợp doanh thu, số đơn, SL bán theo tháng."""
    df = data['sales'].copy()
    df['Năm_Tháng'] = df['Năm'].astype(str) + '-' + df['Tháng'].astype(str).str.zfill(2)

    monthly = df.groupby('Năm_Tháng').agg({
        'Tổng tiền hàng': 'sum',
        'Số lượng sản phẩm': 'sum',
        'Mã đơn hàng': 'nunique',
        'Lợi nhuận': 'sum'
    }).reset_index()
    monthly.columns = ['Tháng', 'Doanh thu', 'SL bán', 'Số đơn', 'Lợi nhuận']
    monthly = monthly.sort_values('Tháng')

    return monthly


def get_daily_of_week_stats(data):
    """Tính doanh thu trung bình theo thứ trong tuần."""
    df = data['sales'].copy()
    df['Ngày'] = df['Ngày tạo đơn'].dt.date

    # Tổng doanh thu theo ngày
    daily = df.groupby('Ngày')['Tổng tiền hàng'].sum().reset_index()
    daily['Ngày'] = pd.to_datetime(daily['Ngày'])
    daily['Thứ'] = daily['Ngày'].dt.dayofweek  # 0=Mon, 6=Sun

    # Trung bình theo thứ (chia cho số ngày thực tế)
    avg_by_dow = daily.groupby('Thứ')['Tổng tiền hàng'].mean().reset_index()
    avg_by_dow.columns = ['Thứ', 'Doanh thu TB']

    thu_labels = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN']
    avg_by_dow['Tên thứ'] = avg_by_dow['Thứ'].map(lambda x: thu_labels[x])

    return avg_by_dow


def get_hourly_stats(data):
    """Tính doanh thu trung bình theo khung giờ."""
    df = data['sales'].copy()
    df['Ngày'] = df['Ngày tạo đơn'].dt.date

    # Tổng doanh thu theo ngày + giờ
    hourly = df.groupby(['Ngày', 'Giờ'])['Tổng tiền hàng'].sum().reset_index()

    # Số ngày có dữ liệu
    n_days = df['Ngày'].nunique()

    # Trung bình theo giờ
    avg_by_hour = hourly.groupby('Giờ')['Tổng tiền hàng'].sum().reset_index()
    avg_by_hour['Doanh thu TB'] = avg_by_hour['Tổng tiền hàng'] / n_days
    avg_by_hour = avg_by_hour[['Giờ', 'Doanh thu TB']]

    return avg_by_hour


# ==========================================
# HÀM TOP SẢN PHẨM
# ==========================================
def get_top_sku(data, by='Tổng tiền hàng', top_n=10):
    """Lấy top SKU theo doanh thu hoặc số lượng bán."""
    df = data['sales'].copy()
    df_catalog = data['catalog']

    sku_stats = df.groupby('Mã SKU').agg({
        'Tổng tiền hàng': 'sum',
        'Số lượng sản phẩm': 'sum'
    }).reset_index()

    sku_stats = sku_stats.merge(
        df_catalog[['Mã SKU', 'Tên sản phẩm', 'Danh mục']],
        on='Mã SKU', how='left'
    )

    sku_stats = sku_stats.sort_values(by, ascending=False).head(top_n)

    return sku_stats


def get_category_revenue(data):
    """Doanh thu theo danh mục."""
    df = data['sales'].copy()
    df_catalog = data['catalog']

    df = df.merge(df_catalog[['Mã SKU', 'Danh mục']], on='Mã SKU', how='left')

    cat_rev = df.groupby('Danh mục')['Tổng tiền hàng'].sum().sort_values(ascending=False).reset_index()
    cat_rev.columns = ['Danh mục', 'Doanh thu']

    return cat_rev