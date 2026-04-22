"""
page_goi_y.py — Trang Gợi ý Sản phẩm (đã sửa: lọc SKU có dữ liệu cross-sell)
"""

import streamlit as st
import pandas as pd


def render(data, models):
    st.markdown("""
    <div class="main-header">
        <h1>🔄 Gợi ý Sản phẩm</h1>
        <p>Hỗ trợ nhân viên bán hàng gợi ý sản phẩm cho khách hàng</p>
    </div>
    """, unsafe_allow_html=True)

    if models is None:
        st.warning("Chưa có mô hình. Vui lòng upload dữ liệu.")
        return

    df_catalog = data['catalog']
    substitute_model = models['substitute']
    crosssell_model = models['crosssell']

    # Dict SKU → Tên
    sku_name_map = dict(zip(df_catalog['Mã SKU'], df_catalog['Tên sản phẩm']))

    tab1, tab2 = st.tabs(["🔄 Sản phẩm tương tự", "🛒 Gợi ý bán chéo"])

    # ==========================================
    # TAB 1: SUBSTITUTE
    # ==========================================
    with tab1:
        st.markdown("#### Tìm sản phẩm thay thế")
        st.caption("Khách hỏi \"có cái nào tương tự không?\" → tra ngay tại đây")

        # Dropdown tất cả SKU
        sku_options_all = [f"{sku} — {name[:50]}" for sku, name in sku_name_map.items()]

        col1, col2 = st.columns([3, 1])
        with col1:
            selected = st.selectbox("Chọn sản phẩm:", sku_options_all, key="sub_select")
        with col2:
            top_k = st.slider("Số gợi ý", 3, 10, 5, key="sub_k")

        if selected:
            target_sku = selected.split(" — ")[0]
            target_info = df_catalog[df_catalog['Mã SKU'] == target_sku].iloc[0]

            st.markdown(f"""
            <div style="background: #f0f9ff; border-radius: 10px; padding: 1rem 1.2rem; 
                        border-left: 4px solid #2d5f8a; margin: 1rem 0;">
                <strong style="color: #1e3a5f; font-size: 1rem;">{target_info['Tên sản phẩm']}</strong><br>
                <span style="color: #64748b; font-size: 0.85rem;">
                    Loại SP: <strong>{target_info['Loại SP']}</strong> &nbsp;|&nbsp;
                    Danh mục: <strong>{target_info['Danh mục']}</strong> &nbsp;|&nbsp;
                    Giá: <strong>{target_info['Giá bán']:,}đ</strong>
                </span>
            </div>
            """, unsafe_allow_html=True)

            df_recs = substitute_model.get_substitute_details(target_sku, top_k)

            if df_recs.empty:
                st.info("Không tìm được sản phẩm thay thế phù hợp (loại SP này có quá ít SKU).")
            else:
                st.markdown(f"**Gợi ý {len(df_recs)} sản phẩm thay thế:**")
                for _, row in df_recs.iterrows():
                    price_diff = row['Chênh lệch giá (%)']
                    price_color = "#10b981" if abs(price_diff) <= 10 else ("#f59e0b" if abs(price_diff) <= 25 else "#ef4444")
                    st.markdown(f"""
                    <div style="background: white; border-radius: 8px; padding: 0.8rem 1rem; 
                                margin: 0.4rem 0; border: 1px solid #e2e8f0; display: flex; 
                                justify-content: space-between; align-items: center;">
                        <div>
                            <strong style="color: #1e293b;">{row['Tên sản phẩm'][:60]}</strong><br>
                            <span style="color: #64748b; font-size: 0.8rem;">
                                {row['Loại SP']} &nbsp;|&nbsp; Similarity: {row['Điểm tương đồng']:.3f}
                            </span>
                        </div>
                        <div style="text-align: right;">
                            <strong style="color: #1e3a5f;">{row['Giá bán']:,.0f}đ</strong><br>
                            <span style="color: {price_color}; font-size: 0.8rem; font-weight: 600;">
                                {price_diff:+.1f}%
                            </span>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

    # ==========================================
    # TAB 2: CROSS-SELL (chỉ hiện SKU có dữ liệu gợi ý)
    # ==========================================
    with tab2:
        st.markdown("#### Gợi ý mua thêm")
        st.caption("Khách đang mua hàng → gợi ý sản phẩm hay mua cùng")

        # Lọc SKU có dữ liệu cross-sell (có trong MBA rules hoặc co-occurrence)
        skus_with_data = set()

        # SKU có trong luật MBA
        if crosssell_model.rules is not None and not crosssell_model.rules.empty:
            for _, rule in crosssell_model.rules.iterrows():
                skus_with_data.update(rule['antecedents'])

        # SKU có trong co-occurrence
        skus_with_data.update(crosssell_model.cooccurrence.keys())

        # Tạo dropdown chỉ với SKU có dữ liệu
        sku_options_cross = [
            f"{sku} — {sku_name_map.get(sku, sku)[:50]}"
            for sku in sorted(skus_with_data)
            if sku in sku_name_map
        ]

        st.markdown(f"*Có **{len(sku_options_cross)}** sản phẩm có dữ liệu gợi ý bán chéo*")

        selected_basket = st.multiselect(
            "Chọn sản phẩm trong giỏ hàng:",
            sku_options_cross,
            key="cross_select",
            placeholder="Thêm sản phẩm vào giỏ..."
        )

        if selected_basket:
            basket_skus = [s.split(" — ")[0] for s in selected_basket]

            # Hiển thị giỏ hàng
            total_value = 0
            st.markdown("**🛒 Giỏ hàng hiện tại:**")
            for sku in basket_skus:
                info = df_catalog[df_catalog['Mã SKU'] == sku]
                if not info.empty:
                    info = info.iloc[0]
                    total_value += info['Giá bán']
                    st.markdown(f"""
                    <div style="background: #fefce8; border-radius: 6px; padding: 0.5rem 0.8rem; 
                                margin: 0.2rem 0; font-size: 0.85rem; border-left: 3px solid #f59e0b;">
                        {info['Tên sản phẩm'][:55]} — <strong>{info['Giá bán']:,}đ</strong>
                    </div>
                    """, unsafe_allow_html=True)

            st.markdown(f"<p style='text-align: right; font-weight: 600; color: #1e3a5f;'>"
                        f"Tổng giỏ hàng: {total_value:,}đ</p>", unsafe_allow_html=True)

            # Gợi ý — chạy tự động khi chọn giỏ hàng (không cần nút)
            df_cross = crosssell_model.recommend_details(basket_skus, top_k=5)

            if df_cross.empty:
                st.info("Chưa có đủ dữ liệu để gợi ý cho tổ hợp này.")
            else:
                st.markdown(f"**Gợi ý {len(df_cross)} sản phẩm mua thêm:**")
                for _, row in df_cross.iterrows():
                    source_color = "#2d5f8a" if row['Nguồn gợi ý'] == 'MBA' else "#10b981"
                    source_label = "Luật kết hợp" if row['Nguồn gợi ý'] == 'MBA' else "Hay mua cùng"
                    st.markdown(f"""
                    <div style="background: white; border-radius: 8px; padding: 0.8rem 1rem; 
                                margin: 0.4rem 0; border: 1px solid #e2e8f0; display: flex; 
                                justify-content: space-between; align-items: center;">
                        <div>
                            <strong style="color: #1e293b;">{row['Tên sản phẩm'][:55]}</strong><br>
                            <span style="color: #64748b; font-size: 0.8rem;">{row['Danh mục']}</span>
                        </div>
                        <div style="text-align: right;">
                            <strong style="color: #1e3a5f;">{row['Giá bán']:,.0f}đ</strong><br>
                            <span style="background: {source_color}; color: white; padding: 2px 8px; 
                                         border-radius: 10px; font-size: 0.7rem;">{source_label}</span>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

        # Thông tin model
        with st.expander("ℹ️ Thông tin mô hình"):
            st.markdown(f"""
            - **Số luật MBA:** {crosssell_model.n_rules}
            - **Số cặp Co-purchase:** {crosssell_model.n_pairs:,}
            - **SKU có dữ liệu CF:** {crosssell_model.n_sku_cf}
            """)
            st.markdown("**Top 10 luật kết hợp:**")
            df_rules = crosssell_model.get_top_rules(10)
            if not df_rules.empty:
                st.dataframe(df_rules, use_container_width=True, hide_index=True)