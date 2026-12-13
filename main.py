from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from assistant.agent import HardwareAssistantAgent

console = Console()

def main():
    agent = HardwareAssistantAgent()
    mode = agent.capabilities["mode"]

    console.print(
        Panel.fit(
            f"[bold cyan]Local Linux Hardware Q&A Assistant[/bold cyan]\n"
            f"[dim]Environment: {mode}[/dim]\n"
            f"[dim]Type 'exit' or 'quit' to stop.[/dim]",
            border_style="cyan",
        )
    )

    while True:
        try:
            user_input = console.input("\n[bold green]You > [/bold green]").strip()
            if not user_input:
                continue
            if user_input.lower() in ("exit", "quit"):
                console.print("[yellow]Goodbye![/yellow]")
                break

            with console.status("[bold blue]Inspecting system hardware safely...[/bold blue]"):
                answer, tools_used = agent.ask(user_input)

            if tools_used:
                console.print(f"[dim]Tools invoked (allow-listed, shell=False): {', '.join(tools_used)}[/dim]")

            console.print(Panel(Markdown(answer), title="Assistant", border_style="blue"))

        except KeyboardInterrupt:
            break

if __name__ == "__main__":
    main()