# Calibration Methodology

## Overview

sciops-sim のシミュレーションパラメータを、(A) AI 生産性研究の文献データ、(B) 公開学術 API の定量データの 2 軸で校正する。

---

## 1. シミュレーションの AI ブースト計算式

`scientific_process.py` の `ProcessStep.effective_throughput()` は以下の計算式で AI の効果をモデル化している：

```
ai_boost = 1.0 + (ai_assistance_level * ai_automatable * ai_boost_coefficient)
effective_throughput = base_throughput * allocated_resources * ai_boost
```

- `ai_assistance_level`: 0.0〜1.0。AI-SciOps 戦略が段階的に引き上げる（0.3 → 0.7 → 0.9）
- `ai_automatable`: 0.0〜1.0。各ステージで AI が自動化できる割合（**校正対象**）
- `ai_boost_coefficient`: デフォルト 2.0。AI 効果の倍率スケール

さらに、`ai_assistance_level > 0.5` かつ `human_review_needed > 0.3` のとき人間レビューボトルネックが発生し、throughput が減衰する。

---

## 2. 文献ベース校正（校正 A）

### 2.1 逆算ロジック

研究で観測された生産性倍率（例: Copilot で 1.558 倍）から `ai_automatable` を逆算する。

計算式を変形：

```
multiplier = 1.0 + (observed_ai_level * ai_automatable * boost_coefficient)
```

を解いて：

```
ai_automatable = (multiplier - 1.0) / (observed_ai_level * boost_coefficient)
```

#### observed_ai_level の設定

ここで `observed_ai_level` は研究参加者が実際に AI を使った度合いを表す。シミュレーションの理論的最大値（1.0）ではなく、現実の部分的利用を反映して **0.5** と設定した。

根拠：
- GitHub Copilot は提案の約 30% が採択される（Copilot acceptance rate）
- ChatGPT を使った文章作成では、ユーザーが出力を編集・取捨選択する
- AI ツールの実効的な貢献度は「フル自動化」の半分程度と推定

この値を 1.0 にすると `ai_automatable` が極端に低くなり（例: 0.28）、0.3 にすると高くなりすぎる（例: 0.93）。0.5 は中間的な推定で、計画で想定した校正値（0.3〜0.7）と整合する。

#### 具体例: Analysis ステージ

Copilot RCT: multiplier = 1.558
```
ai_automatable = (1.558 - 1.0) / (0.5 * 2.0) = 0.558
```

METR: multiplier = 0.84（1.0 以下なので 0.0 として扱う）
```
ai_automatable = 0.0
```

### 2.2 加重平均

複数の研究がある場合、加重平均で統合する。重みは以下の 4 要素の積：

```
weight = study_type_reliability * relevance_weight * recency_bonus * sample_size_factor
```

| 要素 | 計算方法 |
|------|---------|
| study_type_reliability | RCT: 1.0, Meta-analysis: 0.9, Observational: 0.7, Survey: 0.5, Industry estimate: 0.4 |
| relevance_weight | 研究内容とステージの関連度（0〜1、手動設定） |
| recency_bonus | 2024年以降の研究に 1.1 倍のボーナス |
| sample_size_factor | min(2.0, log10(N)/3 + 0.5)。サンプルサイズが大きいほど重い |

#### Analysis の加重平均計算

Copilot の重み:
```
RCT(1.0) * relevance(0.7) * recency(1.0) * size(log10(95)/3 + 0.5)
= 1.0 * 0.7 * 1.0 * 1.16 = 0.812
```

METR の重み:
```
RCT(1.0) * relevance(0.3) * recency(1.1) * size(log10(16)/3 + 0.5)
= 1.0 * 0.3 * 1.1 * 0.90 = 0.297
```

加重平均:
```
(0.558 * 0.812 + 0.0 * 0.297) / (0.812 + 0.297) = 0.408
```

### 2.3 Monte Carlo 用 Beta 分布

100 seeds の Monte Carlo では、各シードで異なるパラメータ値をサンプリングする。各ステージに Beta 分布をフィットし、その分布からサンプリングする。

Beta 分布のパラメータ（alpha, beta）はモーメント法で推定：

```
variance = (ci_width / 4)^2  # 95% CI ≈ 4 sigma
common = mean * (1 - mean) / variance - 1
alpha = mean * common
beta = (1 - mean) * common
```

---

## 3. API ベース校正（校正 B）

### 3.1 Crossref API → Review ステージ

投稿〜採択の期間を実測し、Review の `base_throughput` と `uncertainty` を校正。

- **フィルタ**: `type:journal-article,from-accepted-date:2023-01-01`
- **計算**: `accepted_date - created_date`（日数）の中央値と IQR
- **throughput 変換**: `base_throughput = 60 / median_review_days`（60日を基準値 1.0 とする）
- **uncertainty 変換**: `uncertainty = IQR / median * 0.4 + 0.1`

### 3.2 OpenAlex API → 全体生産性

LLM 普及前後（2019-2022 vs 2023-2025）の分野別論文出版数の変化率を計測。シミュレーションの AI-SciOps 改善率と比較する外部参照値として使用。

### 3.3 Semantic Scholar API → Analysis ステージ

研究タイプ分類（empirical / theoretical / review）の比率から、分析ステージの AI 自動化可能性を補強推定。

---

## 4. 統合校正

文献校正（校正 A）と API 校正（校正 B）を統合する際のルール：

1. `ai_automatable` は文献校正の値を使用
2. Review の `base_throughput`, `uncertainty` は API 校正の値で上書き
3. Analysis の `ai_automatable` は API データが利用可能な場合のみ上書き（文献値が優先）
4. Baseline と TOC+PDCA は `ai_automatable` を使わないため、文献校正の影響を受けない

---

## 5. 検証基準

校正結果の妥当性を以下の基準で判定：

1. **方向チェック**: 校正後 AI-SciOps 改善率 < 校正前（+36.6%）
2. **範囲チェック**: 改善率が +10〜40% の範囲内（Stanford HAI 2025 AI Index の知識労働生産性レンジ）
3. **ボトルネック保持**: Review が依然として主要ボトルネック
4. **順序保持**: ステージ間の AI 自動化順位が大きく変わらない
5. **Win Rate**: Monte Carlo で AI-SciOps が Baseline を上回る割合が 90% 以上
