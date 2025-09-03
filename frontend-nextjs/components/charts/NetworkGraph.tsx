'use client';

import React from 'react';
import { NetworkNode, NetworkLink } from '@/types';

interface NetworkGraphProps {
  nodes: NetworkNode[];
  links: NetworkLink[];
}

const NetworkGraph: React.FC<NetworkGraphProps> = ({ nodes, links }) => {
  const svgWidth = 600;
  const svgHeight = 400;
  const centerX = svgWidth / 2;
  const centerY = svgHeight / 2;
  const radius = Math.min(svgWidth, svgHeight) / 3;

  // Position nodes in a circle
  const positionedNodes = nodes.map((node, index) => {
    const angle = (index / nodes.length) * 2 * Math.PI;
    const x = centerX + radius * Math.cos(angle);
    const y = centerY + radius * Math.sin(angle);
    return { ...node, x, y };
  });

  // Create positioned links
  const positionedLinks = links.map(link => {
    const sourceNode = positionedNodes.find(n => n.id === link.source);
    const targetNode = positionedNodes.find(n => n.id === link.target);
    return {
      ...link,
      x1: sourceNode?.x || 0,
      y1: sourceNode?.y || 0,
      x2: targetNode?.x || 0,
      y2: targetNode?.y || 0
    };
  });

  return (
    <div className="w-full h-96 flex items-center justify-center bg-gray-50 rounded-lg">
      <svg width={svgWidth} height={svgHeight} className="border border-gray-200 rounded">
        {/* Links */}
        {positionedLinks.map((link, index) => (
          <line
            key={index}
            x1={link.x1}
            y1={link.y1}
            x2={link.x2}
            y2={link.y2}
            stroke="#94a3b8"
            strokeWidth={Math.max(1, link.strength / 10)}
            opacity={0.6}
          />
        ))}
        
        {/* Nodes */}
        {positionedNodes.map((node, index) => (
          <g key={node.id}>
            <circle
              cx={node.x}
              cy={node.y}
              r={Math.max(15, node.size / 5)}
              fill={node.color}
              stroke="#ffffff"
              strokeWidth={2}
              className="cursor-pointer hover:opacity-80 transition-opacity"
            />
            <text
              x={node.x}
              y={node.y + 4}
              textAnchor="middle"
              className="text-xs font-medium fill-white pointer-events-none"
            >
              {node.name.length > 8 ? node.name.substring(0, 8) + '...' : node.name}
            </text>
            
            {/* Tooltip info */}
            <title>
              {`${node.name}\nHealth: ${node.health_score}%\nError Rate: ${node.error_rate}%\nInteractions: ${node.interactions}`}
            </title>
          </g>
        ))}
      </svg>
      
      {/* Legend */}
      <div className="ml-4 space-y-2">
        <div className="text-sm font-medium">Service Health</div>
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 rounded-full bg-green-500"></div>
            <span className="text-xs">Healthy (80%+)</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 rounded-full bg-orange-500"></div>
            <span className="text-xs">Degraded (50-80%)</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 rounded-full bg-red-500"></div>
            <span className="text-xs">Critical (&lt;50%)</span>
          </div>
        </div>
      </div>
    </div>
  );
};

export default NetworkGraph;