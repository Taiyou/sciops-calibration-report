# Literature-to-Parameter Mapping

8 つの AI 生産性研究をシミュレーションの 6 ステージにマッピングする。

---

## Study Registry

### 1. Peng et al. (2023) — GitHub Copilot RCT

| 項目 | 値 |
|------|---|
| 論文 | The Impact of AI on Developer Productivity: Evidence from GitHub Copilot |
| 種別 | RCT |
| サンプルサイズ | 95（完了 35） |
| 知見 | HTTP サーバー実装タスクの完了が 55.8% 高速化 |
| 生産性倍率 | 1.558x |
| 信頼区間 | [1.2, 2.0]（推定） |
| 該当ステージ | Analysis, Writing |
| 関連度 | 0.7（コーディングタスク。科学的分析と類似するが完全一致ではない） |
| 校正への影響 | Analysis の ai_automatable を引き上げる主要なエビデンス |

### 2. Noy & Zhang (2023) — ChatGPT Writing Productivity

| 項目 | 値 |
|------|---|
| 論文 | Experimental evidence on the productivity effects of generative AI (Science) |
| 種別 | RCT |
| サンプルサイズ | 444 |
| 知見 | プロフェッショナルな文章作成タスクの時間が 40% 短縮、品質が 18% 向上 |
| 生産性倍率 | 1.667x |
| 信頼区間 | [1.4, 2.0] |
| 該当ステージ | Writing, Hypothesis |
| 関連度 | 0.9（文章作成は科学論文執筆と直接的に関連） |
| 校正への影響 | Writing ステージの主要エビデンス。最も強い実験的裏付け |

### 3. METR (2025) — AI Developer Productivity

| 項目 | 値 |
|------|---|
| 論文 | Measuring the Impact of Early-2025 AI on Experienced OSS Developer Productivity |
| 種別 | RCT |
| サンプルサイズ | 16（開発者）、246（タスク） |
| 知見 | 経験豊富な OSS 開発者が AI ツール使用で 19% **遅くなった**（95% CI: -40% to -2%） |
| 生産性倍率 | 0.84x |
| 信頼区間 | [0.60, 0.98] |
| 該当ステージ | Analysis |
| 関連度 | 0.3（N=16 と小規模。自分が熟知したコードベースでの結果であり、一般化に注意） |
| 校正への影響 | Analysis の ai_automatable を引き下げる。ただし重みを低く設定（0.3）しているため影響は限定的 |

**備考**: この研究は AI 生産性の「反例」として重要。熟練者が複雑な既知タスクに AI を使うと、コンテキスト切り替えや AI 出力の検証コストで逆効果になりうることを示唆する。ただし小規模かつ特殊な条件のため、一般的な科学的データ分析への適用は慎重に行う。

### 4. Rayyan (2024) — AI Systematic Review Screening

| 項目 | 値 |
|------|---|
| 論文 | Evaluation of Rayyan AI Tool for Systematic Literature Review Screening (ISPOR 2024) |
| 種別 | Observational |
| サンプルサイズ | 不明 |
| 知見 | システマティックレビューのタイトル/抄録スクリーニングの時間が 40-50% 短縮 |
| 生産性倍率 | 1.835x（中央値推定） |
| 信頼区間 | [1.3, 3.0] |
| 該当ステージ | Survey |
| 関連度 | 0.8（文献サーベイのスクリーニングに直接該当） |
| 校正への影響 | Survey の ai_automatable を支持する主要エビデンス |

### 5. ASReview (2020) — ML for Systematic Reviews

| 項目 | 値 |
|------|---|
| 論文 | An open source machine learning framework for efficient and transparent systematic reviews (Nature Machine Intelligence) |
| 種別 | Validation study |
| サンプルサイズ | 不明 |
| 知見 | アクティブラーニングによりスクリーニング作業量が最大 90% 削減 |
| 生産性倍率 | 3.0x（保守的推定。理想条件では 10x） |
| 信頼区間 | [1.5, 10.0] |
| 該当ステージ | Survey |
| 関連度 | 0.5（理想条件での上限値。実運用では低下する可能性が高い） |
| 校正への影響 | Survey の上限値を提供。加重平均では Rayyan より低い重み |

### 6. Liang et al. (2024) — GPT-4 Peer Review

| 項目 | 値 |
|------|---|
| 論文 | GPT-4 peer review overlap study |
| 種別 | Observational |
| サンプルサイズ | 不明 |
| 知見 | GPT-4 のレビューコメントと人間レビュアーのコメントの重複率が 30.1-35.3%（人間同士は 28.6-39.2%） |
| 生産性倍率 | 1.40x（推定） |
| 信頼区間 | [1.15, 1.65] |
| 該当ステージ | Review |
| 関連度 | 0.7（査読プロセスに直接該当） |
| 校正への影響 | Review の ai_automatable（0.40）がほぼそのまま維持される |

### 7. McKinsey (2023) — Pharma R&D Automation

| 項目 | 値 |
|------|---|
| 論文 | McKinsey pharma R&D automation estimate |
| 種別 | Industry estimate |
| サンプルサイズ | 不明 |
| 知見 | 包括的な自動化により R&D コストが約 25% 削減 |
| 生産性倍率 | 1.29x |
| 信頼区間 | [1.10, 1.50] |
| 該当ステージ | Experiment |
| 関連度 | 0.4（産業推定値。実験的検証ではない） |
| 校正への影響 | Experiment の唯一のデータソース。ai_automatable（0.30）がほぼ維持 |

### 8. LLM Paper Output (2025) — Publication Rates

| 項目 | 値 |
|------|---|
| 論文 | LLM impact on scientific publication rates |
| 種別 | Observational |
| サンプルサイズ | 約 200 万論文 |
| 知見 | LLM 採用後に 43-89% の論文数増加 |
| 生産性倍率 | 1.66x（中央値推定） |
| 信頼区間 | [1.43, 1.89] |
| 該当ステージ | Survey, Writing |
| 関連度 | 0.5（複数ステージの効果が混在。因果関係の特定が困難） |
| 校正への影響 | Survey と Writing に分散して寄与 |

---

## Stage-to-Study Mapping Summary

| ステージ | 該当研究 | 校正前 | 校正後 | 最大変動要因 |
|----------|---------|--------|--------|------------|
| Survey | rayyan, asreview, llm_output | 0.80 | 0.784 | 変動小。複数の研究が高い自動化可能性を支持 |
| Hypothesis | noy_zhang | 0.60 | 0.667 | 微増。Noy & Zhang のアイデア生成要素 |
| Experiment | mckinsey | 0.30 | 0.290 | 変動小。物理的制約により AI の効果は限定的 |
| **Analysis** | **peng_copilot, metr** | **0.90** | **0.408** | **最大の修正。Copilot (+55.8%) と METR (-19%) の加重平均** |
| Writing | peng_copilot, noy_zhang, llm_output | 0.70 | 0.634 | 微減。複数の研究が 40-55% 改善を支持 |
| Review | liang_gpt4 | 0.40 | 0.400 | 変動なし。AI の査読支援は約 30% にとどまる |

---

## Key Observations

1. **Analysis ステージが最大の過大評価**: 元の 0.90（「データ分析の 90% は AI で自動化可能」）は Copilot と METR のエビデンスから見て楽観的すぎる。校正後の 0.408 は「約 40% が自動化可能」を意味し、ルーチン的な統計処理は AI で加速できるが、複雑な分析や解釈は依然として人間に依存することを反映する

2. **Survey と Writing は元の仮定値が概ね妥当**: 文献サーベイのスクリーニングと科学論文の執筆は、AI ツールの恩恵を最も受けるタスクであることが複数の研究で確認された

3. **Experiment は外部データが乏しい**: McKinsey の産業推定値のみであり、科学実験における AI の効果を直接測定した研究は見つからなかった。自動化ラボ（self-driving labs）の事例はあるが、一般的な科学実験への適用は限定的

4. **Review は 1 研究のみ**: GPT-4 査読重複率の研究だけが Review にマッピングされている。AI 査読は表層的な問題（形式、一貫性、統計手法）を検出できるが、深い批判的評価は困難というのが現状の合意
