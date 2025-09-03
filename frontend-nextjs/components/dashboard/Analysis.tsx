'use client';

import { useState, useEffect } from 'react';
import { BarChart3, PieChart, TrendingUp, Download, Filter } from 'lucide-react';
import { useAppStore } from '@/lib/store';
import { apiService } from '@/lib/api';
import { formatDate, getSeverityColor, getSeverityIcon, downloadFile } from '@/lib/utils';
import { AnalysisSummary, ChartResponse, DetailedAnalysis, SummaryTableResponse } from '@/types';
import toast from 'react-hot-toast';
import { PieChart as RechartsPieChart, Pie, Cell, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, LineChart, Line } from 'recharts';

const COLORS = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7', '#DDA0DD'];

export default function Analysis() {
  const { auth, availableDates, currentDate } = useAppStore();
  const [activeSubTab, setActiveSubTab] = useState<'analytics' | 'data'>('analytics');
  const [severityFilter, setSeverityFilter] = useState('all');
  const [limit, setLimit] = useState(50);
  const [isLoading, setIsLoading] = useState(false);
  
  const [summaryData, setSummaryData] = useState<AnalysisSummary | null>(null);
  const [chartData, setChartData] = useState<any[]>([]);
  const [hourlyData, setHourlyData] = useState<any[]>([]);
  const [detailedData, setDetailedData] = useState<DetailedAnalysis | null>(null);
  const [summaryTable, setSummaryTable] = useState<SummaryTableResponse | null>(null);

  useEffect(() => {
    if (availableDates.length > 0) {
      loadAnalysisData();
    }
  }, [currentDate, availableDates]);

  const loadAnalysisData = async () => {
    if (!availableDates.length) return;

    setIsLoading(true);
    try {
      // Load summary data
      const summary = await apiService.getAnalysisSummary(currentDate);
      setSummaryData(summary);

      // Load chart data
      const charts = await apiService.getAnalysisCharts(currentDate, 'severity_distribution');
      if (charts.success && charts.chart_data) {
        setChartData(charts.chart_data);
      }

      // Load hourly data
      const hourly = await apiService.getAnalysisCharts(currentDate, 'hourly_distribution');
      if (hourly.success && hourly.chart_data) {
        setHourlyData(hourly.chart_data);
      }

      // Load detailed data
      const detailed = await apiService.getDetailedAnalysis(currentDate, severityFilter, limit);
      setDetailedData(detailed);

      // Load summary table
      const table = await apiService.getSummaryTable(currentDate, 20);
      setSummaryTable(table);

    } catch (error) {
      toast.error('Failed to load analysis data');
    } finally {
      setIsLoading(false);
    }
  };

  const handleExport = (type: 'csv' | 'json') => {
    if (!detailedData?.entries) return;

    const data = detailedData.entries.map(entry => ({
      Timestamp: entry.timestamp,
      Severity: entry.severity,
      Message: entry.message,
      Source: entry.source,
      Line: entry.line_number,
      Type: entry.error_type,
    }));

    if (type === 'csv') {
      const csv = [
        Object.keys(data[0]).join(','),
        ...data.map(row => Object.values(row).map(v => `"${v}"`).join(','))
      ].join('\n');
      downloadFile(csv, `log_analysis_${currentDate}.csv`, 'text/csv');
    } else {
      const json = JSON.stringify(data, null, 2);
      downloadFile(json, `log_analysis_${currentDate}.json`, 'application/json');
    }
  };

  if (!availableDates.length) {
    return (
      <div className="h-full flex flex-col">
        <div className="p-6 border-b border-gray-200">
          <h2 className="text-2xl font-bold text-gray-900 mb-2">📊 My Analysis</h2>
          <p className="text-gray-600">Comprehensive analysis of your log data</p>
        </div>
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center">
            <BarChart3 className="h-16 w-16 text-gray-400 mx-auto mb-4" />
            <h3 className="text-lg font-medium text-gray-900 mb-2">No Data Available</h3>
            <p className="text-gray-600 mb-4">
              Upload log files first to start analyzing your data
            </p>
            <p className="text-sm text-gray-500">
              Go to the "My Upload & Chat" tab to upload your first log file
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col">
      {/* Header */}
      <div className="p-6 border-b border-gray-200">
        <h2 className="text-2xl font-bold text-gray-900 mb-2">📊 My Analysis</h2>
        <p className="text-gray-600">
          Comprehensive analysis of your log data ({auth.user_info?.username}'s workspace)
        </p>
      </div>

      {/* Controls */}
      <div className="p-6 border-b border-gray-200">
        <div className="flex gap-4 items-center">
          <div className="flex-1">
            <label className="block text-sm font-medium text-gray-700 mb-1">
              📅 Select Date for Analysis
            </label>
            <select
              value={currentDate}
              onChange={(e) => useAppStore.getState().setCurrentDate(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-transparent"
            >
              {availableDates.map((date) => (
                <option key={date} value={date}>
                  {formatDate(date)}
                </option>
              ))}
            </select>
          </div>
          
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              ⚠️ Filter by Type
            </label>
            <select
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
              className="px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-transparent"
            >
              <option value="all">All</option>
              <option value="CRITICAL">Critical</option>
              <option value="ERROR">Error</option>
              <option value="WARNING">Warning</option>
              <option value="INFO">Info</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              📊 Entries per page
            </label>
            <select
              value={limit}
              onChange={(e) => setLimit(Number(e.target.value))}
              className="px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-transparent"
            >
              <option value={25}>25</option>
              <option value={50}>50</option>
              <option value={100}>100</option>
              <option value={200}>200</option>
            </select>
          </div>

          <button
            onClick={loadAnalysisData}
            disabled={isLoading}
            className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:opacity-50 transition-colors"
          >
            {isLoading ? '🔄 Analyzing...' : '🔍 Analyze'}
          </button>
        </div>
      </div>

      {/* Sub-tabs */}
      <div className="border-b border-gray-200">
        <div className="flex">
          <button
            onClick={() => setActiveSubTab('analytics')}
            className={`px-6 py-3 text-sm font-medium border-b-2 transition-colors ${
              activeSubTab === 'analytics'
                ? 'border-primary-500 text-primary-600'
                : 'border-transparent text-gray-500 hover:text-gray-700'
            }`}
          >
            📊 Analytics
          </button>
          <button
            onClick={() => setActiveSubTab('data')}
            className={`px-6 py-3 text-sm font-medium border-b-2 transition-colors ${
              activeSubTab === 'data'
                ? 'border-primary-500 text-primary-600'
                : 'border-transparent text-gray-500 hover:text-gray-700'
            }`}
          >
            📋 Data Table
          </button>
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto">
        {activeSubTab === 'analytics' ? (
          <div className="p-6 space-y-6">
            {/* Key Metrics */}
            {summaryData && (
              <div>
                <h3 className="text-lg font-semibold text-gray-900 mb-4">📈 Key Metrics</h3>
                <div className="grid grid-cols-4 gap-4">
                  <div className="bg-white p-4 rounded-lg border border-gray-200">
                    <p className="text-sm text-gray-600">Total Entries</p>
                    <p className="text-2xl font-bold text-gray-900">
                      {summaryData.total_entries.toLocaleString()}
                    </p>
                  </div>
                  <div className="bg-white p-4 rounded-lg border border-gray-200">
                    <p className="text-sm text-gray-600">Critical Issues</p>
                    <p className="text-2xl font-bold text-red-600">
                      {summaryData.critical_issues.toLocaleString()}
                    </p>
                    <p className="text-xs text-gray-500">
                      {summaryData.critical_issues > 0 ? '🚨 High Priority' : '✅ Clean'}
                    </p>
                  </div>
                  <div className="bg-white p-4 rounded-lg border border-gray-200">
                    <p className="text-sm text-gray-600">Error Rate</p>
                    <p className="text-2xl font-bold text-orange-600">
                      {summaryData.error_rate.toFixed(1)}%
                    </p>
                    <p className="text-xs text-gray-500">
                      {summaryData.error_rate > 10 ? '⚠️ High' : '✅ Normal'}
                    </p>
                  </div>
                  <div className="bg-white p-4 rounded-lg border border-gray-200">
                    <p className="text-sm text-gray-600">Warnings</p>
                    <p className="text-2xl font-bold text-yellow-600">
                      {(summaryData.severity_distribution.WARNING || 0) + (summaryData.severity_distribution.WARN || 0)}
                    </p>
                  </div>
                </div>
              </div>
            )}

            {/* Charts */}
            <div className="grid grid-cols-2 gap-6">
              {/* Severity Distribution */}
              {chartData.length > 0 && (
                <div className="bg-white p-4 rounded-lg border border-gray-200">
                  <h4 className="text-lg font-semibold text-gray-900 mb-4">🔍 Error Distribution by Type</h4>
                  <ResponsiveContainer width="100%" height={300}>
                    <RechartsPieChart>
                      <Pie
                        data={chartData}
                        cx="50%"
                        cy="50%"
                        labelLine={false}
                        label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`}
                        outerRadius={80}
                        fill="#8884d8"
                        dataKey="value"
                      >
                        {chartData.map((entry, index) => (
                          <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip />
                    </RechartsPieChart>
                  </ResponsiveContainer>
                </div>
              )}

              {/* Hourly Activity */}
              {hourlyData.length > 0 && (
                <div className="bg-white p-4 rounded-lg border border-gray-200">
                  <h4 className="text-lg font-semibold text-gray-900 mb-4">🕐 Hourly Activity Pattern</h4>
                  <ResponsiveContainer width="100%" height={300}>
                    <LineChart data={hourlyData}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="hour" />
                      <YAxis />
                      <Tooltip />
                      <Line type="monotone" dataKey="count" stroke="#667eea" strokeWidth={3} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            {/* Summary Table */}
            {summaryTable && summaryTable.entries && summaryTable.entries.length > 0 && (
              <div className="bg-white p-4 rounded-lg border border-gray-200">
                <div className="flex justify-between items-center mb-4">
                  <h4 className="text-lg font-semibold text-gray-900">📋 Error Summary & Solutions</h4>
                  <div className="flex gap-2">
                    <button
                      onClick={() => handleExport('csv')}
                      className="flex items-center gap-2 px-3 py-1 text-sm text-blue-600 hover:text-blue-700"
                    >
                      <Download className="h-4 w-4" />
                      CSV
                    </button>
                    <button
                      onClick={() => handleExport('json')}
                      className="flex items-center gap-2 px-3 py-1 text-sm text-blue-600 hover:text-blue-700"
                    >
                      <Download className="h-4 w-4" />
                      JSON
                    </button>
                  </div>
                </div>
                
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-gray-200">
                        <th className="text-left py-2">Time</th>
                        <th className="text-left py-2">Error Type</th>
                        <th className="text-left py-2">Description</th>
                        <th className="text-left py-2">Severity</th>
                        <th className="text-left py-2">Location</th>
                        <th className="text-left py-2">Suggested Fix</th>
                      </tr>
                    </thead>
                    <tbody>
                      {summaryTable.entries.map((entry, index) => (
                        <tr key={index} className="border-b border-gray-100 hover:bg-gray-50">
                          <td className="py-2">{entry.timestamp.slice(0, 16)}</td>
                          <td className="py-2">{entry.error_type}</td>
                          <td className="py-2 max-w-xs truncate" title={entry.error_description}>
                            {entry.error_description.length > 80 
                              ? entry.error_description.slice(0, 80) + '...' 
                              : entry.error_description}
                          </td>
                          <td className="py-2">
                            <span className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${getSeverityColor(entry.severity)}`}>
                              {getSeverityIcon(entry.severity)} {entry.severity}
                            </span>
                          </td>
                          <td className="py-2">{entry.location}</td>
                          <td className="py-2 max-w-xs truncate" title={entry.suggested_solution}>
                            {entry.suggested_solution.length > 60 
                              ? entry.suggested_solution.slice(0, 60) + '...' 
                              : entry.suggested_solution}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                
                <div className="mt-4 text-sm text-gray-600">
                  📊 Error Analysis: {summaryTable.total_errors} total errors found, {summaryTable.critical_errors} critical issues requiring immediate attention
                </div>
              </div>
            )}

            {/* AI Insights */}
            {summaryData && (
              <div className="bg-white p-4 rounded-lg border border-gray-200">
                <h4 className="text-lg font-semibold text-gray-900 mb-4">💡 AI Insights</h4>
                <div className="space-y-2">
                  {summaryData.error_rate > 20 && (
                    <p className="text-red-600">🚨 <strong>High Error Rate in Your Data</strong>: Your error rate is above 20%, indicating significant issues in your systems that require immediate attention.</p>
                  )}
                  {summaryData.error_rate > 10 && summaryData.error_rate <= 20 && (
                    <p className="text-orange-600">⚠️ <strong>Moderate Error Rate in Your Data</strong>: Your error rate is elevated. Consider investigating the most frequent errors in your entries.</p>
                  )}
                  {summaryData.error_rate <= 10 && (
                    <p className="text-green-600">✅ <strong>Healthy Error Rate in Your Data</strong>: Your error rate is within normal ranges.</p>
                  )}
                  
                  {summaryData.critical_issues > 0 ? (
                    <p className="text-red-600">🔴 <strong>Critical Issues Found in Your Data</strong>: {summaryData.critical_issues} critical/fatal issues found in your data requiring immediate attention.</p>
                  ) : (
                    <p className="text-green-600">✅ <strong>No Critical Issues Found in Your Data</strong>: No critical or fatal errors detected in your analyzed period.</p>
                  )}
                  
                  {summaryData.total_entries > 10000 && (
                    <p className="text-blue-600">📊 <strong>High Volume in Your Data</strong>: Large number of log entries detected in your systems. Consider implementing log rotation or filtering.</p>
                  )}
                  {summaryData.total_entries < 100 && (
                    <p className="text-blue-600">📊 <strong>Low Volume in Your Data</strong>: Relatively few log entries in your systems. Your systems may be quiet or logs might be filtered.</p>
                  )}
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="p-6">
            <div className="bg-white p-4 rounded-lg border border-gray-200">
              <div className="flex justify-between items-center mb-4">
                <h4 className="text-lg font-semibold text-gray-900">📋 Data Table</h4>
                <div className="flex gap-2">
                  <button
                    onClick={() => handleExport('csv')}
                    className="flex items-center gap-2 px-3 py-1 text-sm text-blue-600 hover:text-blue-700"
                  >
                    <Download className="h-4 w-4" />
                    CSV
                  </button>
                  <button
                    onClick={() => handleExport('json')}
                    className="flex items-center gap-2 px-3 py-1 text-sm text-blue-600 hover:text-blue-700"
                  >
                    <Download className="h-4 w-4" />
                    JSON
                  </button>
                </div>
              </div>
              
              {detailedData && detailedData.entries && detailedData.entries.length > 0 ? (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-gray-200">
                        <th className="text-left py-2">Timestamp</th>
                        <th className="text-left py-2">Severity</th>
                        <th className="text-left py-2">Message</th>
                        <th className="text-left py-2">Source</th>
                        <th className="text-left py-2">Line</th>
                        <th className="text-left py-2">Type</th>
                      </tr>
                    </thead>
                    <tbody>
                      {detailedData.entries.map((entry, index) => (
                        <tr key={index} className="border-b border-gray-100 hover:bg-gray-50">
                          <td className="py-2">{entry.timestamp}</td>
                          <td className="py-2">
                            <span className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${getSeverityColor(entry.severity)}`}>
                              {getSeverityIcon(entry.severity)} {entry.severity}
                            </span>
                          </td>
                          <td className="py-2 max-w-md truncate" title={entry.message}>
                            {entry.message}
                          </td>
                          <td className="py-2">{entry.source}</td>
                          <td className="py-2">{entry.line_number}</td>
                          <td className="py-2">{entry.error_type}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="text-center py-8 text-gray-500">
                  No log entries found matching the current filters.
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
} 