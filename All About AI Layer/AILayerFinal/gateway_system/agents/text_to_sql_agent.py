from langchain_core.prompts import ChatPromptTemplate
from core.llm_provider import get_llm
from core.utils import extract_json


class TextToSQLAgent:

    def __init__(self):
        self.llm = get_llm()

        self.schema = """
        Table: energy_data
        Columns:
        - building (text)
        - timestamp (datetime)
        - consumption (float)
        """

    def generate_sql(self, user_query: str, entities: dict):

        prompt = ChatPromptTemplate.from_template("""
        You are a Text-to-SQL Agent.

        Database Schema:
        {schema}

        User Request:
        {query}

        Entities:
        {entities}

        Generate SQL query.

        Return ONLY JSON:
        {{
            "sql": "...",
            "explanation": "..."
        }}
        """)

        chain = prompt | self.llm

        response = chain.invoke({
            "schema": self.schema,
            "query": user_query,
            "entities": entities
        })

        parsed = extract_json(response.content)

        #  FAILSAFE
        if not parsed:
            return {
                "sql": "ERROR",
                "explanation": "Failed to generate SQL"
            }

        return parsed

    def execute_sql(self, sql_query: str):
        print("\n[Executing SQL...]")

        # Simulated result
        return [
            {"building": "Building A", "consumption": 120.5},
            {"building": "Building A", "consumption": 135.2}
        ]