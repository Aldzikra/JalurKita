"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type ChangeEvent, type CSSProperties, type FormEvent } from "react";
import { Dialog } from "@/components/Dialog";
import { useSession } from "@/components/Session";
import { KELAS_LABEL, apiFetch } from "@/lib/api";

const MAX_BYTES = 10 * 1024 * 1024;
// sama dengan KONDISI_PELAPOR di backend; dikelompokkan agar mudah dipilih
const KELOMPOK_KONDISI: { judul: string; kelas: string[] }[] = [
  { judul: "Halangan", kelas: ["motor_parkir", "pkl", "konstruksi", "sampah", "lubang_rusak"] },
  {
    judul: "Sulit diakses",
    kelas: ["curb_tinggi", "curb_ramp_tidak_ada", "lebar_sempit", "trotoar_terputus", "penghalang_permanen"],
  },
  { judul: "Fasilitas yang ada", kelas: ["guiding_block", "curb_ramp"] },
];

type Lokasi = { lat: string; lon: string; info: string };

export default function UploadPage() {
  const router = useRouter();
  const { user } = useSession();
  const [file, setFile] = useState<File | null>(null);
  const [photoUrl, setPhotoUrl] = useState<string | null>(null);
  const [rasio, setRasio] = useState(4 / 3);
  const [lokasi, setLokasi] = useState<Lokasi>({ lat: "", lon: "", info: "Mencari lokasi…" });
  const [namaJalan, setNamaJalan] = useState("");
  const [kondisi, setKondisi] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [mengirim, setMengirim] = useState(false);
  const [duplikat, setDuplikat] = useState<{ pesan: string; id: string } | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const cariLokasi = () => {
    if (!navigator.geolocation) {
      setLokasi((l) => ({ ...l, info: "Perangkat tidak mendukung GPS; isi koordinat manual." }));
      return;
    }
    setLokasi((l) => ({ ...l, info: "Mencari lokasi…" }));
    navigator.geolocation.getCurrentPosition(
      (p) =>
        setLokasi({
          lat: p.coords.latitude.toFixed(6),
          lon: p.coords.longitude.toFixed(6),
          info: `GPS perangkat · akurasi ±${Math.round(p.coords.accuracy)} m`,
        }),
      () => setLokasi((l) => ({ ...l, info: "Izin lokasi ditolak; isi koordinat manual." })),
      { enableHighAccuracy: true, timeout: 10_000 },
    );
  };

  // eslint-disable-next-line react-hooks/set-state-in-effect -- minta GPS sekali saat halaman dibuka (API browser)
  useEffect(cariLokasi, []);
  useEffect(() => () => void (photoUrl && URL.revokeObjectURL(photoUrl)), [photoUrl]);

  const pilihFoto = (event: ChangeEvent<HTMLInputElement>) => {
    const f = event.target.files?.[0];
    event.target.value = "";
    if (!f) return;
    if (!["image/jpeg", "image/png"].includes(f.type)) return setError("Foto harus JPEG atau PNG.");
    if (f.size > MAX_BYTES) return setError("Ukuran foto maksimal 10 MB.");
    setError(null);
    const url = URL.createObjectURL(f);
    const img = new Image();
    img.onload = () => setRasio(img.naturalWidth / img.naturalHeight);
    img.src = url;
    setFile(f);
    setPhotoUrl(url);
  };

  const kirim = async (e: FormEvent) => {
    e.preventDefault();
    if (!file) return setError("Ambil atau pilih foto trotoar dulu.");
    const lat = Number(lokasi.lat);
    const lon = Number(lokasi.lon);
    if (!lokasi.lat || !lokasi.lon || Number.isNaN(lat) || Number.isNaN(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180)
      return setError("Lokasi belum valid. Izinkan GPS atau isi lintang dan bujur.");
    setError(null);
    setMengirim(true);
    const form = new FormData();
    form.append("foto", file);
    form.append("lat", String(lat));
    form.append("lon", String(lon));
    // identitas pelapor diambil server dari JWT (apiFetch), tidak pernah dikirim sebagai field
    if (namaJalan.trim()) form.append("road_name", namaJalan.trim());
    kondisi.forEach((k) => form.append("kondisi", k));
    try {
      const res = await apiFetch("/reports", { method: "POST", body: form });
      const body = await res.json().catch(() => ({}));
      if (res.status === 409 && body.duplikat) {
        setDuplikat({ pesan: body.detail, id: body.report_id });
      } else if (!res.ok) {
        setError(body.detail ?? `Gagal mengirim laporan (${res.status}).`);
      } else {
        router.push(`/laporan/${body.report_id}?baru=1`); // halaman analisis mengikuti status secara langsung
        return;
      }
    } catch {
      setError("Tidak bisa terhubung ke server JalurKita.");
    }
    setMengirim(false);
  };

  return (
    <>
      <h1 className="page-title">Unggah laporan</h1>
      <p className="page-lead">
        Foto, lokasi, dan nama jalan sudah cukup. AI menilai fotonya; tandai kondisi yang terlihat agar penilaian lebih
        akurat (ditinjau relawan).
      </p>

      <form className="upload-grid" onSubmit={kirim} noValidate>
        <section className="card upload-photo-card" aria-label="Foto trotoar">
          <div
            className={`photo${photoUrl ? " has-photo" : ""}`}
            style={photoUrl ? ({ backgroundImage: `url(${photoUrl})`, "--r": rasio } as CSSProperties) : undefined}
          >
            {!photoUrl && (
              <>
                <div className="photo-bg" />
                <div className="photo-walk" />
                <div className="photo-path" />
              </>
            )}
            <div className={`overlay${photoUrl ? " overlay-soft" : ""}`}>
              {!photoUrl && <div className="overlay-title">Foto trotoar dari dekat</div>}
              <button type="button" className="btn btn-yellow" onClick={() => fileInputRef.current?.click()}>
                {photoUrl ? "Ganti foto" : "Ambil foto"}
              </button>
              <input
                ref={fileInputRef}
                type="file"
                accept="image/jpeg,image/png"
                capture="environment"
                className="file-input"
                onChange={pilihFoto}
                tabIndex={-1}
                aria-hidden="true"
              />
            </div>
          </div>
          <p className="photo-meta">
            Wajah dan plat nomor diburamkan otomatis sebelum foto disimpan. JPEG/PNG, maksimal 10 MB.
          </p>
        </section>

        <section className="card upload-form-card" aria-label="Detail laporan">
          <div className="form-section">
            <h2 className="card-title">Lokasi</h2>
            <div className="loc-fields">
              <label className="field">
                <span>Lintang</span>
                <input inputMode="decimal" value={lokasi.lat} onChange={(e) => setLokasi({ ...lokasi, lat: e.target.value })} />
              </label>
              <label className="field">
                <span>Bujur</span>
                <input inputMode="decimal" value={lokasi.lon} onChange={(e) => setLokasi({ ...lokasi, lon: e.target.value })} />
              </label>
              <button type="button" className="btn btn-outline btn-sm" onClick={cariLokasi}>
                Pakai lokasi saya
              </button>
            </div>
            <p className="photo-meta">{lokasi.info}</p>
            <label className="field">
              <span>Nama jalan</span>
              <input
                value={namaJalan}
                maxLength={120}
                placeholder="Contoh: Jln. Dago"
                onChange={(e) => setNamaJalan(e.target.value)}
              />
            </label>
          </div>

          <fieldset className="form-section kondisi-set">
            <legend className="card-title">Kondisi yang terlihat (opsional)</legend>
            {KELOMPOK_KONDISI.map((g) => (
              <div key={g.judul} className="kondisi-group">
                <span className="label-sm">{g.judul}</span>
                <div className="chip-row">
                  {g.kelas.map((k) => {
                    const on = kondisi.includes(k);
                    return (
                      <button
                        key={k}
                        type="button"
                        className={`chip kondisi-chip${on ? " on" : ""}`}
                        aria-pressed={on}
                        onClick={() => setKondisi(on ? kondisi.filter((x) => x !== k) : [...kondisi, k])}
                      >
                        {on && <span aria-hidden="true">✓ </span>}
                        {KELAS_LABEL[k]}
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </fieldset>

          {error && (
            <p className="err" role="alert">
              {error}
            </p>
          )}
          <button type="submit" className="btn btn-dark btn-block" disabled={mengirim}>
            {mengirim ? "Mengirim…" : "Kirim & analisis"}
          </button>
          {!user && <p className="photo-meta">Kamu mengirim sebagai warga anonim. Masuk untuk mengumpulkan poin.</p>}
        </section>
      </form>

      <Dialog
        open={!!duplikat}
        onClose={() => setDuplikat(null)}
        title="Laporan serupa sudah ada"
        icon="✓"
        actions={
          <>
            <button type="button" className="btn btn-text" onClick={() => setDuplikat(null)}>
              Tutup
            </button>
            <button type="button" className="btn btn-dark" onClick={() => duplikat && router.push(`/laporan/${duplikat.id}`)}>
              Lihat laporan tersebut
            </button>
          </>
        }
      >
        {duplikat?.pesan}
      </Dialog>
    </>
  );
}
