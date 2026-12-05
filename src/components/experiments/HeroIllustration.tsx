import React from "react";

export function HeroIllustration() {
  return (
    <div className="relative w-full max-w-[540px] mx-auto select-none">
      <svg
        viewBox="0 0 540 420"
        fill="none"
        role="img"
        aria-label="Geometric visual task composition showing network, chart, and spatial elements"
        className="w-full h-auto"
      >
        {/* Subtle studio canvas frame */}
        <rect
          x="16"
          y="16"
          width="508"
          height="388"
          rx="18"
          fill="#FFFEFB"
          stroke="#E4E1DB"
          strokeWidth="1.5"
        />

        {/* Subtle dot grid */}
        <defs>
          <pattern
            id="hero-dots"
            width="24"
            height="24"
            patternUnits="userSpaceOnUse"
          >
            <circle cx="1.5" cy="1.5" r="1" fill="#E5E1D8" />
          </pattern>
        </defs>
        <rect
          x="18"
          y="18"
          width="504"
          height="384"
          rx="16"
          fill="url(#hero-dots)"
        />

        {/* Selection bounding box top-left (Figma-inspired vector handles) */}
        <rect
          x="64"
          y="56"
          width="176"
          height="148"
          fill="none"
          stroke="#181B20"
          strokeWidth="1.5"
        />
        <rect x="59" y="51" width="10" height="10" fill="#FFFFFF" stroke="#181B20" strokeWidth="1.5" />
        <rect x="235" y="51" width="10" height="10" fill="#FFFFFF" stroke="#181B20" strokeWidth="1.5" />
        <rect x="59" y="199" width="10" height="10" fill="#FFFFFF" stroke="#181B20" strokeWidth="1.5" />
        <rect x="235" y="199" width="10" height="10" fill="#FFFFFF" stroke="#181B20" strokeWidth="1.5" />

        {/* Warm amber quadrant slice inside selection box */}
        <path
          d="M 76 192 A 144 144 0 0 1 220 68 L 220 132 A 80 80 0 0 0 140 192 Z"
          fill="#F4B740"
          stroke="#181B20"
          strokeWidth="2"
        />

        {/* Coral badge overlapping left edge */}
        <rect
          x="42"
          y="162"
          width="98"
          height="38"
          rx="4"
          fill="#E85A3F"
          stroke="#181B20"
          strokeWidth="2"
        />
        <text
          x="91"
          y="186"
          textAnchor="middle"
          fontSize="12"
          fontWeight="600"
          fill="#FFFFFF"
          fontFamily="var(--font-geist-mono), monospace"
        >
          VERIFIED
        </text>

        {/* Periwinkle-lavender donut arc (right side) */}
        <path
          d="M 284 74 A 150 150 0 1 1 142 246 L 204 246 A 88 88 0 1 0 284 136 Z"
          fill="#B7AEF7"
          stroke="#181B20"
          strokeWidth="2"
        />

        {/* Vector node handles on the arc */}
        <circle cx="284" cy="74" r="7" fill="#FFFFFF" stroke="#181B20" strokeWidth="2" />
        <circle cx="434" cy="224" r="7" fill="#FFFFFF" stroke="#181B20" strokeWidth="2" />
        <circle cx="284" cy="374" r="7" fill="#FFFFFF" stroke="#181B20" strokeWidth="2" />
        <circle cx="142" cy="246" r="7" fill="#FFFFFF" stroke="#181B20" strokeWidth="2" />
        <circle cx="204" cy="246" r="7" fill="#FFFFFF" stroke="#181B20" strokeWidth="2" />
        <circle cx="284" cy="136" r="7" fill="#FFFFFF" stroke="#181B20" strokeWidth="2" />

        {/* Blue pill tag on top-right */}
        <rect
          x="338"
          y="88"
          width="116"
          height="40"
          rx="4"
          fill="#4779A8"
          stroke="#181B20"
          strokeWidth="2"
        />
        <text
          x="396"
          y="112"
          textAnchor="middle"
          fontSize="12"
          fontWeight="600"
          fill="#FFFFFF"
          fontFamily="var(--font-geist-mono), monospace"
        >
          SEED: EK-42
        </text>

        {/* Mini embedded chart + grid preview card (bottom-left) */}
        <rect
          x="52"
          y="252"
          width="174"
          height="112"
          rx="10"
          fill="#FFFFFF"
          stroke="#181B20"
          strokeWidth="2"
        />
        <text
          x="68"
          y="275"
          fontSize="11"
          fontWeight="600"
          fill="#181B20"
          fontFamily="var(--font-geist-sans), sans-serif"
        >
          Clean Model Input
        </text>
        <rect x="68" y="318" width="22" height="30" rx="2" fill="#4779A8" stroke="#181B20" strokeWidth="1.4" />
        <rect x="98" y="298" width="22" height="50" rx="2" fill="#F4B740" stroke="#181B20" strokeWidth="1.4" />
        <rect x="128" y="308" width="22" height="40" rx="2" fill="#25736E" stroke="#181B20" strokeWidth="1.4" />
        <rect x="158" y="288" width="22" height="60" rx="2" fill="#E85A3F" stroke="#181B20" strokeWidth="1.4" />

        {/* Pointer cursors */}
        <path
          d="M 122 140 L 142 150 L 131 154 L 127 165 Z"
          fill="#E85A3F"
          stroke="#181B20"
          strokeWidth="1.5"
        />
        <path
          d="M 326 118 L 310 132 L 321 134 L 326 144 Z"
          fill="#4779A8"
          stroke="#181B20"
          strokeWidth="1.5"
        />
      </svg>
    </div>
  );
}
