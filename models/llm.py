import os
import re
import time

import openai
from openai import OpenAI


MODEL = "openai/gpt5_6_luna"
BASE_URL = "https://api-main.aiml.asu.edu/v1"
MAX_TOKENS = 512         # the longest tool name is ~12 tokens; no room for explanations
RETRIES = 3              # extra attempts after a rate-limit, timeout or connection error
BACKOFF_SECONDS = 2      # waits 2, 4, 8 seconds
TIMEOUT_SECONDS = 60

SYSTEM_PROMPT = "You are a tool router. Return exactly one tool name and nothing else."

_client = None           # created once and reused for every call
_use_temperature = True  # switched off if the endpoint rejects temperature=0


def _get_client():
    global _client
    if _client is None:
        token = os.environ.get("CREATEAI_SERVICE_TOKEN")
        if not token:
            raise ValueError("CREATEAI_SERVICE_TOKEN is not set.")
        # max_retries=0: retries are done below, so they can be counted and reported.
        _client = OpenAI(base_url=BASE_URL, api_key=token, timeout=TIMEOUT_SECONDS, max_retries=0)
    return _client


def _normalize(text):
    """Lower-case, without quotes/backticks/bullets/trailing punctuation, for matching a reply."""
    junk = "`\"' \n\t.,;!?"  # also removed from the tool names, so a "?" in a name is harmless
    text = text.strip(junk)
    text = re.sub(r"^[-*•]\s*", "", text)          # "- card_swallowed"
    text = text.split("\n")[0].split(":")[0]       # "card_swallowed: Help when ..."
    return text.strip(junk).lower()


def _match(reply, candidate_tools):
    """The candidate tool the reply names, or None. Exact match first, then a forgiving one.

    Tool names are used as given in data/tools.json (some contain a capital letter or a
    question mark, e.g. "Refund_not_showing_up", "reverted_card_payment?")."""
    reply = reply.strip()
    if reply in candidate_tools:
        return reply
    by_norm = {}
    for tool in candidate_tools:
        by_norm.setdefault(_normalize(tool), tool)
    return by_norm.get(_normalize(reply))


def _create(client, messages):
    """One API call; drops temperature if the endpoint does not accept it."""
    global _use_temperature
    kwargs = {"model": MODEL, "messages": messages, "max_tokens": MAX_TOKENS}
    if _use_temperature:
        kwargs["temperature"] = 0
    try:
        return client.chat.completions.create(**kwargs)
    except openai.BadRequestError as exc:
        # Some models only allow their default temperature, or call the token limit
        # max_completion_tokens. Adjust once and try again instead of failing every case.
        message = str(exc).lower()
        if "temperature" in message and _use_temperature:
            _use_temperature = False
            print("models/llm.py: endpoint rejected temperature=0; running with its default temperature")
            kwargs.pop("temperature", None)
            return client.chat.completions.create(**kwargs)
        if "max_tokens" in message:
            kwargs["max_completion_tokens"] = kwargs.pop("max_tokens")
            return client.chat.completions.create(**kwargs)
        raise


def predict(text, candidate_tools, tool_definitions):
    tools = {
        tool: tool_definitions[tool]["description"]
        for tool in candidate_tools
    }

    tool_list = "\n".join(
        f"- {name}: {description}"
        for name, description in tools.items()
    )

    prompt = f"""User request:
{text}

Available tools:
{tool_list}

Choose the single best tool for the user request.
Return exactly one tool name from the list and nothing else."""

    client = _get_client()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]

    retries = 0
    while True:
        try:
            response = _create(client, messages)
            break
        except (openai.RateLimitError, openai.APITimeoutError, openai.APIConnectionError):
            if retries >= RETRIES:
                raise
            time.sleep(BACKOFF_SECONDS * 2 ** retries)
            retries += 1

    raw = (response.choices[0].message.content or "").strip()
    prediction = _match(raw, candidate_tools)

    if prediction is None:
        raise ValueError(f"Invalid prediction: {raw!r}")

    usage = getattr(response, "usage", None)  # real token counts, used for cost (data/prices.json)
    return {
        "prediction": prediction,
        "input_tokens": getattr(usage, "prompt_tokens", None),
        "output_tokens": getattr(usage, "completion_tokens", None),
        "confidence": None,
        "retries": retries,
        "raw": raw,
    }
