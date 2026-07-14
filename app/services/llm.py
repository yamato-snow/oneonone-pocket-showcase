"""
MVP Boost - LLM Service
Multi-provider LLM integration (OpenAI, Google Gemini)
"""
from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator
from typing import Literal

from app.config import settings


# ==============================================================================
# Base LLM Service
# ==============================================================================
class BaseLLMService(ABC):
    """LLMサービスの基底クラス"""

    @abstractmethod
    async def chat(
        self,
        message: str,
        system_prompt: str | None = None,
        history: list[dict] | None = None,
    ) -> str:
        """チャット応答を取得"""
        pass

    @abstractmethod
    async def chat_stream(
        self,
        message: str,
        system_prompt: str | None = None,
        history: list[dict] | None = None,
    ) -> AsyncGenerator[str, None]:
        """ストリーミングチャット応答を取得"""
        pass


# ==============================================================================
# OpenAI Service
# ==============================================================================
class OpenAIService(BaseLLMService):
    """OpenAI GPT Service"""

    # タイムアウト設定（秒）
    DEFAULT_TIMEOUT = 60.0
    STREAM_TIMEOUT = 120.0

    def __init__(self, api_key: str, model: str = "gpt-4o-mini"):
        from openai import AsyncOpenAI

        self.client = AsyncOpenAI(
            api_key=api_key,
            timeout=self.DEFAULT_TIMEOUT,  # デフォルトタイムアウト
            max_retries=2,  # リトライ回数
        )
        self.model = model

    async def chat(
        self,
        message: str,
        system_prompt: str | None = None,
        history: list[dict] | None = None,
    ) -> str:
        messages = []

        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        if history:
            messages.extend(history)

        messages.append({"role": "user", "content": message})

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
        )

        return response.choices[0].message.content or ""

    async def chat_stream(
        self,
        message: str,
        system_prompt: str | None = None,
        history: list[dict] | None = None,
    ) -> AsyncGenerator[str, None]:
        messages = []

        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        if history:
            messages.extend(history)

        messages.append({"role": "user", "content": message})

        stream = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            stream=True,
        )

        async for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content


# ==============================================================================
# Google Gemini Service
# ==============================================================================
class GeminiService(BaseLLMService):
    """Google Gemini Service"""

    # タイムアウト設定（秒）
    DEFAULT_TIMEOUT = 60

    def __init__(self, api_key: str, model: str = "gemini-1.5-flash"):
        import google.generativeai as genai

        genai.configure(api_key=api_key)
        # リクエスト設定にタイムアウトを追加
        self.model = genai.GenerativeModel(
            model,
            generation_config=genai.types.GenerationConfig(
                max_output_tokens=4096,
            ),
        )
        self.request_options = {"timeout": self.DEFAULT_TIMEOUT}

    async def chat(
        self,
        message: str,
        system_prompt: str | None = None,
        history: list[dict] | None = None,
    ) -> str:
        # Geminiは履歴形式が異なるため変換
        chat_history = []
        if history:
            for msg in history:
                role = "user" if msg["role"] == "user" else "model"
                chat_history.append({"role": role, "parts": [msg["content"]]})

        chat = self.model.start_chat(history=chat_history)

        # システムプロンプトをメッセージに含める
        full_message = message
        if system_prompt:
            full_message = f"{system_prompt}\n\n{message}"

        response = await chat.send_message_async(
            full_message,
            request_options=self.request_options,
        )
        return response.text

    async def chat_stream(
        self,
        message: str,
        system_prompt: str | None = None,
        history: list[dict] | None = None,
    ) -> AsyncGenerator[str, None]:
        chat_history = []
        if history:
            for msg in history:
                role = "user" if msg["role"] == "user" else "model"
                chat_history.append({"role": role, "parts": [msg["content"]]})

        chat = self.model.start_chat(history=chat_history)

        full_message = message
        if system_prompt:
            full_message = f"{system_prompt}\n\n{message}"

        response = await chat.send_message_async(
            full_message,
            stream=True,
            request_options=self.request_options,
        )

        async for chunk in response:
            if chunk.text:
                yield chunk.text


# ==============================================================================
# LLM Service Factory
# ==============================================================================
LLMProvider = Literal["openai", "gemini"]


class LLMService:
    """マルチプロバイダーLLMサービス"""

    def __init__(
        self,
        provider: LLMProvider | None = None,
    ):
        self.provider = provider or settings.LLM_PROVIDER
        self._service: BaseLLMService | None = None

    @property
    def service(self) -> BaseLLMService:
        """遅延初期化でLLMサービスを取得"""
        if self._service is None:
            self._service = self._create_service()
        return self._service

    def _create_service(self) -> BaseLLMService:
        """プロバイダーに応じたサービスを作成"""
        if self.provider == "openai":
            if not settings.OPENAI_API_KEY:
                raise ValueError("OPENAI_API_KEY is not set")
            return OpenAIService(
                api_key=settings.OPENAI_API_KEY,
                model=settings.OPENAI_MODEL,
            )

        elif self.provider == "gemini":
            if not settings.GOOGLE_AI_API_KEY:
                raise ValueError("GOOGLE_AI_API_KEY is not set")
            return GeminiService(
                api_key=settings.GOOGLE_AI_API_KEY,
                model=settings.GOOGLE_AI_MODEL,
            )

        else:
            raise ValueError(f"Unknown provider: {self.provider}")

    async def chat(
        self,
        message: str,
        system_prompt: str | None = None,
        history: list[dict] | None = None,
    ) -> str:
        """チャット応答を取得"""
        return await self.service.chat(message, system_prompt, history)

    async def chat_stream(
        self,
        message: str,
        system_prompt: str | None = None,
        history: list[dict] | None = None,
    ) -> AsyncGenerator[str, None]:
        """ストリーミングチャット応答を取得"""
        async for chunk in self.service.chat_stream(message, system_prompt, history):
            yield chunk


def get_llm_service(
    provider: LLMProvider | None = None,
) -> LLMService:
    """LLMサービスのインスタンスを取得"""
    return LLMService(provider=provider)
