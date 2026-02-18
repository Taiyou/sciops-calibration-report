# SciOps Simulation Calibration Report

sciops-sim ([Taiyou/sciops-sim](https://github.com/Taiyou/sciops-sim)) の AI 生産性パラメータを実証研究データで校正した分析レポート。

## Background

sciops-sim は論文「Science in the Loop」の主張を検証する PoC シミュレーションである。科学研究を 6 段階パイプライン（Survey → Hypothesis → Experiment → Analysis → Writing → Review）としてモデル化し、3 つの最適化戦略（Baseline / TOC+PDCA / AI-SciOps）のスループットを比較する。

**問題**: 元のシミュレーションでは全パラメータが仮定値であり、AI による自動化可能性（`ai_automatable`）や各ステージの throughput は著者の直感に基づいていた。

**本レポートの目的**: 公開されている AI 生産性研究のデータと学術 API から取得した定量データを用いて、仮定値の妥当性を検証し、校正後のシミュレーション結果がどう変わるかを報告する。

## Key Findings

| 指標 | 校正前 | 校正後（文献） | 校正後（統合） |
|------|--------|--------------|--------------|
| AI-SciOps 改善率（seed=42） | +36.6% | +25.0% | +32.2% |
| AI-SciOps 改善率（MC 100seeds 平均） | +31.6% | +21.7% | — |
| AI-SciOps Win Rate | 100/100 | 99/100 | — |

- 校正前後で **AI-SciOps が Baseline を上回るという定性的結論は維持** された
- ただし改善幅は約 30% 縮小し、より保守的で現実的な推定値となった
- 最大の修正は **Analysis ステージ** の `ai_automatable`: 0.90 → 0.408

## Documents

| ドキュメント | 内容 |
|-------------|------|
| [docs/methodology.md](docs/methodology.md) | 校正手法の詳細（逆算ロジック、加重平均、Beta 分布） |
| [docs/literature-mapping.md](docs/literature-mapping.md) | 8 つの AI 生産性研究とシミュレーションパラメータの対応表 |
| [docs/results.md](docs/results.md) | 校正前後のシミュレーション結果比較 |

## Code

| ファイル | 役割 |
|---------|------|
| [code/literature_calibration.py](code/literature_calibration.py) | 文献ベース校正モジュール |
| [code/api_calibration.py](code/api_calibration.py) | 公開 API（Crossref, OpenAlex, Semantic Scholar）校正モジュール |
| [code/run_calibrated.py](code/run_calibrated.py) | 統合校正シミュレーション実行スクリプト |
| [code/run_calibrated_mc.py](code/run_calibrated_mc.py) | Monte Carlo 校正版 |

## Data

| ファイル | 内容 |
|---------|------|
| [data/calibration_comparison.json](data/calibration_comparison.json) | 校正前後の単一シード結果 |
| [data/mc_calibration_comparison.json](data/mc_calibration_comparison.json) | Monte Carlo 100 seeds 比較結果 |

## Limitations

- **パラメータの校正であり、モデルの検証ではない**: シミュレーションの「入力」を改善しただけで、「出力」を実際の研究成果と比較したわけではない
- **モデル構造の妥当性は未検証**: 6 段階直列パイプラインが科学研究プロセスを正しく表現しているかは別問題
- **逆算に仮定が含まれる**: `observed_ai_level = 0.5` は推定であり、実際の研究でのAI利用度は不明
- **研究間の異質性**: Copilot のコーディングタスクと科学的データ分析は異なるタスクだが、同じステージにマッピングしている

## Related

- [Taiyou/sciops-sim](https://github.com/Taiyou/sciops-sim) - 元のシミュレーションリポジトリ
