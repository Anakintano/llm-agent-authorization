"""
Groq API Client for baseline experiment configurations.

Provides unified interface to Groq API with cost tracking, rate limiting,
and configurable model selection. Supports batch operations and error recovery.

Reference: EXPERIMENT_DESIGN.md Section 3.3 - Groq API Models (March 2026)
"""

import os
import time
import json
import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
import re

try:
    from groq import Groq, APIError, RateLimitError, APIConnectionError
except ImportError:
    Groq = None


# ── Logging Setup ──────────────────────────────────────────────────────────

def setup_logging(log_dir: str = "logs") -> logging.Logger:
    """Set up file-based logging for API calls and errors."""
    os.makedirs(log_dir, exist_ok=True)

    logger = logging.getLogger("groq_client")
    if logger.handlers:
        return logger

    handler = logging.FileHandler(
        os.path.join(log_dir, f"groq_api_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
    )
    formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

    return logger


# ── Groq Model Specifications ──────────────────────────────────────────────

GROQ_MODELS = {
    "mixtral-8x7b-32768": {
        "parameters": "56B (8x7B MoE)",
        "context_length": 32768,
        "cost_per_1m_input_tokens": 0.27,
        "cost_per_1m_output_tokens": 0.81,
        "latency_baseline_ms": 45,  # approximate
    },
    "llama3-70b-8192": {
        "parameters": "70B",
        "context_length": 8192,
        "cost_per_1m_input_tokens": 0.59,
        "cost_per_1m_output_tokens": 0.79,
        "latency_baseline_ms": 80,
    },
    "llama3-8b-8192": {
        "parameters": "8B",
        "context_length": 8192,
        "cost_per_1m_input_tokens": 0.05,
        "cost_per_1m_output_tokens": 0.10,
        "latency_baseline_ms": 25,
    },
}


class GroqLLMClient:
    """
    Unified Groq API client with cost tracking, rate limiting, and batch support.

    Features:
    - Model selection from GROQ_MODELS catalog
    - Token tracking for cost estimation
    - Rate limit handling with exponential backoff
    - Batch operation support
    - Detailed logging of all API interactions
    - Graceful error handling and retry logic

    Usage:
        client = GroqLLMClient(model_id="mixtral-8x7b-32768")
        response = client.call(
            prompt="What is 2+2?",
            tools_definition=[...],
            max_tokens=256
        )
        cost = client.get_cost_estimate()
    """

    def __init__(
        self,
        model_id: str = "mixtral-8x7b-32768",
        api_key: Optional[str] = None,
        timeout_sec: int = 30,
        max_retries: int = 3,
        retry_backoff_factor: float = 2.0,
        log_dir: str = "logs",
    ):
        """
        Initialize Groq API client.

        Args:
            model_id: Model identifier from GROQ_MODELS catalog
            api_key: Groq API key (default: GROQ_API_KEY env var)
            timeout_sec: Request timeout in seconds
            max_retries: Maximum retry attempts on rate limit
            retry_backoff_factor: Exponential backoff multiplier
            log_dir: Directory for API logs
        """
        if Groq is None:
            raise ImportError(
                "groq library not installed. Install with: pip install groq"
            )

        if model_id not in GROQ_MODELS:
            raise ValueError(
                f"Unknown model: {model_id}. Available: {list(GROQ_MODELS.keys())}"
            )

        self.model_id = model_id
        self.model_spec = GROQ_MODELS[model_id]
        self.timeout_sec = timeout_sec
        self.max_retries = max_retries
        self.retry_backoff_factor = retry_backoff_factor

        # API initialization
        api_key = api_key or os.environ.get("GROQ_API_KEY")
        if not api_key:
            raise ValueError(
                "GROQ_API_KEY not provided. Set via env var or api_key parameter."
            )

        self.client = Groq(api_key=api_key, timeout=timeout_sec)
        self.logger = setup_logging(log_dir)

        # Cost tracking
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.api_calls = 0

        self.logger.info(
            f"GroqLLMClient initialized: model={model_id}, "
            f"context_len={self.model_spec['context_length']}, "
            f"timeout={timeout_sec}s"
        )

    def call(
        self,
        prompt: str,
        tools_definition: Optional[List[Dict[str, Any]]] = None,
        max_tokens: int = 256,
        temperature: float = 0.0,
        top_p: float = 0.95,
    ) -> Dict[str, Any]:
        """
        Call Groq API with prompt and optional tools.

        Args:
            prompt: User prompt/question
            tools_definition: List of tool schemas (OpenAI format)
            max_tokens: Maximum tokens in response
            temperature: Sampling temperature (0=deterministic)
            top_p: Nucleus sampling parameter

        Returns:
            Dict with keys:
            - 'response': The LLM's text response
            - 'input_tokens': Tokens in prompt
            - 'output_tokens': Tokens in response
            - 'latency_ms': Actual response time
            - 'tool_calls': List of tool calls made by LLM (if any)
            - 'model': Model used
            - 'timestamp': API call time

        Raises:
            APIError: If API call fails after retries
            RateLimitError: If rate limited (after backoff retries)
        """
        messages = [{"role": "user", "content": prompt}]

        retry_count = 0
        last_error = None

        while retry_count <= self.max_retries:
            try:
                start_time = time.time()

                # Build request kwargs
                request_kwargs = {
                    "model": self.model_id,
                    "messages": messages,
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                    "top_p": top_p,
                }

                if tools_definition:
                    request_kwargs["tools"] = tools_definition

                response = self.client.chat.completions.create(**request_kwargs)

                latency_ms = (time.time() - start_time) * 1000

                # Extract response content and tool calls
                response_text = ""
                tool_calls = []

                for choice in response.choices:
                    if choice.message.content:
                        response_text += choice.message.content
                    if hasattr(choice.message, "tool_calls") and choice.message.tool_calls:
                        tool_calls.extend([
                            {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            }
                            for tc in choice.message.tool_calls
                        ])

                # Track tokens
                self.total_input_tokens += response.usage.prompt_tokens
                self.total_output_tokens += response.usage.completion_tokens
                self.api_calls += 1

                result = {
                    "response": response_text,
                    "input_tokens": response.usage.prompt_tokens,
                    "output_tokens": response.usage.completion_tokens,
                    "latency_ms": latency_ms,
                    "tool_calls": tool_calls,
                    "model": self.model_id,
                    "timestamp": datetime.now().isoformat(),
                }

                self.logger.info(
                    f"API call successful: model={self.model_id}, "
                    f"tokens_in={response.usage.prompt_tokens}, "
                    f"tokens_out={response.usage.completion_tokens}, "
                    f"latency_ms={latency_ms:.0f}"
                )

                return result

            except RateLimitError as e:
                last_error = e
                retry_count += 1
                if retry_count <= self.max_retries:
                    wait_time = self.retry_backoff_factor ** retry_count
                    self.logger.warning(
                        f"Rate limited. Retry {retry_count}/{self.max_retries} "
                        f"after {wait_time}s. Error: {e}"
                    )
                    time.sleep(wait_time)
                else:
                    self.logger.error(f"Rate limit exceeded after {self.max_retries} retries")
                    raise

            except (APIConnectionError, APIError) as e:
                last_error = e
                self.logger.error(f"API error on attempt {retry_count + 1}: {e}")
                if retry_count < self.max_retries:
                    retry_count += 1
                    wait_time = self.retry_backoff_factor ** retry_count
                    time.sleep(wait_time)
                else:
                    raise

        raise last_error or APIError("Unknown API error")

    def batch_call(
        self,
        prompts: List[str],
        tools_definition: Optional[List[Dict[str, Any]]] = None,
        max_tokens: int = 256,
    ) -> List[Dict[str, Any]]:
        """
        Call Groq API for multiple prompts sequentially.

        Args:
            prompts: List of user prompts
            tools_definition: Shared tool schema for all calls
            max_tokens: Maximum tokens per response

        Returns:
            List of response dicts (see call() for format)
        """
        results = []
        for i, prompt in enumerate(prompts):
            try:
                result = self.call(
                    prompt=prompt,
                    tools_definition=tools_definition,
                    max_tokens=max_tokens,
                )
                results.append(result)
                self.logger.info(
                    f"Batch call {i+1}/{len(prompts)} completed"
                )
            except Exception as e:
                self.logger.error(
                    f"Batch call {i+1}/{len(prompts)} failed: {e}"
                )
                results.append({
                    "error": str(e),
                    "prompt": prompt,
                    "timestamp": datetime.now().isoformat(),
                })

        return results

    def get_cost_estimate(self) -> Dict[str, float]:
        """
        Calculate cost of API calls made so far.

        Returns:
            Dict with:
            - 'input_cost_usd': Cost of input tokens
            - 'output_cost_usd': Cost of output tokens
            - 'total_cost_usd': Total cost
            - 'model': Model used
            - 'total_tokens': Total tokens processed
        """
        spec = self.model_spec

        input_cost = (
            self.total_input_tokens / 1_000_000 *
            spec["cost_per_1m_input_tokens"]
        )
        output_cost = (
            self.total_output_tokens / 1_000_000 *
            spec["cost_per_1m_output_tokens"]
        )

        return {
            "input_cost_usd": round(input_cost, 6),
            "output_cost_usd": round(output_cost, 6),
            "total_cost_usd": round(input_cost + output_cost, 6),
            "model": self.model_id,
            "total_tokens": self.total_input_tokens + self.total_output_tokens,
            "api_calls": self.api_calls,
        }

    def get_model_specs(self) -> Dict[str, Any]:
        """Return specifications of the current model."""
        return {
            "model_id": self.model_id,
            **self.model_spec,
        }

    @staticmethod
    def list_available_models() -> Dict[str, Dict[str, Any]]:
        """Return all available Groq models."""
        return GROQ_MODELS
