"""
page_ton_kho.py — Trang Quản lý Tồn kho
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import numpy as np
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'modules'))

from inventory import (
    get_abcxyz_matrix, export_abcxyz_excel, export_alert_excel, STRATEGIES
)
from forecast import get_sku_weekly_series, export_forecast_excel

COLORS = {
    'primary': '#2d5f8a',
    'success': '#10b981',
    'warning': '#f59e0b',
    'danger': '#ef4444',
    'info': '#3b82f6',
}


def render(data, df_abcxyz, df_rop, forecast_summary, best_models, df_forecast):
    # Header
    st.markdown("""
    <div class="main-header">
        <h1>📦 Quản lý Tồn kho</h1>
        <p>Phân loại ABC-XYZ, Cảnh báo tồn kho & Dự báo nhu cầu</p>
    </div>
    """, unsafe_allow_html=True)

    if df_abcxyz is None:
        st.warning("Chưa có dữ liệu. Vui lòng upload file.")
        return

    tab1, tab2, tab3 = st.tabs(["📊 ABC-XYZ", "🚨 Cảnh báo tồn kho", "📈 Dự báo nhu cầu"])

    # ==========================================
    # TAB 1: ABC-XYZ
    # ==========================================
    with tab1:
        st.markdown("#### Ma trận phân loại ABC-XYZ")

        col1, col2 = st.columns([1, 1])

        with col1:
            # Heatmap
            matrix = get_abcxyz_matrix(df_abcxyz)

            fig = px.imshow(
                matrix.values,
                labels=dict(x="XYZ (Biến động)", y="ABC (Doanh thu)", color="Số SKU"),
                x=matrix.columns.tolist(),
                y=matrix.index.tolist(),
                text_auto=True,
                color_continuous_scale='YlOrRd',
                aspect='auto'
            )
            fig.update_layout(
                title=dict(text=f"Ma trận ABC-XYZ ({len(df_abcxyz)} SKU)", font=dict(size=14)),
                height=300, margin=dict(t=50, b=30),
            )
            fig.update_traces(textfont_size=16)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            # Thống kê nhanh
            st.markdown("**Thống kê theo nhóm:**")

            abc_stats = df_abcxyz.groupby('ABC').agg({
                'Mã SKU': 'count',
                'Doanh thu': 'sum'
            }).reset_index()
            abc_stats.columns = ['Nhóm', 'Số SKU', 'Doanh thu']
            abc_stats['% DT'] = (abc_stats['Doanh thu'] / abc_stats['Doanh thu'].sum() * 100).round(1)

            for _, row in abc_stats.iterrows():
                color = COLORS['success'] if row['Nhóm'] == 'A' else (COLORS['warning'] if row['Nhóm'] == 'B' else COLORS['danger'])
                st.markdown(f"""
                <div style="background: white; border-radius: 6px; padding: 0.5rem 0.8rem; 
                            margin: 0.3rem 0; border-left: 4px solid {color};">
                    <strong>Nhóm {row['Nhóm']}</strong>: {row['Số SKU']} SKU — {row['% DT']}% doanh thu
                </div>
                """, unsafe_allow_html=True)

        # Bộ lọc theo nhóm
        st.divider()
        col_f1, col_f2 = st.columns([1, 3])
        with col_f1:
            group_options = ['Tất cả'] + sorted(df_abcxyz['Nhóm'].unique().tolist())
            selected_group = st.selectbox("Lọc theo nhóm:", group_options, key="abc_group")

        # Bảng chi tiết
        if selected_group == 'Tất cả':
            df_show = df_abcxyz
        else:
            df_show = df_abcxyz[df_abcxyz['Nhóm'] == selected_group]

        # Hiển thị chiến lược
        if selected_group != 'Tất cả':
            strategy = STRATEGIES.get(selected_group, '')
            st.info(f"**Chiến lược nhóm {selected_group}:** {strategy}")

        cols_display = ['Nhóm', 'Mã SKU', 'Tên sản phẩm', 'Danh mục', 'Doanh thu', 'CV', 'ABC', 'XYZ']
        available_cols = [c for c in cols_display if c in df_show.columns]

        st.dataframe(
            df_show[available_cols].sort_values('Doanh thu', ascending=False),
            use_container_width=True, hide_index=True,
            height=400
        )

        st.markdown(f"Hiển thị **{len(df_show)}** SKU")

        # Nút tải Excel
        excel_data = export_abcxyz_excel(df_abcxyz)
        st.download_button(
            "📥 Tải báo cáo ABC-XYZ (Excel)",
            data=excel_data,
            file_name="Bao_Cao_ABC_XYZ.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    # ==========================================
    # TAB 2: CẢNH BÁO TỒN KHO
    # ==========================================
    with tab2:
        if df_rop is None:
            st.warning("Chưa tính được Safety Stock / ROP.")
            return

        st.markdown("#### Hệ thống cảnh báo tồn kho")

        # 4 metric cards
        alert_counts = df_rop['Trạng thái'].value_counts().to_dict()

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            n = alert_counts.get('BÁO ĐỘNG ĐỎ', 0)
            st.markdown(f"""
            <div class="kpi-card alert-red">
                <div class="kpi-label">Báo động đỏ</div>
                <div class="kpi-value" style="color: #ef4444;">{n}</div>
            </div>
            """, unsafe_allow_html=True)

        with col2:
            n = alert_counts.get('ĐẶT HÀNG NGAY', 0)
            st.markdown(f"""
            <div class="kpi-card alert-orange">
                <div class="kpi-label">Đặt hàng ngay</div>
                <div class="kpi-value" style="color: #f59e0b;">{n}</div>
            </div>
            """, unsafe_allow_html=True)

        with col3:
            n = alert_counts.get('AN TOÀN', 0)
            st.markdown(f"""
            <div class="kpi-card alert-green">
                <div class="kpi-label">An toàn</div>
                <div class="kpi-value" style="color: #10b981;">{n}</div>
            </div>
            """, unsafe_allow_html=True)

        with col4:
            n = alert_counts.get('TỒN NHIỀU', 0)
            st.markdown(f"""
            <div class="kpi-card alert-blue">
                <div class="kpi-label">Tồn nhiều</div>
                <div class="kpi-value" style="color: #3b82f6;">{n}</div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)

        # Bộ lọc
        col_f1, col_f2 = st.columns([1, 2])
        with col_f1:
            status_options = ['Tất cả'] + list(alert_counts.keys())
            selected_status = st.selectbox("Lọc theo trạng thái:", status_options, key="alert_status")
        with col_f2:
            search_sku = st.text_input("🔍 Tìm theo tên/mã SKU:", key="alert_search")

        # Lọc
        df_alert = df_rop.copy()
        if selected_status != 'Tất cả':
            df_alert = df_alert[df_alert['Trạng thái'] == selected_status]
        if search_sku:
            mask = (
                df_alert['Mã SKU'].str.contains(search_sku, case=False, na=False) |
                df_alert['Tên sản phẩm'].str.contains(search_sku, case=False, na=False)
            )
            df_alert = df_alert[mask]

        # Bảng
        cols_alert = ['Mã SKU', 'Tên sản phẩm', 'Nhóm', 'Lead Time', 'Tồn kho', 'Safety Stock', 'ROP', 'Trạng thái']
        available = [c for c in cols_alert if c in df_alert.columns]

        st.dataframe(
            df_alert[available].sort_values('Trạng thái'),
            use_container_width=True, hide_index=True,
            height=400
        )

        st.markdown(f"Hiển thị **{len(df_alert)}** SKU")

        # Nút tải
        excel_alert = export_alert_excel(df_rop)
        st.download_button(
            "📥 Tải báo cáo cảnh báo tồn kho (Excel)",
            data=excel_alert,
            file_name="Canh_Bao_Ton_Kho.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    # ==========================================
    # TAB 3: DỰ BÁO NHU CẦU
    # ==========================================
    with tab3:
        if df_forecast is None or forecast_summary is None:
            st.warning("Chưa có dữ liệu dự báo.")
            return

        st.markdown("#### Dự báo nhu cầu tuần tiếp theo (SKU nhóm A)")

        # Kết quả đánh giá mô hình
        with st.expander("📊 Kết quả đánh giá mô hình WMA vs SES"):
            st.dataframe(forecast_summary, use_container_width=True, hide_index=True)

            if best_models:
                for grp, model in best_models.items():
                    st.markdown(f"- **{grp}:** Chọn **{model}**")

        # Chọn SKU để xem chi tiết
        sku_a_list = df_forecast['Mã SKU'].tolist()
        sku_name_map = dict(zip(df_forecast['Mã SKU'], df_forecast['Tên sản phẩm']))
        sku_display = [f"{sku} — {name[:45]}" for sku, name in sku_name_map.items()]

        selected_sku_display = st.selectbox(
            "Chọn SKU để xem biểu đồ:", sku_display,
            key="forecast_sku"
        )

        if selected_sku_display:
            selected_sku = selected_sku_display.split(" — ")[0]

            # Thông tin dự báo
            sku_forecast = df_forecast[df_forecast['Mã SKU'] == selected_sku].iloc[0]

            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Nhóm", sku_forecast['Nhóm'])
            with col2:
                st.metric("Dự báo tuần tới", f"{sku_forecast['Dự báo tuần tới (SL)']:.1f} SP")
            with col3:
                st.metric("Mô hình", sku_forecast['Mô hình'])

            # Biểu đồ chuỗi thời gian
            series_df = get_sku_weekly_series(data, selected_sku)

            if not series_df.empty:
                from forecast import get_sku_forecast_vs_actual
                
                compare_df = get_sku_forecast_vs_actual(
                    data, df_abcxyz, best_models, selected_sku
                )
                
                fig = go.Figure()

                # Đường thực tế toàn bộ
                fig.add_trace(go.Scatter(
                    x=series_df['Tuần'],
                    y=series_df['Số lượng'],
                    mode='lines+markers',
                    name='Thực tế',
                    line=dict(color=COLORS['primary'], width=2.5),
                    marker=dict(size=6),
                ))

                if not compare_df.empty:
                    # Đường dự báo trên tập test
                    test_data = compare_df[compare_df['Loại'] == 'Test']
                    fig.add_trace(go.Scatter(
                        x=test_data['Tuần'],
                        y=test_data['Dự báo'],
                        mode='lines+markers+text',
                        name='Dự báo (test)',
                        line=dict(color=COLORS['warning'], width=2, dash='dash'),
                        marker=dict(size=8, symbol='diamond'),
                        text=[f"{v:.1f}" for v in test_data['Dự báo']],
                        textposition='top center',
                        textfont=dict(size=9, color=COLORS['warning']),
                    ))

                    # Điểm dự báo tuần tới
                    future = compare_df[compare_df['Loại'] == 'Tương lai']
                    fig.add_trace(go.Scatter(
                        x=future['Tuần'],
                        y=future['Dự báo'],
                        mode='markers+text',
                        name='Dự báo tuần tới',
                        marker=dict(size=14, color=COLORS['danger'], symbol='diamond'),
                        text=[f"{v:.1f}" for v in future['Dự báo']],
                        textposition='top center',
                        textfont=dict(size=12, color=COLORS['danger']),
                    ))

                fig.update_layout(
                    title=dict(
                        text=f"Thực tế vs Dự báo — {sku_forecast['Tên sản phẩm'][:50]}",
                        font=dict(size=13)
                    ),
                    xaxis_title="Tuần",
                    yaxis_title="Số lượng",
                    height=400, margin=dict(t=50, b=30),
                    plot_bgcolor='rgba(0,0,0,0)',
                    legend=dict(orientation="h", y=1.12),
                )
                st.plotly_chart(fig, use_container_width=True)

        # Bảng tổng hợp dự báo
        st.divider()
        st.markdown("#### Bảng tổng hợp dự báo")

        col_f1, col_f2 = st.columns([1, 3])
        with col_f1:
            group_filter = st.selectbox(
                "Lọc nhóm:", ['Tất cả', 'AX', 'AY', 'AZ'],
                key="forecast_group"
            )

        df_fc_show = df_forecast if group_filter == 'Tất cả' else df_forecast[df_forecast['Nhóm'] == group_filter]

        st.dataframe(
            df_fc_show,
            use_container_width=True, hide_index=True,
            height=400
        )

        st.markdown(f"Hiển thị **{len(df_fc_show)}** SKU")

        # Nút tải
        excel_fc = export_forecast_excel(df_forecast)
        st.download_button(
            "📥 Tải bảng dự báo (Excel)",
            data=excel_fc,
            file_name="Du_Bao_Tuan_Toi.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )