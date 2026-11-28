import { formatNumber } from "@/lib/format";

/** Avatar + nama pelapor; `name` null = pelapor memilih anonim atau laporan tanpa akun. */
export function Avatar({ src, name, size = 32 }: { src: string | null; name: string | null; size?: number }) {
  if (src && name) {
    // eslint-disable-next-line @next/next/no-img-element -- foto/SVG kecil
    return <img className="avatar" src={src} alt="" width={size} height={size} />;
  }
  if (name) {
    const inisial = name.split(/\s+/).slice(0, 2).map((k) => k[0]).join("").toUpperCase();
    return (
      <span className="avatar avatar-yellow" aria-hidden="true" style={{ width: size, height: size, fontSize: size * 0.38 }}>
        {inisial}
      </span>
    );
  }
  return (
    <span className="avatar avatar-muted" aria-hidden="true" style={{ width: size, height: size }}>
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#4A4A4A" strokeWidth="2">
        <circle cx="12" cy="8" r="4" />
        <path d="M4 21c1-4 4-6 8-6s7 2 8 6" />
      </svg>
    </span>
  );
}

export function Reporter({
  name,
  avatar,
  badge,
  points,
  extra,
}: {
  name: string | null;
  avatar: string | null;
  badge?: string | null;
  points?: number | null;
  extra?: string;
}) {
  return (
    <div className="reporter">
      <Avatar src={avatar} name={name} />
      <span>
        Dilaporkan oleh <strong>{name ?? "warga anonim"}</strong>
        {name && badge ? ` · ${badge}` : ""}
        {name && points != null ? ` · ${formatNumber(points)} poin` : ""}
        {extra ? ` · ${extra}` : ""}
      </span>
    </div>
  );
}
