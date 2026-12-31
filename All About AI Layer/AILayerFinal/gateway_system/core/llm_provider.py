import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

MODEL = "amazon.nova-pro-v1:0"


def get_llm():
    return ChatOpenAI(
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url="https://openai.generative.engine.capgemini.com/v1",
        model=MODEL,
        temperature=0
    )