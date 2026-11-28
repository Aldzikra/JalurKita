"""Autentikasi & otorisasi JalurKita.

- Password: Argon2id (argon2-cffi).
- Access token: JWT HS256, 15 menit, klaim iss/sub/sid/role/exp/iat; dikirim di header
  Authorization dan hanya disimpan di memori browser.
- Refresh token: acak 256-bit, 7 hari, di cookie httpOnly + SameSite=Strict; DB hanya
  menyimpan hash SHA-256. Dirotasi setiap dipakai; token lama yang dipakai ulang (dicuri)
  mencabut sesinya. Setiap login = satu baris `sesi` (per perangkat).
- Middleware `pasang_identitas` memvalidasi signature, kedaluwarsa, dan issuer lalu menaruh
  klaim di request.state; dependency `wajib_login` / `butuh_peran` memastikan sesinya masih
  aktif di DB (logout langsung berlaku) dan menaruh pengguna di request.state.user.
- Login dibatasi: 5 gagal per email / 15 menit (kunci sementara), 30 percobaan per IP / 15 menit.
"""

import hashlib
import logging
import os
import re
import secrets
import time
import uuid
from dataclasses import dataclass

import jwt
import psycopg
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from psycopg.rows import dict_row

from app.pantau import samarkan_email
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

log = logging.getLogger("jalurkita.auth")

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://jalurkita:jalurkita@db:5432/jalurkita")
ISSUER = "jalurkita"
ALGORITMA = "HS256"
ACCESS_TTL = 15 * 60
REFRESH_TTL = 7 * 24 * 3600
COOKIE = "jk_refresh"
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false") == "true"  # wajib true di HTTPS/produksi
PERCAYA_PROXY = os.getenv("TRUST_PROXY", "false") == "true"  # true bila di belakang proxy Next/nginx
MAKS_GAGAL_EMAIL = 5
MAKS_PERCOBAAN_IP = 30
JENDELA_MENIT = 15
GRASI_ROTASI_DETIK = 10  # dua tab me-refresh bersamaan tidak dianggap pencurian

PERAN = ("citizen", "volunteer", "admin", "super_admin", "petugas")
RELAWAN_KE_ATAS = ("volunteer", "admin", "super_admin")
ADMIN_KE_ATAS = ("admin", "super_admin")
EMAIL = r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$"

SECRET = os.getenv("JWT_SECRET", "")
if len(SECRET) < 32:
    if os.getenv("ENV") == "production":
        raise RuntimeError("JWT_SECRET wajib diisi (min. 32 karakter) di produksi")
    log.warning("JWT_SECRET belum diset: memakai kunci acak sementara, semua sesi hilang saat restart")
    SECRET = secrets.token_hex(32)

# Argon2id eksplisit = profil RFC 9106 "low memory" (t=3, m=64 MiB, p=4); hash lama otomatis di-rehash saat login
_hasher = PasswordHasher(time_cost=3, memory_cost=64 * 1024, parallelism=4, hash_len=32, salt_len=16)
_HASH_PALSU = _hasher.hash(secrets.token_hex(16))  # agar waktu respons email tak dikenal = email dikenal

router = APIRouter(prefix="/v1/auth", tags=["auth"])


# ---------- util ----------


def hash_password(pw: str) -> str:
    return _hasher.hash(pw)


def cek_password(hash_: str | None, pw: str) -> bool:
    try:
        return _hasher.verify(hash_ or _HASH_PALSU, pw) and bool(hash_)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def _sha(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


def ip_klien(request: Request) -> str:
    if PERCAYA_PROXY and (xff := request.headers.get("x-forwarded-for")):
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "?"


def nama_perangkat(ua: str | None) -> str:
    """'Chrome di Windows' dari User-Agent (cukup untuk daftar sesi, bukan fingerprinting)."""
    ua = ua or ""
    browser = next(
        (n for p, n in (("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"),
                        ("Safari/", "Safari")) if p in ua),
        "Browser lain",
    )
    os_ = next(
        (n for p, n in (("Android", "Android"), ("iPhone", "iPhone"), ("iPad", "iPad"), ("Windows", "Windows"),
                        ("Mac OS", "macOS"), ("Linux", "Linux")) if p in ua),
        "perangkat lain",
    )
    return f"{browser} di {os_}"


def audit(conn: psycopg.Connection, request: Request | None, user_id, aksi: str, target: str | None = None,
          **detail) -> None:
    conn.execute(
        "INSERT INTO audit_log (user_id, aksi, target, ip, perangkat, detail) VALUES (%s, %s, %s, %s, %s, %s)",
        (user_id, aksi, target, ip_klien(request) if request else None,
         nama_perangkat(request.headers.get("user-agent")) if request else None, Jsonb(detail) if detail else None),
    )


def buat_access(user_id, role: str, sid) -> str:
    now = int(time.time())
    return jwt.encode(
        {"iss": ISSUER, "sub": str(user_id), "sid": str(sid), "role": role, "typ": "access",
         "iat": now, "exp": now + ACCESS_TTL},
        SECRET,
        algorithm=ALGORITMA,
    )


def _pasang_cookie(resp: Response, token: str) -> None:
    resp.set_cookie(COOKIE, token, max_age=REFRESH_TTL, httponly=True, secure=COOKIE_SECURE, samesite="strict",
                    path="/")


def _hapus_cookie(resp: Response) -> None:
    resp.delete_cookie(COOKIE, path="/", httponly=True, secure=COOKIE_SECURE, samesite="strict")


def _sesi_baru(conn: psycopg.Connection, user_id, request: Request) -> tuple[str, uuid.UUID]:
    token = secrets.token_urlsafe(32)
    (sid,) = conn.execute(
        "INSERT INTO sesi (user_id, refresh_hash, perangkat, ip, kedaluwarsa) "
        "VALUES (%s, %s, %s, %s, now() + make_interval(secs => %s)) RETURNING id",
        (user_id, _sha(token), nama_perangkat(request.headers.get("user-agent")), ip_klien(request), REFRESH_TTL),
    ).fetchone()
    return token, sid


def _respons_token(resp: Response, user_id, role: str, sid, refresh: str | None) -> dict:
    if refresh:
        _pasang_cookie(resp, refresh)
    resp.headers["Cache-Control"] = "no-store"
    return {"access_token": buat_access(user_id, role, sid), "token_type": "bearer", "expires_in": ACCESS_TTL}


# ---------- middleware & dependency ----------


async def pasang_identitas(request: Request, call_next):
    """Middleware: validasi JWT (signature, exp, iss) bila ada; simpan klaim / galat di request.state."""
    request.state.klaim = None
    request.state.galat_auth = None
    request.state.user = None
    h = request.headers.get("authorization", "")
    if h.lower().startswith("bearer "):
        try:
            klaim = jwt.decode(h[7:], SECRET, algorithms=[ALGORITMA], issuer=ISSUER,
                               options={"require": ["exp", "iat", "iss", "sub", "sid"]})
            if klaim.get("typ") != "access":
                raise jwt.InvalidTokenError("bukan access token")
            request.state.klaim = klaim
        except jwt.ExpiredSignatureError:
            request.state.galat_auth = "Sesi kedaluwarsa"
        except jwt.InvalidTokenError:
            request.state.galat_auth = "Token tidak valid"
    return await call_next(request)


@dataclass
class Saya:
    id: uuid.UUID
    role: str
    sid: uuid.UUID


def _401(pesan: str) -> HTTPException:
    return HTTPException(401, pesan, headers={"WWW-Authenticate": "Bearer"})


def pengguna_opsional(request: Request) -> Saya | None:
    """Identitas dari JWT bila ada. Token rusak/kedaluwarsa → 401 (klien me-refresh), bukan anonim."""
    if request.state.galat_auth:
        raise _401(request.state.galat_auth)
    k = request.state.klaim
    if not k:
        return None
    # sesi harus masih aktif & peran diambil terbaru dari DB (pencabutan/ubah peran langsung berlaku)
    with psycopg.connect(DATABASE_URL) as conn:
        row = conn.execute(
            "SELECT u.role FROM sesi s JOIN users u ON u.id = s.user_id "
            "WHERE s.id = %s AND s.user_id = %s AND s.dicabut IS NULL AND s.kedaluwarsa > now()",
            (k["sid"], k["sub"]),
        ).fetchone()
    if not row:
        raise _401("Sesi telah berakhir, silakan masuk kembali")
    request.state.user = Saya(uuid.UUID(k["sub"]), row[0], uuid.UUID(k["sid"]))
    return request.state.user


def wajib_login(saya: Saya | None = Depends(pengguna_opsional)) -> Saya:
    if not saya:
        raise _401("Silakan masuk terlebih dahulu")
    return saya


def butuh_peran(*peran: str):
    def cek(saya: Saya = Depends(wajib_login)) -> Saya:
        if saya.role not in peran:
            raise HTTPException(403, "Akses ditolak untuk peran ini")
        return saya

    return cek


# ---------- endpoint ----------


class Daftar(BaseModel):
    email: str = Field(pattern=EMAIL, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=80)


class Masuk(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)


def _batas(conn: psycopg.Connection, email: str, ip: str) -> None:
    gagal_email, semua_ip = conn.execute(
        "SELECT count(*) FILTER (WHERE lower(email) = %(e)s AND NOT berhasil), count(*) FILTER (WHERE ip = %(ip)s) "
        "FROM percobaan_login WHERE waktu > now() - make_interval(mins => %(m)s)",
        {"e": email, "ip": ip, "m": JENDELA_MENIT},
    ).fetchone()
    if gagal_email >= MAKS_GAGAL_EMAIL or semua_ip >= MAKS_PERCOBAAN_IP:
        raise HTTPException(429, f"Terlalu banyak percobaan masuk. Coba lagi dalam {JENDELA_MENIT} menit.",
                            headers={"Retry-After": str(JENDELA_MENIT * 60)})


@router.post("/register", status_code=201)
def register(body: Daftar, request: Request, response: Response):
    email = body.email.strip().lower()
    ip = ip_klien(request)
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        (baru,) = conn.execute(
            "SELECT count(*) FROM audit_log WHERE aksi = 'auth.register' AND ip = %s AND waktu > now() - interval '1 hour'",
            (ip,),
        ).fetchone()
        if baru >= 10:
            raise HTTPException(429, "Terlalu banyak pendaftaran dari jaringan ini. Coba lagi nanti.")
        try:
            (uid,) = conn.execute(
                "INSERT INTO users (role, email, password_hash, full_name) VALUES ('citizen', %s, %s, %s) RETURNING id",
                (email, hash_password(body.password), body.full_name.strip()),
            ).fetchone()
        except psycopg.errors.UniqueViolation:
            raise HTTPException(409, "Email sudah terdaftar. Silakan masuk.") from None
        token, sid = _sesi_baru(conn, uid, request)
        audit(conn, request, uid, "auth.register")
    return _respons_token(response, uid, "citizen", sid, token)


@router.post("/login")
def login(body: Masuk, request: Request, response: Response):
    email = body.email.strip().lower()
    ip = ip_klien(request)
    # autocommit: percobaan gagal tetap tercatat walau respons berupa galat
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        _batas(conn, email, ip)
        row = conn.execute("SELECT id, password_hash, role FROM users WHERE lower(email) = %s", (email,)).fetchone()
        ok = cek_password(row[1] if row else None, body.password)
        conn.execute("INSERT INTO percobaan_login (email, ip, berhasil) VALUES (%s, %s, %s)", (email, ip, ok))
        if not ok:
            # email disamarkan: log & audit tidak boleh jadi daftar email yang bisa dipanen
            audit(conn, request, row[0] if row else None, "auth.login_gagal", email=samarkan_email(email))
            log.warning("login_gagal", extra={"email": samarkan_email(email), "ip": ip})
            raise HTTPException(401, "Email atau kata sandi salah")
        uid, hash_, role = row
        if _hasher.check_needs_rehash(hash_):
            conn.execute("UPDATE users SET password_hash = %s WHERE id = %s", (hash_password(body.password), uid))
        token, sid = _sesi_baru(conn, uid, request)
        audit(conn, request, uid, "auth.login")
    return _respons_token(response, uid, role, sid, token)


@router.post("/refresh")
def refresh(request: Request, response: Response):
    token = request.cookies.get(COOKIE)
    if not token:
        raise _401("Belum masuk")
    h = _sha(token)
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        row = conn.execute(
            "SELECT s.id, s.user_id, u.role, (s.dicabut IS NULL AND s.kedaluwarsa > now()) AS aktif "
            "FROM sesi s JOIN users u ON u.id = s.user_id WHERE s.refresh_hash = %s",
            (h,),
        ).fetchone()
        if not row:
            lama = conn.execute(
                "SELECT s.id, s.user_id, u.role, now() - s.terakhir_dipakai < make_interval(secs => %s) AS baru_saja "
                "FROM sesi s JOIN users u ON u.id = s.user_id "
                "WHERE s.hash_lama = %s AND s.dicabut IS NULL AND s.kedaluwarsa > now()",
                (GRASI_ROTASI_DETIK, h),
            ).fetchone()
            if lama and lama[3]:
                # tab lain baru saja merotasi: beri access token tanpa cookie baru
                return _respons_token(response, lama[1], lama[2], lama[0], None)
            if lama:
                # token lama dipakai lagi setelah rotasi → kemungkinan dicuri: cabut sesinya
                conn.execute("UPDATE sesi SET dicabut = now() WHERE id = %s", (lama[0],))
                audit(conn, request, lama[1], "auth.refresh_dipakai_ulang", str(lama[0]))
            _hapus_cookie(response)
            raise _401("Sesi tidak valid, silakan masuk kembali")
        sid, uid, role, aktif = row
        if not aktif:
            _hapus_cookie(response)
            raise _401("Sesi telah berakhir, silakan masuk kembali")
        baru = secrets.token_urlsafe(32)
        conn.execute(
            "UPDATE sesi SET hash_lama = refresh_hash, refresh_hash = %s, terakhir_dipakai = now(), "
            "kedaluwarsa = now() + make_interval(secs => %s), ip = %s WHERE id = %s",
            (_sha(baru), REFRESH_TTL, ip_klien(request), sid),
        )
    return _respons_token(response, uid, role, sid, baru)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response):
    """Keluar dari perangkat ini (cookie refresh dan/atau sesi di access token)."""
    token = request.cookies.get(COOKIE)
    sid = (request.state.klaim or {}).get("sid")
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        row = conn.execute(
            "UPDATE sesi SET dicabut = now() WHERE dicabut IS NULL AND (refresh_hash = %s OR id = %s::uuid) "
            "RETURNING user_id",
            (_sha(token) if token else None, sid),
        ).fetchone()
        if row:
            audit(conn, request, row[0], "auth.logout")
    _hapus_cookie(response)
    response.status_code = 204
    return response


@router.post("/logout-all", status_code=204)
def logout_semua(request: Request, response: Response, saya: Saya = Depends(wajib_login)):
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        n = conn.execute(
            "UPDATE sesi SET dicabut = now() WHERE user_id = %s AND dicabut IS NULL", (saya.id,)
        ).rowcount
        audit(conn, request, saya.id, "auth.logout_semua", jumlah=n)
    _hapus_cookie(response)
    response.status_code = 204
    return response


@router.get("/sessions")
def daftar_sesi(saya: Saya = Depends(wajib_login)):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        return conn.execute(
            "SELECT id, perangkat, ip, dibuat, terakhir_dipakai, id = %s AS perangkat_ini FROM sesi "
            "WHERE user_id = %s AND dicabut IS NULL AND kedaluwarsa > now() ORDER BY terakhir_dipakai DESC",
            (saya.sid, saya.id),
        ).fetchall()


@router.delete("/sessions/{sesi_id}", status_code=204)
def cabut_sesi(sesi_id: uuid.UUID, request: Request, saya: Saya = Depends(wajib_login)):
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        if not conn.execute(
            "UPDATE sesi SET dicabut = now() WHERE id = %s AND user_id = %s AND dicabut IS NULL", (sesi_id, saya.id)
        ).rowcount:
            raise HTTPException(404, "Sesi tidak ditemukan")
        audit(conn, request, saya.id, "auth.cabut_sesi", str(sesi_id))
    return Response(status_code=204)


class LupaPassword(BaseModel):
    email: str = Field(max_length=254)


@router.post("/forgot-password", status_code=202)
def lupa_password(body: LupaPassword):
    # Placeholder: pengiriman email belum ada. Respons sama untuk email terdaftar atau tidak
    # (tidak membocorkan keberadaan akun).
    if not re.match(EMAIL, body.email.strip()):
        raise HTTPException(422, "Email tidak valid")
    return {"detail": "Jika email terdaftar, tautan atur ulang kata sandi akan dikirim."}


@router.post("/reset-password", status_code=501)
def reset_password():
    raise HTTPException(501, "Atur ulang kata sandi belum tersedia")
