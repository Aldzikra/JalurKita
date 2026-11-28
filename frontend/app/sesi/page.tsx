"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Dialog } from "@/components/Dialog";
import { Icon } from "@/components/Icon";
import { Reveal } from "@/components/Motion";
import { useSession } from "@/components/Session";
import { WajibMasuk } from "@/components/WajibMasuk";
import { getJson, useApi, waktuRelatif } from "@/lib/api";

type Sesi = {
  id: string;
  perangkat: string;
  ip: string;
  dibuat: string;
  terakhir_dipakai: string;
  perangkat_ini: boolean;
};

const TANGGAL = new Intl.DateTimeFormat("id-ID", { dateStyle: "medium", timeStyle: "short" });

function DaftarSesi() {
  const router = useRouter();
  const { logout, logoutSemua } = useSession();
  const [ulang, setUlang] = useState(0);
  const { data, error } = useApi<Sesi[]>(`/auth/sessions?u=${ulang}`);
  const [tanya, setTanya] = useState(false);

  const cabut = async (id: string) => {
    await getJson(`/auth/sessions/${id}`, { method: "DELETE" });
    setUlang((n) => n + 1);
  };

  return (
    <>
      <Link href="/profil" className="back-link">
        ← Profil
      </Link>
      <h1 className="page-title">Sesi & perangkat</h1>
      <p className="page-lead">Perangkat yang sedang masuk ke akunmu. Cabut yang tidak kamu kenali.</p>
      {error && <p className="err">{error}</p>}

      <div className="session-list">
        {!data && [0, 1].map((i) => <div key={i} className="card skeleton" style={{ height: 88 }} />)}
        {data?.map((s, i) => (
          <Reveal as="article" key={s.id} className="card session-item" delay={i * 60}>
            <div className="session-icon" aria-hidden="true">
              <Icon nama={/android|iphone|ipad/i.test(s.perangkat) ? "hp" : "laptop"} />
            </div>
            <div className="session-main">
              <strong>
                {s.perangkat} {s.perangkat_ini && <span className="chip chip-sm chip-primary">Perangkat ini</span>}
              </strong>
              <small>
                Masuk {TANGGAL.format(new Date(s.dibuat))} · aktif {waktuRelatif(s.terakhir_dipakai)} · IP {s.ip}
              </small>
            </div>
            {s.perangkat_ini ? (
              <button
                type="button"
                className="btn btn-outline btn-sm"
                onClick={async () => {
                  await logout();
                  router.push("/masuk");
                }}
              >
                Keluar
              </button>
            ) : (
              <button type="button" className="btn btn-danger btn-sm" onClick={() => cabut(s.id)}>
                Cabut
              </button>
            )}
          </Reveal>
        ))}
      </div>

      <div className="card danger-zone">
        <div>
          <strong>Keluar dari semua perangkat</strong>
          <small>Semua sesi dicabut seketika, termasuk perangkat ini. Gunakan bila akunmu terasa disalahgunakan.</small>
        </div>
        <button type="button" className="btn btn-danger" onClick={() => setTanya(true)}>
          Keluar dari semua perangkat
        </button>
      </div>

      <Dialog
        open={tanya}
        onClose={() => setTanya(false)}
        title="Keluar dari semua perangkat?"
        icon={<Icon nama="keluar" />}
        actions={
          <>
            <button type="button" className="btn btn-text" onClick={() => setTanya(false)}>
              Batal
            </button>
            <button
              type="button"
              className="btn btn-danger"
              onClick={async () => {
                await logoutSemua();
                router.push("/masuk");
              }}
            >
              Keluar semua
            </button>
          </>
        }
      >
        Kamu perlu masuk lagi di setiap perangkat.
      </Dialog>
    </>
  );
}

export default function SesiPage() {
  return (
    <WajibMasuk>
      <DaftarSesi />
    </WajibMasuk>
  );
}
