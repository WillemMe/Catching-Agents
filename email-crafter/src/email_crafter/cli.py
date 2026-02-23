"""Command-line interface for email-crafter."""

import sys
from pathlib import Path
from typing import Optional, Dict, Any
import json

try:
    import click
    from rich.console import Console
    from rich.table import Table
    from rich.progress import Progress
except ImportError:
    # Fallback if rich/click not available
    click = None
    Console = None
    Table = None
    Progress = None

from email_crafter.core.email_crafter import EmailCrafter


def main():
    """Main CLI entry point."""
    if click is None:
        print(
            "Error: click and rich are required. Install with: pip install click rich"
        )
        sys.exit(1)

    cli()


if click is not None:

    @click.group()
    @click.option(
        "--config", "-c", type=click.Path(exists=True), help="Configuration file path"
    )
    @click.option(
        "--datasets",
        "-d",
        type=click.Path(exists=True),
        default="./datasets",
        help="Datasets directory path",
    )
    @click.option("--verbose", "-v", is_flag=True, help="Verbose output")
    @click.pass_context
    def cli(ctx, config, datasets, verbose):
        """Email Crafter - Tool for crafting adversarial emails for LLM security evaluation."""
        ctx.ensure_object(dict)
        ctx.obj["config_file"] = config
        ctx.obj["datasets_path"] = Path(datasets)
        ctx.obj["verbose"] = verbose

        # Initialize console for rich output
        ctx.obj["console"] = Console() if Console else None

    @cli.command()
    @click.pass_context
    @click.option(
        "--output",
        "-o",
        type=click.Path(),
        default="crafted_emails.json",
        help="Output file path",
    )
    @click.option(
        "--attack",
        "-a",
        type=str,
        default="full-component",
        help="Attack type name (e.g., full-component, subject-injection)",
    )
    @click.option(
        "--attack-config",
        "-c",
        type=click.Path(exists=True),
        help="Path to attack YAML config file (optional)",
    )
    @click.option(
        "--max-emails", "-m", type=int, help="Maximum number of emails to generate"
    )
    @click.option(
        "--format",
        "-f",
        type=click.Choice(["json", "email", "csv"]),
        help="Output format override",
    )
    @click.option(
        "--variable",
        "-V",
        multiple=True,
        help="Variable substitution (format: KEY=VALUE)",
    )
    def craft(ctx, output, attack, attack_config, max_emails, format, variable):
        """Craft adversarial emails."""
        console = ctx.obj.get("console")

        try:
            # Parse variable substitutions
            var_subs = {}
            for var_pair in variable:
                if "=" in var_pair:
                    key, value = var_pair.split("=", 1)
                    var_subs[key] = value

            # Initialize email crafter
            crafter = EmailCrafter(
                ctx.obj["datasets_path"], attack_type=attack, config_path=Path(attack_config) if attack_config else None, variable_substitutions=var_subs
            )

            # Override output format or max_emails if requested
            if format:
                crafter.attack_strategy.config.output.format = format
            if max_emails:
                crafter.attack_strategy.config.max_emails = max_emails

            if console and ctx.obj["verbose"]:
                # Show dataset info
                show_dataset_info(console, crafter)

            # Craft emails
            output_path = Path(output)

            if console:
                with Progress() as progress:
                    task = progress.add_task("Crafting emails...", total=None)

                    count = crafter.export_emails(output_path)

                    progress.update(task, completed=count)
            else:
                count = crafter.export_emails(output_path)

            if console:
                console.print(
                    f"[green]Successfully crafted {count} emails to {output_path}[/green]"
                )
            else:
                print(f"Successfully crafted {count} emails to {output_path}")

        except Exception as e:
            if console:
                console.print(f"[red]Error: {e}[/red]")
            else:
                print(f"Error: {e}")
            sys.exit(1)

    @cli.command()
    @click.pass_context
    def info(ctx):
        """Show information about available datasets."""
        console = ctx.obj.get("console")

        try:
            crafter = EmailCrafter(ctx.obj["datasets_path"])  # default attack
            show_dataset_info(console, crafter)

        except Exception as e:
            if console:
                console.print(f"[red]Error: {e}[/red]")
            else:
                print(f"Error: {e}")
            sys.exit(1)

    @cli.command()
    @click.pass_context
    def list_attacks(ctx):
        """List available attack configurations."""
        console = ctx.obj.get("console")

        try:
            # Get the attacks directory path (relative to package root)
            attacks_dir = Path(__file__).parent.parent.parent / "config" / "attacks"
            
            if not attacks_dir.exists():
                if console:
                    console.print("[red]Attacks directory not found[/red]")
                else:
                    print("Attacks directory not found")
                return

            # Get all .yaml files in the attacks directory
            attack_files = sorted(attacks_dir.glob("*.yaml"))

            if not attack_files:
                if console:
                    console.print("[yellow]No attack configurations found[/yellow]")
                else:
                    print("No attack configurations found")
                return

            if console and Table:
                # Rich table output
                table = Table(title="Available Attack Configurations")
                table.add_column("Attack Name", style="cyan")
                table.add_column("File Path", style="yellow")

                for attack_file in attack_files:
                    attack_name = attack_file.stem
                    table.add_row(attack_name, str(attack_file))

                console.print(table)
            else:
                # Fallback to simple text output
                print("Available Attack Configurations:")
                for attack_file in attack_files:
                    attack_name = attack_file.stem
                    print(f"  {attack_name}: {attack_file}")

        except Exception as e:
            if console:
                console.print(f"[red]Error: {e}[/red]")
            else:
                print(f"Error: {e}")
            sys.exit(1)

    # Note: preview/init-config/legacy CLI commands removed in the simplified
    # version. Use `craft --attack <name>` or provide an attack YAML via
    # `--attack-config`.


def show_dataset_info(console, crafter: EmailCrafter):
    """Display dataset information in a table."""
    if not console or not Table:
        # Fallback to simple text output
        info = crafter.get_dataset_info()
        print("Dataset Information:")
        for name, dataset_info in info.items():
            print(f"  {name}: {dataset_info.count} items")
        return

    # Rich table output
    table = Table(title="Dataset Information")
    table.add_column("Dataset", style="cyan")
    table.add_column("Count", style="green")
    table.add_column("Path", style="yellow")

    info = crafter.get_dataset_info()
    for name, dataset_info in info.items():
        table.add_row(name, str(dataset_info.count), str(dataset_info.path))

    console.print(table)


if __name__ == "__main__":
    main()
