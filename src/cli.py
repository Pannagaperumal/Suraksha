"""Command line interface for Suraksha."""

import click
from .api.main import app
import uvicorn


@click.group()
def cli():
    """Suraksha - AI Agent Trust Layer."""
    pass


@cli.command()
@click.option("--host", default="0.0.0.0", help="Host to bind to")
@click.option("--port", default=8000, help="Port to bind to")
@click.option("--reload", is_flag=True, help="Enable auto-reload")
def serve(host: str, port: int, reload: bool):
    """Start the Suraksha API server."""
    uvicorn.run(
        "src.suraksha.api.main:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info"
    )


@cli.command()
def version():
    """Show version information."""
    from . import __version__
    click.echo(f"Suraksha version {__version__}")


@cli.command()
@click.option("--url", default="http://localhost:8000", help="API URL to check")
def health(url: str):
    """Check if Suraksha API is healthy."""
    import httpx
    
    try:
        response = httpx.get(f"{url}/health")
        if response.status_code == 200:
            click.echo("✅ Suraksha API is healthy")
            click.echo(response.json())
        else:
            click.echo(f"❌ Suraksha API returned status {response.status_code}")
    except Exception as e:
        click.echo(f"❌ Failed to connect to Suraksha API: {e}")


def main():
    """Main entry point."""
    cli()


if __name__ == "__main__":
    main()
