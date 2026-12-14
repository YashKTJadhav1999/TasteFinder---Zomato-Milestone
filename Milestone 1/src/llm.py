"""LLM client: Groq through its OpenAI-compatible API (architecture section 3.5).

Live check, after putting a Groq key in `.env`:

    python -m src.llm
"""

from __future__ import annotations

import logging
import time

import openai

from src import config

log = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """The model could not produce text. `kind` says why; callers fall back."""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind


class LLMClient:
    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        client=None,
    ):
        self.api_key = api_key if api_key is not None else config.LLM_API_KEY
        self.model = model or config.LLM_MODEL
        self.base_url = base_url or config.LLM_BASE_URL
        self._client = client

    @property
    def configured(self) -> bool:
        # No model in .env means no call: never fall back to some other model.
        return (bool(self.api_key) and bool(self.model)) or self._client is not None

    def _sdk(self):
        if self._client is None:
            # The SDK retries timeouts, connection errors, 408/409/429 and 5xx
            # with backoff; one retry matches the architecture (L-04 to L-07).
            # 400/401/403/404 are never retried (L-03, L-08).
            self._client = openai.OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=config.LLM_TIMEOUT_SECONDS,
                max_retries=config.LLM_MAX_RETRIES,
            )
        return self._client

    def complete(self, system: str, user: str) -> str:
        """Send one chat completion and return the message text, or raise LLMError."""
        if not self.configured:  # edge case L-01: no network call without key and model
            raise LLMError(
                "not_configured", "Set LLM_API_KEY (or GROQ_API_KEY) and LLM_MODEL in .env."
            )

        started = time.monotonic()
        try:
            try:
                response = self._create(system, user, json_mode=True)
            except openai.BadRequestError as exc:
                # JSON mode unsupported by the model, or Groq rejected output that
                # failed its JSON check. Retry once without it (edge case L-09).
                log.warning("JSON mode request failed (%s); retrying without it", exc)
                response = self._create(system, user, json_mode=False)
        except (openai.AuthenticationError, openai.PermissionDeniedError) as exc:
            raise LLMError("auth", f"The API key was rejected ({exc.status_code}).") from exc
        except openai.NotFoundError as exc:
            raise LLMError("bad_request", f"Model '{self.model}' was not found.") from exc
        except openai.RateLimitError as exc:
            raise LLMError("rate_limit", "Rate limited by the provider.") from exc
        except openai.APITimeoutError as exc:
            raise LLMError("timeout", "The model did not answer in time.") from exc
        except openai.APIConnectionError as exc:
            raise LLMError("connection", f"Could not reach {self.base_url}.") from exc
        except openai.BadRequestError as exc:
            raise LLMError("bad_request", f"The provider rejected the request: {exc}") from exc
        except openai.APIStatusError as exc:
            raise LLMError("server", f"Provider error {exc.status_code}.") from exc

        choice = response.choices[0] if response.choices else None
        text = (choice.message.content or "").strip() if choice else ""
        finish = getattr(choice, "finish_reason", None)
        log.info(
            "LLM call model=%s finish=%s chars=%d seconds=%.1f",
            self.model, finish, len(text), time.monotonic() - started,
        )
        if finish == "length":  # edge case L-10: truncated JSON is unusable
            raise LLMError("truncated", "The model response was cut off.")
        if not text:  # edge case L-11
            raise LLMError("empty", "The model returned no text.")
        return text

    def _create(self, system: str, user: str, json_mode: bool):
        kwargs = dict(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=config.LLM_TEMPERATURE,
            max_tokens=config.LLM_MAX_TOKENS,
        )
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        if "gpt-oss" in (self.model or ""):  # other models reject this parameter
            kwargs["extra_body"] = {"reasoning_effort": config.LLM_REASONING_EFFORT}
        log.debug("LLM request: %s", kwargs["messages"])  # never includes the key
        return self._sdk().chat.completions.create(**kwargs)


def _main() -> int:
    """Phase 4 live check: rank the Banashankari / Italian slate with Groq."""
    import sys

    from src.catalog import get_catalog
    from src.filters import build_slate
    from src.models import Preferences
    from src.prompt import build_messages
    from src.validate import ModelOutputError, validate_output

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    prefs = Preferences(
        location="Banashankari", budget="medium", cuisine="Italian", min_rating=4.0,
        additional_preferences="good for a quick bite with friends",
    )
    slate = build_slate(prefs, get_catalog())
    system, user = build_messages(slate.preferences, slate.candidates)
    try:
        text = LLMClient().complete(system, user)
    except LLMError as exc:
        print(f"LLM unavailable [{exc.kind}]: {exc}", file=sys.stderr)
        return 1
    try:
        result = validate_output(text, slate.candidates, slate.preferences.limit)
    except ModelOutputError as exc:
        print(f"Unusable model output: {exc}\n---\n{text}", file=sys.stderr)
        return 1

    slate_ids = {c.id for c in slate.candidates}
    print(f"Model: {config.LLM_MODEL}\nSummary: {result.summary}\n")
    for r in result.recommendations:
        print(f"[{r.id}] {r.name} ({r.location}) · {r.rating:.1f} · ₹{r.estimated_cost_for_two}")
        print(f"     {r.explanation}\n")
    print(f"Dropped: {result.dropped or 'none'}")
    ok = 1 <= len(result.recommendations) <= 5 and all(r.id in slate_ids for r in result.recommendations)
    print("Exit check:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(_main())
