"""
recommendation.py — Mô hình gợi ý sản phẩm cho Streamlit App
Tính năng 1: Gợi ý SP Tương tự (Content-Based Filtering)
Tính năng 2: Gợi ý Bán chéo (MBA + Item-Based CF)
"""

import pandas as pd
import numpy as np
import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from mlxtend.frequent_patterns import apriori, association_rules
from mlxtend.preprocessing import TransactionEncoder
from collections import Counter


# ==========================================
# TÍNH NĂNG 1: GỢI Ý THAY THẾ (SUBSTITUTE)
# ==========================================
class SubstituteFeature:
    """Gợi ý sản phẩm thay thế bằng Content-Based Filtering theo Loại SP"""

    def __init__(self, catalog_df):
        self.catalog = catalog_df.copy().reset_index(drop=True)
        self.similarity_matrix = None
        self._build_model()

    def _clean_text(self, text):
        """Làm sạch tên sản phẩm — giữ lại từ khóa chức năng"""
        text = str(text).lower()
        text = re.sub(r'\d+(\.\d+)?\s*(cm|mm|ml|l|kg|g)\b', '', text)
        text = re.sub(r'màu\s+\w+', '', text)
        text = re.sub(r'size\s+\w+', '', text)
        text = re.sub(r'\([^)]*\)', '', text)
        text = re.sub(
            r'[^a-zàáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễ'
            r'ìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ\s]', ' ', text
        )
        return re.sub(r'\s+', ' ', text).strip()

    def _build_model(self):
        self.catalog['Tên_Clean'] = self.catalog['Tên sản phẩm'].apply(self._clean_text)

        # TF-IDF (40%)
        tfidf = TfidfVectorizer(max_features=100, min_df=2, max_df=0.8, ngram_range=(1, 2))
        tfidf_matrix = tfidf.fit_transform(self.catalog['Tên_Clean'])
        df_tfidf = pd.DataFrame(tfidf_matrix.toarray(), index=self.catalog['Mã SKU'])

        # Loại SP (50%)
        df_loai_sp = pd.get_dummies(
            self.catalog[['Mã SKU', 'Loại SP']], columns=['Loại SP']
        ).set_index('Mã SKU')

        # Danh mục (5%)
        df_category = pd.get_dummies(
            self.catalog[['Mã SKU', 'Danh mục']], columns=['Danh mục']
        ).set_index('Mã SKU')

        # Giá bán log-transformed (5%)
        df_price = pd.DataFrame(
            np.log1p(self.catalog[['Giá bán']].values),
            index=self.catalog['Mã SKU'], columns=['Giá_Log']
        )

        # Ghép features
        df_features = pd.concat([
            df_loai_sp  * 0.50,
            df_tfidf    * 0.40,
            df_category * 0.05,
            df_price    * 0.05,
        ], axis=1).fillna(0)

        sim_matrix = cosine_similarity(df_features)
        self.similarity_matrix = pd.DataFrame(
            sim_matrix, index=df_features.index, columns=df_features.index
        )

    def get_substitutes(self, target_sku, top_k=5, price_tolerance=0.3):
        """
        Gợi ý SP thay thế:
          Hard Filter 1: Cùng Loại SP
          Hard Filter 2: Giá chênh tối đa price_tolerance (fallback 50%)
        """
        if target_sku not in self.similarity_matrix.index:
            return []

        target_info = self.catalog[self.catalog['Mã SKU'] == target_sku]
        if target_info.empty:
            return []

        target_price = target_info.iloc[0]['Giá bán']
        target_loai_sp = target_info.iloc[0]['Loại SP']

        similar_candidates = self.similarity_matrix[target_sku].nlargest(80).iloc[1:]

        def _filter(candidates, tol):
            min_p = target_price * (1 - tol)
            max_p = target_price * (1 + tol)
            result = []
            for sku in candidates.index:
                rec_info = self.catalog[self.catalog['Mã SKU'] == sku]
                if rec_info.empty:
                    continue
                if rec_info.iloc[0]['Loại SP'] != target_loai_sp:
                    continue
                if not (min_p <= rec_info.iloc[0]['Giá bán'] <= max_p):
                    continue
                result.append(sku)
                if len(result) == top_k:
                    break
            return result

        valid_recs = _filter(similar_candidates, price_tolerance)
        if len(valid_recs) < top_k:
            valid_recs = _filter(similar_candidates, 0.5)

        return valid_recs

    def get_substitute_details(self, target_sku, top_k=5):
        """Trả về DataFrame chi tiết gợi ý thay thế (dùng cho hiển thị trên Streamlit)"""
        recs = self.get_substitutes(target_sku, top_k)
        if not recs:
            return pd.DataFrame()

        target_info = self.catalog[self.catalog['Mã SKU'] == target_sku].iloc[0]
        target_price = target_info['Giá bán']

        rows = []
        for sku in recs:
            rec_info = self.catalog[self.catalog['Mã SKU'] == sku].iloc[0]
            sim_score = self.similarity_matrix.loc[target_sku, sku]
            price_diff = (rec_info['Giá bán'] - target_price) / target_price * 100

            rows.append({
                'Mã SKU': sku,
                'Tên sản phẩm': rec_info['Tên sản phẩm'],
                'Loại SP': rec_info['Loại SP'],
                'Giá bán': rec_info['Giá bán'],
                'Chênh lệch giá (%)': round(price_diff, 1),
                'Điểm tương đồng': round(sim_score, 4)
            })

        return pd.DataFrame(rows)


# ==========================================
# TÍNH NĂNG 2: GỢI Ý BÁN CHÉO (CROSS-SELL)
# ==========================================
class CrossSellFeature:
    """Gợi ý bán chéo: MBA (Tầng 1) + Item-Based CF (Tầng 2)"""

    def __init__(self, sales_df, catalog_df, min_support=0.005, min_confidence=0.2):
        self.sales = sales_df
        self.catalog = catalog_df
        self.min_support = min_support
        self.min_confidence = min_confidence
        self.rules = None
        self.cooccurrence = {}
        self.n_rules = 0
        self.n_pairs = 0
        self.n_sku_cf = 0
        self._build_model()

    def _build_model(self):
        # Lọc đơn hàng ≥2 SP
        order_counts = self.sales.groupby('Mã đơn hàng')['Mã SKU'].nunique()
        multi_orders = order_counts[order_counts >= 2].index
        df_multi = self.sales[self.sales['Mã đơn hàng'].isin(multi_orders)]

        transactions = df_multi.groupby('Mã đơn hàng')['Mã SKU'].apply(list).tolist()

        # ===== Tầng 1: MBA (Apriori) =====
        te = TransactionEncoder()
        te_array = te.fit_transform(transactions)
        df_encoded = pd.DataFrame(te_array, columns=te.columns_)

        frequent = apriori(df_encoded, min_support=self.min_support, use_colnames=True)
        frequent['length'] = frequent['itemsets'].apply(len)
        rules = association_rules(frequent, metric='confidence', min_threshold=self.min_confidence)
        self.rules = rules.sort_values('lift', ascending=False)
        self.n_rules = len(self.rules)

        # ===== Tầng 2: Item-Based CF (Jaccard) =====
        all_transactions = df_multi.groupby('Mã đơn hàng')['Mã SKU'].apply(
            lambda x: list(set(x))
        ).tolist()

        pair_counts = Counter()
        item_counts = Counter()

        for items in all_transactions:
            for item in items:
                item_counts[item] += 1
            for i in range(len(items)):
                for j in range(i + 1, len(items)):
                    pair = tuple(sorted([items[i], items[j]]))
                    pair_counts[pair] += 1

        for (a, b), count in pair_counts.items():
            if count >= 2:
                jaccard = count / (item_counts[a] + item_counts[b] - count)
                self.cooccurrence.setdefault(a, {})[b] = jaccard
                self.cooccurrence.setdefault(b, {})[a] = jaccard

        self.n_pairs = sum(1 for c in pair_counts.values() if c >= 2)
        self.n_sku_cf = len(self.cooccurrence)

    def recommend(self, basket_skus, top_k=5, strategy='hybrid'):
        """
        Gợi ý bán chéo.
        strategy: 'mba_only', 'cf_only', 'hybrid'
        """
        recommendations = []
        seen = set(basket_skus)

        # Tầng 1: MBA
        if strategy in ['mba_only', 'hybrid'] and self.rules is not None and not self.rules.empty:
            mba_scores = {}
            for sku in basket_skus:
                for _, rule in self.rules.iterrows():
                    if sku in rule['antecedents']:
                        for con in rule['consequents']:
                            if con not in seen:
                                score = rule['lift'] * rule['confidence']
                                mba_scores[con] = max(mba_scores.get(con, 0), score)

            for sku in sorted(mba_scores, key=mba_scores.get, reverse=True):
                recommendations.append(sku)
                seen.add(sku)
                if len(recommendations) >= top_k:
                    return recommendations

        # Tầng 2: Item-Based CF
        if strategy in ['cf_only', 'hybrid'] and self.cooccurrence:
            cf_scores = {}
            for sku in basket_skus:
                if sku in self.cooccurrence:
                    for neighbor, score in self.cooccurrence[sku].items():
                        if neighbor not in seen:
                            cf_scores[neighbor] = max(cf_scores.get(neighbor, 0), score)

            for sku in sorted(cf_scores, key=cf_scores.get, reverse=True):
                recommendations.append(sku)
                seen.add(sku)
                if len(recommendations) >= top_k:
                    return recommendations

        return recommendations

    def recommend_details(self, basket_skus, top_k=5):
        """Trả về DataFrame chi tiết gợi ý bán chéo (dùng cho Streamlit)"""
        recs = self.recommend(basket_skus, top_k, strategy='hybrid')
        if not recs:
            return pd.DataFrame()

        # Xác định nguồn gợi ý (MBA hay CF)
        mba_recs = set(self.recommend(basket_skus, top_k=50, strategy='mba_only'))

        rows = []
        for sku in recs:
            info = self.catalog[self.catalog['Mã SKU'] == sku]
            if info.empty:
                continue
            info = info.iloc[0]
            source = 'MBA' if sku in mba_recs else 'Item-Based CF'

            rows.append({
                'Mã SKU': sku,
                'Tên sản phẩm': info['Tên sản phẩm'],
                'Danh mục': info['Danh mục'],
                'Giá bán': info['Giá bán'],
                'Nguồn gợi ý': source
            })

        return pd.DataFrame(rows)

    def get_top_rules(self, top_n=10):
        """Trả về top N luật MBA (dùng cho hiển thị)"""
        if self.rules is None or self.rules.empty:
            return pd.DataFrame()

        rows = []
        for _, rule in self.rules.head(top_n).iterrows():
            ant_names = []
            for s in list(rule['antecedents']):
                info = self.catalog[self.catalog['Mã SKU'] == s]
                ant_names.append(info.iloc[0]['Tên sản phẩm'][:40] if not info.empty else s)

            con_names = []
            for s in list(rule['consequents']):
                info = self.catalog[self.catalog['Mã SKU'] == s]
                con_names.append(info.iloc[0]['Tên sản phẩm'][:40] if not info.empty else s)

            rows.append({
                'Nếu mua': ', '.join(ant_names),
                'Gợi ý': ', '.join(con_names),
                'Support (%)': round(rule['support'] * 100, 2),
                'Confidence (%)': round(rule['confidence'] * 100, 1),
                'Lift': round(rule['lift'], 2)
            })

        return pd.DataFrame(rows)


# ==========================================
# HÀM KHỞI TẠO MÔ HÌNH (gọi từ app.py)
# ==========================================
def build_models(data):
    """
    Xây dựng cả 2 mô hình gợi ý từ dữ liệu.
    Trả về dict chứa 2 model.
    """
    substitute_model = SubstituteFeature(data['catalog'])
    crosssell_model = CrossSellFeature(data['sales'], data['catalog'])

    return {
        'substitute': substitute_model,
        'crosssell': crosssell_model
    }