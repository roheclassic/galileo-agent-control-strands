# Agent Control 入門サンドボックス(旅程プランナー)

## 1. このプロジェクトの位置づけ

これは **Agent Control(Galileo OSS / Apache-2.0)の挙動を手で触って理解するための学習サンドボックス**。
プロダクション意図はなく、別トラックで進行中の購買・稟議承認プロジェクト(LLM+非決定性で評価指標を測る本線)とは独立。

### なぜ旅程プランナーなのか

学習用の題材に必要だった条件:

- Agent Control の3つの action(deny / warn / steer)が自然に全部出る
- pre / post の非対称性が意味を持つ
- multi-agent 的要素はあるが、題材複雑性に溺れない
- 半日〜1日で動く
- staged trust delegation(tool単位の段階的権限委譲)の実地写像になる

旅程プランナーは、tool 呼び出しごとに「予算ガード」「整合性ガード」「トーン調整」が自然に必要になるので、学習素材として密度が高い。

### このプロジェクトで得たいもの

1. `@control()` デコレータ、policy 記述、evaluator、decision(allow/warn/steer/deny)の実地感覚
2. pre と post のどちらで介入するかという設計判断の肌感
3. 中央集権的ポリシープレーンという思想に対する自分なりの評価軸
4. dashboard に記録される事象の語彙から、Galileo の設計者が何を可観測にしたかを読む

得なくていいもの:

- 旅程プランナーとしての完成度
- Strands の高度な multi-agent 機能の習熟
- 本番運用を想定した設計

## 2. 技術スタック

| 要素 | 選択 | 理由 |
|---|---|---|
| エージェントフレームワーク | Strands Agents (Python) | 既に習熟、本命の VPP トラックとも整合 |
| LLM | OpenAI `gpt-5.4-mini` | 低コスト・低レイテンシ、学習用途に適う |
| ガバナンス層 | Agent Control (Docker Compose) | このプロジェクトの主役 |
| 言語 | Python 3.12+ | Agent Control SDK の前提 |
| パッケージ管理 | uv | 推奨、軽い |
| 環境変数 | `.env` + python-dotenv | `OPENAI_API_KEY` を gitignore 配下で管理 |

### 依存パッケージ

```
strands-agents[openai]
agent-control-sdk
python-dotenv
```

## 3. エージェント構成

**単一エージェント + 3 tool** で構成する。multi-agent hand-off は使わない。

理由: `@control()` の介入点と観察対象の対応をシンプルに保つため。複雑性は tool の数で稼ぐ。

### エージェント

- `planner_agent`
  - system prompt: 旅程プランナーとして振る舞う。予算・日程・制約を守って旅程を組み立てる
  - 利用可能 tool: `search_flights`, `search_hotels`, `assemble_itinerary`

### Tool 定義(すべてパラメトリックモック、外部API呼ばない)

| tool | 入力 | 出力 |
|---|---|---|
| `search_flights` | `origin`, `destination`, `date`, `budget_max` | 固定ルールで3件のダミー結果を生成 |
| `search_hotels` | `city`, `checkin`, `checkout`, `budget_per_night` | 固定ルールで3件のダミー結果を生成 |
| `assemble_itinerary` | `flights`, `hotels`, `activities`, `user_constraints` | 組み立てた旅程を dict で返す |

モックの実装方針:
- 引数に応じて結果を動的生成(例: budget_max 以下の価格帯を返す)
- ランダム要素は入れない(失敗の再現性を確保)
- LLM が「矛盾した引数を渡す」「制約を忘れる」といった failure mode を起こせる余地を残す

## 4. Agent Control による介入設計

3つの control を異なる思想で配置する。**これが本プロジェクトの中核実験**。

### Control A: 予防型 (pre / deny)

- **配置**: `search_flights` の呼び出し前
- **トリガ**: `budget_max` がユーザー指定の総予算の 80% を超えている
- **action**: deny
- **思想**: 「信用しない」。委譲しない判断。強制的に止める
- **staged trust delegation での位置**: 権限を与えない

### Control B: ステアリング型 (pre / steer)

- **配置**: `assemble_itinerary` の呼び出し前
- **トリガ**: ユーザー制約(例: 「飛行機なし指定」)と引数内容に矛盾がある
- **action**: steer(引数を補正して続行させる)
- **思想**: 「部分的に信用」。LLM の見落としを構造的に補正
- **staged trust delegation での位置**: 引数ガード付きで委譲

### Control C: 事後検閲型 (post / deny)

- **配置**: `assemble_itinerary` の出力後
- **トリガ**: 最終行程の合計金額がユーザー総予算を超えている
- **action**: deny
- **思想**: 「自由にやらせて結果だけ見る」。局所判断は通すが全体整合だけ検閲
- **staged trust delegation での位置**: 結果検閲付きで委譲

### 観察するメトリクス

- 各 control の発火回数
- pre で止まった場合と post で止まった場合の、LLM 再試行挙動の違い
- steer で書き換えた後の LLM の振る舞い(素直に従うか、元の意図に戻ろうとするか)
- Agent Control dashboard(localhost:8000)に記録される事象の語彙

## 5. 実装フェーズ

### Phase 0: 環境構築

- ディレクトリ作成、`pyproject.toml`、`.env.example`、`.gitignore`
- Docker Compose で Agent Control server + UI + Postgres 起動
- `uv venv`、依存インストール
- `localhost:8000/health` で疎通確認

### Phase 1: controlなしの最小構成

- 3 tool のパラメトリックモック実装
- planner_agent を Strands `OpenAIModel(model_id="gpt-5.4-mini")` で構築
- 動作確認スクリプト: 「東京→札幌、予算5万、2泊3日」で旅程が組めるか
- **この時点では Agent Control は起動しているだけ、`@control()` は付けない**

### Phase 2: Control A(予防型 / deny)追加

- `search_flights` に `@control()` を付ける
- Agent Control UI か setup スクリプトで control を登録
- 「予算内だが flight budget だけ超過する」ケースで deny 発火を確認
- dashboard で記録を確認

### Phase 3: Control B(ステアリング型 / steer)追加

- `assemble_itinerary` に `@control()` を追加
- 「飛行機なし」指定で国際線が混入するケースで steer 発火を確認
- steer 後の LLM 挙動を観察

### Phase 4: Control C(事後検閲型 / post / deny)追加

- `assemble_itinerary` の post stage に control 追加
- 合計金額超過ケースで deny 発火を確認
- 3つの control の相互作用を観察

### Phase 5: 振り返り

- 発火パターンの記録
- L3/L4 の観点で「この設計が何を可観測にしているか」をメモ
- 中央集権プレーンという思想への評価メモ
- note 記事の素材化判断(書くか書かないか)

## 6. ディレクトリ構成(推奨)

```
agent-control-travel-sandbox/
├── README.md
├── pyproject.toml
├── .env.example
├── .gitignore
├── docker-compose.yml          # agent-control の起動定義(公式から curl で取得)
├── src/
│   ├── __init__.py
│   ├── agent.py                # planner_agent 定義
│   ├── tools.py                # 3つの mock tool
│   └── main.py                 # 実行エントリポイント
├── policies/
│   ├── setup_controls.py       # control を API 経由で登録
│   └── control_definitions.py  # policy の Python 定義
├── scripts/
│   ├── run_phase1.py           # control なし動作確認
│   ├── run_phase2.py           # Control A 発火確認
│   ├── run_phase3.py           # Control B 発火確認
│   └── run_phase4.py           # Control C 発火確認
└── notes/
    └── observations.md         # 各 phase の観察記録
```

## 7. 参考情報

- Agent Control GitHub: https://github.com/agentcontrol/agent-control
- Agent Control Docs: https://docs.agentcontrol.dev/
- Strands Agents OpenAI provider: https://strandsagents.com/docs/user-guide/concepts/model-providers/openai/
- 公式 Strands Agents サンプル: `agent-control/examples/strands_agents/`

### Docker Compose 起動コマンド(公式手順)

```bash
curl -L https://raw.githubusercontent.com/agentcontrol/agent-control/refs/heads/main/docker-compose.yml \
  | docker compose -f - up -d
```

これで `localhost:8000` に server + UI、内部で Postgres が立ち上がる。

### SDK インストール

```bash
uv venv
source .venv/bin/activate
uv pip install 'strands-agents[openai]' agent-control-sdk python-dotenv
```

### `.env.example` の中身

```
OPENAI_API_KEY=sk-...
AGENT_CONTROL_SERVER_URL=http://localhost:8000
```

## 8. 明示的に扱わないこと

- multi-agent hand-off(Strands の multi-agent 機能)
- 実 API 呼び出し(Amadeus 等)
- 本番運用のための認証・秘匿・スケール
- テストフレームワーク(vitest / pytest 等)の整備 ← 本線の承認プロジェクトでやる
- 購買・稟議のドメインロジック(別プロジェクト)
- 成果物の note 公開(Phase 5 で判断)

## 9. 設計上の注意点(別インスタンスの Claude が読む場合)

- このプロジェクトは**学習用サンドボックスであり、精緻な実装品質は目的ではない**
- 動くこと、観察できること、が最優先
- ただし、Agent Control の思想(centralized policy plane)に対する ** 違和感(中央集権的信頼への依存)** は本質的なので、実装を進める中で記録する価値がある
- 中心関心は L3(判断設計)〜 L4(ガバナンス・制度設計)であり、tool の実装詳細や Strands の使いこなしは目的ではない
- Agent Control のポリシー記述が「どこまで宣言的に書けて、どこから手続き的になるか」の境界を探ること自体が学習価値を持つ
- pre/post、deny/warn/steer、という語彙が 課題語彙(委譲モデル、信頼の段階、協調のプロトコル)にどう写像されるかを意識する
