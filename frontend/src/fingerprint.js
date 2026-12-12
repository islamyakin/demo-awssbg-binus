import FingerprintJS from "@fingerprintjs/fingerprintjs";

// Dimuat sekali saat halaman dibuka. Kalau gagal (misalnya diblokir ekstensi), hasilnya string kosong
// dan server memakai batas per IP saja.
let pending;
export function visitorId() {
  pending ??= FingerprintJS.load()
    .then((fp) => fp.get())
    .then((r) => r.visitorId)
    .catch(() => "");
  return pending;
}
