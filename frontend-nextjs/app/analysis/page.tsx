// Add this import at the top
import AdvancedAnalyticsDashboard from '@/components/analytics/AdvancedAnalyticsDashboard';

// Replace the existing analytics tab content (around line 160-280) with:
{activeSubTab === 'analytics' ? (
  <div className="p-6 space-y-6">
    {/* Enhanced Analytics Dashboard */}
    <AdvancedAnalyticsDashboard 
      currentDate={currentDate} 
      userId={auth.user_info?.user_id || ''} 
    />
     // to test the code review agent end to end
    {/* Keep existing Key Metrics section */}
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

    {/* Keep existing Charts section but move it after Advanced Analytics */}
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

    {/* Keep existing Summary Table and AI Insights sections */}
    {/* ... rest of existing content ... */}
  </div>
) : (
  // Keep existing Data Table tab content unchanged
  // ... existing data table content ...
)}
