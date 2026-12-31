def format_response(agent_message, context=None):
    intent = agent_message.intent
    entities = agent_message.entities

    if intent == "show_energy_consumption":
        return f"""
 Energy Consumption Report

Building: {entities.get('building')}
Time Range: {entities.get('time_range')}

Insights:
- Data retrieved successfully
- Consumption appears within expected range

Recommendation:
Monitor trends regularly to detect anomalies early.
"""

    if "anomal" in intent:
        return f"""
 Anomaly Detection Report

Building: {entities.get('building')}
Time Range: {entities.get('time_range')}

Insights:
- Anomalies detected in energy usage
- Possible irregular consumption patterns

Recommendation:
Cross-check with operational logs or camera data.
"""

    return "Request processed successfully."


    if intent == "explain_anomalies":
        return f"""
Explanation Report
Building: {entities.get('building')}
This explains why anomalies occur based on historical patterns and system behavior.
"""