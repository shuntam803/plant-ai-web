import os
from pathlib import Path


# プロジェクト全体で共通利用するルートディレクトリ
APP_ROOT = Path(__file__).resolve().parent.parent

# --- 環境変数から読み込む設定値 ---
PLANT_PROVIDER = os.getenv("PLANT_PROVIDER", "mock").lower()
PLANTNET_API_KEY = os.getenv("PLANTNET_API_KEY", "").strip()
GOOGLE_VISION_API_KEY = os.getenv("GOOGLE_VISION_API_KEY", "").strip()
PLANT_ID_API_KEY = os.getenv("PLANT_ID_API_KEY", "").strip()
DEFAULT_REGION = os.getenv("DEFAULT_REGION", "asia")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
LOG_FILE = Path(os.getenv("LOG_FILE", APP_ROOT / "logs" / "app.log")).resolve()
UPLOAD_ROOT = Path(os.getenv("UPLOAD_ROOT", APP_ROOT / "uploads")).resolve()
DATA_ROOT = APP_ROOT / "data"
RESULTS_FILE = DATA_ROOT / "results.json"
# 受け付け可能な画像拡張子（アップロード時に利用）
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

# プロバイダ名の揺らぎを吸収するためのマッピング
PROVIDER_ALIASES = {
    "mock": "mock",
    "plantnet": "plantnet",
    "plant-net": "plantnet",
    "google": "google",
    "googlevision": "google",
    "vision": "google",
    "plantid": "plantid",
    "plant.id": "plantid",
    "plant-id": "plantid",
}
VALID_PROVIDER_KEYS = {"mock", "plantnet", "google", "plantid"}
# 環境変数から決まる既定プロバイダ（不正値は mock にフォールバック）
DEFAULT_PROVIDER = PROVIDER_ALIASES.get((PLANT_PROVIDER or "mock").lower(), "mock")

INDEX_FILE = APP_ROOT / "static" / "index.html"
FAVICON_FILE = APP_ROOT / "static" / "favicon.ico"


def ensure_directories() -> None:
    """必要なディレクトリや結果ファイルを事前に作成する"""
    UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not RESULTS_FILE.exists():
        RESULTS_FILE.write_text("[]", encoding="utf-8")
# 学名と和名の簡易辞書（不足分のみ補完）
SCIENTIFIC_NAME_JA_MAP = {
    "Campanula carpatica": "イワシャジン",
    "Campanula latifolia": "ヒメシャジン",
    "Campanula rotundifolia": "イトシャジン",
    "Campanula lactiflora": "シロバナシャジン",
    "Anemone blanda": "アネモネ ブランダ",
    "Anemone nemorosa": "アネモネ ネモローサ",
    "Ficaria verna": "ヒメリュウキンカ",
    "Gaultheria": "シラタマノキ",
    "Ugni molinae": "チリグアバ",
    "Alniaria alnifolia": "ズミ",
    "Aria edulis": "サルナシモドキ",
    "Prunus maackii": "チョウセンシウリザクラ",
    "Prunus pensylvanica": "アメリカミヤマザクラ",
}

# Wikipedia（日本語）ページへのリンク用マッピング（存在するもののみ定義）
SCIENTIFIC_NAME_WIKI_MAP = {
    "Platycodon grandiflorus": "キキョウ",
    "Campanula rotundifolia": "イトシャジン",
    "Campanula carpatica": "イワシャジン",
    "Campanula latifolia": "ヒメシャジン",
    "Campanula lactiflora": "キャンパニュラ",
    "Anemone blanda": "アネモネ",
    "Anemone nemorosa": "アネモネ",
    "Ficaria verna": "ヒメリュウキンカ",
    "Semiaquilegia adoxoides": "ヒメウズ",
    "Aquilegia vulgaris": "オダマキ",
    "Gaultheria": "シラタマノキ",
    "Ugni molinae": "チリグアバ",
    "Alniaria alnifolia": "ズミ",
    "Prunus maackii": "チョウセンシウリザクラ",
    "Prunus pensylvanica": "アメリカミヤマザクラ",
}
