"""
CLI interface for clewcrew-framework.

Provides command-line access to framework functionality.
"""

import argparse
import asyncio
import logging
import sys

from .workflow_engine import WorkflowEngine, WorkflowContext
from .plugin_manager import PluginManager
from .config_manager import ConfigManager


def setup_logging(level: str = "INFO") -> None:
    """Setup logging configuration."""
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )


async def run_workflow(args) -> None:
    """Run a workflow."""
    engine = WorkflowEngine()

    # Load configuration
    config_manager = ConfigManager()
    config = config_manager.load_config()

    # Create workflow context
    context = WorkflowContext(
        workflow_id=args.workflow, data=config, metadata={"cli_args": vars(args)}
    )

    # Execute workflow
    try:
        results = await engine.execute_workflow(args.workflow, context)
        print(f"Workflow '{args.workflow}' completed successfully")
        print(f"Results: {results}")
    except Exception as e:
        print(f"Workflow failed: {e}")
        sys.exit(1)


async def manage_plugins(args) -> None:
    """Manage plugins."""
    plugin_manager = PluginManager()

    if args.action == "list":
        plugins = plugin_manager.get_all_plugins()
        if not plugins:
            print("No plugins loaded")
            return

        print("Loaded plugins:")
        for name, info in plugins.items():
            status = (
                "ACTIVE" if name in plugin_manager.get_active_plugins() else "INACTIVE"
            )
            print(f"  {name} ({status}) - {info.description}")

    elif args.action == "load":
        plugin_info = plugin_manager.load_plugin(args.plugin_path)
        if plugin_info:
            print(f"Plugin '{plugin_info.name}' loaded successfully")
        else:
            print(f"Failed to load plugin from {args.plugin_path}")
            sys.exit(1)

    elif args.action == "activate":
        if plugin_manager.activate_plugin(args.plugin_name):
            print(f"Plugin '{args.plugin_name}' activated")
        else:
            print(f"Failed to activate plugin '{args.plugin_name}'")
            sys.exit(1)

    elif args.action == "deactivate":
        if plugin_manager.deactivate_plugin(args.plugin_name):
            print(f"Plugin '{args.plugin_name}' deactivated")
        else:
            print(f"Failed to deactivate plugin '{args.plugin_name}'")
            sys.exit(1)


async def manage_config(args) -> None:
    """Manage configuration."""
    config_manager = ConfigManager()

    if args.action == "load":
        config = config_manager.load_config(args.config_path)
        print(f"Configuration loaded with {len(config)} keys")

    elif args.action == "get":
        value = config_manager.get(args.key)
        if value is not None:
            print(f"{args.key} = {value}")
        else:
            print(f"Key '{args.key}' not found")

    elif args.action == "set":
        config_manager.set(args.key, args.value)
        print(f"Set {args.key} = {args.value}")

    elif args.action == "export":
        config_manager.export_config(args.output_file, args.format)
        print(f"Configuration exported to {args.output_file}")

    elif args.action == "summary":
        summary = config_manager.get_config_summary()
        print("Configuration Summary:")
        for key, value in summary.items():
            print(f"  {key}: {value}")


async def run_multi_agent_analysis(args) -> None:
    """Run multi-agent hallucination detection and recovery."""
    try:
        from clewcrew_core import ClewcrewOrchestrator
        
        # Initialize orchestrator
        orchestrator = ClewcrewOrchestrator(args.project_path)
        
        print(f"Starting multi-agent analysis of: {args.project_path}")
        print("Running hallucination detection...")
        
        # Run the complete workflow
        final_state = await orchestrator.run_workflow(args.project_path)
        
        print("\n=== Multi-Agent Analysis Results ===")
        print(f"Project: {final_state.project_path}")
        print(f"Confidence Score: {final_state.confidence_score:.2%}")
        print(f"Hallucinations Detected: {len(final_state.hallucinations_detected)}")
        print(f"Recovery Actions: {len(final_state.recovery_actions)}")
        print(f"Current Phase: {final_state.current_phase}")
        
        if final_state.hallucinations_detected:
            print("\n=== Detected Issues ===")
            for i, hallucination in enumerate(final_state.hallucinations_detected, 1):
                print(f"{i}. {hallucination.get('type', 'unknown')}: {hallucination.get('description', 'No description')}")
                print(f"   File: {hallucination.get('file', 'unknown')}")
                print(f"   Priority: {hallucination.get('priority', 'unknown')}")
                print()
        
        if final_state.errors:
            print("\n=== Errors ===")
            for error in final_state.errors:
                print(f"❌ {error}")
        
        if final_state.warnings:
            print("\n=== Warnings ===")
            for warning in final_state.warnings:
                print(f"⚠️  {warning}")
        
        print(f"\nAnalysis completed with confidence: {final_state.confidence_score:.2%}")
        
    except ImportError as e:
        print(f"Error: Could not import clewcrew-core: {e}")
        print("Please ensure clewcrew-core is installed and available")
        sys.exit(1)
    except Exception as e:
        print(f"Multi-agent analysis failed: {e}")
        sys.exit(1)


async def main() -> None:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="clewcrew-framework: Core framework for hallucination detection"
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level",
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Workflow command
    workflow_parser = subparsers.add_parser("workflow", help="Workflow management")
    workflow_parser.add_argument("workflow", help="Workflow name to execute")

    # Multi-agent analysis command
    analysis_parser = subparsers.add_parser("analyze", help="Run multi-agent analysis")
    analysis_parser.add_argument("project_path", nargs="?", default=".", help="Path to project to analyze")

    # Plugin command
    plugin_parser = subparsers.add_parser("plugin", help="Plugin management")
    plugin_parser.add_argument(
        "action", choices=["list", "load", "activate", "deactivate"]
    )
    plugin_parser.add_argument("--plugin-path", help="Path to plugin file/directory")
    plugin_parser.add_argument(
        "--plugin-name", help="Name of plugin to activate/deactivate"
    )

    # Config command
    config_parser = subparsers.add_parser("config", help="Configuration management")
    config_parser.add_argument(
        "action", choices=["load", "get", "set", "export", "summary"]
    )
    config_parser.add_argument("--config-path", help="Path to configuration file")
    config_parser.add_argument("--key", help="Configuration key")
    config_parser.add_argument("--value", help="Configuration value")
    config_parser.add_argument("--output-file", help="Output file for export")
    config_parser.add_argument(
        "--format", default="json", choices=["json", "yaml"], help="Export format"
    )

    args = parser.parse_args()

    # Setup logging
    setup_logging(args.log_level)

    # Execute command
    if args.command == "workflow":
        await run_workflow(args)
    elif args.command == "analyze":
        await run_multi_agent_analysis(args)
    elif args.command == "plugin":
        await manage_plugins(args)
    elif args.command == "config":
        await manage_config(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
