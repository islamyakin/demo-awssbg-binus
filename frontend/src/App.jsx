import { useEffect, useState } from "react";
import { Badge, Banner, Button, Empty, Input, Link, Surface, Text } from "@cloudflare/kumo";
import { ArrowRight, CheckCircle, WarningCircle } from "@phosphor-icons/react";
import { visitorId } from "./fingerprint.js";

const icon = (name) => `/static/img/aws/${name}.svg`;

const TOPICS = [
  { name: "Amazon VPC", icon: "vpc", text: "Jaringan terisolasi di AWS. Di demo, web server EC2 jalan di public subnet." },
  { name: "Amazon S3", icon: "s3", text: "Penyimpanan file dalam bucket. Di demo, poster disimpan di bucket private." },
  { name: "AWS IAM", icon: "iam", text: "Atur akses di AWS. Di demo, web server baca bucket lewat IAM role." },
];

const SESI = [
  ["Pembuka", "Kenalan dengan app pendaftaran yang dipakai di semua demo."],
  ["Amazon VPC", "Bikin VPC dan public subnet untuk web server EC2."],
  ["Amazon S3", "Simpan poster di bucket private."],
  ["AWS IAM", "Pasang IAM role supaya web server bisa baca bucket, tanpa access key."],
  ["Penutup", "Rangkuman tiga topik."],
];

const wrap = "mx-auto w-full max-w-6xl px-5 sm:px-8";
const h2 = "text-2xl font-semibold tracking-tight text-kumo-default sm:text-3xl";

function Nav() {
  return (
    <header className="sticky top-0 z-10 border-b border-kumo-hairline bg-kumo-base/90 backdrop-blur">
      <div className={`${wrap} flex h-14 items-center justify-between`}>
        <a href="#top" className="flex items-center gap-2 font-semibold text-kumo-default">
          <img src={icon("group-vpc")} alt="" width="24" height="24" />
          AWS Core Services 201
        </a>
        <nav aria-label="Menu utama" className="hidden items-center gap-6 text-sm sm:flex">
          <Link variant="plain" href="#topik">Topik</Link>
          <Link variant="plain" href="#sesi">Sesi</Link>
          <Link variant="plain" href="#daftar">Daftar</Link>
        </nav>
      </div>
    </header>
  );
}

function Poster({ url, error, title }) {
  if (url) {
    return <img src={url} alt={`Poster ${title}`} className="w-full rounded-xl border border-kumo-hairline" fetchPriority="high" />;
  }
  return (
    <Surface className="rounded-xl p-8" role="status">
      <Empty title="Poster belum bisa dibuka" description={error} />
    </Surface>
  );
}

function Hero({ boot }) {
  return (
    <section className={`${wrap} grid items-center gap-10 py-12 md:grid-cols-2 md:py-20`} aria-labelledby="hero-h">
      <div className="space-y-6">
        {boot.total > 0 && <Badge variant="info">{boot.total} orang sudah mendaftar</Badge>}
        <h1 id="hero-h" className="text-4xl font-semibold tracking-tight text-kumo-default sm:text-5xl">
          Tech talk AWS untuk mahasiswa
        </h1>
        <p className="text-lg text-kumo-subtle">
          {boot.subtitle} dalam satu sesi, tiap topik dengan live demo di AWS Console. Diadakan AWS Student Builder Group BINUS University.
        </p>
        <Button variant="primary" size="lg" onClick={() => document.getElementById("daftar").scrollIntoView({ behavior: "smooth" })}>
          Daftar tech talk <ArrowRight className="ml-1 inline" aria-hidden="true" />
        </Button>
        <dl className="grid grid-cols-3 gap-4 border-t border-kumo-hairline pt-6 text-sm">
          {[["Sesi", "90 menit"], ["Topik", "3 layanan AWS"], ["Demo", "3 live demo"]].map(([k, v]) => (
            <div key={k}>
              <dt className="text-kumo-subtle">{k}</dt>
              <dd className="font-medium text-kumo-default">{v}</dd>
            </div>
          ))}
        </dl>
      </div>
      <Poster url={boot.posterUrl} error={boot.posterError} title={boot.title} />
    </section>
  );
}

function Topics() {
  return (
    <section id="topik" className={`${wrap} py-12`} aria-labelledby="topik-h">
      <h2 id="topik-h" className={h2}>Tiga layanan AWS</h2>
      <div className="mt-8 grid gap-4 md:grid-cols-3">
        {TOPICS.map((t) => (
          <Surface key={t.name} className="flex flex-col gap-4 rounded-xl p-6">
            <img src={icon(t.icon)} alt="" width="56" height="56" loading="lazy" />
            <h3 className="text-lg font-semibold text-kumo-default">{t.name}</h3>
            <p className="text-kumo-subtle">{t.text}</p>
          </Surface>
        ))}
      </div>
    </section>
  );
}

function Sesi() {
  return (
    <section id="sesi" className="border-y border-kumo-hairline bg-kumo-recessed" aria-labelledby="sesi-h">
      <div className={`${wrap} grid gap-10 py-12 md:grid-cols-2`}>
        <div>
          <h2 id="sesi-h" className={h2}>Urutan sesi 90 menit</h2>
          <ol className="mt-8 space-y-5">
            {SESI.map(([name, text], i) => (
              <li key={name} className="flex gap-4">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-kumo-brand text-sm font-medium text-white">{i + 1}</span>
                <div>
                  <p className="font-medium text-kumo-default">{name}</p>
                  <p className="text-kumo-subtle">{text}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
        <Surface className="flex flex-col justify-center gap-5 rounded-xl p-6" role="img" aria-label="App pendaftaran: web server EC2 di public subnet dalam VPC pendaftaran-vpc, membaca bucket S3 private lewat IAM role">
          <div className="rounded-lg border border-dashed border-kumo-line p-4">
            <p className="mb-3 flex items-center gap-2 text-sm font-medium text-kumo-default"><img src={icon("group-vpc")} alt="" width="24" height="24" />pendaftaran-vpc</p>
            <div className="rounded-lg border border-dashed border-kumo-line p-4">
              <p className="mb-3 flex items-center gap-2 text-sm font-medium text-kumo-default"><img src={icon("group-public-subnet")} alt="" width="24" height="24" />Public subnet</p>
              <p className="flex items-center gap-3 text-kumo-default"><img src={icon("ec2")} alt="" width="48" height="48" />Web server EC2</p>
            </div>
          </div>
          <p className="flex items-center gap-3 pl-6 text-sm text-kumo-subtle"><img src={icon("role")} alt="" width="36" height="36" />IAM role</p>
          <p className="flex items-center gap-3 text-kumo-default"><img src={icon("bucket")} alt="" width="48" height="48" />Bucket S3 private</p>
        </Surface>
      </div>
    </section>
  );
}

function Demo() {
  return (
    <section className={`${wrap} py-16`} aria-label="Demo">
      <Text variant="secondary" size="sm">Demo</Text>
      <p className="mt-2 max-w-3xl text-2xl font-medium leading-snug text-kumo-default sm:text-3xl">
        Tiap topik punya live demo di AWS Console, dan semuanya dibangun dari satu app pendaftaran kecil. Cocok untuk mahasiswa dan pemula yang baru mulai pakai AWS.
      </p>
    </section>
  );
}

function Form({ boot }) {
  const [nama, setNama] = useState("");
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(() => {
    const f = boot.flashes?.[0];
    return f ? { ok: f[0] === "ok", message: f[1] } : null;
  });

  useEffect(() => { visitorId(); }, []); // mulai hitung fingerprint lebih awal

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setResult(null);
    try {
      const body = new FormData();
      body.set("nama", nama);
      body.set("email", email);
      body.set("fingerprint", await visitorId());
      const r = await fetch("/daftar", { method: "POST", body, headers: { Accept: "application/json", "X-CSRFToken": boot.csrf } });
      const data = await r.json();
      setResult({ ok: data.ok, message: data.message });
      if (data.ok) { setNama(""); setEmail(""); }
    } catch {
      setResult({ ok: false, message: "Koneksi gagal. Coba lagi sebentar lagi." });
    } finally {
      setBusy(false);
    }
  }

  return (
    <section id="daftar" className="bg-kumo-recessed" aria-labelledby="daftar-h">
      <div className={`${wrap} grid gap-10 py-14 md:grid-cols-2`}>
        <div>
          <h2 id="daftar-h" className={h2}>Pendaftaran tech talk</h2>
          <p className="mt-3 text-kumo-subtle">Cukup nama dan email.</p>
        </div>
        <Surface className="rounded-xl p-6">
          <form onSubmit={submit} className="space-y-4" noValidate={false}>
            <Input label="Nama" name="nama" required maxLength={80} autoComplete="name" value={nama} onChange={(e) => setNama(e.target.value)} />
            <Input label="Email" name="email" type="email" required maxLength={120} autoComplete="email" inputMode="email" value={email} onChange={(e) => setEmail(e.target.value)} />
            <Button type="submit" variant="primary" size="lg" loading={busy} className="w-full justify-center">Daftar tech talk</Button>
            <div role="status" aria-live="polite">
              {result && (
                <Banner
                  variant={result.ok ? "default" : "error"}
                  icon={result.ok ? <CheckCircle weight="fill" /> : <WarningCircle weight="fill" />}
                  description={result.message}
                />
              )}
            </div>
          </form>
        </Surface>
      </div>
    </section>
  );
}

function Footer() {
  return (
    <footer className="border-t border-kumo-hairline">
      <div className={`${wrap} flex flex-col gap-2 py-8 text-sm text-kumo-subtle sm:flex-row sm:justify-between`}>
        <span>&copy; 2026 AWS Student Builder Group &bull; BINUS University</span>
        <Link href="https://linktr.ee/AWSSbgBinusUniversity" rel="noopener">linktr.ee/AWSSbgBinusUniversity</Link>
        <span>Nama produk dan logo adalah merek dagang pemiliknya.</span>
      </div>
    </footer>
  );
}

function ErrorPage({ error }) {
  return (
    <main className={`${wrap} flex min-h-[60vh] flex-col items-start justify-center gap-4`}>
      <Text variant="secondary">{error.code}</Text>
      <h1 className="text-3xl font-semibold text-kumo-default">{error.message}</h1>
      <Button variant="primary" onClick={() => (window.location.href = "/")}>Kembali ke beranda</Button>
    </main>
  );
}

export default function App({ boot }) {
  return (
    <div id="top" className="min-h-screen bg-kumo-base text-kumo-default">
      <Nav />
      {boot.error ? (
        <ErrorPage error={boot.error} />
      ) : (
        <main>
          <Hero boot={boot} />
          <Topics />
          <Sesi />
          <Demo />
          <Form boot={boot} />
        </main>
      )}
      <Footer />
    </div>
  );
}
