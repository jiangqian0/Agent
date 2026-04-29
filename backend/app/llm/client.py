from openai import OpenAI
from typing import Optional, Generator, List, Dict, Any

from app.core.config import get_settings


class LLMClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: str = "deepseek-chat",
    ):
        settings = get_settings()
        cfg = settings.get_llm_config()
        self.api_key = api_key or cfg.api_key
        self.base_url = base_url or cfg.base_url
        self.model = model or cfg.model
        self.temperature = cfg.temperature
        self.max_tokens = cfg.max_tokens
        self._client: Optional[OpenAI] = None
        self._init_client()

    def _init_client(self) -> None:
        try:
            self._client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
            )
        except Exception as e:
            print(f"[LLMClient] Init failed: {e}")

    def get_embedding(self, text: str, model: str = "deepseek-embed") -> Optional[List[float]]:
        """获取文本的 embedding 向量"""
        if not self._client:
            return None
        try:
            response = self._client.embeddings.create(
                model=model,
                input=text
            )
            return response.data[0].embedding
        except Exception as e:
            print(f"[LLMClient] Embedding failed: {e}")
            return None

    def chat(
        self,
        messages: List[Dict[str, Any]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stream: bool = False
    ) -> str | Generator[str, None, None]:
        if not self._client:
            return "[错误] LLM 客户端未初始化"

        effective_model = model or self.model

        try:
            response = self._client.chat.completions.create(
                model=effective_model,
                messages=messages,
                temperature=temperature or self.temperature,
                max_tokens=max_tokens or self.max_tokens,
                stream=stream
            )

            if stream:
                return (chunk.choices[0].delta.content for chunk in response)
            else:
                return response.choices[0].message.content.strip()

        except Exception as e:
            return f"[错误] {str(e)}"

    def chat_simple(self, prompt: str, system_prompt: str = None) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        return self.chat(messages)


_llm_client: LLMClient = None


def get_llm_client() -> LLMClient:
    global _llm_client
    if _llm_client is None:
        _llm_client = LLMClient()
    return _llm_client
