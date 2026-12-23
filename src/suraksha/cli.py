"""Command line interface for Suraksha."""

import click
import httpx
import uvicorn

from . import __version__


@click.group()
@click.version_option(__version__)
def main() -> None:
    """Suraksha: a trust layer between AI agents and their tools."""


@main.command()
@click.option("--host", default="0.0.0.0")
@click.option("--port", default=8000)
@click.option("--reload", is_flag=True)
def serve(host: str, port: int, reload: bool) -> None:
    """Start the control plane."""
    uvicorn.run("suraksha.api.main:app", host=host, port=port, reload=reload)


@main.command()
@click.option("--url", default="http://localhost:8000")
def health(url: str) -> None:
    """Exit with an error if the control plane is not healthy."""
    try:
        httpx.get(f"{url}/health", timeout=3).raise_for_status()
    except httpx.HTTPError as e:
        raise click.ClickException(f"Not healthy: {e}") from e
    click.echo("Healthy")
