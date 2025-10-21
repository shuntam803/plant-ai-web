# 🌿 植物画像認識 Web システム（MVP）設計書
Google Vision / Plant.idへ切り替えできるような拡張性をもつこと
## 1. 目的・スコープ

* **目的**：画像アップロード or URL から植物名（学名・和名）を推定し、結果を閲覧・共有できる。
* **対象ユーザー**：一般利用者／社内デモ／PoC。
* **MVPスコープ**：

  * 画像入力（アップロード/URL）
  * 判定（Pl@ntNet API）
  * 結果表示（候補上位N件、確信度、学名・和名、科/属）
  * 履歴保存（任意のユーザー識別子または匿名セッション）
  * 管理用ダッシュボード（簡易）

> 非MVP（将来）：ユーザー登録、バッチ推定、教師データ管理、評価ダッシュボード、課金、アクセス制御の細分化等。

---

## 2. 要求仕様

### 2.1 機能要件（FR）

1. **画像入力**：単一 or 複数枚（葉・花など部位別）を受け付ける
2. **推定実行**：Pl@ntNet API に対して organs（leaf/flower/…）付きでリクエスト
3. **結果表示**：上位3～5候補、score、学名・和名、画像サムネイル
4. **履歴**：過去推定の一覧・詳細（匿名でもクッキー/セッションで紐付け）
5. **共有**：判定結果ページの共有URL発行
6. **管理機能**：簡易メトリクス（当日リクエスト数、エラー率、API残量）

### 2.2 非機能要件（NFR）

* **パフォーマンス**：p95 応答 < 2.5s（外部API含む）
* **可用性**：MVPは 99.5% 目標
* **セキュリティ**：APIキーはサーバー側保管、WAF/CSRF対策、ファイル型式/サイズ検証
* **コスト**：月間 1〜2万リクエスト想定で数万円以内（Pl@ntNet契約に準拠）
* **運用**：ログ/トレース、簡易アラート、ローテーション

---

## 3. 全体アーキテクチャ

```
[Browser]
  ├─ React/Next.js (SSR推奨)
  │   └─ /upload, /result/:id, /history
  └─ Auth（匿名 or 軽量認証）

[Backend API]（FastAPI / Express など）
  ├─ /api/identify  ← 画像受付・バリデーション・非同期呼び出し
  ├─ /api/result/:id
  ├─ /api/history
  ├─ /api/admin/metrics
  ├─ Provider層（Pl@ntNet / Google / Plant.id のアダプタ）
  └─ Storage層（ローカル永続ボリューム）+ DB層

[External]
  ├─ Pl@ntNet API（既定）
  └─（将来）Google Vision / Plant.id
```

* **アダプタパターン**で外部プロバイダを切り替え可能に設計（IF固定）。
* 画像はサーバーでウイルス/型式検査 → ローカル永続ボリュームへ保存 → 推定にはローカルパスから読み込み（必要に応じて一時URLを生成）。

---

## 4. 技術スタック（例）

* **フロント**：Next.js 14（App Router）/ React、TypeScript、Tailwind
* **バック**：FastAPI（Python） or Express（Node.js）
* **DB**：未使用（MVPではローカルJSONストレージで履歴を管理）
* **ストレージ**：アプリサーバー内のローカル永続ボリューム（例：`/var/app/uploads`）＋バックアップジョブ
* **キュー（任意）**：Celery/RQ（Python） or BullMQ（Node）
* **監視**：OpenTelemetry + Grafana/Loki（最小はアプリログ＋CloudWatch等でOK）
* **CI/CD**：GitHub Actions（lint/test/build/deploy）

---

## 5. 外部APIアダプタ設計

### 5.1 共通インタフェース（擬似）

```ts
interface PlantIdentifyProvider {
  identify(input: {
    imageUrls: string[];       // or Buffers
    organs: ("leaf"|"flower"|"fruit"|"bark"|"habit")[];
    region?: "all"|"asia"|"weurope"|"america"|"tropical"|"africa";
    locale?: "ja"|"en";
  }): Promise<{
    candidates: Array<{
      scientificName: string;
      commonNames: string[];
      score: number;           // 0..1
      family?: string;
      genus?: string;
      referenceImages?: string[];
    }>;
    raw?: any;
  }>;
}
```

### 5.2 Pl@ntNet 実装ポイント

* エンドポイント例：`POST https://my-api.plantnet.org/v2/identify/asia?api-key=...`
* `images`（multipart）、`organs` を複数指定可
* レスポンスから `species.scientificNameWithoutAuthor / commonNames / family / genus / score` をマッピング
* **地域**：`asia` を初期値（UIで変更可能に）
* **レート制限**：プランに応じた RPS 制御（トークンバケツ）

---

## 6. API 設計（自サーバ）

### 6.1 エンドポイント一覧

| Method | Path                 | 説明                              |
| ------ | -------------------- | ------------------------------- |
| `POST` | `/api/upload`        | 画像バイナリを直接受信しローカルへ保存（パスを返却）   |
| `POST` | `/api/identify`      | 画像パス、organs、region を受け、識別実行     |
| `GET`  | `/api/result/:id`    | 単一結果を取得                         |
| `GET`  | `/api/history`       | 最近の結果一覧（セッション紐付け）               |
| `GET`  | `/api/admin/metrics` | 管理用メトリクス                        |

### 6.2 契約例

**POST `/api/identify`（Req）**

```json
{
  "imagePaths": ["uploads/2025/10/14/abc.jpg"], 
  "organs": ["flower"],
  "region": "asia",
  "locale": "ja"
}
```

**POST `/api/identify`（Res）**

```json
{
  "resultId": "res_01HZW....",
  "candidates": [
    {
      "scientificName": "Hydrangea macrophylla",
      "commonNames": ["アジサイ", "Hydrangea"],
      "score": 0.92,
      "family": "Hydrangeaceae",
      "genus": "Hydrangea",
      "referenceImages": ["https://..."]
    }
  ],
  "createdAt": "2025-10-14T09:10:00Z"
}
```

---

### 6.3 ローカルストレージ実装方針

* 保存先は `/var/app/uploads/{YYYY}/{MM}/{DD}/{uuid}.jpg` のように日付＋UUIDでディレクトリ分散し、APIからは相対パス（`uploads/...`）のみ返却する。
* `/api/upload` は `multipart/form-data` を受け取り、ファイル検証 → 一時ディレクトリ保存 → 本保存 → パス返却までを一連で実施する。
* 結果共有時は `/files/:imagePath` のようなプロキシエンドポイント越しに読み出し、有効期限付きトークンでアクセス制御する。
* 画像は識別完了後も履歴参照用に保持するが、30〜60日での自動削除や手動削除APIをオプションとして用意する。
* ディスク容量を監視し、閾値超過時には古い画像をアーカイブ／削除するバッチを走らせる。

---

## 7. データモデル

### 7.1 テーブル（簡易）

**`identifications`**

| 列          | 型           | 備考                     |
| ---------- | ----------- | ---------------------- |
| id         | uuid        | PK                     |
| user_token | text        | 匿名ユーザー識別（クッキー由来）       |
| region     | text        | "asia" 等               |
| organs     | jsonb       | ["leaf","flower"]      |
| image_paths | jsonb      | ローカル保存した相対パス配列       |
| provider   | text        | "plantnet"             |
| status     | text        | "succeeded" / "failed" |
| candidates | jsonb       | 上位N候補（正規化はMVPでは省略）     |
| created_at | timestamptz |                        |

**`ratelimits`**（任意）
| key | remaining | reset_at |

> 画像のハッシュ（SHA-256）を別テーブルで管理して**重複判定**・**キャッシュ**するとコスト最適化可。

---

## 8. 主要フロー

### 8.1 同期フロー（MVP）

```
Browser → /api/upload(画像バイナリ) → Backend → ローカル保存＆パス返却
Browser → /api/identify(imagePath, organs, region)
Backend → ローカルパスから画像読込 → Provider(Pl@ntNet) 呼び出し → 結果保存
Backend → JSON を返却 → Browser 表示
```

### 8.2 非同期（後日拡張）

* /api/identify はジョブ登録のみ → 結果は Webhook/WS/Polling。

---

## 9. バリデーション & セキュリティ

* **アップロード**：拡張子/Content-Type/サイズ（例：10MB）を検証。画像マジックナンバー確認。
* **ローカル保存**：保存ディレクトリへの実行権限を排除し、アプリユーザーのみ書き込み。容量監視＋不要ファイルのライフサイクル管理を行う。
* **APIキー**：**サーバー側のみ保持**（`.env` / Secret Manager）。フロントへ出さない。
* **CSRF**：SameSite=Lax、APIはJWT/セッショントークン＋CSRFトークン（POST）。
* **CORS**：必要最小限のオリジンのみ許可。
* **レート制限**：IP＋ユーザー単位でリミット。429応答。
* **ログ**：PIIを避け、外部APIレスポンスは要マスキング（キー/URL）。

---

## 10. UI ワイヤ（簡易）

* `/`：Hero＋「画像を選択／URL貼付」「部位選択（花/葉/実/樹皮/全体）」「地域」
* `/result/:id`：上位候補カード（学名・和名・score・家族/属・参考リンク）
* `/history`：サムネイルグリッド（最新→古い）

---

## 11. テスト計画

* **ユニット**：アダプタ（Pl@ntNet）モック、DTOバリデーション、料金換算のユーティリティ
* **統合**：/api/identify → モック外部APIでE2E
* **UI**：Playwright で基本フロー
* **負荷**：Locust/K6 で 10 req/s × 10分、エラーハンドリング確認
* **セキュリティ**：OWASP ASVS チェック、依存パッケージの脆弱性スキャン

---

## 12. 運用・監視

* **メトリクス**：総呼び出し数・成功率・p95・外部API失敗率・平均画像サイズ
* **アラート**：外部API 5xx > 2%（5分移動）、RPS急増、ローカルストレージ残容量 < 20%
* **ログ保持**：30〜90日、PII/キーは除外
* **バックアップ**：日次でアップロードディレクトリをスナップショット取得し、週次でオフラインに退避

---

## 13. 環境変数（例）

```
PLANTNET_API_KEY=*****
PLANT_PROVIDER=plantnet     # 将来 google / plantid に差し替え
UPLOAD_ROOT=/var/app/uploads
MAX_UPLOAD_MB=10
DEFAULT_REGION=asia
```

---

## 14. サンプル実装断片

**FastAPI: `/api/identify`**

```python
@app.post("/api/identify")
def identify(req: IdentifyRequest, user=Depends(current_user)):
    # 1) 画像パスをローカルディスクから実URLへ変換（共有時は署名付きアクセストークンを付与）
    urls = resolve_local_image_paths(req.imagePaths)
    # 2) Provider呼び出し
    res = plantnet_identify(urls, req.organs, region=req.region or "asia")
    # 3) 保存
    ident_id = save_result(user_token=user.token, req=req, res=res)
    return {"resultId": ident_id, "candidates": res["candidates"], "createdAt": now_iso()}
```

---

## 15. 粗い見積 & スケジュール（MVP）

* **期間**：2〜3週間（1名〜2名）

  * Day1-3：骨組み（Next.js / FastAPI / ローカル永続ストレージ設定 / DB）
  * Day4-7：Pl@ntNet アダプタ、アップロード、結果画面
  * Day8-10：履歴、共有URL、メトリクス簡易
  * Day11-14：E2E/負荷テスト、チューニング、ドキュメント

---

## 16. リスクと対策

* **外部APIのレート・障害**：リトライ＋サーキットブレーカ、キャッシュ活用
* **誤判定**：部位の複数送信を促すUI、候補複数提示、ユーザー補正入力（将来）
* **コスト超過**：重複画像ハッシュで再利用、履歴キャッシュ、夜間バッチで整理
