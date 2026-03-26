import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from collections import defaultdict, Counter
import json

class AdvancedChartGenerator:
    
    
    # to test the code review agent_1
    def generate_error_heatmap_data(self, log_entries: List[Dict]) -> Dict[str, Any]:
        """Generate heat map data for error intensity by hour and day"""
        heatmap_data = []
        
        if not log_entries:
            return {"heatmap_data": [], "max_intensity": 0}
        
        # Group errors by day and hour
        day_hour_errors = defaultdict(lambda: defaultdict(int))
        
        for entry in log_entries:
            timestamp = entry.get('timestamp', '')
            severity = entry.get('severity', '').upper()
            
            if timestamp and severity in ['ERROR', 'CRITICAL', 'FATAL']:
                try:
                    if isinstance(timestamp, str):
                        dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                    else:
                        dt = timestamp
                    
                    day = dt.strftime('%Y-%m-%d')
                    hour = dt.hour
                    day_hour_errors[day][hour] += 1
                except:
                    continue
        
        # Convert to chart format
        max_intensity = 0
        for day, hours in day_hour_errors.items():
            for hour, count in hours.items():
                max_intensity = max(max_intensity, count)
                heatmap_data.append({
                    "day": day,
                    "hour": hour,
                    "intensity": count,
                    "value": count  # For recharts compatibility
                })
        
        return {
            "heatmap_data": heatmap_data,
            "max_intensity": max_intensity,
            "total_data_points": len(heatmap_data)
        }
    
    def generate_service_network_data(self, dependencies: Dict[str, Any]) -> Dict[str, Any]:
        """Generate network graph data for service dependencies"""
        nodes = []
        links = []
        
        service_interactions = dependencies.get("service_interactions", [])
        
        for i, interaction in enumerate(service_interactions[:10]):  # Limit to top 10 services
            service_name = interaction["service"]
            health_score = interaction.get("health_score", 100)
            error_rate = interaction.get("error_rate", 0)
            
            # Node size based on interaction count
            node_size = min(100, max(20, interaction["total_interactions"]))
            
            # Node color based on health
            if health_score > 80:
                node_color = "#4CAF50"  # Green
            elif health_score > 50:
                node_color = "#FF9800"  # Orange
            else:
                node_color = "#F44336"  # Red
            
            nodes.append({
                "id": service_name,
                "name": service_name,
                "size": node_size,
                "color": node_color,
                "health_score": health_score,
                "error_rate": error_rate,
                "interactions": interaction["total_interactions"]
            })
            
            # Create links between services (simplified)
            if i > 0:  # Connect to previous service
                links.append({
                    "source": service_interactions[i-1]["service"],
                    "target": service_name,
                    "strength": min(interaction["total_interactions"], service_interactions[i-1]["total_interactions"])
                })
        
        return {
            "nodes": nodes,
            "links": links,
            "total_services": len(nodes)
        }
    
    def generate_multi_metric_timeline(self, log_entries: List[Dict], performance_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate multi-metric timeline data"""
        timeline_data = []
        
        if not log_entries:
            return {"timeline_data": []}
        
        # Group data by hour
        hourly_metrics = defaultdict(lambda: {
            "errors": 0,
            "warnings": 0,
            "info": 0,
            "avg_response_time": 0,
            "hour": ""
        })
        
        response_times = performance_data.get("response_times", {})
        hourly_response_times = defaultdict(list)
        
        for entry in log_entries:
            timestamp = entry.get('timestamp', '')
            severity = entry.get('severity', '').upper()
            
            if timestamp:
                try:
                    if isinstance(timestamp, str):
                        dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                    else:
                        dt = timestamp
                    
                    hour_key = dt.strftime('%Y-%m-%d %H:00')
                    hourly_metrics[hour_key]["hour"] = dt.strftime('%H:00')
                    
                    if severity == 'ERROR':
                        hourly_metrics[hour_key]["errors"] += 1
                    elif severity == 'WARNING':
                        hourly_metrics[hour_key]["warnings"] += 1
                    elif severity == 'INFO':
                        hourly_metrics[hour_key]["info"] += 1
                    
                    # Extract response time if available in message
                    message = entry.get('message', '')
                    response_time = self._extract_response_time(message)
                    if response_time:
                        hourly_response_times[hour_key].append(response_time)
                        
                except:
                    continue
        
        # Calculate average response times per hour
        for hour_key, times in hourly_response_times.items():
            if times and hour_key in hourly_metrics:
                hourly_metrics[hour_key]["avg_response_time"] = round(np.mean(times), 2)
        
        # Convert to timeline format
        for hour_key in sorted(hourly_metrics.keys()):
            metrics = hourly_metrics[hour_key]
            timeline_data.append({
                "time": hour_key,
                "hour": metrics["hour"],
                "errors": metrics["errors"],
                "warnings": metrics["warnings"],
                "info_messages": metrics["info"],
                "response_time_ms": metrics["avg_response_time"],
                "total_events": metrics["errors"] + metrics["warnings"] + metrics["info"]
            })
        
        return {"timeline_data": timeline_data}
    
    def generate_error_flow_data(self, log_entries: List[Dict]) -> Dict[str, Any]:
        """Generate Sankey diagram data for error flow analysis"""
        flow_data = {
            "nodes": [],
            "links": []
        }
        
        if not log_entries:
            return flow_data
        
        # Extract error sources and types
        source_type_counts = defaultdict(lambda: defaultdict(int))
        type_severity_counts = defaultdict(lambda: defaultdict(int))
        
        for entry in log_entries:
            source = entry.get('source', 'Unknown')
            error_type = entry.get('error_type', 'Unknown')
            severity = entry.get('severity', 'UNKNOWN').upper()
            
            if severity in ['ERROR', 'CRITICAL', 'FATAL']:
                source_type_counts[source][error_type] += 1
                type_severity_counts[error_type][severity] += 1
        
        # Create nodes
        node_id = 0
        node_map = {}
        
        # Add source nodes
        for source in source_type_counts.keys():
            flow_data["nodes"].append({"id": node_id, "name": source, "category": "source"})
            node_map[f"source_{source}"] = node_id
            node_id += 1
        
        # Add error type nodes
        for error_type in type_severity_counts.keys():
            flow_data["nodes"].append({"id": node_id, "name": error_type, "category": "error_type"})
            node_map[f"type_{error_type}"] = node_id
            node_id += 1
        
        # Add severity nodes
        for severity in ['ERROR', 'CRITICAL', 'FATAL']:
            flow_data["nodes"].append({"id": node_id, "name": severity, "category": "severity"})
            node_map[f"severity_{severity}"] = node_id
            node_id += 1
        
        # Create links
        # Source to Error Type links
        for source, types in source_type_counts.items():
            for error_type, count in types.items():
                if count > 0:
                    flow_data["links"].append({
                        "source": node_map[f"source_{source}"],
                        "target": node_map[f"type_{error_type}"],
                        "value": count
                    })
        
        # Error Type to Severity links
        for error_type, severities in type_severity_counts.items():
            for severity, count in severities.items():
                if count > 0:
                    flow_data["links"].append({
                        "source": node_map[f"type_{error_type}"],
                        "target": node_map[f"severity_{severity}"],
                        "value": count
                    })
        
        return flow_data
    
    def generate_correlation_matrix(self, log_entries: List[Dict]) -> Dict[str, Any]:
        """Generate correlation matrix for different metrics"""
        correlation_data = []
        
        if not log_entries:
            return {"correlation_data": []}
        
        # Extract metrics by hour
        hourly_data = defaultdict(lambda: {
            "errors": 0,
            "warnings": 0,
            "response_times": [],
            "unique_sources": set()
        })
        
        for entry in log_entries:
            timestamp = entry.get('timestamp', '')
            severity = entry.get('severity', '').upper()
            source = entry.get('source', '')
            message = entry.get('message', '')
            
            if timestamp:
                try:
                    if isinstance(timestamp, str):
                        dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                    else:
                        dt = timestamp
                    
                    hour_key = dt.strftime('%Y-%m-%d %H:00')
                    
                    if severity == 'ERROR':
                        hourly_data[hour_key]["errors"] += 1
                    elif severity == 'WARNING':
                        hourly_data[hour_key]["warnings"] += 1
                    
                    if source:
                        hourly_data[hour_key]["unique_sources"].add(source)
                    
                    response_time = self._extract_response_time(message)
                    if response_time:
                        hourly_data[hour_key]["response_times"].append(response_time)
                        
                except:
                    continue
        
        # Calculate correlations
        metrics = ["errors", "warnings", "avg_response_time", "source_diversity"]
        
        for i, metric1 in enumerate(metrics):
            for j, metric2 in enumerate(metrics):
                if i <= j:  # Only upper triangle including diagonal
                    values1 = []
                    values2 = []
                    
                    for hour_data in hourly_data.values():
                        val1 = self._get_metric_value(hour_data, metric1)
                        val2 = self._get_metric_value(hour_data, metric2)
                        values1.append(val1)
                        values2.append(val2)
                    
                    if len(values1) > 1 and np.std(values1) > 0 and np.std(values2) > 0:
                        correlation = np.corrcoef(values1, values2)[0, 1]
                    else:
                        correlation = 0 if i != j else 1
                    
                    correlation_data.append({
                        "metric1": metric1,
                        "metric2": metric2,
                        "correlation": round(correlation, 3),
                        "strength": "strong" if abs(correlation) > 0.7 else "moderate" if abs(correlation) > 0.3 else "weak"
                    })
        
        return {"correlation_data": correlation_data}
    
    def _extract_response_time(self, message: str) -> Optional[float]:
        """Extract response time from log message"""
        import re
        patterns = [
            r'(\d+\.?\d*)\s*ms',
            r'(\d+\.?\d*)\s*seconds?',
            r'took\s+(\d+\.?\d*)',
            r'duration[:\s]+(\d+\.?\d*)',
            r'elapsed[:\s]+(\d+\.?\d*)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                try:
                    time_val = float(match.group(1))
                    if 'second' in message.lower():
                        time_val *= 1000  # Convert to ms
                    return time_val
                except ValueError:
                    continue
        return None
    
    def _get_metric_value(self, hour_data: Dict, metric: str) -> float:
        """Get metric value from hourly data"""
        if metric == "errors":
            return hour_data["errors"]
        elif metric == "warnings":
            return hour_data["warnings"]
        elif metric == "avg_response_time":
            times = hour_data["response_times"]
            return np.mean(times) if times else 0
        elif metric == "source_diversity":
            return len(hour_data["unique_sources"])
        return 0
