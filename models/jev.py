"""
Jev model routing implementation.

Uses the shared tool definitions in data/tools.json
and returns predictions in the same format as other models.
"""

from typesafe_sdk import TypeSafeClient, Choice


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

    with TypeSafeClient() as client:
        response = client.system_one(
            state=text,
            questions={
                "tool": Choice(
                    instructions="Which tool should handle this request?",
                    criteria=tools,
                ),
            },
        )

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
        "confidence": confidence
    }
