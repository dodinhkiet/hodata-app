"""
forecast.py — Module dự báo nhu cầu cho Streamlit App
- WMA (Weighted Moving Average)
- SES (Simple Exponential Smoothing)
- Dự báo theo tuần cho SKU nhóm A
"""

import pandas as pd
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error


# ==========================================
# CHUẨN BỊ DỮ LIỆU THEO TUẦN
# ==========================================
def prepare_weekly_data(data):
    """
    Tạo pivot table theo tuần, loại tuần bất thường (Tết, tuần cuối không trọn).
    Trả về pivot_weekly và danh sách tuần.
    """
    df_sales = data['sales'].copy()

    df_sales['Week_Start'] = df_sales['Ngày tạo đơn'].dt.to_period('W').apply(lambda r: r.start_time)

    weekly_sku = df_sales.groupby(['Mã SKU', 'Week_Start'])['Số lượng sản phẩm'].sum().reset_index()
    pivot_weekly = weekly_sku.pivot(
        index='Week_Start', columns='Mã SKU', values='Số lượng sản phẩm'
    ).fillna(0).sort_index()

    # Phát hiện và loại tuần bất thường
    weekly_total = pivot_weekly.sum(axis=1)
    median_total = weekly_total.median()

    # Tuần có tổng SL < 30% median → bất thường (Tết, tuần không trọn)
    drop_weeks = weekly_total[weekly_total < median_total * 0.3].index.tolist()

    # Luôn loại tuần cuối nếu tổng SL quá thấp
    last_week = pivot_weekly.index[-1]
    if last_week not in drop_weeks and weekly_total.iloc[-1] < median_total * 0.5:
        drop_weeks.append(last_week)

    pivot_weekly = pivot_weekly.drop(drop_weeks, errors='ignore')

    return pivot_weekly, drop_weeks


# ==========================================
# HÀM DỰ BÁO
# ==========================================
def forecast_wma(series, n_test, weights=(0.5, 0.3, 0.2)):
    """Weighted Moving Average — trọng số giảm dần cho tuần cũ hơn."""
    w = np.array(weights)
    preds = []
    for i in range(n_test):
        idx = len(series) - n_test + i
        if idx >= len(w):
            window = series[idx - len(w): idx]
            pred = np.dot(w, window[::-1])
        else:
            pred = np.mean(series[:idx]) if idx > 0 else 0
        preds.append(max(0, pred))
    return np.array(preds)


def forecast_ses(series, n_test, alpha=None):
    """
    Simple Exponential Smoothing với alpha tối ưu.
    Công thức: L_t = α × Y_t + (1-α) × L_{t-1}
    """
    train = series[:-n_test]

    if len(train) < 3:
        return forecast_wma(series, n_test), 0.3

    # Tối ưu alpha bằng grid search
    if alpha is None:
        best_alpha, best_mae = 0.3, np.inf
        for a in np.arange(0.1, 0.95, 0.05):
            level = train[0]
            errs = []
            for j in range(1, len(train)):
                errs.append(abs(train[j] - level))
                level = a * train[j] + (1 - a) * level
            mae = np.mean(errs)
            if mae < best_mae:
                best_mae, best_alpha = mae, a
        alpha = best_alpha

    # Fit
    level = train[0]
    for val in train[1:]:
        level = alpha * val + (1 - alpha) * level

    # Rolling forecast
    preds = []
    for i in range(n_test):
        preds.append(max(0, level))
        actual_idx = len(series) - n_test + i
        level = alpha * series[actual_idx] + (1 - alpha) * level

    return np.array(preds), alpha


def optimize_ses_alpha(series):
    """Tìm alpha tối ưu cho SES trên toàn bộ series (dùng khi dự báo tương lai)."""
    if len(series) < 3:
        return 0.3

    best_alpha, best_mae = 0.3, np.inf
    for a in np.arange(0.1, 0.95, 0.05):
        level = series[0]
        errs = []
        for j in range(1, len(series)):
            errs.append(abs(series[j] - level))
            level = a * series[j] + (1 - a) * level
        mae = np.mean(errs)
        if mae < best_mae:
            best_mae, best_alpha = mae, a

    return best_alpha


# ==========================================
# ĐÁNH GIÁ MÔ HÌNH
# ==========================================
def evaluate_models(data, df_abcxyz, n_test=4):
    """
    Đánh giá WMA vs SES trên tập test (Leave-Last-N-Out).
    Trả về df_summary và best_models theo nhóm.
    """
    pivot_weekly, _ = prepare_weekly_data(data)

    sku_target = df_abcxyz[df_abcxyz['ABC'] == 'A']['Mã SKU'].tolist()
    sku_target = [s for s in sku_target if s in pivot_weekly.columns]

    group_results = {grp: {
        'WMA': {'mae': [], 'rmse': []},
        'SES': {'mae': [], 'rmse': []}
    } for grp in ['AX', 'AY', 'AZ']}

    for sku in sku_target:
        grp = df_abcxyz[df_abcxyz['Mã SKU'] == sku]['Nhóm'].iloc[0]
        series = pivot_weekly[sku].values.astype(float)

        if len(series) <= n_test:
            continue

        y_true = series[-n_test:]

        # WMA
        wma_pred = forecast_wma(series, n_test)
        group_results[grp]['WMA']['mae'].append(mean_absolute_error(y_true, wma_pred))
        group_results[grp]['WMA']['rmse'].append(np.sqrt(mean_squared_error(y_true, wma_pred)))

        # SES
        try:
            ses_pred, _ = forecast_ses(series, n_test)
            group_results[grp]['SES']['mae'].append(mean_absolute_error(y_true, ses_pred))
            group_results[grp]['SES']['rmse'].append(np.sqrt(mean_squared_error(y_true, ses_pred)))
        except Exception:
            group_results[grp]['SES']['mae'].append(mean_absolute_error(y_true, wma_pred))
            group_results[grp]['SES']['rmse'].append(np.sqrt(mean_squared_error(y_true, wma_pred)))

    # Tổng hợp
    summary_rows = []
    for grp in ['AX', 'AY', 'AZ']:
        for model in ['WMA', 'SES']:
            d = group_results[grp][model]
            if d['mae']:
                summary_rows.append({
                    'Nhóm': grp,
                    'Model': model,
                    'Số SKU': len(d['mae']),
                    'MAE (TB)': round(np.mean(d['mae']), 2),
                    'RMSE (TB)': round(np.mean(d['rmse']), 2)
                })

    df_summary = pd.DataFrame(summary_rows)

    # Chọn mô hình tốt nhất theo nhóm
    best_models = {}
    for grp in ['AX', 'AY', 'AZ']:
        grp_data = df_summary[df_summary['Nhóm'] == grp]
        if len(grp_data) == 2:
            wma_mae = grp_data[grp_data['Model'] == 'WMA']['MAE (TB)'].values[0]
            ses_mae = grp_data[grp_data['Model'] == 'SES']['MAE (TB)'].values[0]
            best_models[grp] = 'WMA' if wma_mae <= ses_mae else 'SES'
        else:
            best_models[grp] = 'WMA'

    return df_summary, best_models


# ==========================================
# DỰ BÁO TUẦN TIẾP THEO
# ==========================================
def forecast_next_week(data, df_abcxyz, best_models):
    """
    Dự báo tuần tiếp theo cho tất cả SKU nhóm A.
    Trả về DataFrame kết quả.
    """
    pivot_weekly, _ = prepare_weekly_data(data)
    df_catalog = data['catalog']

    sku_target = df_abcxyz[df_abcxyz['ABC'] == 'A']['Mã SKU'].tolist()
    sku_target = [s for s in sku_target if s in pivot_weekly.columns]

    results = []
    for sku in sku_target:
        grp = df_abcxyz[df_abcxyz['Mã SKU'] == sku]['Nhóm'].iloc[0]
        series = pivot_weekly[sku].values.astype(float)

        if best_models.get(grp, 'WMA') == 'WMA':
            w = np.array([0.5, 0.3, 0.2])
            if len(series) >= 3:
                pred_week = np.dot(w, series[-3:][::-1])
            else:
                pred_week = np.mean(series)
        else:
            alpha = optimize_ses_alpha(series)
            level = series[0]
            for val in series[1:]:
                level = alpha * val + (1 - alpha) * level
            pred_week = level

        pred_week = max(0, pred_week)

        ten_sp = df_catalog[df_catalog['Mã SKU'] == sku]['Tên sản phẩm']
        ten_sp = ten_sp.iloc[0] if not ten_sp.empty else sku

        results.append({
            'Nhóm': grp,
            'Mã SKU': sku,
            'Tên sản phẩm': ten_sp,
            'Dự báo tuần tới (SL)': round(pred_week, 1),
            'TB/ngày': round(pred_week / 7, 2),
            'Mô hình': best_models.get(grp, 'WMA')
        })

    df_forecast = pd.DataFrame(results)
    df_forecast = df_forecast.sort_values(['Nhóm', 'Dự báo tuần tới (SL)'], ascending=[True, False])

    return df_forecast


def get_sku_weekly_series(data, sku):
    """Lấy chuỗi bán theo tuần của 1 SKU (dùng cho biểu đồ)."""
    pivot_weekly, _ = prepare_weekly_data(data)

    if sku not in pivot_weekly.columns:
        return pd.DataFrame()

    series = pivot_weekly[sku].reset_index()
    series.columns = ['Tuần', 'Số lượng']
    return series

def get_sku_last_actual(data, sku):
    """Lấy giá trị thực tế tuần cuối cùng của 1 SKU (để so sánh với dự báo)."""
    pivot_weekly, _ = prepare_weekly_data(data)
    
    if sku not in pivot_weekly.columns:
        return None, None
    
    last_week = pivot_weekly.index[-1]
    last_value = pivot_weekly[sku].iloc[-1]
    
    return last_week, last_value

def get_sku_forecast_vs_actual(data, df_abcxyz, best_models, sku, n_test=4):
    """Lấy giá trị dự báo vs thực tế trên tập test của 1 SKU."""
    pivot_weekly, _ = prepare_weekly_data(data)
    
    if sku not in pivot_weekly.columns:
        return pd.DataFrame()
    
    series = pivot_weekly[sku].values.astype(float)
    weeks = list(pivot_weekly.index)
    
    if len(series) <= n_test:
        return pd.DataFrame()
    
    y_true = series[-n_test:]
    
    grp = df_abcxyz[df_abcxyz['Mã SKU'] == sku]['Nhóm'].iloc[0]
    model_name = best_models.get(grp, 'WMA')
    
    if model_name == 'WMA':
        y_pred = forecast_wma(series, n_test)
    else:
        y_pred, _ = forecast_ses(series, n_test)
    
    # Tuần tiếp theo (dự báo tương lai)
    if model_name == 'WMA':
        w = np.array([0.5, 0.3, 0.2])
        next_pred = np.dot(w, series[-3:][::-1]) if len(series) >= 3 else np.mean(series)
    else:
        alpha = optimize_ses_alpha(series)
        level = series[0]
        for val in series[1:]:
            level = alpha * val + (1 - alpha) * level
        next_pred = level
    
    next_pred = max(0, next_pred)
    
    result = pd.DataFrame({
        'Tuần': list(weeks[-n_test:]) + [weeks[-1] + pd.Timedelta(weeks=1)],
        'Thực tế': list(y_true) + [None],
        'Dự báo': list(y_pred) + [next_pred],
        'Loại': ['Test'] * n_test + ['Tương lai']
    })
    
    return result

def export_forecast_excel(df_forecast):
    """Xuất bảng dự báo ra bytes cho nút tải Excel."""
    from io import BytesIO

    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df_forecast.to_excel(writer, sheet_name='Dự_Báo_Tuần_Tới', index=False)

    output.seek(0)
    return output