"""
Template for model routing implementations.

All models use the shared tool definitions in data/tools.json
and return predictions in the same format.
"""

def predict(text, candidate_tools, tool_definitions):
    """
    Route a user request to one of the candidate tools.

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

    # Model-specific inference
    # Use `text` and `tools` to make the routing decision.
    prediction = ...
    confidence = ...

    if prediction not in candidate_tools:
        raise ValueError(
            f"Invalid prediction: {prediction}"
        )

    return {
        "prediction": prediction,
        "confidence": confidence
    }