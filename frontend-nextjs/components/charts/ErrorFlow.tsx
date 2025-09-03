'use client';

import React from 'react';
import { FlowNode, FlowLink } from '@/types';

interface ErrorFlowProps {
  nodes: FlowNode[];
  links: FlowLink[];
}

const ErrorFlow: React.FC<ErrorFlowProps> = ({ nodes, links }) => {
  const svgWidth = 800;
  const svgHeight = 400;
  
  // Group nodes by category
  const nodesByCategory = nodes.reduce((groups, node) => {
    if (!groups[node.category]) {
      groups[node.category] = [];
    }
    groups[node.category].push(node);
    return groups;
  }, {} as Record<string, FlowNode[]>);

  const categories = ['source', 'error_type', 'severity'];
  const columnWidth = svgWidth / (categories.length + 1);
  
  // Position nodes
  const positionedNodes = nodes.map(node => {
    const categoryIndex = categories.indexOf(node.category);
    const categoryNodes = nodesByCategory[node.category];
    const nodeIndex = categoryNodes.indexOf(node);
    const nodeCount = categoryNodes.length;
    
    const x = columnWidth * (categoryIndex + 1);
    const y = (svgHeight / (nodeCount + 1)) * (nodeIndex + 1);
    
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
      y2: targetNode?.y || 0,
      strokeWidth: Math.max(2, Math.min(20, link.value / 2))
    };
  });

  const getCategoryColor = (category: string) => {
    switch (category) {
      case 'source': return '#2196f3';
      case 'error_type': return '#ff9800';
      case 'severity': return '#f44336';
      default: return '#9e9e9e';
    }
  };

  return (
    <div className="w-full h-96 flex flex-col">
      <div className="flex justify-center gap-8 mb-4">
        {categories.map(category => (
          <div key={category} className="flex items-center gap-2">
            <div 
              className="w-4 h-4 rounded" 
              style={{ backgroundColor: getCategoryColor(category) }}
            />
            <span className="text-sm font-medium capitalize">{category.replace('_', ' ')}</span>
          </div>
        ))}
      </div>
      
      <div className="flex-1 flex items-center justify-center bg-gray-50 rounded-lg">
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
              strokeWidth={link.strokeWidth}
              opacity={0.6}
            >
              <title>{`${link.value} errors`}</title>
            </line>
          ))}
          
          {/* Nodes */}
          {positionedNodes.map((node) => (
            <g key={node.id}>
              <rect
                x={node.x - 40}
                y={node.y - 15}
                width={80}
                height={30}
                fill={getCategoryColor(node.category)}
                rx={4}
                className="cursor-pointer hover:opacity-80 transition-opacity"
              />
              <text
                x={node.x}
                y={node.y + 4}
                textAnchor="middle"
                className="text-xs font-medium fill-white pointer-events-none"
              >
                {node.name.length > 10 ? node.name.substring(0, 10) + '...' : node.name}
              </text>
              <title>{node.name}</title>
            </g>
          ))}
          
          {/* Category labels */}
          {categories.map((category, index) => (
            <text
              key={category}
              x={columnWidth * (index + 1)}
              y={30}
              textAnchor="middle"
              className="text-sm font-bold fill-gray-700"
            >
              {category.replace('_', ' ').toUpperCase()}
            </text>
          ))}
        </svg>
      </div>
    </div>
  );
};

export default ErrorFlow;