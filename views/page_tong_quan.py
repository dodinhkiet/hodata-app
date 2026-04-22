"""
page_tong_quan.py — Trang Tổng quan Kinh doanh (đã sửa bộ lọc)
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'modules'))

from data_loader import (
    filter_sales, get_month_options, get_category_options,
    get_category_revenue
)

COLORS = {
    'primary': '#2d5f8a',
    'success': '#10b981',
    'warning': '#f59e0b',
    'danger': '#ef4444',
    'info': '#3b82f6',
}


def render(data):
    st.markdown("""
    <div class="main-header">
        <h1>🏠 Tổng quan Kinh doanh</h1>
        <p>Dashboard theo dõi hiệu quả kinh doanh — Đồng Tâm Hodata</p>
    </div>
    """, unsafe_allow_html=True)

    # ==========================================
    # BỘ LỌC
    # ==========================================
    col_f1, col_f2 = st.columns(2)
    with col_f1:
        month_options = get_month_options(data)
        selected_month = st.selectbox("📅 Tháng", month_options, index=0)
    with col_f2:
        cat_options = get_category_options(data)
        selected_category = st.selectbox("📁 Danh mục", cat_options, index=0)

    # Dữ liệu đã lọc — TẤT CẢ biểu đồ bên dưới dùng df_filtered
    df_filtered = filter_sales(data, selected_month, selected_category)

    # ==========================================
    # HÀNG 1: KPI
    # ==========================================
    total_revenue = df_filtered['Tổng tiền hàng'].sum()
    total_orders = df_filtered['Mã đơn hàng'].nunique()
    avg_order = total_revenue / total_orders if total_orders > 0 else 0
    total_profit = df_filtered['Lợi nhuận'].sum()
    margin = total_profit / total_revenue * 100 if total_revenue > 0 else 0

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f"""<div class="kpi-card"><div class="kpi-label">Tổng doanh thu</div>
        <div class="kpi-value">{total_revenue/1e6:,.0f}tr</div></div>""", unsafe_allow_html=True)
    with col2:
        st.markdown(f"""<div class="kpi-card"><div class="kpi-label">Tổng đơn hàng</div>
        <div class="kpi-value">{total_orders:,}</div></div>""", unsafe_allow_html=True)
    with col3:
        st.markdown(f"""<div class="kpi-card"><div class="kpi-label">Giá trị TB/đơn</div>
        <div class="kpi-value">{avg_order/1e3:,.0f}k</div></div>""", unsafe_allow_html=True)
    with col4:
        st.markdown(f"""<div class="kpi-card"><div class="kpi-label">Biên lợi nhuận</div>
        <div class="kpi-value">{margin:.1f}%</div></div>""", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # ==========================================
    # HÀNG 2: DOANH THU & SỐ ĐƠN THEO THÁNG (dùng df_filtered)
    # ==========================================
    col1, col2 = st.columns(2)

    # Tổng hợp theo tháng từ dữ liệu ĐÃ LỌC
    df_monthly = df_filtered.copy()
    if 'Năm_Tháng' not in df_monthly.columns:
        df_monthly['Năm_Tháng'] = df_monthly['Năm'].astype(str) + '-' + df_monthly['Tháng'].astype(str).str.zfill(2)

    monthly = df_monthly.groupby('Năm_Tháng').agg({
        'Tổng tiền hàng': 'sum',
        'Số lượng sản phẩm': 'sum',
        'Mã đơn hàng': 'nunique',
        'Lợi nhuận': 'sum'
    }).reset_index()
    monthly.columns = ['Tháng', 'Doanh thu', 'SL bán', 'Số đơn', 'Lợi nhuận']
    monthly = monthly.sort_values('Tháng')

    with col1:
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=monthly['Tháng'], y=monthly['Doanh thu'] / 1e6,
            mode='lines+markers+text',
            text=[f"{v:.0f}" for v in monthly['Doanh thu'] / 1e6],
            textposition='top center',
            textfont=dict(size=11, color=COLORS['primary']),
            line=dict(color=COLORS['primary'], width=3),
            marker=dict(size=8),
            fill='tozeroy', fillcolor='rgba(45,95,138,0.1)',
        ))
        if len(monthly) > 1:
            avg_rev = monthly['Doanh thu'].mean() / 1e6
            fig.add_hline(y=avg_rev, line_dash="dash", line_color=COLORS['danger'],
                          annotation_text=f"TB: {avg_rev:.0f}tr")
        fig.update_layout(
            title=dict(text="Doanh thu theo tháng (triệu VND)", font=dict(size=14)),
            yaxis_title="Triệu VND", height=350, margin=dict(t=50, b=30),
            plot_bgcolor='rgba(0,0,0,0)',
        )
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=monthly['Tháng'], y=monthly['Số đơn'],
            text=monthly['Số đơn'], textposition='outside',
            marker_color=COLORS['success'], opacity=0.8, name='Số đơn'
        ))
        fig.add_trace(go.Scatter(
            x=monthly['Tháng'], y=monthly['SL bán'],
            mode='lines+markers+text',
            text=[f"{v:,}" for v in monthly['SL bán']],
            textposition='top center',
            textfont=dict(size=10, color=COLORS['danger']),
            line=dict(color=COLORS['danger'], width=2.5),
            marker=dict(size=7), name='SL bán', yaxis='y2'
        ))
        fig.update_layout(
            title=dict(text="Số đơn & SL bán theo tháng", font=dict(size=14)),
            yaxis=dict(title="Số đơn"),
            yaxis2=dict(title="SL bán", overlaying='y', side='right'),
            height=350, margin=dict(t=50, b=30),
            plot_bgcolor='rgba(0,0,0,0)',
            legend=dict(orientation="h", y=1.12),
        )
        st.plotly_chart(fig, use_container_width=True)

    # ==========================================
    # HÀNG 3: DANH MỤC & TOP SKU (dùng df_filtered)
    # ==========================================
    col1, col2 = st.columns(2)

    with col1:
        if 'Danh mục' not in df_filtered.columns:
            df_cat = df_filtered.merge(data['catalog'][['Mã SKU', 'Danh mục']], on='Mã SKU', how='left')
        else:
            df_cat = df_filtered

        cat_rev = df_cat.groupby('Danh mục')['Tổng tiền hàng'].sum().sort_values(ascending=True).reset_index()

        fig = go.Figure(go.Bar(
            x=cat_rev['Tổng tiền hàng'] / 1e6, y=cat_rev['Danh mục'],
            orientation='h',
            text=[f"{v:.0f}tr" for v in cat_rev['Tổng tiền hàng'] / 1e6],
            textposition='outside',
            marker_color=COLORS['warning'], opacity=0.85,
        ))
        fig.update_layout(
            title=dict(text="Doanh thu theo danh mục (triệu VND)", font=dict(size=14)),
            xaxis_title="Triệu VND", height=380, margin=dict(t=50, b=30, l=150),
            plot_bgcolor='rgba(0,0,0,0)',
        )
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        # Top SKU từ dữ liệu đã lọc
        sku_stats = df_filtered.groupby('Mã SKU').agg({
            'Tổng tiền hàng': 'sum', 'Số lượng sản phẩm': 'sum'
        }).reset_index()
        sku_stats = sku_stats.merge(data['catalog'][['Mã SKU', 'Tên sản phẩm']], on='Mã SKU', how='left')
        top_sku = sku_stats.sort_values('Tổng tiền hàng', ascending=True).tail(10)
        top_sku['Tên ngắn'] = top_sku['Tên sản phẩm'].apply(
            lambda x: x[:35] + "..." if len(str(x)) > 35 else x
        )

        fig = go.Figure(go.Bar(
            x=top_sku['Tổng tiền hàng'] / 1e6, y=top_sku['Tên ngắn'],
            orientation='h',
            text=[f"{v:.1f}tr" for v in top_sku['Tổng tiền hàng'] / 1e6],
            textposition='outside',
            marker_color=COLORS['info'], opacity=0.85,
        ))
        fig.update_layout(
            title=dict(text="Top 10 SKU bán chạy (triệu VND)", font=dict(size=14)),
            xaxis_title="Triệu VND", height=380, margin=dict(t=50, b=30, l=200),
            plot_bgcolor='rgba(0,0,0,0)',
        )
        st.plotly_chart(fig, use_container_width=True)

    # ==========================================
    # HÀNG 4: THỜI ĐIỂM BÁN HÀNG (dùng df_filtered)
    # ==========================================
    col1, col2 = st.columns(2)

    with col1:
        # Doanh thu TB theo thứ — từ dữ liệu đã lọc
        df_dow = df_filtered.copy()
        df_dow['Ngày'] = df_dow['Ngày tạo đơn'].dt.date
        daily = df_dow.groupby('Ngày')['Tổng tiền hàng'].sum().reset_index()
        daily['Ngày'] = pd.to_datetime(daily['Ngày'])
        daily['Thứ_num'] = daily['Ngày'].dt.dayofweek

        avg_dow = daily.groupby('Thứ_num')['Tổng tiền hàng'].mean().reset_index()
        thu_labels = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN']
        avg_dow['Tên thứ'] = avg_dow['Thứ_num'].map(lambda x: thu_labels[x])

        fig = go.Figure(go.Bar(
            x=avg_dow['Tên thứ'], y=avg_dow['Tổng tiền hàng'] / 1e6,
            text=[f"{v:.1f}" for v in avg_dow['Tổng tiền hàng'] / 1e6],
            textposition='outside',
            marker_color=[COLORS['primary'] if v >= avg_dow['Tổng tiền hàng'].median()
                          else '#94a3b8' for v in avg_dow['Tổng tiền hàng']],
            opacity=0.85,
        ))
        fig.update_layout(
            title=dict(text="Doanh thu TB theo thứ (triệu VND)", font=dict(size=14)),
            yaxis_title="Triệu VND", height=350, margin=dict(t=50, b=30),
            plot_bgcolor='rgba(0,0,0,0)',
        )
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        # Doanh thu TB theo giờ — từ dữ liệu đã lọc
        df_hour = df_filtered.copy()
        if 'Giờ' not in df_hour.columns:
            df_hour['Giờ'] = df_hour['Ngày tạo đơn'].dt.hour
        df_hour['Ngày'] = df_hour['Ngày tạo đơn'].dt.date
        n_days = df_hour['Ngày'].nunique()

        hourly = df_hour.groupby('Giờ')['Tổng tiền hàng'].sum().reset_index()
        hourly['DT_TB'] = hourly['Tổng tiền hàng'] / max(n_days, 1)

        fig = go.Figure(go.Bar(
            x=hourly['Giờ'], y=hourly['DT_TB'] / 1e6,
            text=[f"{v:.1f}" for v in hourly['DT_TB'] / 1e6],
            textposition='outside',
            marker_color=[COLORS['success'] if v >= hourly['DT_TB'].median()
                          else '#94a3b8' for v in hourly['DT_TB']],
            opacity=0.85,
        ))
        fig.update_layout(
            title=dict(text="Doanh thu TB theo khung giờ (triệu VND)", font=dict(size=14)),
            xaxis_title="Giờ", yaxis_title="Triệu VND",
            height=350, margin=dict(t=50, b=30),
            plot_bgcolor='rgba(0,0,0,0)',
            xaxis=dict(dtick=1),
        )
        st.plotly_chart(fig, use_container_width=True)