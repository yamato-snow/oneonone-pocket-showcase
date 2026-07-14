"""
MVP Boost - Firebase Authentication
Firebase Admin SDKの初期化と認証関連機能
"""
import logging
import os

import firebase_admin
from firebase_admin import credentials

from app.config import settings

logger = logging.getLogger(__name__)


def initialize_firebase() -> None:
    """
    Firebase Admin SDKを初期化

    認証のみに使用（Firestore/Storageは使用しない）
    """
    # 既に初期化済みの場合はスキップ
    if firebase_admin._apps:
        logger.info("Firebase already initialized")
        return

    try:
        # 認証情報のパスを取得
        cred_path = settings.GOOGLE_APPLICATION_CREDENTIALS

        if os.path.exists(cred_path) and os.path.isfile(cred_path):
            # サービスアカウントJSONファイルから初期化
            cred = credentials.Certificate(cred_path)
            firebase_admin.initialize_app(cred)
            logger.info(
                f"Firebase initialized with service account for project: "
                f"{settings.FIREBASE_PROJECT_ID}"
            )
        else:
            # Cloud Run等ではデフォルト認証を使用
            firebase_admin.initialize_app(
                options={
                    "projectId": settings.FIREBASE_PROJECT_ID,
                }
            )
            logger.info(
                f"Firebase initialized with default credentials for project: "
                f"{settings.FIREBASE_PROJECT_ID}"
            )

    except Exception as e:
        logger.error(f"Firebase initialization failed: {e}")
        raise
