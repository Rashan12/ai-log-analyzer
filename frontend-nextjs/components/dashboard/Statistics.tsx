'use client';

import { useState, useEffect } from 'react';
import { TrendingUp, Calendar, FileText, Activity } from 'lucide-react';
import { useAppStore } from '@/lib/store';
import { apiService } from '@/lib/api';
import { formatDate } from '@/lib/utils';
import { UserStats } from '@/types';
import toast from 'react-hot-toast';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, LineChart, Line } from 'recharts';

export default function Statistics() {
  const { auth, availableDates, currentDate } = useAppStore();
  const [userStats, setUserStats] = useState<UserStats | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    loadUserStats();
  }, []);

  const loadUserStats = async () => {
    setIsLoading(true);
    try {
      const stats = await apiService.getUserStats();
      setUserStats(stats);
    } catch (error) {
      console.error('Failed to load user stats:', error);
      // Don't show error toast as stats are optional
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="h-full flex flex-col">
      {/* Header */}
      <div className="p-6 border-b border-gray-200">
        <h2 className="text-2xl font-bold text-gray-900 mb-2">📈 My Statistics</h2>
        <p className="text-gray-600">
          Overview of your log analysis activity ({auth.user_info?.username}'s workspace)
        </p>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-6">
        {availableDates.length > 0 ? (
          <div className="space-y-6">
            {/* Basic Stats */}
            <div className="bg-white p-4 rounded-lg border border-gray-200">
              <h3 className="text-lg font-semibold text-gray-900 mb-4">📊 Basic Statistics</h3>
              <div className="grid grid-cols-3 gap-4">
                <div className="text-center">
                  <Calendar className="h-8 w-8 text-blue-600 mx-auto mb-2" />
                  <p className="text-2xl font-bold text-gray-900">{availableDates.length}</p>
                  <p className="text-sm text-gray-600">Days with Logs</p>
                </div>
                <div className="text-center">
                  <FileText className="h-8 w-8 text-green-600 mx-auto mb-2" />
                  <p className="text-2xl font-bold text-gray-900">{formatDate(availableDates[0])}</p>
                  <p className="text-sm text-gray-600">Latest Log</p>
                </div>
                <div className="text-center">
                  <TrendingUp className="h-8 w-8 text-purple-600 mx-auto mb-2" />
                  <p className="text-2xl font-bold text-gray-900">{availableDates.length}</p>
                  <p className="text-sm text-gray-600">Total Files</p>
                </div>
              </div>
            </div>

            {/* Activity Timeline */}
            {availableDates.length >= 2 && (
              <div className="bg-white p-4 rounded-lg border border-gray-200">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">📊 Activity Timeline</h3>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={availableDates.map(date => ({ date: formatDate(date), logs: 1 }))}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="date" />
                      <YAxis />
                      <Tooltip />
                      <Bar dataKey="logs" fill="#667eea" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <p className="text-sm text-gray-600 mt-2 text-center">
                  Your log activity timeline
                </p>
              </div>
            )}

            {/* Detailed Statistics */}
            {userStats && userStats.success && (
              <div className="bg-white p-4 rounded-lg border border-gray-200">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">📊 Detailed Statistics</h3>
                <div className="grid grid-cols-4 gap-4 mb-6">
                  <div className="text-center">
                    <FileText className="h-8 w-8 text-blue-600 mx-auto mb-2" />
                    <p className="text-2xl font-bold text-gray-900">
                      {userStats.total_entries.toLocaleString()}
                    </p>
                    <p className="text-sm text-gray-600">Total Entries</p>
                  </div>
                  <div className="text-center">
                    <Activity className="h-8 w-8 text-red-600 mx-auto mb-2" />
                    <p className="text-2xl font-bold text-gray-900">
                      {userStats.error_entries.toLocaleString()}
                    </p>
                    <p className="text-sm text-gray-600">Error Entries</p>
                  </div>
                  <div className="text-center">
                    <FileText className="h-8 w-8 text-green-600 mx-auto mb-2" />
                    <p className="text-2xl font-bold text-gray-900">
                      {userStats.files.toLocaleString()}
                    </p>
                    <p className="text-sm text-gray-600">Files</p>
                  </div>
                  <div className="text-center">
                    <TrendingUp className="h-8 w-8 text-purple-600 mx-auto mb-2" />
                    <p className="text-2xl font-bold text-gray-900">
                      {userStats.analysis.toLocaleString()}
                    </p>
                    <p className="text-sm text-gray-600">Analysis</p>
                  </div>
                </div>

                {/* Daily Activity Chart */}
                {userStats.daily_activity && userStats.daily_activity.length > 0 && (
                  <div>
                    <h4 className="text-md font-semibold text-gray-900 mb-4">📈 Daily Activity Pattern</h4>
                    <div className="h-64">
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={userStats.daily_activity}>
                          <CartesianGrid strokeDasharray="3 3" />
                          <XAxis dataKey="date" />
                          <YAxis />
                          <Tooltip />
                          <Legend />
                          <Line type="monotone" dataKey="entries" stroke="#667eea" strokeWidth={2} />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Info Message */}
            <div className="bg-blue-50 p-4 rounded-lg">
              <p className="text-sm text-blue-800">
                📊 Statistics based on your logs in your secure workspace!
              </p>
            </div>
          </div>
        ) : (
          <div className="text-center py-12">
            <TrendingUp className="h-16 w-16 text-gray-400 mx-auto mb-4" />
            <h3 className="text-lg font-medium text-gray-900 mb-2">No Statistics Available</h3>
            <p className="text-gray-600 mb-4">
              Upload log files first to see your statistics!
            </p>
            <p className="text-sm text-gray-500">
              Go to the "My Upload & Chat" tab to upload your first log file
            </p>
          </div>
        )}

        {/* Loading State */}
        {isLoading && (
          <div className="text-center py-8">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600 mx-auto"></div>
            <p className="text-sm text-gray-600 mt-2">Loading statistics...</p>
          </div>
        )}
      </div>
    </div>
  );
} 