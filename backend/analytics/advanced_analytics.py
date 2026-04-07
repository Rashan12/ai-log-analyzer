import re
import json
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from collections import Counter, defaultdict
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans
from sklearn.metrics.pairwise import cosine_similarity
import pandas as pd
from scipy import stats
import hashlib

# for the PR review agent
class AdvancedLogAnalytics:
    def __init__(self):
        self.vectorizer = TfidfVectorizer(max_features=100, stop_words='english')
        
    def analyze_error_patterns(self, log_entries: List[Dict]) -> Dict[str, Any]:
        """Advanced error pattern analysis with clustering and trends"""
        if not log_entries:
            return {"error_clusters": [], "trend_analysis": {}, "anomalies": []}
        
        # Extract error messages for clustering
        error_messages = [entry.get('message', '') for entry in log_entries 
                         if entry.get('severity', '').upper() in ['ERROR', 'CRITICAL', 'FATAL']]
        
        if not error_messages:
            return {"error_clusters": [], "trend_analysis": {}, "anomalies": []}
        
        # Error clustering
        clusters = self._cluster_errors(error_messages)
        
        # Trend analysis
        trends = self._analyze_trends(log_entries)
        
        # Anomaly detection
        anomalies = self._detect_anomalies(log_entries)
        
        return {
            "error_clusters": clusters,
            "trend_analysis": trends,
            "anomalies": anomalies,
            "total_errors_analyzed": len(error_messages)
        }
    
    def _cluster_errors(self, error_messages: List[str]) -> List[Dict]:
        """Cluster similar error messages"""
        if len(error_messages) < 2:
            return [{"cluster_id": 0, "representative_error": error_messages[0] if error_messages else "", "count": len(error_messages)}]
        
        try:
            # Vectorize error messages
            tfidf_matrix = self.vectorizer.fit_transform(error_messages)
            
            # Determine optimal number of clusters (max 5)
            n_clusters = min(5, len(error_messages))
            if n_clusters < 2:
                n_clusters = 2
            
            # Perform clustering
            kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
            cluster_labels = kmeans.fit_predict(tfidf_matrix)
            
            # Analyze clusters
            clusters = []
            for i in range(n_clusters):
                cluster_messages = [msg for j, msg in enumerate(error_messages) if cluster_labels[j] == i]
                if cluster_messages:
                    # Find most representative message (closest to centroid)
                    cluster_indices = [j for j, label in enumerate(cluster_labels) if label == i]
                    if cluster_indices:
                        cluster_vectors = tfidf_matrix[cluster_indices]
                        centroid = cluster_vectors.mean(axis=0)
                        similarities = cosine_similarity(cluster_vectors, centroid)
                        best_idx = cluster_indices[similarities.argmax()]
                        representative = error_messages[best_idx]
                    else:
                        representative = cluster_messages[0]
                    
                    clusters.append({
                        "cluster_id": i,
                        "representative_error": representative[:200],
                        "count": len(cluster_messages),
                        "percentage": round((len(cluster_messages) / len(error_messages)) * 100, 1)
                    })
            
            return sorted(clusters, key=lambda x: x['count'], reverse=True)
        
        except Exception as e:
            # Fallback to frequency-based grouping
            return self._fallback_error_grouping(error_messages)
    
    def _fallback_error_grouping(self, error_messages: List[str]) -> List[Dict]:
        """Fallback error grouping by frequency"""
        counter = Counter(error_messages)
        clusters = []
        for i, (message, count) in enumerate(counter.most_common(5)):
            clusters.append({
                "cluster_id": i,
                "representative_error": message[:200],
                "count": count,
                "percentage": round((count / len(error_messages)) * 100, 1)
            })
        return clusters
    
    def _analyze_trends(self, log_entries: List[Dict]) -> Dict[str, Any]:
        """Analyze error trends over time"""
        if not log_entries:
            return {}
        
        # Group errors by hour
        hourly_errors = defaultdict(int)
        hourly_criticals = defaultdict(int)
        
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
                    
                    if severity in ['ERROR', 'CRITICAL', 'FATAL']:
                        hourly_errors[hour_key] += 1
                        if severity in ['CRITICAL', 'FATAL']:
                            hourly_criticals[hour_key] += 1
                except:
                    continue
        
        if not hourly_errors:
            return {}
        
        # Calculate trends
        hours = sorted(hourly_errors.keys())
        error_counts = [hourly_errors[hour] for hour in hours]
        critical_counts = [hourly_criticals[hour] for hour in hours]
        
        # Simple trend analysis
        error_trend = "stable"
        if len(error_counts) > 2:
            recent_avg = np.mean(error_counts[-3:]) if len(error_counts) >= 3 else error_counts[-1]
            earlier_avg = np.mean(error_counts[:3]) if len(error_counts) >= 3 else error_counts[0]
            
            if recent_avg > earlier_avg * 1.5:
                error_trend = "increasing"
            elif recent_avg < earlier_avg * 0.5:
                error_trend = "decreasing"
        
        return {
            "hourly_error_pattern": [{"hour": h, "errors": hourly_errors[h], "criticals": hourly_criticals[h]} for h in hours],
            "peak_error_hour": max(hourly_errors.items(), key=lambda x: x[1])[0] if hourly_errors else None,
            "total_error_hours": len([h for h in hours if hourly_errors[h] > 0]),
            "error_trend": error_trend,
            "average_errors_per_hour": round(np.mean(error_counts), 2),
            "max_errors_per_hour": max(error_counts) if error_counts else 0
        }
    
    def _detect_anomalies(self, log_entries: List[Dict]) -> List[Dict]:
        """Detect anomalous log patterns"""
        anomalies = []
        
        if not log_entries:
            return anomalies
        
        # Group by hour for anomaly detection
        hourly_counts = defaultdict(int)
        for entry in log_entries:
            timestamp = entry.get('timestamp', '')
            if timestamp:
                try:
                    if isinstance(timestamp, str):
                        dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                    else:
                        dt = timestamp
                    hour_key = dt.hour
                    hourly_counts[hour_key] += 1
                except:
                    continue
        
        if len(hourly_counts) < 3:
            return anomalies
        
        # Z-score based anomaly detection
        counts = list(hourly_counts.values())
        mean_count = np.mean(counts)
        std_count = np.std(counts)
        
        if std_count > 0:
            for hour, count in hourly_counts.items():
                z_score = abs((count - mean_count) / std_count)
                if z_score > 2:  # Anomaly threshold
                    anomalies.append({
                        "type": "volume_anomaly",
                        "hour": hour,
                        "actual_count": count,
                        "expected_range": f"{mean_count-std_count:.1f}-{mean_count+std_count:.1f}",
                        "severity": "high" if z_score > 3 else "medium"
                    })
        
        return anomalies
    
    def generate_performance_metrics(self, log_entries: List[Dict]) -> Dict[str, Any]:
        """Extract performance metrics from log content"""
        performance_data = {
            "response_times": [],
            "throughput_analysis": {},
            "bottlenecks": [],
            "performance_trends": {}
        }
        
        # Extract timing information from log messages
        timing_patterns = [
            r'(\d+\.?\d*)\s*ms',  # milliseconds
            r'(\d+\.?\d*)\s*seconds?',  # seconds
            r'took\s+(\d+\.?\d*)',  # took X time
            r'duration[:\s]+(\d+\.?\d*)',  # duration: X
            r'elapsed[:\s]+(\d+\.?\d*)'  # elapsed: X
        ]
        
        response_times = []
        slow_operations = []
        
        for entry in log_entries:
            message = entry.get('message', '')
            for pattern in timing_patterns:
                matches = re.findall(pattern, message, re.IGNORECASE)
                for match in matches:
                    try:
                        time_val = float(match)
                        # Convert to milliseconds if needed
                        if 'second' in message.lower():
                            time_val *= 1000
                        response_times.append(time_val)
                        
                        # Identify slow operations (>1000ms)
                        if time_val > 1000:
                            slow_operations.append({
                                "timestamp": entry.get('timestamp', ''),
                                "operation": message[:100],
                                "duration_ms": time_val
                            })
                    except ValueError:
                        continue
        
        if response_times:
            performance_data["response_times"] = {
                "average_ms": round(np.mean(response_times), 2),
                "median_ms": round(np.median(response_times), 2),
                "p95_ms": round(np.percentile(response_times, 95), 2),
                "max_ms": max(response_times),
                "total_measurements": len(response_times)
            }
            
            performance_data["bottlenecks"] = sorted(slow_operations, key=lambda x: x['duration_ms'], reverse=True)[:10]
        
        return performance_data
    
    def analyze_service_dependencies(self, log_entries: List[Dict]) -> Dict[str, Any]:
        """Analyze service dependencies and interactions"""
        dependencies = {
            "service_interactions": [],
            "failure_propagation": [],
            "dependency_health": {}
        }
        
        # Extract service names and interactions
        service_patterns = [
            r'service[:\s]+([a-zA-Z0-9\-_]+)',
            r'calling\s+([a-zA-Z0-9\-_]+)',
            r'connecting\s+to\s+([a-zA-Z0-9\-_]+)',
            r'([a-zA-Z0-9\-_]+)\s+service',
            r'upstream\s+([a-zA-Z0-9\-_]+)',
            r'downstream\s+([a-zA-Z0-9\-_]+)'
        ]
        
        service_mentions = defaultdict(int)
        service_errors = defaultdict(int)
        
        for entry in log_entries:
            message = entry.get('message', '')
            severity = entry.get('severity', '').upper()
            
            for pattern in service_patterns:
                matches = re.findall(pattern, message, re.IGNORECASE)
                for service_name in matches:
                    if len(service_name) > 2 and service_name.lower() not in ['the', 'and', 'for', 'with']:
                        service_mentions[service_name.lower()] += 1
                        if severity in ['ERROR', 'CRITICAL', 'FATAL']:
                            service_errors[service_name.lower()] += 1
        
        # Calculate service health scores
        for service, mentions in service_mentions.items():
            error_count = service_errors.get(service, 0)
            health_score = max(0, 100 - (error_count / mentions * 100)) if mentions > 0 else 100
            dependencies["dependency_health"][service] = {
                "mentions": mentions,
                "errors": error_count,
                "health_score": round(health_score, 1)
            }
        
        # Create service interaction network
        interactions = []
        for service, data in dependencies["dependency_health"].items():
            if data["mentions"] > 2:  # Only include services with significant mentions
                interactions.append({
                    "service": service,
                    "total_interactions": data["mentions"],
                    "error_rate": round((data["errors"] / data["mentions"]) * 100, 1) if data["mentions"] > 0 else 0,
                    "health_status": "healthy" if data["health_score"] > 80 else "degraded" if data["health_score"] > 50 else "critical"
                })
        
        dependencies["service_interactions"] = sorted(interactions, key=lambda x: x["total_interactions"], reverse=True)
        
        return dependencies
