export function BrandMark({ size = 36 }: { size?: number }) {
  return (
    <span className="brand-mark" style={{ width: size, height: size, borderRadius: size / 3.6 }}>
      <svg
        width={size * 0.78}
        height={size * 0.78}
        viewBox="0 0 64 64"
        aria-hidden="true"
        focusable="false"
      >
        <path d="M14 54 L27 12" fill="none" stroke="#2F2F2F" strokeWidth="5" strokeLinecap="round" />
        <path d="M50 54 L37 12" fill="none" stroke="#2F2F2F" strokeWidth="5" strokeLinecap="round" />
        <circle cx="32" cy="20" r="2.6" fill="#2F2F2F" />
        <circle cx="32" cy="31" r="3.2" fill="#2F2F2F" />
        <circle cx="32" cy="44" r="3.8" fill="#2F2F2F" />
      </svg>
    </span>
  );
}

export function UserIcon() {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="#4A4A4A"
      strokeWidth="2"
      aria-hidden="true"
      focusable="false"
    >
      <circle cx="12" cy="8" r="4" />
      <path d="M4 21c1-4 4-6 8-6s7 2 8 6" />
    </svg>
  );
}
