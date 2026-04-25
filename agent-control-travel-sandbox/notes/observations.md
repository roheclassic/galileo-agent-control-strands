# 観察メモ

## Phase 0

- `uv venv` でセットアップを開始した。
- `uv pip install -e .` による editable install を完了した。
- 再現性のある実験のために deterministic な mock tool を用意した。

## Phase 1

- [x] Agent Control なしで planner を実行する。
- [x] Tokyo → Sapporo の最初の成功例を記録する。
- 結果: control なしの deterministic な mock tool で、41,666 円の旅程が安定して再現できた。

## Phase 2

- [x] flight の予算チェック用に pre-deny control を追加する。
- 結果: `flight-budget-guard` は `budget_max` が 50,000 円のケースで `search_flights` を止めた。
- その結果、agent は flight 選択を完了せず、予算に関する説明へフォールバックした。

## Phase 3

- [x] 制約修正用に pre-steer control を追加する。
- 結果: `itinerary-flight-conflict-steer` は `flight_allowed=False` なのに flight があるときに `assemble_itinerary` を steer した。
- 直接の guard check では、ground-only alternatives を促す `ControlSteerError` が返った。

## Phase 4

- [x] 総予算チェック用に post-deny control を追加する。
- 結果: `itinerary-total-budget-deny` は、組み立てた旅程が総予算を超えたときに post-execution で止めた。
- 直接の guard check では、`within_budget` が false であることを示す `ControlViolationError` が返った。

## Phase 5

- [x] control モデルについての振り返りを記録する。
- pre-deny は、tool 呼び出しが business logic に届かないという意味で、強い委譲の境界に感じられた。
- pre-steer は、実行可能な修正指示として表現できるときに有効だった。
- post-deny は、局所的な生成を許しつつ、後段で全体制約を守らせる最も素直な方法だった。
- centralized policy plane は観測しやすい一方で、信頼と正しさを一箇所に強く集中させる構造でもある。
- 一方で、実行ログからは control の効き方にも差があることが見えた。
- Phase 2 では、`search_flights` が deny されたあとに LLM が再試行しており、pre-deny は単に止めるだけでなく再試行を誘発することが分かった。
- Phase 3 では、steering_context が実質的に LLM への修正文として働き、flight を外した ground-only の回答に切り替わった。
- Phase 4 では、post-deny は `assemble_itinerary` を通る経路では有効だったが、LLM が tool を使わずに自力で答える経路は別に存在していた。つまり、post-deny は tool 経路の検閲としては強いが、LLM の直答経路までは捕まえない。

## メモ

- 各観察は短く、事実ベースで書く。
- pre/post で LLM の再試行挙動がどう違うかも記録する。
