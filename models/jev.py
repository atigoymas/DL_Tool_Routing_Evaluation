"""
Jev model routing implementation.

Uses the shared tool definitions in data/tools.json
and returns predictions in the same format as other models.
"""

import time

from typesafe_sdk import (
    Choice,
    TypeSafeAPITimeoutError,
    TypeSafeClient,
    TypeSafeRateLimitError,
)

RETRY_ON = (TypeSafeRateLimitError, TypeSafeAPITimeoutError)
MAX_RETRIES = 3
_client = None


def _get_client():
    """One client for all calls (reuses the HTTP connection)."""
    global _client
    if _client is None:
        _client = TypeSafeClient()
    return _client


def predict(text, candidate_tools, tool_definitions):
    """
    Route a user request to one of the candidate tools using Jev.

    Args:
        text: User request.
        candidate_tools: Available tool names for this test case.
        tool_definitions: Shared data/tools.json, loaded once by the caller.

    Returns:
        {
            "prediction": str,
            "confidence": float | None
        }
    """

    tools = {
        tool: tool_definitions[tool]["description"]
        for tool in candidate_tools
    }

    retries = 0
    while True:
        try:
            response = _get_client().system_one(
                state=text,
                questions={
                    "tool": Choice(
                        instructions="Which tool should handle this request?",
                        criteria=tools,
                    ),
                },
            )
            break
        except RETRY_ON:
            if retries == MAX_RETRIES:
                raise
            time.sleep(2 ** retries)  # 1s, 2s, 4s
            retries += 1

    answer = response.choices["tool"]
    prediction = answer.choice
    confidence = answer.confidence

    if prediction not in candidate_tools:
        raise ValueError(
            f"Invalid prediction: {prediction}"
        )

    usage = getattr(response, "usage", None)  # real token counts, used for cost (data/prices.json)
    return {
        "prediction": prediction,
        "input_tokens": getattr(usage, "input_tokens", None),
        "output_tokens": getattr(usage, "output_tokens", None),
        "confidence": confidence,
        "retries": retries,
    }
