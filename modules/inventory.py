"""
inventory.py — Module tối ưu tồn kho cho Streamlit App
- Phân loại ABC-XYZ
- Lead Time (PERT)
- Safety Stock, ROP, Cảnh báo tồn kho
"""

import pandas as pd
import numpy as np
import scipy.stats as st


# ==========================================
# LEAD TIME THEO NHÃN HIỆU (PERT)
# ==========================================
LEADTIME_PARAMS = {
    'SUNKUN':      {'min': 1, 'mode': 2, 'max': 3},
    'INOCHI':      {'min': 3, 'mode': 4, 'max': 5},
    'LOCK & LOCK': {'min': 5, 'mode': 6, 'max': 8},
    'KAIYO':       {'min': 5, 'mode': 7, 'max': 9},
    'ENCHEN':      {'min': 7, 'mode': 9, 'max': 12},
    'ECOKIT':      {'min': 7, 'mode': 9, 'max': 12},
}

Z_SCORE_MAP = {
    'AX': st.norm.ppf(0.95),
    'AY': st.norm.ppf(0.97),
    'AZ': st.norm.ppf(0.99),
    'BX': st.norm.ppf(0.90),
    'BY': st.norm.ppf(0.92),
    'BZ': st.norm.ppf(0.95),
    'CX': st.norm.ppf(0.80),
    'CY': st.norm.ppf(0.75),
    'CZ': st.norm.ppf(0.70),
}

STRATEGIES = {
    'AX': 'Kiểm soát chặt, dự báo chính xác, giữ safety stock thấp',
    'AY': 'Kiểm soát chặt, dự báo thường xuyên, safety stock vừa',
    'AZ': 'Kiểm soát chặt, theo dõi sát, safety stock cao',
    'BX': 'Kiểm soát định kỳ, dự báo đơn giản, tồn kho vừa',
    'BY': 'Kiểm soát định kỳ, dự báo thường xuyên, tồn kho vừa',
    'BZ': 'Kiểm soát định kỳ, safety stock cao hoặc mua theo đơn',
    'CX': 'Kiểm soát đơn giản, dự báo dài hạn, tồn kho tối thiểu',
    'CY': 'Kiểm soát đơn giản, tồn kho thấp',
    'CZ': 'Xem xét loại bỏ hoặc mua theo đơn',
}


def calc_pert(params):
    """Tính Lead Time kỳ vọng theo PERT: (min + 4*mode + max) / 6"""
    return (params['min'] + 4 * params['mode'] + params['max']) / 6


# ==========================================
# PHÂN LOẠI ABC
# ==========================================
def classify_abc(data):
    """Phân loại ABC theo doanh thu tích lũy."""
    df_sales = data['sales']

    sku_revenue = df_sales.groupby('Mã SKU')['Tổng tiền hàng'].sum() \
        .sort_values(ascending=False).reset_index()
    sku_revenue.columns = ['Mã SKU', 'Doanh thu']

    sku_revenue['Tích lũy'] = sku_revenue['Doanh thu'].cumsum()
    sku_revenue['% Tích lũy'] = sku_revenue['Tích lũy'] / sku_revenue['Doanh thu'].sum() * 100
    sku_revenue['ABC'] = sku_revenue['% Tích lũy'].apply(
        lambda x: 'A' if x <= 80 else ('B' if x <= 95 else 'C')
    )

    return sku_revenue


# ==========================================
# PHÂN LOẠI XYZ
# ==========================================
def classify_xyz(data):
    """Phân loại XYZ theo hệ số biến thiên CV."""
    df_sales = data['sales']

    df_sales = df_sales.copy()
    df_sales['Năm_Tháng'] = df_sales['Năm'].astype(str) + '-' + df_sales['Tháng'].astype(str).str.zfill(2)

    monthly_sku = df_sales.groupby(['Mã SKU', 'Năm_Tháng'])['Số lượng sản phẩm'].sum().reset_index()
    pivot = monthly_sku.pivot(index='Mã SKU', columns='Năm_Tháng', values='Số lượng sản phẩm').fillna(0)

    cv_data = []
    for sku in pivot.index:
        vals = pivot.loc[sku].values
        mean_v = np.mean(vals)
        std_v = np.std(vals)
        cv = std_v / mean_v if mean_v > 0 else 999
        cv_data.append({'Mã SKU': sku, 'TB/tháng': round(mean_v, 2), 'CV': round(cv, 2)})

    df_cv = pd.DataFrame(cv_data)
    df_cv['XYZ'] = df_cv['CV'].apply(lambda x: 'X' if x <= 0.5 else ('Y' if x <= 1.0 else 'Z'))

    return df_cv


# ==========================================
# MA TRẬN ABC-XYZ
# ==========================================
def build_abcxyz(data):
    """Xây dựng ma trận ABC-XYZ đầy đủ."""
    sku_revenue = classify_abc(data)
    df_cv = classify_xyz(data)

    df_abcxyz = sku_revenue[['Mã SKU', 'Doanh thu', 'ABC']].merge(
        df_cv[['Mã SKU', 'CV', 'TB/tháng', 'XYZ']], on='Mã SKU'
    )
    df_abcxyz['Nhóm'] = df_abcxyz['ABC'] + df_abcxyz['XYZ']

    # Thêm tên SP và danh mục
    df_catalog = data['catalog']
    df_abcxyz = df_abcxyz.merge(
        df_catalog[['Mã SKU', 'Tên sản phẩm', 'Danh mục', 'Nhãn hiệu', 'Giá bán']],
        on='Mã SKU', how='left'
    )

    # Thêm chiến lược
    df_abcxyz['Chiến lược'] = df_abcxyz['Nhóm'].map(STRATEGIES)

    return df_abcxyz


def get_abcxyz_matrix(df_abcxyz):
    """Tạo ma trận 9 ô (số SKU)."""
    return df_abcxyz.groupby(['ABC', 'XYZ']).size().unstack(fill_value=0)


# ==========================================
# LEAD TIME
# ==========================================
def assign_leadtime(data):
    """Gán Lead Time theo nhãn hiệu bằng PERT."""
    df_catalog = data['catalog'].copy()
    df_inventory = data['inventory'].copy()

    lt_mapping = {brand: round(calc_pert(p), 1) for brand, p in LEADTIME_PARAMS.items()}

    df_catalog['Lead Time'] = df_catalog['Nhãn hiệu'].map(lt_mapping).fillna(7)

    # Merge vào inventory
    df_inventory = df_inventory.merge(
        df_catalog[['Mã SKU', 'Lead Time', 'Nhãn hiệu']],
        left_on='SKU', right_on='Mã SKU', how='left'
    )
    if 'Mã SKU' in df_inventory.columns:
        df_inventory.drop(columns=['Mã SKU'], inplace=True)
    df_inventory['Lead Time'] = df_inventory['Lead Time'].fillna(7)

    return df_inventory, lt_mapping


# ==========================================
# SAFETY STOCK, ROP, CẢNH BÁO
# ==========================================
def calculate_safety_stock_rop(data, df_abcxyz):
    """Tính Safety Stock, ROP và gán cảnh báo tồn kho."""
    df_sales = data['sales'].copy()
    df_inventory, _ = assign_leadtime(data)

    # 1. Tính nhu cầu TB/ngày
    df_sales['Ngày'] = df_sales['Ngày tạo đơn'].dt.date
    all_dates = pd.date_range(
        df_sales['Ngày tạo đơn'].min().date(),
        df_sales['Ngày tạo đơn'].max().date(), freq='D'
    )

    daily_sales = df_sales.groupby(['Mã SKU', 'Ngày'])['Số lượng sản phẩm'].sum().reset_index()
    pivot_daily = daily_sales.pivot(index='Ngày', columns='Mã SKU', values='Số lượng sản phẩm')
    pivot_daily = pivot_daily.reindex(all_dates.date).fillna(0)

    daily_stats = pd.DataFrame({
        'Mã SKU': pivot_daily.columns,
        'D_ngày': pivot_daily.mean().values,
        'Sigma_ngày': pivot_daily.std().values
    })

    # 2. Ghép với ABC-XYZ và Lead Time
    df_rop = df_abcxyz[['Mã SKU', 'Nhóm', 'ABC', 'Tên sản phẩm', 'Danh mục']].merge(
        daily_stats, on='Mã SKU', how='left'
    )
    df_rop = df_rop.merge(
        df_inventory[['SKU', 'Lead Time', 'Tồn kho']],
        left_on='Mã SKU', right_on='SKU', how='left'
    )
    if 'SKU' in df_rop.columns:
        df_rop.drop(columns=['SKU'], inplace=True)

    # 3. Z-Score theo nhóm
    df_rop['Z_Score'] = df_rop['Nhóm'].map(Z_SCORE_MAP)

    # 4. Tính SS và ROP
    df_rop['Safety Stock'] = np.ceil(
        df_rop['Z_Score'] * df_rop['Sigma_ngày'] * np.sqrt(df_rop['Lead Time'])
    ).fillna(0).astype(int)

    df_rop['ROP'] = np.ceil(
        df_rop['D_ngày'] * df_rop['Lead Time'] + df_rop['Safety Stock']
    ).fillna(0).astype(int)

    # 5. Cảnh báo
    def canh_bao(row):
        ton = row['Tồn kho']
        rop = row['ROP']
        ss = row['Safety Stock']
        if pd.isna(ton) or pd.isna(rop):
            return 'Thiếu dữ liệu'
        elif ton <= ss:
            return 'BÁO ĐỘNG ĐỎ'
        elif ton <= rop:
            return 'ĐẶT HÀNG NGAY'
        elif ton > (rop * 2):
            return 'TỒN NHIỀU'
        else:
            return 'AN TOÀN'

    df_rop['Trạng thái'] = df_rop.apply(canh_bao, axis=1)

    return df_rop


def get_alert_summary(df_rop):
    """Tóm tắt số SKU theo trạng thái cảnh báo."""
    return df_rop['Trạng thái'].value_counts().to_dict()


def export_abcxyz_excel(df_abcxyz):
    """Xuất báo cáo ABC-XYZ ra bytes (dùng cho st.download_button)."""
    from io import BytesIO

    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        # Sheet tổng hợp
        cols = ['Nhóm', 'Mã SKU', 'Tên sản phẩm', 'Danh mục', 'Giá bán',
                'Doanh thu', 'CV', 'ABC', 'XYZ', 'Chiến lược']
        available_cols = [c for c in cols if c in df_abcxyz.columns]
        df_report = df_abcxyz[available_cols].sort_values(['Nhóm', 'Doanh thu'], ascending=[True, False])
        df_report.to_excel(writer, sheet_name='Tổng_Hợp', index=False)

        # Mỗi nhóm 1 sheet
        for nhom in ['AX', 'AY', 'AZ', 'BX', 'BY', 'BZ', 'CX', 'CY', 'CZ']:
            df_nhom = df_report[df_report['Nhóm'] == nhom]
            if len(df_nhom) > 0:
                df_nhom.to_excel(writer, sheet_name=f'Nhóm_{nhom}', index=False)

    output.seek(0)
    return output


def export_alert_excel(df_rop):
    """Xuất báo cáo cảnh báo tồn kho ra bytes."""
    from io import BytesIO

    output = BytesIO()
    cols = ['Mã SKU', 'Tên sản phẩm', 'Danh mục', 'Nhóm', 'Lead Time',
            'Tồn kho', 'Safety Stock', 'ROP', 'Trạng thái']
    available_cols = [c for c in cols if c in df_rop.columns]

    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df_rop[available_cols].sort_values('Trạng thái').to_excel(
            writer, sheet_name='Cảnh_Báo_Tồn_Kho', index=False
        )

    output.seek(0)
    return output