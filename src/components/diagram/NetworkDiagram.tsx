import React from "react";
import { NetworkDiagramSpec, NetworkNodeRole } from "@/types/ekayantra";

interface NetworkDiagramProps {
  diagram: NetworkDiagramSpec;
  title: string;
  showReferenceHighlights?: boolean;
}

export function isEdgeOnPath(
  fromId: string,
  toId: string,
  highlightPath?: string[],
): boolean {
  if (!highlightPath || highlightPath.length < 2) {
    return false;
  }

  for (let i = 0; i < highlightPath.length - 1; i += 1) {
    const a = highlightPath[i];
    const b = highlightPath[i + 1];
    if ((a === fromId && b === toId) || (a === toId && b === fromId)) {
      return true;
    }
  }
  return false;
}

export function NodeGlyph({
  role,
  stroke,
}: {
  role: NetworkNodeRole;
  stroke: string;
}) {
  switch (role) {
    case "workstation":
      return (
        <g stroke={stroke} strokeWidth="1.6" fill="none">
          <rect x="-11" y="-9" width="22" height="14" rx="2" />
          <path d="M-5 9h10M0 5v4" strokeLinecap="round" />
        </g>
      );
    case "server":
      return (
        <g stroke={stroke} strokeWidth="1.6" fill="none">
          <rect x="-10" y="-11" width="20" height="9" rx="1.5" />
          <rect x="-10" y="2" width="20" height="9" rx="1.5" />
          <circle cx="-5.5" cy="-6.5" r="1" fill={stroke} />
          <circle cx="-5.5" cy="6.5" r="1" fill={stroke} />
        </g>
      );
    case "firewall":
      return (
        <g stroke={stroke} strokeWidth="1.6" fill="none">
          <path d="M0 -11L10 -7v6c0 6-4 10-10 12C-6 9-10 5-10 -1v-6L0 -11z" />
          <path d="M-4 0h8M0 -4v8" strokeLinecap="round" />
        </g>
      );
    case "switch":
      return (
        <g stroke={stroke} strokeWidth="1.6" fill="none">
          <rect x="-12" y="-7" width="24" height="14" rx="2" />
          <path d="M-7 -2h5M2 2h5" strokeLinecap="round" />
          <circle cx="-6" cy="2.5" r="1" fill={stroke} />
          <circle cx="6" cy="-2.5" r="1" fill={stroke} />
        </g>
      );
    case "router":
    default:
      return (
        <g stroke={stroke} strokeWidth="1.6" fill="none">
          <circle cx="0" cy="0" r="10.5" />
          <path d="M-5 0h10M0 -5v10" strokeLinecap="round" />
        </g>
      );
  }
}

export function NetworkDiagram({
  diagram,
  title,
  showReferenceHighlights = false,
}: NetworkDiagramProps) {
  const nodeMap = new Map(diagram.nodes.map((node) => [node.id, node]));
  const disconnectedSet = new Set(
    showReferenceHighlights ? (diagram.disconnectedNodeIds ?? []) : [],
  );
  const pathNodeSet = new Set(
    showReferenceHighlights ? (diagram.highlightPath ?? []) : [],
  );

  const hasFailedEdges = diagram.edges.some((edge) => edge.status === "failed");
  const hasWeights = diagram.edges.some((edge) => Boolean(edge.label));

  return (
    <div className="rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] shadow-[0_1px_2px_rgba(37,42,48,0.04)] overflow-hidden">
      <div className="p-3 sm:p-5 bg-[#FCFBF8]">
        <svg
          viewBox={`0 0 ${diagram.width} ${diagram.height}`}
          role="img"
          aria-label={`Network diagram: ${title}`}
          className="w-full h-auto max-h-[420px] select-none"
        >
          <defs>
            <pattern
              id={`grid-${title.replace(/[^a-zA-Z0-9]/g, "")}`}
              width="24"
              height="24"
              patternUnits="userSpaceOnUse"
            >
              <circle cx="1" cy="1" r="0.8" fill="#E6E2DA" />
            </pattern>
          </defs>

          <rect
            x="0"
            y="0"
            width={diagram.width}
            height={diagram.height}
            rx="8"
            fill="#FFFEFB"
          />
          <rect
            x="0"
            y="0"
            width={diagram.width}
            height={diagram.height}
            rx="8"
            fill={`url(#grid-${title.replace(/[^a-zA-Z0-9]/g, "")})`}
          />

          {/* Connections */}
          <g>
            {diagram.edges.map((edge) => {
              const fromNode = nodeMap.get(edge.from);
              const toNode = nodeMap.get(edge.to);
              if (!fromNode || !toNode) return null;

              const isFailed = edge.status === "failed";
              const isHighlighted =
                showReferenceHighlights &&
                !isFailed &&
                (edge.id === diagram.highlightEdgeId ||
                  isEdgeOnPath(edge.from, edge.to, diagram.highlightPath));

              const midX = (fromNode.x + toNode.x) / 2;
              const midY = (fromNode.y + toNode.y) / 2;

              const strokeColor = isFailed
                ? "#B84A39"
                : isHighlighted
                  ? "#4779A8"
                  : "#6B7480";

              return (
                <g key={edge.id}>
                  <line
                    x1={fromNode.x}
                    y1={fromNode.y}
                    x2={toNode.x}
                    y2={toNode.y}
                    stroke={strokeColor}
                    strokeWidth={isHighlighted ? 3.5 : isFailed ? 2.2 : 2}
                    strokeDasharray={isFailed ? "6 5" : undefined}
                    strokeLinecap="round"
                  />

                  {isFailed && (
                    <g transform={`translate(${midX}, ${midY})`}>
                      <circle
                        cx="0"
                        cy="0"
                        r="10"
                        fill="#FFFEFB"
                        stroke="#B84A39"
                        strokeWidth="1.5"
                      />
                      <path
                        d="M-3.5 -3.5L3.5 3.5M3.5 -3.5L-3.5 3.5"
                        stroke="#B84A39"
                        strokeWidth="1.8"
                        strokeLinecap="round"
                      />
                    </g>
                  )}

                  {edge.label && (
                    <g transform={`translate(${midX}, ${midY})`}>
                      <rect
                        x="-24"
                        y="-10"
                        width="48"
                        height="20"
                        rx="4"
                        fill="#FFFEFB"
                        stroke={isHighlighted ? "#4779A8" : "#D9D5CD"}
                        strokeWidth="1"
                      />
                      <text
                        x="0"
                        y="3.5"
                        textAnchor="middle"
                        fontSize="10.5"
                        fontWeight="600"
                        fill={isHighlighted ? "#2A537A" : "#252A30"}
                        fontFamily="var(--font-geist-mono), monospace"
                      >
                        {edge.label}
                      </text>
                    </g>
                  )}
                </g>
              );
            })}
          </g>

          {/* Nodes */}
          <g>
            {diagram.nodes.map((node) => {
              const isEndpoint =
                node.id === "comp-a" || node.id === "srv-b";
              const isDisconnected = disconnectedSet.has(node.id);
              const isOnPath = pathNodeSet.has(node.id);

              const boxFill = isEndpoint
                ? "#E8F1FA"
                : isOnPath
                  ? "#F0F6FC"
                  : "#FFFEFB";
              const boxStroke = isDisconnected
                ? "#B84A39"
                : isEndpoint || isOnPath
                  ? "#4779A8"
                  : "#C8C3B9";
              const iconStroke = isDisconnected
                ? "#93392B"
                : isEndpoint || isOnPath
                  ? "#2A537A"
                  : "#3A414A";

              return (
                <g
                  key={node.id}
                  transform={`translate(${node.x}, ${node.y})`}
                >
                  <rect
                    x="-26"
                    y="-22"
                    width="52"
                    height="44"
                    rx="8"
                    fill={boxFill}
                    stroke={boxStroke}
                    strokeWidth={isEndpoint || isOnPath ? 2 : 1.5}
                    strokeDasharray={isDisconnected ? "4 3" : undefined}
                  />
                  <NodeGlyph role={node.role} stroke={iconStroke} />

                  <rect
                    x="-46"
                    y="27"
                    width="92"
                    height="19"
                    rx="4"
                    fill="#FFFEFB"
                    fillOpacity="0.92"
                  />
                  <text
                    x="0"
                    y="40"
                    textAnchor="middle"
                    fontSize="11.5"
                    fontWeight={isEndpoint ? "600" : "500"}
                    fill="#252A30"
                  >
                    {node.label}
                  </text>
                </g>
              );
            })}
          </g>
        </svg>
      </div>

      {/* Compact legend */}
      <div className="border-t border-[#E4E1DB] bg-[#FFFEFB] px-4 py-2.5 flex flex-wrap items-center gap-x-5 gap-y-1.5 text-xs text-[#5A626C]">
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block w-4 h-0.5 bg-[#6B7480]" />
          Active connection
        </span>
        {hasFailedEdges && (
          <span className="inline-flex items-center gap-1.5 text-[#8B3629]">
            <span className="inline-block w-4 border-t-2 border-dashed border-[#B84A39]" />
            Failed connection (Ã—)
          </span>
        )}
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block w-3 h-3 rounded-sm border border-[#4779A8] bg-[#E8F1FA]" />
          Source / Destination
        </span>
        {hasWeights && (
          <span className="inline-flex items-center gap-1.5">
            <span className="font-mono text-[11px] px-1 rounded border border-[#D9D5CD] bg-[#FFFEFB] text-[#252A30]">
              ms
            </span>
            Link latency
          </span>
        )}
        {showReferenceHighlights && (diagram.highlightPath || diagram.highlightEdgeId) && (
          <span className="inline-flex items-center gap-1.5 text-[#2A537A] font-medium">
            <span className="inline-block w-4 h-[3px] bg-[#4779A8] rounded-full" />
            Reference path / critical link
          </span>
        )}
      </div>
    </div>
  );
}
