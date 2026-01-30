"""GitLab API client wrapper."""

import os

import gitlab


def create_client() -> gitlab.Gitlab:
    """Create a GitLab client from environment variables.

    Environment variables:
        GITLAB_URL: GitLab instance URL (default: https://gitlab.com)
        GITLAB_TOKEN: Personal access token with read_api scope

    Returns:
        Authenticated GitLab client

    Raises:
        ValueError: If GITLAB_TOKEN is not set
    """
    url = os.environ.get("GITLAB_URL", "https://gitlab.com")
    token = os.environ.get("GITLAB_TOKEN")

    if not token:
        raise ValueError(
            "GITLAB_TOKEN environment variable is required. "
            "Create a personal access token with 'read_api' scope."
        )

    gl = gitlab.Gitlab(url=url, private_token=token)
    gl.auth()
    return gl
