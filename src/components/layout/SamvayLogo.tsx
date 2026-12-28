export function SamvayLogo({ size = 32 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      aria-hidden="true"
      className="shrink-0"
    >
      <rect
        x="1"
        y="1"
        width="30"
        height="30"
        rx="7"
        fill="var(--card)"
        stroke="var(--edge)"
        strokeWidth="1.25"
      />
      <path
        d="M22 9H13.5C10.5 9 9 10.6 9 12.6C9 14.6 10.6 16 13.8 16H16"
        stroke="var(--ink)"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M10 23H18.5C21.5 23 23 21.4 23 19.4C23 17.4 21.4 16 18.2 16H16"
        stroke="var(--accent)"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="16" cy="16" r="2.1" fill="var(--accent)" />
    </svg>
  );
}
