import os

from openai import OpenAI


MODEL = "openai/gpt5_6_luna"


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

    token = os.environ.get("CREATEAI_SERVICE_TOKEN")

    if not token:
        raise ValueError("CREATEAI_SERVICE_TOKEN is not set.")

    client = OpenAI(
        base_url="https://api-main.aiml.asu.edu/v1",
        api_key=token,
    )

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": "You are a tool router. Return exactly one tool name and nothing else."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
    )

    prediction = response.choices[0].message.content.strip()
    prediction = prediction.strip("`").strip('"').strip("'").strip()

    if prediction not in candidate_tools:
        raise ValueError(f"Invalid prediction: {prediction}")

    usage = getattr(response, "usage", None)  # real token counts, used for cost (data/prices.json)
    return {
        "prediction": prediction,
        "input_tokens": getattr(usage, "prompt_tokens", None),
        "output_tokens": getattr(usage, "completion_tokens", None),
        "confidence": None
    }
