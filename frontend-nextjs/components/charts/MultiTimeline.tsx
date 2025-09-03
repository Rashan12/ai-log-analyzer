'use client';

import React from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, BarChart, Bar, ComposedChart } from 'recharts';
import { TimelineData } from '@/types';

interface MultiTimelineProps {
  data: TimelineData[];
}

const MultiTimeline: React.FC<MultiTimelineProps> = ({ data }) => {
  return (
    <div className="w-full h-96">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ top: 20, right: 30, left: 20, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis 
            dataKey="hour" 
            tick={{ fontSize: 12 }}
          />
          <YAxis 
            yAxisId="left"
            tick={{ fontSize: 12 }}
            label={{ value: 'Count', angle: -90, position: 'insideLeft' }}
          />
          <YAxis 
            yAxisId="right" 
            orientation="right"
            tick={{ fontSize: 12 }}
            label={{ value: 'Response Time (ms)', angle: 90, position: 'insideRight' }}
          />
          <Tooltip 
            formatter={(value, name) => [value, name]}
            labelFormatter={(label) => `Hour: ${label}`}
          />
          <Legend />
          
          <Bar yAxisId="left" dataKey="errors" fill="#f44336" name="Errors" />
          <Bar yAxisId="left" dataKey="warnings" fill="#ff9800" name="Warnings" />
          <Line 
            yAxisId="right" 
            type="monotone" 
            dataKey="response_time_ms" 
            stroke="#2196f3" 
            strokeWidth={3}
            name="Avg Response Time (ms)"
            dot={{ r: 4 }}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
};

export default MultiTimeline;