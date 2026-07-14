"""
1on1ポケット - Configuration
Pydantic Settings for environment management
"""
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """アプリケーション設定"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ==========================================================================
    # App Settings
    # ==========================================================================
    APP_NAME: str = "1on1ポケット"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = False  # 本番環境ではFalseをデフォルト
    SECRET_KEY: str = "change-this-in-production"

    # CORS設定（カンマ区切りで複数指定可能）
    ALLOWED_ORIGINS: str = "http://localhost:4100,http://localhost:8000"

    # ==========================================================================
    # Firebase Settings (Authentication only)
    # ==========================================================================
    FIREBASE_PROJECT_ID: str = ""
    FIREBASE_API_KEY: str = ""
    FIREBASE_AUTH_DOMAIN: str = ""
    FIREBASE_STORAGE_BUCKET: str = ""
    GOOGLE_APPLICATION_CREDENTIALS: str = "./firebase-credentials.json"

    # ==========================================================================
    # Neon PostgreSQL Settings
    # ==========================================================================
    # Option 1: Use DATABASE_URL directly (recommended for Neon)
    NEON_DATABASE_URL: str = ""

    # Option 2: Individual settings (fallback)
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_HOST: str = "db"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "oneonone_pocket"

    @property
    def DATABASE_URL(self) -> str:
        """PostgreSQL接続URL (Neon優先)"""
        # NEON_DATABASE_URLが有効な値かチェック（プレースホルダーは除外）
        if self.NEON_DATABASE_URL and not self._is_placeholder_url(self.NEON_DATABASE_URL):
            # Neon URL は postgresql:// で始まるので asyncpg 用に変換
            url = self.NEON_DATABASE_URL
            if url.startswith("postgresql://"):
                url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
            elif url.startswith("postgres://"):
                url = url.replace("postgres://", "postgresql+asyncpg://", 1)
            # asyncpg用にsslmodeをsslに変換
            url = url.replace("sslmode=require", "ssl=require")
            url = url.replace("sslmode=prefer", "ssl=prefer")
            # SSLモードがない場合は追加（Neonは必須）
            if "ssl=" not in url:
                url += "?ssl=require" if "?" not in url else "&ssl=require"
            return url
        # ローカル開発用フォールバック
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    def _is_placeholder_url(self, url: str) -> bool:
        """URLがプレースホルダー値かどうかをチェック"""
        placeholder_patterns = [
            "user:password@host",
            "your-",
            "example.com",
            "localhost",  # ローカルホストは本番URLではない
        ]
        return any(pattern in url.lower() for pattern in placeholder_patterns)

    # ==========================================================================
    # LINE Messaging API Settings (通知)
    # ==========================================================================
    LINE_CHANNEL_ACCESS_TOKEN: str = ""
    LINE_CHANNEL_SECRET: str = ""

    # ==========================================================================
    # SendGrid Settings (メール通知・招待)
    # ==========================================================================
    SENDGRID_API_KEY: str = ""
    SENDGRID_FROM_EMAIL: str = "noreply@example.com"
    SENDGRID_FROM_NAME: str = "1on1ポケット"

    # ==========================================================================
    # Admin Account (Initial Setup)
    # ==========================================================================
    ADMIN_EMAIL: str = ""
    ADMIN_PASSWORD: str = ""

    # ==========================================================================
    # Development Settings (ローカル開発専用)
    # ==========================================================================
    # 開発用マスターキー - Firebase認証をバイパスしてログイン可能
    # 本番環境では絶対に設定しないこと！
    DEV_MASTER_KEY: str = ""

    # 開発用デフォルトユーザー（マスターキー使用時）
    DEV_USER_EMAIL: str = "dev@example.com"
    DEV_USER_ROLE: Literal["system_admin", "boss", "employee"] = "boss"

    @property
    def is_dev_mode(self) -> bool:
        """開発モードかどうか"""
        return self.ENVIRONMENT == "development" and bool(self.DEV_MASTER_KEY)

    @property
    def allowed_origins_list(self) -> list[str]:
        """CORS許可オリジンのリスト"""
        origins = [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]
        # Firebase Auth Domain も追加（設定されている場合）
        if self.FIREBASE_AUTH_DOMAIN and self.FIREBASE_AUTH_DOMAIN not in origins:
            origins.append(f"https://{self.FIREBASE_AUTH_DOMAIN}")
        return origins

    # ==========================================================================
    # AI / LLM Settings (OpenAI & Google Gemini)
    # ==========================================================================
    # OpenAI
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"

    # Google Gemini
    GOOGLE_AI_API_KEY: str = ""
    GOOGLE_AI_MODEL: str = "gemini-1.5-flash"

    # Default LLM Provider (openai or gemini)
    LLM_PROVIDER: Literal["openai", "gemini"] = "openai"

    # ==========================================================================
    # Cloud Run Settings
    # ==========================================================================
    PORT: int = 8000  # Cloud Runは環境変数で上書き


@lru_cache
def get_settings() -> Settings:
    """設定のシングルトンインスタンスを取得"""
    return Settings()


settings = get_settings()
