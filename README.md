## Plant AI Web デモ

FastAPI ベースで動作する簡易植物画像認識システムです。Pl@ntNet などの外部 API とは未接続ですが、サンプル候補を返すことでアップロード〜識別フローを体験できます。

### 必要要件

- Python 3.10+
- `virtualenv` など任意の仮想環境管理ツール

### セットアップ

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # 必要に応じて編集
```

`.env` の `UPLOAD_ROOT` が書き込み可能なパスを指していることを確認してください。`PLANT_PROVIDER` は既定で `mock` になっており、実 API を呼び出さない擬似モードで動作します。

### 実 API を利用する場合

#### Pl@ntNet

1. `.env` で `PLANT_PROVIDER=plantnet` を設定し、`PLANTNET_API_KEY` に発行済みのキーをセットします。
2. 必要に応じて `DEFAULT_REGION` や `PLANTNET_API_BASE` を調整してください。
3. サーバーを再起動すると、`/api/identify` が Pl@ntNet API を経由して結果を返します。エラー時は HTTP 502 などで通知されます（指定した地域が未知の場合は `all` プロジェクトにフォールバックします）。

#### Google Cloud Vision

1. `.env` で `PLANT_PROVIDER=google` を設定し、`GOOGLE_VISION_API_KEY` に取得した API キーをセットします。
2. `GOOGLE_VISION_API_BASE` を指定すればエンドポイントを上書き可能です（省略時は `https://vision.googleapis.com/v1/images:annotate`）。
3. 再起動後、`/api/identify` が Google Cloud Vision API に画像を送信し、Web Detection/Label Detection の結果を候補として返します。

#### Plant.id

1. `.env` で `PLANT_PROVIDER=plantid` を設定し、`PLANT_ID_API_KEY` に Plant.id v3 の API キーをセットします。
2. `PLANT_ID_API_BASE` を指定すればエンドポイントを上書き可能です（省略時は `https://plant.id/api/v3/identification`）。
3. サーバーを再起動すると、`/api/identify` が Plant.id API に画像を Base64 で送信し、`suggestions` に含まれる候補を上位 5 件まで返します。

### プロバイダ別UI

- `http://127.0.0.1:8000/mock` : モックモード（ダミー結果）
- `http://127.0.0.1:8000/google` : Google Cloud Vision API
- `http://127.0.0.1:8000/plantid` : Plant.id API v3
- `http://127.0.0.1:8000/plantnet` : Pl@ntNet API
- `http://127.0.0.1:8000/combined` : 上記すべてのプロバイダをまとめて実行

URLに応じてフロントエンドから送信される `provider` フィールドが切り替わり、バックエンドはリクエスト単位でプロバイダを決定します。既定の `/` では `.env` の `PLANT_PROVIDER` を利用します。

- 結果一覧からは JSON / CSV / Excel 形式でエクスポート可能です（上位3件の候補・Wikipedia 情報を含む）。

### 実行

```bash
uvicorn app.main:app --reload --env-file .env
```


ブラウザで `http://127.0.0.1:8000/` を開き、画像をアップロードして推定を実行できます。アップロードした画像は `UPLOAD_ROOT` 配下に保存され、直近の結果は `data/results.json` にキャッシュされます。

### 補足

- `PLANT_PROVIDER` は `mock` / `plantnet` / `google` / `plantid` をサポートしています。追加プロバイダを差し込みたい場合は `app/main.py` の `PlantIdentifyProvider` 実装を拡張してください。
- `/files/{path}` にアクセスするとアップロード済み画像を確認できます。外部公開する場合は適切な認証・署名 URL などを追加してください。
- 各 API の生レスポンスは `data/results.json` の `rawResponse` に保存されるので、後から詳細を再確認できます。
- favicon を利用する場合は `static/favicon.ico` に配置してください（ `/favicon.ico` で配信されます ）。
- ログは標準出力に加えて `LOG_FILE`（既定は `logs/app.log`）へ出力されます。`LOG_LEVEL` と合わせて `.env` で変更可能です。
