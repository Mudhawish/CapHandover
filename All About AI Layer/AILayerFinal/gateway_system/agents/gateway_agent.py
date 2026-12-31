from langchain_core.prompts import ChatPromptTemplate
from core.llm_provider import get_llm
from services.retriever import Retriever
from core.utils import extract_json
from core.models import AgentMessage


class GatewayAgent:

    def __init__(self):
        self.llm = get_llm()
        self.retriever = Retriever()

    def process(self, user_input: str) -> AgentMessage:

        context = self.retriever.retrieve(user_input)

        prompt = ChatPromptTemplate.from_template("""
        You are a Gateway Agent.

        Context:
        {context}

        User Request:
        {input}

        Perform:
        - Intent classification
        - Entity extraction

        Return ONLY JSON:

        {{
          "intent": "...",
          "entities": {{
            "building": "...",
            "time_range": "...",
            "comparison": "..."
          }}
        }}
        """)

        chain = prompt | self.llm

        response = chain.invoke({
            "context": context,
            "input": user_input
        })

        parsed = extract_json(response.content)

        return AgentMessage(
            agent="gateway",
            intent=parsed.get("intent", "unknown"),
            entities=parsed.get("entities", {}),
            context=context,
            metadata={
                "status": "processed",
                "version": "1.0"
            }
        )