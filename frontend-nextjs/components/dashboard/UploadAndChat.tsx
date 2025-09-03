'use client';

import { useState, useRef, useEffect } from 'react';
import { Upload, Send, FileText, Eye, EyeOff, RefreshCw } from 'lucide-react';
import { useAppStore } from '@/lib/store';
import { apiService } from '@/lib/api';
import { formatFileSize, cleanText, formatAIResponse, generateSessionId } from '@/lib/utils';
import { ChatMessage } from '@/types';
import toast from 'react-hot-toast';

// Component for rendering formatted AI responses
function FormattedAIResponse({ content }: { content: string }) {
  const formattedContent = formatAIResponse(content);
  
  return (
    <div className="whitespace-pre-wrap leading-relaxed">
      {formattedContent.split('\n').map((line, index) => {
        // Handle headers with underlines
        if (line.includes('─') && index > 0) {
          const prevLine = formattedContent.split('\n')[index - 1];
          return (
            <div key={index} className="my-3">
              <div className="font-semibold text-gray-800 text-base mb-1">{prevLine}</div>
              <div className="text-gray-400 text-xs">{line}</div>
            </div>
          );
        }
        
        // Skip underline lines (they're handled above)
        if (line.includes('─')) {
          return null;
        }
        
        // Handle code blocks
        if (line.includes('┌─ Code Block ─┐') || line.includes('└──────────────┘')) {
          return null;
        }
        
        // Handle bullet points
        if (line.startsWith('• ')) {
          return (
            <div key={index} className="ml-4 my-1 flex items-start">
              <span className="text-blue-600 mr-2 mt-0.5">•</span>
              <span className="flex-1">{line.substring(2)}</span>
            </div>
          );
        }
        
        // Handle numbered lists
        if (/^\d+\.\s/.test(line)) {
          return (
            <div key={index} className="ml-4 my-1 flex items-start">
              <span className="text-blue-600 mr-2 mt-0.5 font-medium">{line.match(/^\d+\./)?.[0]}</span>
              <span className="flex-1">{line.replace(/^\d+\.\s/, '')}</span>
            </div>
          );
        }
        
        // Handle bold text
        if (line.includes('**')) {
          const parts = line.split(/(\*\*.*?\*\*)/g);
          return (
            <div key={index} className="my-1">
              {parts.map((part, partIndex) => {
                if (part.startsWith('**') && part.endsWith('**')) {
                  return (
                    <strong key={partIndex} className="font-semibold text-gray-800">
                      {part.slice(2, -2)}
                    </strong>
                  );
                }
                return <span key={partIndex}>{part}</span>;
              })}
            </div>
          );
        }
        
        // Handle italic text
        if (line.includes('*') && !line.includes('**')) {
          const parts = line.split(/(\*.*?\*)/g);
          return (
            <div key={index} className="my-1">
              {parts.map((part, partIndex) => {
                if (part.startsWith('*') && part.endsWith('*')) {
                  return (
                    <em key={partIndex} className="italic text-gray-700">
                      {part.slice(1, -1)}
                    </em>
                  );
                }
                return <span key={partIndex}>{part}</span>;
              })}
            </div>
          );
        }
        
        // Handle inline code
        if (line.includes('`')) {
          const parts = line.split(/`([^`]+)`/g);
          return (
            <div key={index} className="my-1">
              {parts.map((part, partIndex) => {
                if (partIndex % 2 === 1) {
                  return (
                    <code key={partIndex} className="bg-gray-100 px-1 py-0.5 rounded text-xs font-mono text-gray-800">
                      {part}
                    </code>
                  );
                }
                return <span key={partIndex}>{part}</span>;
              })}
            </div>
          );
        }
        
        // Handle empty lines
        if (line.trim() === '') {
          return <div key={index} className="my-2"></div>;
        }
        
        // Regular paragraphs
        return (
          <div key={index} className="my-1 text-gray-700">
            {line}
          </div>
        );
      })}
    </div>
  );
}

export default function UploadAndChat() {
  const {
    auth,
    availableDates,
    currentDate,
    chatHistory,
    currentResponse,
    streamingActive,
    processingLock,
    lastUploadStats,
    addChatMessage,
    setCurrentResponse,
    setStreamingActive,
    setProcessingLock,
    setLastUploadStats,
    getAvailableDates,
  } = useAppStore();

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [filePreview, setFilePreview] = useState<string>('');
  const [showPreview, setShowPreview] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [message, setMessage] = useState('');
  const [sessionId] = useState(generateSessionId());
  const fileInputRef = useRef<HTMLInputElement>(null);
  const chatContainerRef = useRef<HTMLDivElement>(null);
  const hasCompletedRef = useRef<boolean>(false);

  // Auto-scroll to bottom of chat
  useEffect(() => {
    if (chatContainerRef.current) {
      chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
    }
  }, [chatHistory, currentResponse]);

  const handleFileSelect = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) {
      setSelectedFile(file);
      setFilePreview('');
      setShowPreview(false);
    }
  };

  const handleFilePreview = async () => {
    if (!selectedFile) return;

    try {
      const text = await selectedFile.text();
      setFilePreview(text.slice(0, 1000) + (text.length > 1000 ? '...' : ''));
      setShowPreview(!showPreview);
    } catch (error) {
      toast.error('Cannot preview this file type');
    }
  };

  const handleUpload = async () => {
    if (!selectedFile) return;

    setIsUploading(true);
    try {
      const result = await apiService.uploadLogFile(selectedFile);
      
      setLastUploadStats({
        entries_processed: Number(result?.entries_processed ?? 0),
        user_file_count: Number(result?.user_file_count ?? 0),
        errors_found: Number(result?.errors_found ?? 0),
        actual_processed_date: result?.actual_processed_date || new Date().toISOString().slice(0, 10),
        file_size_kb: selectedFile.size / 1024,
      });

      toast.success('File processed successfully!');
      
      // Refresh available dates
      await getAvailableDates();
      
      // Reset file selection
      setSelectedFile(null);
      setFilePreview('');
      setShowPreview(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    } catch (error) {
      toast.error('Upload failed. Please try again.');
    } finally {
      setIsUploading(false);
    }
  };

  const handleSendMessage = async () => {
    if (!message.trim() || streamingActive || processingLock) return;

    const userMessage: ChatMessage = {
      role: 'user',
      content: message.trim(),
      timestamp: new Date().toISOString(),
    };

    addChatMessage(userMessage);
    setMessage('');
    setProcessingLock(true);
    setStreamingActive(true);
    hasCompletedRef.current = false;

    // CRITICAL FIX: Keep track of the accumulated response
    let accumulatedResponse = '';

    try {
      const dateFilter = availableDates.length > 0 ? currentDate : new Date().toISOString().split('T')[0];
      
      await apiService.streamChatResponse(
        userMessage.content,
        sessionId,
        dateFilter,
        (event) => {
          console.log('Stream event received:', event);
          
          if ('stream_id' in event) {
            // Stream started - metadata event
            console.log('Stream started with ID:', event.stream_id);
          } else if (event.type === 'progress') {
            setCurrentResponse(`🔄 Your AI is analyzing: ${event.message}`);
          } else if (event.type === 'content') {
            if (hasCompletedRef.current) return; // ignore late chunks after completion
            // CRITICAL FIX: Use full_text from backend, not partial text
            const fullText = event.full_text || '';
            accumulatedResponse = fullText; // Keep updating accumulated response
            setCurrentResponse(formatAIResponse(fullText));
          } else if (event.type === 'complete') {
            if (hasCompletedRef.current) return; // guard against duplicate completes
            hasCompletedRef.current = true;
            console.log('Stream complete event received');
            
            // CRITICAL FIX: Use the accumulated response as final text
            const finalText = event.final_text || accumulatedResponse || currentResponse;
            const cleanFinalText = formatAIResponse(finalText);
            
            console.log('Final text length:', finalText.length);
            console.log('Clean final text length:', cleanFinalText.length);
            
            // CRITICAL FIX: Only add to history if we have actual content
            if (cleanFinalText && cleanFinalText.trim().length > 10) {
              // Check for duplicates
              const isDuplicate = chatHistory.some(msg => 
                msg.role === 'assistant' && msg.content === cleanFinalText
              );
              
              if (!isDuplicate) {
                console.log('Adding message to chat history');
                addChatMessage({
                  role: 'assistant',
                  content: cleanFinalText,
                  timestamp: new Date().toISOString(),
                  confidence: 0.8, // Default confidence since it's not in the complete event
                });
              } else {
                console.log('Duplicate message detected, not adding to history');
              }
            } else {
              console.log('No valid final text to add to history');
              // Show error if no content received
              toast.error('No response received from AI. Please try again.');
            }
            
            // CRITICAL FIX: Clear state properly after adding to history
            setTimeout(() => {
              setCurrentResponse('');
              setStreamingActive(false);
              setProcessingLock(false);
            }, 100); // Small delay to ensure message is added
            
          } else if (event.type === 'error') {
            console.error('Stream error:', event.message);
            toast.error(`AI Error: ${event.message}`);
            setCurrentResponse('');
            setStreamingActive(false);
            setProcessingLock(false);
          }
        }
      );
    } catch (error) {
      console.error('Stream chat error:', error);
      toast.error('Failed to get AI response');
      setCurrentResponse('');
      setStreamingActive(false);
      setProcessingLock(false);
    }
  };

  const handleKeyPress = (event: React.KeyboardEvent) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      handleSendMessage();
    }
  };

  return (
    <div className="h-full flex flex-col bg-gray-50">
      {/* Header */}
      <div className="p-6 border-b border-gray-200 bg-white/70 backdrop-blur supports-[backdrop-filter]:bg-white/60">
        <h2 className="text-2xl font-bold text-gray-900 mb-1">📁 My Upload & Chat</h2>
        <p className="text-gray-600 text-sm">
          Upload your log files and chat with your personal AI assistant
        </p>
      </div>

      {/* Main Content */}
      <div className="flex-1 flex gap-6 p-6">
        {/* Upload Section */}
        <div className="w-1/2 p-0">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">📁 Upload Log File</h3>
          
          {auth.user_info && (
            <div className="bg-blue-50/80 p-3 rounded-lg mb-4 border border-blue-100">
              <p className="text-sm text-blue-800">
                Uploading to: {auth.user_info.username} workspace
              </p>
            </div>
          )}

          {/* Enhanced File Upload Section */}
          <div className="space-y-4">
            <div className="border-2 border-dashed border-gray-300 rounded-xl p-8 text-center hover:border-gray-400 transition-colors bg-white shadow-sm">
              <Upload className="h-16 w-16 text-gray-400 mx-auto mb-4" />
              <h3 className="text-lg font-medium text-gray-900 mb-2">Upload Your Log File</h3>
              <p className="text-sm text-gray-600 mb-4">
                Drag and drop your log files here, or click to browse
              </p>
              <input
                ref={fileInputRef}
                type="file"
                accept=".log,.txt,.out,.err,.json,.csv,.xml,.docx,.pdf,.xlsx,.xls"
                onChange={handleFileSelect}
                className="hidden"
              />
              <button
                onClick={() => fileInputRef.current?.click()}
                className="bg-primary-600 text-white px-6 py-3 rounded-lg hover:bg-primary-700 transition-colors font-medium shadow"
              >
                Select Log File
              </button>
              <div className="mt-4 text-xs text-gray-500">
                Supported formats: .log, .txt, .json, .csv, .xml, .docx, .pdf, .xlsx
                <br />
                Maximum size: 450MB
              </div>
            </div>

            {/* Enhanced File Info */}
            {selectedFile && (
              <div className="bg-white p-6 rounded-xl border border-blue-100 shadow-sm">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <h4 className="font-medium text-gray-900 mb-3 flex items-center gap-2">
                      <FileText className="h-5 w-5 text-blue-600" />
                      Selected File Details
                    </h4>
                    <div className="grid grid-cols-2 gap-4 text-sm">
                      <div>
                        <span className="font-medium text-gray-700">Name:</span>
                        <p className="text-gray-600 break-all">{selectedFile.name}</p>
                      </div>
                      <div>
                        <span className="font-medium text-gray-700">Size:</span>
                        <p className="text-gray-600">{formatFileSize(selectedFile.size)}</p>
                      </div>
                      <div>
                        <span className="font-medium text-gray-700">Type:</span>
                        <p className="text-gray-600">{selectedFile.type || 'Unknown'}</p>
                      </div>
                      <div>
                        <span className="font-medium text-gray-700">Workspace:</span>
                        <p className="text-gray-600">{auth.user_info?.username || 'Unknown'}</p>
                      </div>
                    </div>
                  </div>
                  <button
                    onClick={() => {
                      setSelectedFile(null);
                      setFilePreview('');
                      setShowPreview(false);
                      if (fileInputRef.current) {
                        fileInputRef.current.value = '';
                      }
                    }}
                    className="text-gray-400 hover:text-gray-600 transition-colors"
                  >
                    ✕
                  </button>
                </div>
                
                <div className="mt-4 flex gap-3">
                  <button
                    onClick={handleFilePreview}
                    className="flex items-center gap-2 text-sm text-blue-600 hover:text-blue-700 font-medium"
                  >
                    {showPreview ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    {showPreview ? 'Hide Preview' : 'Preview Content'}
                  </button>
                  
                  {showPreview && filePreview && (
                    <div className="w-full mt-3">
                      <div className="bg-white p-4 rounded border text-xs max-h-40 overflow-y-auto font-mono">
                        <pre className="whitespace-pre-wrap">{filePreview}</pre>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Enhanced Upload Button */}
            {selectedFile && (
              <button
                onClick={handleUpload}
                disabled={isUploading}
                className="w-full bg-gradient-to-r from-green-600 to-green-700 text-white py-4 px-6 rounded-xl hover:from-green-700 hover:to-green-800 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200 font-medium text-lg shadow-lg"
              >
                {isUploading ? (
                  <div className="flex items-center justify-center gap-3">
                    <div className="animate-spin rounded-full h-5 w-5 border-2 border-white border-t-transparent"></div>
                    Processing Your Log File...
                  </div>
                ) : (
                  <div className="flex items-center justify-center gap-3">
                    <Upload className="h-5 w-5" />
                    Process & Analyze File
                  </div>
                )}
              </button>
            )}

            {/* Enhanced Upload Stats */}
            {lastUploadStats && (
              <div className="bg-white p-6 rounded-xl border border-green-100 shadow-sm">
                <div className="flex items-center gap-3 mb-4">
                  <div className="w-10 h-10 bg-green-100 rounded-full flex items-center justify-center">
                    <svg className="w-6 h-6 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                    </svg>
                  </div>
                  <div>
                    <h4 className="font-medium text-green-800">Latest Upload Success</h4>
                    <p className="text-sm text-green-600">Your log file has been processed successfully</p>
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-4">
                  <div className="bg-emerald-50 p-3 rounded border border-green-100">
                    <p className="text-green-600 text-sm font-medium">Entries Processed</p>
                    <p className="font-bold text-lg text-green-800">{(lastUploadStats?.entries_processed ?? 0).toLocaleString()}</p>
                  </div>
                  <div className="bg-emerald-50 p-3 rounded border border-green-100">
                    <p className="text-green-600 text-sm font-medium">Errors Found</p>
                    <p className="font-bold text-lg text-green-800">{(lastUploadStats?.errors_found ?? 0).toLocaleString()}</p>
                  </div>
                  <div className="bg-emerald-50 p-3 rounded border border-green-100">
                    <p className="text-green-600 text-sm font-medium">Total Files</p>
                    <p className="font-bold text-lg text-green-800">{(lastUploadStats?.user_file_count ?? 0).toLocaleString()}</p>
                  </div>
                  <div className="bg-emerald-50 p-3 rounded border border-green-100">
                    <p className="text-green-600 text-sm font-medium">File Size</p>
                    <p className="font-bold text-lg text-green-800">{((lastUploadStats?.file_size_kb ?? 0).toFixed ? lastUploadStats.file_size_kb.toFixed(1) : (0).toFixed(1))} KB</p>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Chat Section */}
        <div className="w-1/2 p-0">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">💬 Chat with Your AI Assistant</h3>
          
          {/* Date Selection */}
          {availableDates.length > 0 ? (
            <div className="flex gap-3 mb-4">
              <select
                value={currentDate}
                onChange={(e) => useAppStore.getState().setCurrentDate(e.target.value)}
                className="flex-1 px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-transparent bg-white shadow-sm"
              >
                {availableDates.map((date) => (
                  <option key={date} value={date}>
                    {date}
                  </option>
                ))}
              </select>
              <button
                onClick={getAvailableDates}
                className="px-3 py-2 text-gray-600 hover:text-gray-800 border border-gray-200 rounded-lg bg-white shadow-sm"
              >
                <RefreshCw className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <div className="bg-yellow-50 p-3 rounded-lg mb-4">
              <p className="text-sm text-yellow-800">
                📁 No log files found in your workspace! Upload a file first.
              </p>
            </div>
          )}

          {/* Chat Container */}
          <div
            ref={chatContainerRef}
            className="bg-white rounded-xl p-4 h-96 overflow-y-auto mb-4 border border-gray-200 shadow-sm"
          >
            {chatHistory.length === 0 && !currentResponse ? (
              <div className="text-center text-gray-500 py-8">
                {availableDates.length > 0 ? (
                  <p>👋 Welcome to your personal AI Log Analyzer workspace! Your log files are ready for private analysis.</p>
                ) : (
                  <p>👋 Welcome to your secure AI workspace! Upload your file first, or ask general questions.</p>
                )}
              </div>
            ) : (
              <div className="space-y-4">
                {chatHistory.map((msg, index) => (
                  <div
                    key={index}
                    className={`p-3 rounded-lg ${
                      msg.role === 'user'
                        ? 'bg-blue-50 border-l-4 border-blue-500'
                        : 'bg-purple-50 border-l-4 border-purple-500'
                    }`}
                  >
                    <div className="flex items-start gap-2">
                      <span className="font-medium">
                        {msg.role === 'user' ? '👤 You' : '🤖 AI Assistant'}
                      </span>
                      <span className="text-xs text-gray-500">
                        {new Date(msg.timestamp || Date.now()).toLocaleTimeString()}
                      </span>
                    </div>
                    <div className="mt-1 text-sm">
                      {msg.role === 'assistant' ? (
                        <FormattedAIResponse content={msg.content} />
                      ) : (
                        <p className="whitespace-pre-wrap">{msg.content}</p>
                      )}
                    </div>
                    {msg.role === 'assistant' && msg.confidence && (
                      <p className="text-xs text-gray-500 mt-1">
                        Confidence: {Math.round(msg.confidence * 100)}% | 🔒 Private Analysis
                      </p>
                    )}
                  </div>
                ))}
                
                {/* Show streaming response only when active and has content */}
                {streamingActive && currentResponse && (
                  <div className="p-3 rounded-lg bg-purple-100 border-l-4 border-purple-500">
                    <div className="flex items-start gap-2">
                      <span className="font-medium">🤖 AI Assistant</span>
                      <span className="text-xs text-gray-500">
                        {new Date().toLocaleTimeString()}
                      </span>
                    </div>
                    <div className="mt-1 text-sm">
                      <FormattedAIResponse content={currentResponse} />
                    </div>
                    <p className="text-xs text-gray-500 mt-1">🔄 Generating response...</p>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Message Input */}
          <div className="flex gap-2">
            <input
              type="text"
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              onKeyPress={handleKeyPress}
              placeholder={
                availableDates.length > 0
                  ? "Ask about your log data: 'What issues occurred today?'"
                  : "Ask your AI: 'How to troubleshoot server issues?'"
              }
              disabled={streamingActive || processingLock}
              className="flex-1 px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-transparent disabled:opacity-50 bg-white shadow-sm"
            />
            <button
              onClick={handleSendMessage}
              disabled={!message.trim() || streamingActive || processingLock}
              className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors shadow"
            >
              <Send className="h-4 w-4" />
            </button>
          </div>

          {streamingActive && (
            <div className="mt-2 text-center">
              <button
                onClick={() => {
                  setStreamingActive(false);
                  setProcessingLock(false);
                  setCurrentResponse('');
                }}
                className="text-sm text-red-600 hover:text-red-700"
              >
                🛑 Cancel Analysis
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}