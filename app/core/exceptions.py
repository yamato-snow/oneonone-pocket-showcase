"""
アプリケーション例外クラス

カスタム例外を定義し、レイヤー間の責務を明確にする。
services層でこれらの例外を送出し、routers層でHTTPExceptionに変換する。

参照: docs/エラーハンドリング規約.md
"""

from __future__ import annotations


class AppException(Exception):
    """
    アプリケーション例外の基底クラス

    Attributes:
        message: エラーメッセージ
        error_code: アプリケーション固有のエラーコード（オプション）
    """

    def __init__(self, message: str, error_code: str | None = None) -> None:
        self.message = message
        self.error_code = error_code
        super().__init__(self.message)

    def __str__(self) -> str:
        return self.message


# === リソース関連 ===


class NotFoundError(AppException):
    """
    リソースが見つからない（404）

    使用例:
        raise NotFoundError(
            message="社員ID 123 が存在しません",
            error_code="RESOURCE_NOT_FOUND"
        )
    """

    pass


class AlreadyExistsError(AppException):
    """
    リソースが既に存在する（409）

    使用例:
        raise AlreadyExistsError(
            message="メールアドレス example@test.com は既に登録されています",
            error_code="RESOURCE_ALREADY_EXISTS"
        )
    """

    pass


# === 認証・認可関連 ===


class UnauthorizedError(AppException):
    """
    認証エラー（401）- トークン無効、期限切れ

    使用例:
        raise UnauthorizedError(
            message="認証トークンが無効です",
            error_code="UNAUTHORIZED"
        )
    """

    pass


class ForbiddenError(AppException):
    """
    認可エラー（403）- ロール不足

    使用例:
        raise ForbiddenError(
            message="この操作には管理者権限が必要です",
            error_code="FORBIDDEN"
        )
    """

    pass


class CompanyAccessError(AppException):
    """
    テナント分離違反（403）- 他社データへのアクセス

    マルチテナント環境において、他社のデータにアクセスしようとした場合に送出。

    使用例:
        raise CompanyAccessError(
            message="他社の社員にはアクセスできません",
            error_code="COMPANY_ACCESS_DENIED"
        )
    """

    pass


# === ビジネスルール関連 ===


class BusinessRuleError(AppException):
    """
    ビジネスルール違反の基底クラス（400）

    具体的なビジネスルール違反は、このクラスを継承して定義する。
    """

    pass


class InvalidConditionError(BusinessRuleError):
    """
    コンディション入力が不正

    使用例:
        raise InvalidConditionError(
            message="コンディションスコアは1-5の範囲で入力してください",
            error_code="INVALID_CONDITION"
        )
    """

    pass


class OneOnOneNotAllowedError(BusinessRuleError):
    """
    1on1を作成できない状態

    使用例:
        raise OneOnOneNotAllowedError(
            message="この社員との1on1は既に予定されています",
            error_code="ONEONONE_NOT_ALLOWED"
        )
    """

    pass


class InvitationError(BusinessRuleError):
    """
    招待処理のエラー

    使用例:
        raise InvitationError(
            message="招待の有効期限が切れています",
            error_code="INVITATION_EXPIRED"
        )
    """

    pass
