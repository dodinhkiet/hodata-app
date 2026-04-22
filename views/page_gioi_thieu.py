"""
page_gioi_thieu.py — Trang Giới thiệu
"""

import streamlit as st


def render():
    # Header
    st.markdown("""
    <div class="main-header">
        <h1>ℹ️ Giới thiệu Hệ thống</h1>
        <p>Hệ thống Hỗ trợ Gợi ý Sản phẩm & Tối ưu Tồn kho</p>
    </div>
    """, unsafe_allow_html=True)

    # Thông tin chung
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("#### 🏢 Thông tin")
        st.markdown("""
        - **Công ty:** Công ty Cổ phần Đồng Tâm Hodata
        - **Lĩnh vực:** Phân phối đồ gia dụng
        - **Nhãn hiệu chính:** INOCHI, Kaiyo, Lock & Lock, Sunkun, Enchen, EcoKit
        - **Khu vực:** Miền Trung, Việt Nam
        """)

    with col2:
        st.markdown("#### 🎯 Mục tiêu hệ thống")
        st.markdown("""
        - Hỗ trợ **nhân viên bán hàng** gợi ý sản phẩm cho khách
        - Hỗ trợ **quản lý kho** theo dõi tồn kho và nhập hàng
        - **Tự động cập nhật** khi upload dữ liệu mới
        """)

    st.divider()

    # Kiến trúc hệ thống
    st.markdown("#### 🏗️ Kiến trúc hệ thống")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown("""
        <div style="background: #f0f9ff; border-radius: 10px; padding: 1.2rem; border-left: 4px solid #2d5f8a; height: 100%;">
            <h4 style="color: #1e3a5f; margin-top: 0;">📥 Đầu vào</h4>
            <p style="font-size: 0.85rem; color: #475569;">
                File Excel đã xử lý gồm 3 sheet:<br>
                • <strong>Bán hàng</strong> — lịch sử giao dịch<br>
                • <strong>Danh mục SP</strong> — thông tin sản phẩm<br>
                • <strong>Tồn kho</strong> — số lượng tồn hiện tại
            </p>
        </div>
        """, unsafe_allow_html=True)

    with col2:
        st.markdown("""
        <div style="background: #f0fdf4; border-radius: 10px; padding: 1.2rem; border-left: 4px solid #10b981; height: 100%;">
            <h4 style="color: #065f46; margin-top: 0;">⚙️ Xử lý</h4>
            <p style="font-size: 0.85rem; color: #475569;">
                <strong>Gợi ý sản phẩm:</strong><br>
                • Content-Based Filtering (Substitute)<br>
                • MBA + Item-Based CF (Cross-sell)<br><br>
                <strong>Tối ưu tồn kho:</strong><br>
                • ABC-XYZ, Safety Stock, ROP<br>
                • Dự báo WMA / SES
            </p>
        </div>
        """, unsafe_allow_html=True)

    with col3:
        st.markdown("""
        <div style="background: #fefce8; border-radius: 10px; padding: 1.2rem; border-left: 4px solid #f59e0b; height: 100%;">
            <h4 style="color: #92400e; margin-top: 0;">📤 Đầu ra</h4>
            <p style="font-size: 0.85rem; color: #475569;">
                • Dashboard tổng quan kinh doanh<br>
                • Gợi ý SP tương tự & bán chéo<br>
                • Cảnh báo tồn kho tự động<br>
                • Dự báo nhu cầu tuần tới<br>
                • Xuất báo cáo Excel
            </p>
        </div>
        """, unsafe_allow_html=True)

    st.divider()

    # Phương pháp
    st.markdown("#### 📚 Phương pháp sử dụng")

    tab1, tab2 = st.tabs(["🔄 Gợi ý sản phẩm", "📦 Tối ưu tồn kho"])

    with tab1:
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("""
            **Tính năng 1 — Gợi ý SP tương tự (Substitute)**
            
            Phương pháp: **Content-Based Filtering**
            
            Xây dựng vector đặc trưng cho mỗi SP dựa trên:
            - Loại SP (50%) — ràng buộc chính
            - TF-IDF tên SP (40%) — từ khóa chức năng
            - Danh mục (5%) + Giá bán (5%)
            
            Đo độ tương đồng bằng **Cosine Similarity**, áp dụng hard filter cùng Loại SP 
            và giá chênh tối đa 30%.
            """)
        with col2:
            st.markdown("""
            **Tính năng 2 — Gợi ý bán chéo (Cross-sell)**
            
            Phương pháp: **Cascade Hybrid**
            
            - **Tầng 1 — MBA (Apriori):** Khai phá luật kết hợp từ lịch sử đồng mua. 
              Ưu tiên gợi ý chính xác nhất.
            - **Tầng 2 — Item-Based CF:** Đo Jaccard Similarity trên co-purchase matrix. 
              Bổ sung khi MBA không đủ gợi ý.
            
            Kiến trúc cascade đảm bảo chất lượng (MBA) + độ phủ (CF).
            """)

    with tab2:
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("""
            **Phân loại & Cảnh báo tồn kho**
            
            - **ABC:** Phân loại theo doanh thu tích lũy (80/95/100%)
            - **XYZ:** Phân loại theo hệ số biến thiên CV
            - **Ma trận 9 ô:** Kết hợp ABC-XYZ → chiến lược quản lý riêng
            - **Safety Stock:** SS = Z × σ × √LT (Z-score theo nhóm)
            - **Reorder Point:** ROP = D × LT + SS
            - **Lead Time:** Ước lượng PERT theo nhãn hiệu
            """)
        with col2:
            st.markdown("""
            **Dự báo nhu cầu**
            
            Dự báo theo **tuần** cho SKU nhóm A:
            
            - **WMA** (Weighted Moving Average): Trung bình trọng số 3 tuần gần nhất 
              (0.5, 0.3, 0.2). Phản ứng nhanh với biến động.
            - **SES** (Simple Exponential Smoothing): Làm trơn hàm mũ với alpha tối ưu. 
              Nhớ toàn bộ lịch sử, ổn định hơn.
            
            Tự động chọn mô hình tốt nhất theo nhóm dựa trên MAE.
            """)

    st.divider()

    # Hướng dẫn sử dụng
    st.markdown("#### 📖 Hướng dẫn sử dụng")

    st.markdown("""
    1. **Upload dữ liệu:** Ở sidebar bên trái, upload file Excel đã xử lý (hoặc dùng dữ liệu mặc định).
    2. **Tổng quan:** Xem KPI, biểu đồ doanh thu, top sản phẩm. Dùng bộ lọc tháng/danh mục.
    3. **Gợi ý sản phẩm:** Chọn SP → xem gợi ý thay thế hoặc chọn giỏ hàng → xem gợi ý bán chéo.
    4. **Quản lý tồn kho:** Xem ABC-XYZ, cảnh báo tồn kho, dự báo nhu cầu. Tải Excel để theo dõi chi tiết.
    5. **Cập nhật:** Upload file mới → toàn bộ hệ thống tự động cập nhật.
    """)