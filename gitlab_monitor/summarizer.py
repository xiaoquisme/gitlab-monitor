"""AI-powered MR summary generation."""

import os

from openai import OpenAI

from .fetchers import MergeRequestInfo


def get_ai_client() -> OpenAI | None:
    """Get OpenAI-compatible client from environment.

    Returns:
        OpenAI client or None if not configured
    """
    api_key = os.environ.get("AI_API_KEY")
    base_url = os.environ.get("AI_BASE_URL")

    if not api_key:
        return None

    return OpenAI(
        api_key=api_key,
        base_url=base_url,
    )


def summarize_mr(mr: MergeRequestInfo, client: OpenAI | None = None) -> str:
    """Generate a concise summary for a merge request.

    Args:
        mr: Merge request info
        client: OpenAI client (creates one if not provided)

    Returns:
        Summary string (or title if AI not available)
    """
    if client is None:
        client = get_ai_client()

    if client is None:
        # Fallback to title if AI not configured
        return mr.title

    model = os.environ.get("AI_MODEL", "gpt-4")

    # Build context from MR info
    context_parts = [f"Title: {mr.title}"]

    if mr.description:
        # Truncate long descriptions
        desc = mr.description[:1000] + "..." if len(mr.description) > 1000 else mr.description
        context_parts.append(f"Description: {desc}")

    if mr.changed_files:
        files_str = ", ".join(mr.changed_files[:10])
        if len(mr.changed_files) > 10:
            files_str += f" (+{len(mr.changed_files) - 10} more)"
        context_parts.append(f"Changed files: {files_str}")

    context = "\n".join(context_parts)

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a technical writer. Generate a concise one-sentence summary "
                        "of what this merge request does. Focus on the business/functional impact. "
                        "Keep it under 100 characters. Do not include MR number or author."
                    ),
                },
                {"role": "user", "content": context},
            ],
            max_tokens=100,
            temperature=0.3,
        )
        return response.choices[0].message.content.strip()
    except Exception:
        # Fallback to title on any error
        return mr.title


def summarize_mrs_batch(mrs: list[MergeRequestInfo]) -> dict[int, str]:
    """Generate summaries for multiple MRs.

    Args:
        mrs: List of merge requests

    Returns:
        Dict mapping MR iid to summary
    """
    client = get_ai_client()
    summaries = {}

    for mr in mrs:
        summaries[mr.iid] = summarize_mr(mr, client)

    return summaries
