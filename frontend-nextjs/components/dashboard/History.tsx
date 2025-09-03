'use client';

import { useState } from 'react';
import { History, Download, Trash2, FileText, FileJson } from 'lucide-react';
import { useAppStore } from '@/lib/store';
import { cleanText, formatAIResponse, downloadFile } from '@/lib/utils';
import toast from 'react-hot-toast';

export default function History() {
  const { auth, chatHistory, clearChatHistory } = useAppStore();
  const [expandedMessages, setExpandedMessages] = useState<Set<number>>(new Set());

  const toggleMessage = (index: number) => {
    const newExpanded = new Set(expandedMessages);
    if (newExpanded.has(index)) {
      newExpanded.delete(index);
    } else {
      newExpanded.add(index);
    }
    setExpandedMessages(newExpanded);
  };

  const handleExportText = () => {
    if (chatHistory.length === 0) return;

    let historyText = '';
    for (const msg of chatHistory) {
      const role = msg.role === 'user' ? 'You' : 'AI Assistant';
      const cleanMsg = msg.role === 'assistant' ? formatAIResponse(msg.content) : msg.content;
      historyText += `${role}: ${cleanMsg}\n\n`;
    }

    downloadFile(
      historyText,
      `chat_history_${new Date().toISOString().slice(0, 19).replace(/:/g, '-')}.txt`,
      'text/plain'
    );
    toast.success('Chat history exported as text');
  };

  const handleExportJSON = () => {
    if (chatHistory.length === 0) return;

    const cleanHistory = chatHistory.map(msg => ({
      role: msg.role,
      content: msg.role === 'assistant' ? cleanText(msg.content) : msg.content,
      timestamp: msg.timestamp || new Date().toISOString(),
      user_id: msg.user_id || auth.user_id,
      ...(msg.role === 'assistant' && { confidence: msg.confidence || 0.8 }),
    }));

    const historyJson = JSON.stringify(cleanHistory, null, 2);
    downloadFile(
      historyJson,
      `chat_history_${new Date().toISOString().slice(0, 19).replace(/:/g, '-')}.json`,
      'application/json'
    );
    toast.success('Chat history exported as JSON');
  };

  const handleClearHistory = () => {
    if (confirm('Are you sure you want to clear all chat history? This action cannot be undone.')) {
      clearChatHistory();
      toast.success('Chat history cleared');
    }
  };

  const totalMessages = chatHistory.length;
  const userMessages = chatHistory.filter(msg => msg.role === 'user').length;
  const aiMessages = chatHistory.filter(msg => msg.role === 'assistant').length;

  return (
    <div className="h-full flex flex-col">
      {/* Header */}
      <div className="p-6 border-b border-gray-200">
        <h2 className="text-2xl font-bold text-gray-900 mb-2">📖 My Chat History</h2>
        <p className="text-gray-600">
          All your conversations ({auth.user_info?.username}'s workspace)
        </p>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-6">
        {chatHistory.length > 0 ? (
          <div className="space-y-6">
            {/* Statistics */}
            <div className="bg-white p-4 rounded-lg border border-gray-200">
              <h3 className="text-lg font-semibold text-gray-900 mb-4">📊 Conversation Statistics</h3>
              <div className="grid grid-cols-3 gap-4">
                <div className="text-center">
                  <p className="text-2xl font-bold text-primary-600">{totalMessages}</p>
                  <p className="text-sm text-gray-600">Total Messages</p>
                </div>
                <div className="text-center">
                  <p className="text-2xl font-bold text-blue-600">{userMessages}</p>
                  <p className="text-sm text-gray-600">Your Messages</p>
                </div>
                <div className="text-center">
                  <p className="text-2xl font-bold text-purple-600">{aiMessages}</p>
                  <p className="text-sm text-gray-600">AI Responses</p>
                </div>
              </div>
            </div>

            {/* Export Options */}
            <div className="bg-white p-4 rounded-lg border border-gray-200">
              <h3 className="text-lg font-semibold text-gray-900 mb-4">📥 Export History</h3>
              <div className="flex gap-4">
                <button
                  onClick={handleExportText}
                  className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
                >
                  <FileText className="h-4 w-4" />
                  Export as Text
                </button>
                <button
                  onClick={handleExportJSON}
                  className="flex items-center gap-2 px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors"
                >
                  <FileJson className="h-4 w-4" />
                  Export as JSON
                </button>
                <button
                  onClick={handleClearHistory}
                  className="flex items-center gap-2 px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors"
                >
                  <Trash2 className="h-4 w-4" />
                  Clear All History
                </button>
              </div>
            </div>

            {/* Conversation History */}
            <div className="bg-white p-4 rounded-lg border border-gray-200">
              <h3 className="text-lg font-semibold text-gray-900 mb-4">💬 Complete Conversation</h3>
              <div className="space-y-4">
                {chatHistory.map((message, index) => (
                  <div key={index} className="border border-gray-200 rounded-lg overflow-hidden">
                    <button
                      onClick={() => toggleMessage(index)}
                      className="w-full p-4 text-left bg-gray-50 hover:bg-gray-100 transition-colors"
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-3">
                          <span className="text-lg">
                            {message.role === 'user' ? '👤 You' : '🤖 AI'}
                          </span>
                          <span className="text-sm text-gray-500">
                            Message {index + 1}
                          </span>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="text-sm text-gray-500">
                            {new Date(message.timestamp || Date.now()).toLocaleString()}
                          </span>
                          <span className="text-gray-400">
                            {expandedMessages.has(index) ? '▼' : '▶'}
                          </span>
                        </div>
                      </div>
                    </button>
                    
                    {expandedMessages.has(index) && (
                      <div className="p-4 bg-white">
                        {message.role === 'user' ? (
                          <div>
                            <p className="font-medium text-gray-900 mb-2">Your Question:</p>
                            <div className="bg-blue-50 p-3 rounded-lg">
                              <p className="text-gray-800 whitespace-pre-wrap">{message.content}</p>
                            </div>
                          </div>
                        ) : (
                          <div>
                            <p className="font-medium text-gray-900 mb-2">AI Response:</p>
                            <div className="bg-purple-50 p-3 rounded-lg">
                              <p className="text-gray-800 whitespace-pre-wrap">
                                {cleanText(message.content)}
                              </p>
                              {message.confidence && (
                                <p className="text-sm text-gray-600 mt-2">
                                  Confidence: {Math.round(message.confidence * 100)}%
                                </p>
                              )}
                            </div>
                          </div>
                        )}
                        <p className="text-xs text-gray-500 mt-2">
                          🔒 Private conversation in your workspace
                        </p>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <div className="text-center py-12">
            <History className="h-16 w-16 text-gray-400 mx-auto mb-4" />
            <h3 className="text-lg font-medium text-gray-900 mb-2">No Chat History Yet</h3>
            <p className="text-gray-600 mb-4">
              Start a conversation in the "My Upload & Chat" tab to see your history here!
            </p>
            
            <div className="bg-blue-50 p-4 rounded-lg max-w-md mx-auto">
              <h4 className="font-medium text-blue-900 mb-2">💡 Tips for Better Conversations:</h4>
              <ul className="text-sm text-blue-800 space-y-1 text-left">
                <li>• Upload your log files first for specific analysis</li>
                <li>• Ask specific questions about your data</li>
                <li>• Use natural language - the AI understands context</li>
                <li>• Try questions like "What errors occurred?" or "Show me patterns"</li>
              </ul>
            </div>
          </div>
        )}
      </div>
    </div>
  );
} 