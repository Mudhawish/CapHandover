class EnergyAgent:
    def execute(self, entities, context):
        result = f"Energy data for {entities['building']} ({entities['time_range']})"
        context.set("energy_data", result)
        return result


class AnomalyAgent:
    def execute(self, entities, context):
        energy = context.get("energy_data")
        result = f"Anomalies detected from: {energy}"
        context.set("anomalies", result)
        return result


class CameraAgent:
    def execute(self, entities, context):
        result = f"Camera analysis for {entities['building']}"
        context.set("camera_data", result)
        return result


class ComparisonAgent:
    def execute(self, entities, context):
        energy = context.get("energy_data")
        camera = context.get("camera_data")

        result = f"Comparison: energy vs camera shows correlation"
        context.set("comparison", result)
        return result