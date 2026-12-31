from langchain_core.prompts import ChatPromptTemplate
from core.llm_provider import get_llm
from services.retriever import Retriever


class RAGAgent:

    def __init__(self):
        self.llm = get_llm()
        self.retriever = Retriever()

    def process(self, user_input: str):

        print("\n🔹 RAG Retrieval Started...")

        # Step 1: Retrieve relevant docs
        documents = self.retriever.retrieve(user_input)

        # Step 2: Generate answer using LLM
        prompt = ChatPromptTemplate.from_template("""
        You are a RAG (Retrieval-Augmented Generation) Agent.

        Use the following retrieved context to answer the user question.

        Context:
        {context}

        Question:
        {question}

        Provide a clear, concise, helpful answer.
        """)

        chain = prompt | self.llm

        response = chain.invoke({
            "context": documents,
            "question": user_input
        })

        return {
            "documents": documents,
            "answer": response.content
        }