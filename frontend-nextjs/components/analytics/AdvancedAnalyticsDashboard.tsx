'use client';

import React, { useState, useEffect } from 'react';
import { BarChart3, Network, TrendingUp, Activity, Zap, AlertTriangle } from 'lucide-react';
import { apiService } from '@/lib/api';
import { AdvancedAnalyticsSummary, HeatmapResponse, NetworkGraphResponse, MultiTimelineResponse, ErrorFlowResponse } from '@/types';
import HeatMap from '@/components/charts/HeatMap';
import NetworkGraph from '@/components/charts/NetworkGraph';
import MultiTimeline from '@/components/charts/MultiTimeline';
import ErrorFlow from '@/components/charts/ErrorFlow';
import toast from 'react-hot-toast';

interface AdvancedAnalyticsDashboardProps {
  currentDate: string;
  userId: string;
}

const AdvancedAnalyticsDashboard: React.FC<AdvancedAnalyticsDashboardProps> = ({ currentDate, userId }) => {
  const [analyticsData, setAnalyticsData] = useState<AdvancedAnalyticsSummary | null>(null);
  const [heatmapData, setHeatmapData] = useState<HeatmapResponse | null>(null);
  const [networkData, setNetworkData] = useState<NetworkGraphResponse | null>(null);
  const [timelineData, setTimelineData] = useState<MultiTimelineResponse | null>(null);
  const [flowData, setFlowData] = useState<ErrorFlowResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<'overview' | 'patterns' | 'performance' | 'network'>('overview');

  useEffect(() => {
    loadAdvancedAnalytics();
  }, [currentDate]);

  const loadAdvancedAnalytics = async () => {
    setIsLoading(true);
    try {
      // Load all advanced analytics data
      const [analytics, heatmap, network, timeline, flow] = await Promise.all([
        apiService.getAdvancedAnalyticsSummary(currentDate),
        apiService.getErrorHeatmap(currentDate),
        apiService.getServiceNetworkGraph(currentDate),
        apiService.getMultiMetricTimeline(currentDate),
        apiService.getErrorFlowAnalysis(currentDate)
      ]);

      setAnalyticsData(analytics);
      setHeatmapData(heatmap);
      setNetworkData(network);
      setTimelineData(timeline);
      setFlowData(flow);
    } catch (error) {
      toast.error('Failed to load advanced analytics');
      console.error('Advanced analytics error:', error);
    } finally {
      setIsLoading(false);
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-96">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600 mx-auto mb-4"></div>
          <p className="text-gray-600">Loading advanced analytics...</p>
        </div>
      </div>
   );
 }

 if (!analyticsData?.success) {
   return (
     <div className="text-center py-8">
       <AlertTriangle className="h-16 w-16 text-gray-400 mx-auto mb-4" />
       <h3 className="text-lg font-medium text-gray-900 mb-2">Advanced Analytics Unavailable</h3>
       <p className="text-gray-600">
         Advanced analytics features require sufficient log data. Upload more log files to enable these features.
       </p>
     </div>
   );
 }

 const { error_analysis, performance_metrics, service_dependencies } = analyticsData;

 return (
   <div className="space-y-6">
     {/* Advanced Metrics Overview */}
     <div className="grid grid-cols-4 gap-4">
       <div className="bg-white p-4 rounded-lg border border-gray-200">
         <div className="flex items-center justify-between">
           <div>
             <p className="text-sm text-gray-600">Error Clusters Found</p>
             <p className="text-2xl font-bold text-gray-900">
               {error_analysis.error_clusters.length}
             </p>
           </div>
           <BarChart3 className="h-8 w-8 text-blue-600" />
         </div>
       </div>
       
       <div className="bg-white p-4 rounded-lg border border-gray-200">
         <div className="flex items-center justify-between">
           <div>
             <p className="text-sm text-gray-600">Anomalies Detected</p>
             <p className="text-2xl font-bold text-red-600">
               {error_analysis.anomalies.length}
             </p>
           </div>
           <AlertTriangle className="h-8 w-8 text-red-600" />
         </div>
       </div>
       
       <div className="bg-white p-4 rounded-lg border border-gray-200">
         <div className="flex items-center justify-between">
           <div>
             <p className="text-sm text-gray-600">Services Monitored</p>
             <p className="text-2xl font-bold text-green-600">
               {service_dependencies.service_interactions.length}
             </p>
           </div>
           <Network className="h-8 w-8 text-green-600" />
         </div>
       </div>
       
       <div className="bg-white p-4 rounded-lg border border-gray-200">
         <div className="flex items-center justify-between">
           <div>
             <p className="text-sm text-gray-600">Error Trend</p>
             <p className="text-2xl font-bold text-orange-600 capitalize">
               {error_analysis.trend_analysis.error_trend}
             </p>
           </div>
           <TrendingUp className="h-8 w-8 text-orange-600" />
         </div>
       </div>
     </div>

     {/* Navigation Tabs */}
     <div className="border-b border-gray-200">
       <div className="flex space-x-8">
         {[
           { id: 'overview', label: 'Overview', icon: BarChart3 },
           { id: 'patterns', label: 'Error Patterns', icon: Zap },
           { id: 'performance', label: 'Performance', icon: Activity },
           { id: 'network', label: 'Service Network', icon: Network }
         ].map(tab => {
           const Icon = tab.icon;
           return (
             <button
               key={tab.id}
               onClick={() => setActiveTab(tab.id as any)}
               className={`flex items-center gap-2 py-3 px-1 border-b-2 text-sm font-medium transition-colors ${
                 activeTab === tab.id
                   ? 'border-blue-500 text-blue-600'
                   : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
               }`}
             >
               <Icon className="h-4 w-4" />
               {tab.label}
             </button>
           );
         })}
       </div>
     </div>

     {/* Tab Content */}
     <div className="space-y-6">
       {activeTab === 'overview' && (
         <div className="grid grid-cols-2 gap-6">
           {/* Error Heatmap */}
           <div className="bg-white p-6 rounded-lg border border-gray-200">
             <h4 className="text-lg font-semibold text-gray-900 mb-4">🔥 Error Intensity Heatmap</h4>
             {heatmapData?.success && heatmapData.heatmap_data.length > 0 ? (
               <HeatMap data={heatmapData.heatmap_data} maxIntensity={heatmapData.max_intensity} />
             ) : (
               <div className="text-center py-8 text-gray-500">No heatmap data available</div>
             )}
           </div>

           {/* Multi-Metric Timeline */}
           <div className="bg-white p-6 rounded-lg border border-gray-200">
             <h4 className="text-lg font-semibold text-gray-900 mb-4">📈 Multi-Metric Timeline</h4>
             {timelineData?.success && timelineData.timeline_data.length > 0 ? (
               <MultiTimeline data={timelineData.timeline_data} />
             ) : (
               <div className="text-center py-8 text-gray-500">No timeline data available</div>
             )}
           </div>
         </div>
       )}

       {/* test commet for the PR review agent */}
       {activeTab === 'patterns' && (
         <div className="space-y-6">
           {/* Error Clusters */}
           <div className="bg-white p-6 rounded-lg border border-gray-200">
             <h4 className="text-lg font-semibold text-gray-900 mb-4">🔍 Error Clusters</h4>
             <div className="space-y-4">
               {error_analysis.error_clusters.map((cluster, index) => (
                 <div key={cluster.cluster_id} className="border border-gray-200 rounded-lg p-4">
                   <div className="flex justify-between items-start mb-2">
                     <h5 className="font-medium text-gray-900">Cluster #{cluster.cluster_id + 1}</h5>
                     <span className="bg-blue-100 text-blue-800 text-xs font-medium px-2 py-1 rounded">
                       {cluster.count} errors ({cluster.percentage}%)
                     </span>
                   </div>
                   <p className="text-sm text-gray-600 font-mono bg-gray-50 p-2 rounded">
                     {cluster.representative_error}
                   </p>
                 </div>
               ))}
             </div>
           </div>

           {/* Error Flow Analysis */}
           <div className="bg-white p-6 rounded-lg border border-gray-200">
             <h4 className="text-lg font-semibold text-gray-900 mb-4">🌊 Error Flow Analysis</h4>
             {flowData?.success && flowData.nodes.length > 0 ? (
               <ErrorFlow nodes={flowData.nodes} links={flowData.links} />
             ) : (
               <div className="text-center py-8 text-gray-500">No error flow data available</div>
             )}
           </div>

           {/* Anomalies */}
           {error_analysis.anomalies.length > 0 && (
             <div className="bg-white p-6 rounded-lg border border-gray-200">
               <h4 className="text-lg font-semibold text-gray-900 mb-4">⚡ Detected Anomalies</h4>
               <div className="space-y-3">
                 {error_analysis.anomalies.map((anomaly, index) => (
                   <div key={index} className="flex items-center justify-between p-3 bg-red-50 border border-red-200 rounded-lg">
                     <div>
                       <p className="font-medium text-red-900">Volume Spike at Hour {anomaly.hour}</p>
                       <p className="text-sm text-red-700">
                         Found {anomaly.actual_count} errors (expected: {anomaly.expected_range})
                       </p>
                     </div>
                     <span className={`px-2 py-1 text-xs font-medium rounded ${
                       anomaly.severity === 'high' ? 'bg-red-100 text-red-800' : 'bg-yellow-100 text-yellow-800'
                     }`}>
                       {anomaly.severity} severity
                     </span>
                   </div>
                 ))}
               </div>
             </div>
           )}
         </div>
       )}

       {activeTab === 'performance' && (
         <div className="space-y-6">
           {/* Performance Metrics */}
           {performance_metrics.response_times && (
             <div className="bg-white p-6 rounded-lg border border-gray-200">
               <h4 className="text-lg font-semibold text-gray-900 mb-4">⚡ Response Time Analytics</h4>
               <div className="grid grid-cols-5 gap-4">
                 <div className="text-center">
                   <p className="text-sm text-gray-600">Average</p>
                   <p className="text-xl font-bold text-blue-600">
                     {performance_metrics.response_times.average_ms.toFixed(1)}ms
                   </p>
                 </div>
                 <div className="text-center">
                   <p className="text-sm text-gray-600">Median</p>
                   <p className="text-xl font-bold text-green-600">
                     {performance_metrics.response_times.median_ms.toFixed(1)}ms
                   </p>
                 </div>
                 <div className="text-center">
                   <p className="text-sm text-gray-600">95th Percentile</p>
                   <p className="text-xl font-bold text-orange-600">
                     {performance_metrics.response_times.p95_ms.toFixed(1)}ms
                   </p>
                 </div>
                 <div className="text-center">
                   <p className="text-sm text-gray-600">Max</p>
                   <p className="text-xl font-bold text-red-600">
                     {performance_metrics.response_times.max_ms.toFixed(1)}ms
                   </p>
                 </div>
                 <div className="text-center">
                   <p className="text-sm text-gray-600">Measurements</p>
                   <p className="text-xl font-bold text-gray-600">
                     {performance_metrics.response_times.total_measurements}
                   </p>
                 </div>
               </div>
             </div>
           )}

           {/* Performance Bottlenecks */}
           {performance_metrics.bottlenecks.length > 0 && (
             <div className="bg-white p-6 rounded-lg border border-gray-200">
               <h4 className="text-lg font-semibold text-gray-900 mb-4">🐌 Performance Bottlenecks</h4>
               <div className="space-y-3">
                 {performance_metrics.bottlenecks.slice(0, 10).map((bottleneck, index) => (
                   <div key={index} className="flex items-center justify-between p-3 bg-yellow-50 border border-yellow-200 rounded-lg">
                     <div className="flex-1">
                       <p className="font-medium text-yellow-900 truncate">
                         {bottleneck.operation}
                       </p>
                       <p className="text-sm text-yellow-700">
                         {new Date(bottleneck.timestamp).toLocaleString()}
                       </p>
                     </div>
                     <span className="bg-yellow-100 text-yellow-800 text-sm font-medium px-3 py-1 rounded">
                       {bottleneck.duration_ms.toFixed(1)}ms
                     </span>
                   </div>
                 ))}
               </div>
             </div>
           )}
         </div>
       )}

       {activeTab === 'network' && (
         <div className="space-y-6">
           {/* Service Network Graph */}
           <div className="bg-white p-6 rounded-lg border border-gray-200">
             <h4 className="text-lg font-semibold text-gray-900 mb-4">🕸️ Service Dependency Network</h4>
             {networkData?.success && networkData.nodes.length > 0 ? (
               <NetworkGraph nodes={networkData.nodes} links={networkData.links} />
             ) : (
               <div className="text-center py-8 text-gray-500">No network data available</div>
             )}
           </div>

           {/* Service Health Table */}
           <div className="bg-white p-6 rounded-lg border border-gray-200">
             <h4 className="text-lg font-semibold text-gray-900 mb-4">📊 Service Health Summary</h4>
             <div className="overflow-x-auto">
               <table className="w-full text-sm">
                 <thead>
                   <tr className="border-b border-gray-200">
                     <th className="text-left py-2">Service</th>
                     <th className="text-left py-2">Interactions</th>
                     <th className="text-left py-2">Error Rate</th>
                     <th className="text-left py-2">Health Status</th>
                   </tr>
                 </thead>
                 <tbody>
                   {service_dependencies.service_interactions.map((service, index) => (
                     <tr key={index} className="border-b border-gray-100">
                       <td className="py-2 font-medium">{service.service}</td>
                       <td className="py-2">{service.total_interactions}</td>
                       <td className="py-2">{service.error_rate}%</td>
                       <td className="py-2">
                         <span className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${
                           service.health_status === 'healthy' ? 'bg-green-100 text-green-800' :
                           service.health_status === 'degraded' ? 'bg-yellow-100 text-yellow-800' :
                           'bg-red-100 text-red-800'
                         }`}>
                           {service.health_status}
                         </span>
                       </td>
                     </tr>
                   ))}
                 </tbody>
               </table>
             </div>
           </div>
         </div>
       )}
     </div>
   </div>
 );
};

export default AdvancedAnalyticsDashboard;
