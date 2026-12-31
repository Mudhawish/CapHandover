class Retriever:
    def __init__(self):
        self.knowledge_base = [
            "Energy anomalies appear as spikes in time-series data.",
            "Camera footage helps validate abnormal activity.",
            "Buildings show different patterns on weekends."
        ]

    def retrieve(self, query):
        return [
            doc for doc in self.knowledge_base
            if any(word in doc.lower() for word in query.lower().split())
        ][:3]