import sys
from agents.supervisor import SupervisorAgent


def main():
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
    else:
        # Prompt user for input if no command-line argument is supplied
        try:
            user_input = input("\nEnter your research query: ").strip()
            if user_input:
                query = user_input
            else:
                query = "Research Quantum Computing advancements and real-world applications"
        except (KeyboardInterrupt, EOFError):
            print("\nAborted.")
            sys.exit(0)

    supervisor = SupervisorAgent(max_iterations=4, min_kb_chunks=80, min_sources=10)
    report = supervisor.run_deep_research(query=query, output_file="output.txt")

    print("\n[Preview of Final Synthesized Report]:")
    preview_lines = report.split("\n")[:25]
    for line in preview_lines:
        print(line.encode("cp1252", errors="replace").decode("cp1252"))
    print("\n... [Full Report saved in output.txt] ...")


if __name__ == "__main__":
    main()

