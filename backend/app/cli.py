"""Command-line tasks: `flask <command>`."""

import click
from flask import Flask

from app.services.demo_service import (
    delete_expired_demo_clinics,
    demo_retention,
    expired_demo_clinic_ids,
)


def register_commands(app: Flask) -> None:
    @app.cli.command("demo-cleanup")
    @click.option("--dry-run", is_flag=True, help="Count what would be deleted; delete nothing.")
    @click.option("--batch-size", default=500, show_default=True, help="Clinics deleted per transaction.")
    def demo_cleanup(dry_run: bool, batch_size: int) -> None:
        """Delete demo clinics nobody can open any more."""
        hours = demo_retention().total_seconds() / 3600
        if dry_run:
            count = len(expired_demo_clinic_ids())
            click.echo(f"{count} demo clinic(s) older than {hours:g} hours would be deleted.")
            return

        total = 0
        while deleted := delete_expired_demo_clinics(limit=batch_size):
            total += deleted
            click.echo(f"Deleted {total} so far...")
        click.echo(f"Done: deleted {total} demo clinic(s) older than {hours:g} hours.")
