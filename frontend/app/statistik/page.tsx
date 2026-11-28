"use client";

import Link from "next/link";
import { useState, type CSSProperties } from "react";
import { Dialog } from "@/components/Dialog";
import { Reveal } from "@/components/Motion";
import { ScoreBadge } from "@/components/ScoreBadge";
import { useSession } from "@/components/Session";
import {
  KELAS_LABEL,
  apiFetch,
  fotoUrl,
  getJson,
  namaRuas,
  pesanGalat,
  useApi,
  type Dashboard,
  type Periode,
} from "@/lib/api";
import { PROFIL_LABEL, type Profil } from "@/lib/data";
import { TINGKAT, formatNumber, type Tingkat } from "@/lib/format";

const URUTAN: Tingkat[] = ["aman", "perhatian", "sulit", "tidak_layak"];
const BULAN = new Intl.DateTimeFormat("id-ID", { month: "short" });
const TGL = new Intl.DateTimeFormat("id-ID", {
  day: "numeric",
  month: "short",
});
const persen = (n: number) =>
  `${n.toLocaleString("id-ID", { maximumFractionDigits: 1 })}%`;

/** Satu kesatuan dibagi empat tingkat: segmented bar tinggi + legend + angka (bukan warna saja). */
function SebaranPenilaian({ d }: { d: Dashboard }) {
  const ada = URUTAN.filter((k) => d.persen_penilaian[k] > 0);
  return (
    <>
      <div
        className="seg-bar"
        role="img"
        aria-label={URUTAN.map(
          (k) => `${TINGKAT[k].label} ${persen(d.persen_penilaian[k])}`,
        ).join(", ")}
      >
        {ada.map((k) => (
          <div
            key={k}
            className="seg-part"
            tabIndex={0}
            style={{
              flexGrow: d.persen_penilaian[k],
              background: TINGKAT[k].warna,
              color: TINGKAT[k].teks,
            }}
            title={`${TINGKAT[k].label}: ${d.jumlah_penilaian[k] ?? 0} laporan (${persen(d.persen_penilaian[k])})`}
          >
            {d.persen_penilaian[k] >= 9 && persen(d.persen_penilaian[k])}
          </div>
        ))}
      </div>
      <ul className="dss-legend">
        {URUTAN.map((k) => (
          <li key={k}>
            <span
              className="dss-legend-key"
              style={{ background: TINGKAT[k].warna }}
              aria-hidden="true"
            />
            {TINGKAT[k].label}
            <strong>{d.jumlah_penilaian[k] ?? 0}</strong>
            {d.persen_penilaian[k] < 9 && (
              <small>{persen(d.persen_penilaian[k])}</small>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}

/** Bar horizontal satu seri (satu warna), nilai di ujung bar. */
function DistribusiHambatan({ d }: { d: Dashboard }) {
  const maks = Math.max(1, ...d.hambatan.map((h) => h.jumlah));
  if (!d.hambatan.length)
    return <p className="empty-note">Belum ada hambatan terdeteksi.</p>;
  return (
    <ul className="hbars">
      {d.hambatan.map((h, i) => (
        <li
          key={h.kelas}
          tabIndex={0}
          title={`${KELAS_LABEL[h.kelas] ?? h.kelas}: ${h.jumlah} temuan`}
        >
          <span className="hbar-label">{KELAS_LABEL[h.kelas] ?? h.kelas}</span>
          <span className="hbar-track">
            <span
              className="hbar-fill"
              style={
                {
                  width: `${(h.jumlah / maks) * 100}%`,
                  "--i": i,
                } as CSSProperties
              }
            />
            <span className="hbar-value">{h.jumlah}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}

/** Kolom jumlah laporan per periode + garis rata-rata skor di grafik terpisah (tanpa dua sumbu-y). */
function Tren({ data, bulanan }: { data: Periode[]; bulanan: boolean }) {
  const [aktif, setAktif] = useState<number | null>(null);
  const maks = Math.max(1, ...data.map((p) => p.laporan));
  const label = (p: Periode) =>
    bulanan
      ? BULAN.format(new Date(p.periode))
      : TGL.format(new Date(p.periode));
  const W = 100 / data.length;
  const titik = data
    .map((p, i) =>
      p.rata_skor == null ? null : `${(i + 0.5) * W},${100 - p.rata_skor}`,
    )
    .filter(Boolean);
  const terakhir = [...data].reverse().find((p) => p.rata_skor != null);
  return (
    <div className="tren" onPointerLeave={() => setAktif(null)}>
      <div className="tren-sub">Laporan masuk</div>
      <div
        className="cols"
        role="img"
        aria-label={data
          .map((p) => `${label(p)}: ${p.laporan} laporan`)
          .join(", ")}
      >
        {data.map((p, i) => (
          <div
            key={p.periode}
            className={`col${aktif === i ? " on" : ""}`}
            tabIndex={0}
            onPointerEnter={() => setAktif(i)}
            onFocus={() => setAktif(i)}
            onBlur={() => setAktif(null)}
          >
            <div
              className="col-fill"
              style={
                {
                  height: `${(p.laporan / maks) * 100}%`,
                  "--i": i,
                } as CSSProperties
              }
            />
          </div>
        ))}
      </div>
      <div className="cols-axis">
        {data.map((p, i) => (
          <span key={p.periode}>
            {i % 2 === data.length % 2 ? label(p) : ""}
          </span>
        ))}
      </div>
      <div className="tren-sub">
        Rata-rata skor aksesibilitas
        {terakhir && (
          <strong> · terakhir {Math.round(terakhir.rata_skor!)}</strong>
        )}
      </div>
      <svg
        className="line"
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        aria-hidden="true"
      >
        {[25, 50, 75].map((y) => (
          <line
            key={y}
            x1="0"
            x2="100"
            y1={100 - y}
            y2={100 - y}
            className="grid"
          />
        ))}
        <polyline points={titik.join(" ")} vectorEffect="non-scaling-stroke" />
        {aktif != null && (
          <line
            x1={(aktif + 0.5) * W}
            x2={(aktif + 0.5) * W}
            y1="0"
            y2="100"
            className="cross"
          />
        )}
      </svg>
      {aktif != null && (
        <div
          className="tip"
          role="status"
          style={{
            left: `${Math.min(80, Math.max(0, (aktif + 0.5) * W - 10))}%`,
          }}
        >
          <small>
            {bulanan ? "Bulan" : "Minggu"} {label(data[aktif])}
          </small>
          <div>
            <strong>{data[aktif].laporan}</strong> laporan
          </div>
          <div>
            <strong>
              {data[aktif].rata_skor == null
                ? "—"
                : Math.round(data[aktif].rata_skor!)}
            </strong>{" "}
            rata-rata skor
          </div>
        </div>
      )}
      <details className="table-view">
        <summary>Lihat sebagai tabel</summary>
        <table>
          <thead>
            <tr>
              <th>Periode</th>
              <th>Laporan</th>
              <th>Rata-rata skor</th>
            </tr>
          </thead>
          <tbody>
            {data.map((p) => (
              <tr key={p.periode}>
                <td>{label(p)}</td>
                <td>{p.laporan}</td>
                <td>{p.rata_skor ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  );
}

function TindakLanjut({
  ruas,
  onSelesai,
}: {
  ruas: Dashboard["prioritas"][number] | null;
  onSelesai: (p: string) => void;
}) {
  const [catatan, setCatatan] = useState("");
  const [galat, setGalat] = useState<string | null>(null);
  const kirim = async () => {
    try {
      const r = await getJson<{ laporan: number }>(
        `/admin/segments/${ruas!.segment_id}/tindak-lanjut`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ catatan }),
        },
      );
      setCatatan("");
      onSelesai(
        `${r.laporan} laporan di ${namaRuas(ruas!)} ditandai ditindaklanjuti; pelapor diberi notifikasi.`,
      );
    } catch (e) {
      setGalat((e as Error).message);
    }
  };
  return (
    <Dialog
      open={!!ruas}
      onClose={() => onSelesai("")}
      title="Tandai ditindaklanjuti"
      actions={
        <>
          <button type="button" className="btn" onClick={() => onSelesai("")}>
            Batal
          </button>
          <button
            type="button"
            className="btn btn-dark"
            disabled={catatan.trim().length < 3}
            onClick={kirim}
          >
            Simpan
          </button>
        </>
      }
    >
      <p>
        {ruas && namaRuas(ruas)}: semua laporan aktif di ruas ini ditandai, dan
        pelapornya mendapat notifikasi.
      </p>
      <label className="field">
        <span>Catatan tindak lanjut</span>
        <textarea
          rows={3}
          maxLength={300}
          value={catatan}
          onChange={(e) => setCatatan(e.target.value)}
          placeholder="Contoh: Dijadwalkan penertiban parkir minggu depan"
        />
      </label>
      {galat && (
        <p className="err" role="alert">
          {galat}
        </p>
      )}
    </Dialog>
  );
}

export default function StatisticsPage() {
  const { user } = useSession();
  const admin = !!user && ["admin", "super_admin"].includes(user.role ?? "");
  const [profil, setProfil] = useState<Profil>("kursi_roda");
  const [bulanan, setBulanan] = useState(false);
  const [ulang, setUlang] = useState(0);
  const { data: d, error } = useApi<Dashboard>(
    `/dashboard?profil=${profil}&u=${ulang}`,
    30_000,
  );
  const [pilih, setPilih] = useState<Dashboard["prioritas"][number] | null>(
    null,
  );
  const [pesan, setPesan] = useState<string | null>(null);

  const unduhCsv = async () => {
    const res = await apiFetch("/admin/export/laporan.csv");
    if (!res.ok) return setPesan(await pesanGalat(res));
    const url = URL.createObjectURL(await res.blob());
    const a = Object.assign(document.createElement("a"), {
      href: url,
      download: `laporan-jalurkita-${new Date().toISOString().slice(0, 10)}.csv`,
    });
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="dss">
      <div className="dss-head">
        <div>
          <h1 className="page-title">Dashboard pemerintah</h1>
          <p className="page-sub">
            Prioritas perbaikan trotoar dari laporan warga.{" "}
            {d && <span className="print-only">Dicetak {new Date().toLocaleString("id-ID")}.</span>}
          </p>
        </div>
        <div className="dss-actions no-print">
          <button type="button" className="btn" onClick={() => window.print()}>
            Cetak / PDF
          </button>
          {admin && (
            <button type="button" className="btn btn-dark" onClick={unduhCsv}>
              Unduh CSV
            </button>
          )}
        </div>
      </div>

      <div className="dss-filter no-print">
        <div
          className="segmented"
          role="tablist"
          aria-label="Kelompok pengguna untuk skor ruas"
        >
          {(Object.keys(PROFIL_LABEL) as Profil[]).map((p) => (
            <button
              key={p}
              type="button"
              role="tab"
              aria-selected={profil === p}
              className={profil === p ? "on" : ""}
              onClick={() => setProfil(p)}
            >
              {PROFIL_LABEL[p].replace("Pejalan kaki umum", "Umum")}
            </button>
          ))}
        </div>
      </div>

      {pesan && (
        <div className="banner banner-info" role="status">
          {pesan}
        </div>
      )}
      {error && (
        <div className="empty-state" role="alert">
          <div className="empty-state-icon" aria-hidden="true">
            !
          </div>
          <h2>Dashboard gagal dimuat</h2>
          <p>{error}</p>
          <button
            type="button"
            className="btn btn-dark"
            onClick={() => setUlang((n) => n + 1)}
          >
            Coba lagi
          </button>
        </div>
      )}
      {!d && !error && (
        <div
          className="skeleton dss-skeleton"
          aria-busy="true"
          aria-label="Memuat dashboard"
        />
      )}

      {d && (
        <>
          <div className="grid-auto">
            {[
              {
                label: "Total laporan",
                v: formatNumber(d.total),
                sub: `${d.hari_ini} hari ini`,
              },
              {
                label: "Rata-rata skor",
                v: d.rata_skor == null ? "—" : Math.round(d.rata_skor),
                sub: "laporan dinilai",
              },
              {
                label: "Ruas sulit / tidak layak",
                v: d.ruas_kritis,
                sub: `dari ${d.ruas_diaudit} ruas diaudit`,
              },
              {
                label: "Sudah ditindaklanjuti",
                v: d.ditindaklanjuti,
                sub: `${d.verifikasi} menunggu verifikasi`,
              },
            ].map((m, i) => (
              <Reveal key={m.label} className="card" delay={i * 60}>
                <div className="metric-label">{m.label}</div>
                <div className="metric">{m.v}</div>
                <small className="metric-sub">{m.sub}</small>
              </Reveal>
            ))}
          </div>

          <Reveal className="card">
            <h2 className="chart-title">
              Kondisi trotoar dari {d.dinilai} laporan dinilai
            </h2>
            {d.dinilai ? (
              <SebaranPenilaian d={d} />
            ) : (
              <p className="empty-note">Belum ada laporan yang dinilai.</p>
            )}
          </Reveal>

          <Reveal className="card scroll-x">
            <h2 className="chart-title">
              10 ruas prioritas perbaikan · {PROFIL_LABEL[profil].toLowerCase()}
            </h2>
            <p className="photo-meta">
              Prioritas = (100 − skor) × (1 + ln(1 + laporan + konfirmasi
              warga)).
            </p>
            {d.prioritas.length === 0 ? (
              <p className="empty-note">
                Tidak ada ruas di bawah skor aman untuk kelompok ini.
              </p>
            ) : (
              <table className="prio">
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Foto</th>
                    <th>Ruas</th>
                    <th>Skor</th>
                    <th>Hambatan utama</th>
                    <th>Ringkasan AI</th>
                    <th>Warga</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {d.prioritas.map((r, i) => (
                    <tr key={r.segment_id}>
                      <td>{i + 1}</td>
                      <td>
                        {r.report_id && (
                          // eslint-disable-next-line @next/next/no-img-element -- foto dari API, sudah thumbnail 480 px
                          <img
                            src={fotoUrl(r.report_id, true)}
                            alt=""
                            width={72}
                            height={54}
                            loading="lazy"
                            className="prio-foto"
                          />
                        )}
                      </td>
                      <td>
                        {r.report_id ? (
                          <Link href={`/laporan/${r.report_id}`}>
                            {namaRuas(r)}
                          </Link>
                        ) : (
                          namaRuas(r)
                        )}
                        <span className="cell-sub">{r.kota}</span>
                      </td>
                      <td>
                        <ScoreBadge score={Math.round(r.skor)} />
                        <span className="cell-sub">
                          {TINGKAT[r.kategori].label}
                        </span>
                      </td>
                      <td>
                        {r.hambatan
                          ?.map((k) => KELAS_LABEL[k] ?? k)
                          .join(", ") ?? "—"}
                      </td>
                      <td className="prio-ringkas">{r.ringkasan ?? "—"}</td>
                      <td>{r.laporan + r.konfirmasi}</td>
                      <td>
                        {r.tindak_lanjut_pada ? (
                          <span className="chip chip-sm chip-safe">
                            Ditindaklanjuti
                          </span>
                        ) : admin ? (
                          <button
                            type="button"
                            className="btn btn-sm no-print"
                            onClick={() => setPilih(r)}
                          >
                            Tindak lanjut
                          </button>
                        ) : (
                          <span className="chip chip-sm">Belum</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Reveal>

          <div className="row stats-row">
            <Reveal className="card stats-card">
              <h2 className="chart-title">Hambatan paling sering ditemukan</h2>
              <DistribusiHambatan d={d} />
            </Reveal>
            <Reveal className="card stats-card">
              <h2 className="chart-title">Distribusi penilaian</h2>
              <SebaranPenilaian d={d} />
            </Reveal>
            <Reveal className="card stats-card">
              <div className="chart-head">
                <h2 className="chart-title">
                  Tren {bulanan ? "12 bulan" : "12 minggu"} terakhir
                </h2>
                <div
                  className="segmented segmented-sm no-print"
                  role="tablist"
                  aria-label="Periode tren"
                >
                  <button
                    type="button"
                    role="tab"
                    aria-selected={!bulanan}
                    className={!bulanan ? "on" : ""}
                    onClick={() => setBulanan(false)}
                  >
                    Mingguan
                  </button>
                  <button
                    type="button"
                    role="tab"
                    aria-selected={bulanan}
                    className={bulanan ? "on" : ""}
                    onClick={() => setBulanan(true)}
                  >
                    Bulanan
                  </button>
                </div>
              </div>
              <Tren
                data={bulanan ? d.tren_bulanan : d.tren_mingguan}
                bulanan={bulanan}
              />
            </Reveal>
          </div>

          <Reveal className="card scroll-x">
            <h2 className="chart-title">Per wilayah</h2>
            <table>
              <thead>
                <tr>
                  <th>Wilayah</th>
                  <th>Laporan</th>
                  <th>Rata-rata skor</th>
                  <th>Sulit / tidak layak</th>
                </tr>
              </thead>
              <tbody>
                {d.wilayah.map((w) => (
                  <tr key={w.wilayah}>
                    <td style={{ textTransform: "capitalize" }}>{w.wilayah}</td>
                    <td>{w.laporan}</td>
                    <td>
                      {w.rata_skor == null ? (
                        "—"
                      ) : (
                        <ScoreBadge score={Math.round(w.rata_skor)} />
                      )}
                    </td>
                    <td>{w.kritis}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!d.per_kecamatan_tersedia && (
              <p className="photo-meta">
                Rincian per kecamatan muncul setelah batas administrasi
                kecamatan diimpor.
              </p>
            )}
          </Reveal>
        </>
      )}

      <TindakLanjut
        ruas={pilih}
        onSelesai={(p) => {
          setPilih(null);
          if (p) {
            setPesan(p);
            setUlang((n) => n + 1);
          }
        }}
      />
    </div>
  );
}
