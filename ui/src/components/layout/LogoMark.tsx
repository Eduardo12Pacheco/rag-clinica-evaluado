/** Simple ceibo leaf mark; drawn with currentColor, no embedded palette. */
export function LogoMark({ size = 28 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      role="img"
      aria-label="Ceibo Dental"
      className="text-accent"
    >
      <rect width="32" height="32" rx="8" fill="currentColor" opacity="0.14" />
      <path
        d="M16 24c-4.6-2.3-7-5.4-7-9.3 0-2.9 1.8-5.2 4.2-6.1 1.1-.4 2-.9 2.8-1.6.8.7 1.7 1.2 2.8 1.6 2.4.9 4.2 3.2 4.2 6.1 0 3.9-2.4 7-7 9.3Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinejoin="round"
      />
      <path d="M16 9v11" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  );
}
