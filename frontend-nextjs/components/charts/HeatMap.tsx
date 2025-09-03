'use client';

import React from 'react';
import { ResponsiveContainer, XAxis, YAxis, CartesianGrid, Tooltip, Cell } from 'recharts';
import { HeatmapData } from '@/types';

interface HeatMapProps {
  data: HeatmapData[];
  maxIntensity: number;
}

const HeatMap: React.FC<HeatMapProps> = ({ data, maxIntensity }) => {
  const getColor = (intensity: number) => {
    if (intensity === 0) return '#f0f0f0';
    const ratio = intensity / maxIntensity;
    if (ratio < 0.2) return '#ffeb3b';
    if (ratio < 0.5) return '#ff9800';
    if (ratio < 0.8) return '#f44336';
    return '#d32f2f';
  };

  // Group data by day
  const dayGroups = data.reduce((groups, item) => {
    if (!groups[item.day]) {
      groups[item.day] = [];
    }
    groups[item.day].push(item);
    return groups;
  }, {} as Record<string, HeatmapData[]>);

  const days = Object.keys(dayGroups).sort();
  const hours = Array.from({ length: 24 }, (_, i) => i);

  return (
    <div className="w-full h-80">
      <div className="grid grid-cols-25 gap-1 p-4">
        {/* Hour labels */}
        <div></div>
        {hours.map(hour => (
          <div key={hour} className="text-xs text-center font-medium">
            {hour}
          </div>
        ))}
        
        {/* Heat map grid */}
        {days.map(day => (
          <React.Fragment key={day}>
            <div className="text-xs font-medium py-1">
              {new Date(day).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}
            </div>
            {hours.map(hour => {
              const dataPoint = dayGroups[day]?.find(d => d.hour === hour);
              const intensity = dataPoint?.intensity || 0;
              return (
                <div
                  key={`${day}-${hour}`}
                  className="aspect-square rounded border border-gray-200 flex items-center justify-center text-xs cursor-pointer hover:border-gray-400 transition-colors"
                  style={{ backgroundColor: getColor(intensity) }}
                  title={`${day} ${hour}:00 - ${intensity} errors`}
                >
                  {intensity > 0 ? intensity : ''}
                </div>
              );
            })}
          </React.Fragment>
        ))}
      </div>
      
      {/* Legend */}
      <div className="flex items-center justify-center gap-2 mt-4">
        <span className="text-xs text-gray-600">Less</span>
        <div className="flex gap-1">
          {[0, 0.2, 0.5, 0.8, 1].map((ratio, i) => (
            <div
              key={i}
              className="w-4 h-4 rounded border border-gray-200"
              style={{ backgroundColor: getColor(ratio * maxIntensity) }}
            />
          ))}
        </div>
        <span className="text-xs text-gray-600">More</span>
      </div>
    </div>
  );
};

export default HeatMap;