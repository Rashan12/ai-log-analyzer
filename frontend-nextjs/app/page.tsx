'use client';

import { useState, useEffect } from 'react';
import { useAppStore } from '@/lib/store';
import AuthForm from '@/components/auth/AuthForm';
import Sidebar from '@/components/dashboard/Sidebar';
import UploadAndChat from '@/components/dashboard/UploadAndChat';
import Analysis from '@/components/dashboard/Analysis';
import History from '@/components/dashboard/History';
import Statistics from '@/components/dashboard/Statistics';

export default function Home() {
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login');
  const [activeTab, setActiveTab] = useState('upload');
  const { auth, checkBackendConnection } = useAppStore();

  useEffect(() => {
    // Check backend connection on mount
    checkBackendConnection();
  }, []);

  // If not authenticated, show auth form
  if (!auth.authenticated) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 flex items-center justify-center p-4">
        <AuthForm mode={authMode} onModeChange={setAuthMode} />
      </div>
    );
  }

  // If authenticated, show dashboard
  return (
    <div className="min-h-screen flex bg-gray-50">
      <Sidebar activeTab={activeTab} onTabChange={setActiveTab} />
      
      <div className="flex-1 flex flex-col min-h-0">
        {activeTab === 'upload' && <UploadAndChat />}
        {activeTab === 'analysis' && <Analysis />}
        {activeTab === 'history' && <History />}
        {activeTab === 'stats' && <Statistics />}
      </div>
    </div>
  );
}