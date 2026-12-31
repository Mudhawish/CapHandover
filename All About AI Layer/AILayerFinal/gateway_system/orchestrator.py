from agents.gateway_agent import GatewayAgent
from agents.text_to_sql_agent import TextToSQLAgent
from agents.rag_agent import RAGAgent
from formatter import format_response


class Orchestrator:

    def __init__(self):
        self.gateway = GatewayAgent()
        self.sql_agent = TextToSQLAgent()
        self.rag_agent = RAGAgent()

    def format_sql_result(self, sql_output, result):
        sql = sql_output.get("sql", "No SQL generated")
        explanation = sql_output.get("explanation", "No explanation")

        return f"""
🔹 Generated SQL:
{sql}

🔹 Explanation:
{explanation}

🔹 Result:
{result}
"""

    def format_rag_result(self, rag_output):
        return f"""
🔹 Retrieved Context:
{rag_output['documents']}

🔹 AI Answer:
{rag_output['answer']}
"""

    def handle_request(self, user_input):

        print("\n🔹 Gateway Processing...")
        message = self.gateway.process(user_input)

        print("\n🔹 Gateway Output:")
        print(message)

        print("\n🔹 Orchestration Started...")

        # ===============================
        # 🔹 ROUTING LOGIC
        # ===============================

        # 🔸 1. SQL Agent (structured data)
        if "energy" in message.intent:

            print("\n🔹 Routing to Text-to-SQL Agent...")

            sql_output = self.sql_agent.generate_sql(
                user_input,
                message.entities
            )

            print("\n🔹 SQL Generated:")
            print(sql_output)

            sql_query = sql_output.get("sql")
            result = self.sql_agent.execute_sql(sql_query)

            sql_section = self.format_sql_result(sql_output, result)
            business_output = format_response(message)

            final_output = f"""
{business_output}

{sql_section}
"""

            return {
                "agent_message": message,
                "sql": sql_output,
                "result": result,
                "user_output": final_output.strip()
            }

        # 🔸 2. RAG Agent (knowledge / explanation)
        elif "explain" in message.intent or "why" in user_input.lower():

            print("\n🔹 Routing to RAG Agent...")

            rag_output = self.rag_agent.process(user_input)

            rag_section = self.format_rag_result(rag_output)

            return {
                "agent_message": message,
                "rag_output": rag_output,
                "user_output": rag_section.strip()
            }

        # 🔸 fallback
        return {
            "agent_message": message,
            "user_output": "No suitable agent found."
        }