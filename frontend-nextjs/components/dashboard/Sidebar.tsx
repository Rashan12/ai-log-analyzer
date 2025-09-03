'use client';

import { useState, useEffect } from 'react';
import { 
  Search, 
  Upload, 
  BarChart3, 
  History, 
  TrendingUp, 
  LogOut, 
  RefreshCw,
  Calendar,
  Brain,
  Settings,
  Wifi,
  WifiOff
} from 'lucide-react';
import { useAppStore } from '@/lib/store';
import { apiService } from '@/lib/api';
import { formatDate } from '@/lib/utils';
import toast from 'react-hot-toast';

interface SidebarProps {
  activeTab: string;
  onTabChange: (tab: string) => void;
}

export default function Sidebar({ activeTab, onTabChange }: SidebarProps) {
  const {
    auth,
    availableDates,
    currentDate,
    backendConnected,
    checkBackendConnection,
    getAvailableDates,
    logout,
  } = useAppStore();

  const [isRefreshing, setIsRefreshing] = useState(false);

  useEffect(() => {
    checkBackendConnection();
    if (auth.authenticated) {
      getAvailableDates();
    }
  }, [auth.authenticated]);

  const handleRefresh = async () => {
    setIsRefreshing(true);
    try {
      await Promise.all([
        checkBackendConnection(),
        getAvailableDates(),
      ]);
      toast.success('Data refreshed successfully!');
    } catch (error) {
      toast.error('Failed to refresh data');
    } finally {
      setIsRefreshing(false);
    }
  };

  const handleLogout = () => {
    logout();
    toast.success('Logged out successfully');
  };

  const tabs = [
    { id: 'upload', label: '📁 My Upload & Chat', icon: Upload },
    { id: 'analysis', label: '📊 My Analysis', icon: BarChart3 },
    { id: 'history', label: '📖 My History', icon: History },
    { id: 'stats', label: '📈 My Statistics', icon: TrendingUp },
  ];

  const quickQuestions = availableDates.length > 0 ? [
    "What issues occurred in my logs?",
    "Show me critical problems in my data",
    "Summarize my log patterns",
    "What should I fix first in my systems?",
    "Are there connection problems in my logs?",
    "Show me timeline of my events"
  ] : [
    "How to troubleshoot network issues?",
    "What are common log file formats?",
    "How to analyze server logs?",
    "Best practices for logging?",
    "Common error patterns in logs",
    "How to monitor system health?"
  ];

  return (
    <div className="w-80 bg-white border-r border-gray-200 h-screen overflow-y-auto">
      {/* Header */}
      <div className="p-6 border-b border-gray-200">
        <h1 className="text-xl font-bold text-gray-900 mb-2">🔍 AI Log Analyzer</h1>
        <p className="text-sm text-gray-600">Your Personal AI Workspace</p>
      </div>

      {/* User Info */}
      {auth.authenticated && auth.user_info && (
        <div className="p-4 border-b border-gray-200">
          <div className="bg-green-50 p-3 rounded-lg">
            <p className="text-sm font-medium text-green-800">
              Welcome, <strong>{auth.user_info.full_name}</strong>!
            </p>
            <p className="text-xs text-green-600 mt-1">
              {auth.tenant_info?.organization || 'Unknown Organization'}
            </p>
            <p className="text-xs text-green-600">
              Role: {auth.user_info.role} | Secure Workspace
            </p>
          </div>
          <button
            onClick={handleLogout}
            className="w-full mt-3 flex items-center justify-center gap-2 px-3 py-2 text-sm text-red-600 hover:bg-red-50 rounded-lg transition-colors"
          >
            <LogOut className="h-4 w-4" />
            Logout
          </button>
        </div>
      )}

      {/* Backend Status */}
      <div className="p-4 border-b border-gray-200">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            {backendConnected ? (
              <>
                <Wifi className="h-4 w-4 text-green-500" />
                <span className="text-sm text-green-600">Backend Connected</span>
              </>
            ) : (
              <>
                <WifiOff className="h-4 w-4 text-red-500" />
                <span className="text-sm text-red-600">Backend Offline</span>
              </>
            )}
          </div>
          <button
            onClick={handleRefresh}
            disabled={isRefreshing}
            className="p-1 text-gray-400 hover:text-gray-600 disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${isRefreshing ? 'animate-spin' : ''}`} />
          </button>
        </div>
        {!backendConnected && (
          <p className="text-xs text-gray-500 mt-1">
            Please make sure to run: python backend/main.py
          </p>
        )}
      </div>

      {/* Navigation Tabs */}
      <div className="p-4">
        <h3 className="text-sm font-medium text-gray-700 mb-3">Navigation</h3>
        <nav className="space-y-1">
          {tabs.map((tab) => {
            const Icon = tab.icon;
            return (
              <button
                key={tab.id}
                onClick={() => onTabChange(tab.id)}
                className={`w-full flex items-center gap-3 px-3 py-2 text-sm rounded-lg transition-colors ${
                  activeTab === tab.id
                    ? 'bg-primary-50 text-primary-700 border border-primary-200'
                    : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                }`}
              >
                <Icon className="h-4 w-4" />
                {tab.label}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Available Dates */}
      <div className="p-4 border-t border-gray-200">
        <h3 className="text-sm font-medium text-gray-700 mb-3">📅 Your Available Data Dates</h3>
        {availableDates.length > 0 ? (
          <div className="space-y-2">
            <p className="text-xs text-green-600">
              Found {availableDates.length} date(s) in your workspace!
            </p>
            {availableDates.slice(0, 5).map((date) => (
              <button
                key={date}
                onClick={() => useAppStore.getState().setCurrentDate(date)}
                className={`w-full text-left px-3 py-2 text-xs rounded-lg transition-colors ${
                  currentDate === date
                    ? 'bg-blue-50 text-blue-700 border border-blue-200'
                    : 'text-gray-600 hover:bg-gray-50'
                }`}
              >
                📊 {formatDate(date)}
              </button>
            ))}
            {availableDates.length > 5 && (
              <p className="text-xs text-gray-500">
                +{availableDates.length - 5} more dates...
              </p>
            )}
          </div>
        ) : (
          <div className="text-center py-4">
            <Calendar className="h-8 w-8 text-gray-400 mx-auto mb-2" />
            <p className="text-xs text-gray-500">No log entries found yet</p>
            <button
              onClick={getAvailableDates}
              className="mt-2 text-xs text-primary-600 hover:text-primary-700"
            >
              Check My Files
            </button>
          </div>
        )}
      </div>

      {/* RAG Stats */}
      <div className="p-4 border-t border-gray-200">
        <h3 className="text-sm font-medium text-gray-700 mb-3">🧠 Personal Knowledge Base</h3>
        <div className="bg-blue-50 p-3 rounded-lg">
          <div className="flex items-center gap-2 mb-2">
            <Brain className="h-4 w-4 text-blue-600" />
            <span className="text-sm font-medium text-blue-800">AI Learning Active</span>
          </div>
          <p className="text-xs text-blue-600">
            Your private AI assistant learns from your data only
          </p>
        </div>
      </div>

      {/* Session Info */}
      <div className="p-4 border-t border-gray-200">
        <h3 className="text-sm font-medium text-gray-700 mb-3">ℹ️ Session Info</h3>
        <div className="space-y-2 text-xs text-gray-600">
          <p>User ID: {auth.user_id || 'Not logged in'}</p>
          <p>Current Date: {formatDate(currentDate)}</p>
          <p>Files: {availableDates.length}</p>
        </div>
      </div>

      {/* Quick Actions */}
      <div className="p-4 border-t border-gray-200">
        <h3 className="text-sm font-medium text-gray-700 mb-3">⚡ Quick Actions</h3>
        <div className="space-y-2">
          {quickQuestions.slice(0, 4).map((question, index) => (
            <button
              key={index}
              onClick={() => {
                // Add to chat history and switch to upload tab
                useAppStore.getState().addChatMessage({
                  role: 'user',
                  content: question,
                  timestamp: new Date().toISOString(),
                });
                onTabChange('upload');
              }}
              className="w-full text-left px-3 py-2 text-xs text-gray-600 hover:bg-gray-50 rounded-lg transition-colors"
            >
              💬 {question}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
} 