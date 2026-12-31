from orchestrator import Orchestrator


if __name__ == "__main__":

    orchestrator = Orchestrator()

    user_input = "Explain why energy anomalies happen"

    response = orchestrator.handle_request(user_input)

    print("\n🔹 FINAL USER OUTPUT:\n")
    print(response["user_output"])