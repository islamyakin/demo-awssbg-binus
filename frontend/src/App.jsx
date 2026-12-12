import { useEffect, useRef, useState } from "react";
import { Badge, Banner, Button, Empty, Input, Link, Surface, Table, Text } from "@cloudflare/kumo";
import { ArrowRight, CheckCircle, DownloadSimple, Eye, Trash, UploadSimple, WarningCircle } from "@phosphor-icons/react";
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
          <Link variant="plain" href="#playground">Playground S3</Link>
          <Link variant="plain" href="#email-playground">Playground email</Link>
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
        <p className="text-sm font-semibold tracking-wide text-kumo-brand">Tech Talk AWSsbg BINUS</p>
        <h1 id="hero-h" className="!mt-2 text-balance text-4xl font-semibold tracking-tight text-kumo-default sm:text-5xl">
          AWS Core Services 201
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

async function call(path, csrf, opts = {}) {
  try {
    const r = await fetch(path, { ...opts, headers: { Accept: "application/json", "X-CSRFToken": csrf } });
    return await r.json();
  } catch {
    return { ok: false, message: "Koneksi gagal. Coba lagi sebentar lagi." };
  }
}

const kb = (n) => (n < 1000 ? `${n} B` : n < 1_000_000 ? `${(n / 1000).toFixed(1)} KB` : `${(n / 1_000_000).toFixed(0)} MB`);

function Playground({ csrf }) {
  const [files, setFiles] = useState([]);
  const [ops, setOps] = useState([]);
  const [info, setInfo] = useState({ bucket: "", limits: { files: 5, bytes: 1000000 } });
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  const input = useRef(null);

  function apply(d) {
    setMsg({ ok: d.ok, message: d.message });
    if (d.ok) {
      setFiles(d.files);
      setOps(d.ops);
    }
  }

  useEffect(() => {
    call("/playground/files", csrf).then((d) => {
      if (d.ok) {
        setFiles(d.files);
        setOps(d.ops);
        setInfo({ bucket: d.bucket, limits: d.limits });
      } else setMsg({ ok: false, message: d.message });
    });
  }, [csrf]);

  async function upload(e) {
    const file = e.target.files[0];
    e.target.value = "";
    if (!file) return;
    setBusy(true);
    // 1. Minta izin ke app (app hanya memeriksa dan menandatangani, file tidak lewat app).
    const t = new FormData();
    t.set("name", file.name);
    t.set("size", String(file.size));
    const ticket = await call("/playground/upload-url", csrf, { method: "POST", body: t });
    if (!ticket.ok) {
      setMsg({ ok: false, message: ticket.message });
      setBusy(false);
      return;
    }
    // 2. Kirim file langsung dari browser ke S3. Field izin harus ikut, dan file harus field terakhir.
    const body = new FormData();
    Object.entries(ticket.fields).forEach(([k, v]) => body.set(k, v));
    body.set("file", file);
    let status = 0;
    let detail = "";
    try {
      const r = await fetch(ticket.url, { method: "POST", body });
      status = r.status;
      if (!r.ok) detail = ((await r.text()).match(/<Message>(.*?)<\/Message>/) || [])[1] || "";
    } catch {
      status = 0;
    }
    const direct = { api: "POST langsung dari browser ke S3", detail: `${new URL(ticket.url).host} menjawab ${status || "tidak ada (CORS atau jaringan)"}` };
    if (status >= 200 && status < 300) {
      const d = await call("/playground/files", csrf);
      if (d.ok) {
        setFiles(d.files);
        setOps([...ticket.ops, direct, ...d.ops]);
      }
      setMsg({ ok: true, message: `${ticket.name} terunggah langsung ke S3.` });
    } else {
      setOps([...ticket.ops, direct]);
      setMsg({ ok: false, message: `Upload ke S3 gagal (${status || "tanpa respons"}). ${detail}` });
    }
    setBusy(false);
  }

  async function remove(name) {
    setBusy(true);
    const body = new FormData();
    body.set("name", name);
    apply(await call("/playground/files/delete", csrf, { method: "POST", body }));
    setBusy(false);
  }

  return (
    <section id="playground" className={`${wrap} py-14`} aria-labelledby="pg-h">
      <h2 id="pg-h" className={h2}>Coba S3 langsung</h2>
      <div className="mt-8 grid gap-6 lg:grid-cols-2">
        <Surface className="space-y-4 rounded-xl p-6">
          <div className="flex flex-wrap items-center gap-3">
            <input ref={input} type="file" className="hidden" accept=".png,.jpg,.jpeg,.gif,.webp,.txt,.pdf" onChange={upload} aria-label="Pilih file untuk diunggah ke S3" />
            <Button variant="primary" loading={busy} icon={UploadSimple} onClick={() => input.current.click()}>Unggah file</Button>
            <Text variant="secondary" size="sm">
              Maks {info.limits.files} file, {kb(info.limits.bytes)} per file. png, jpg, gif, webp, txt, pdf.
            </Text>
          </div>
          {files.length === 0 ? (
            <Empty title="Belum ada file" description="Unggah satu file untuk melihat panggilan S3 di sebelah." />
          ) : (
            <Table>
              <Table.Header>
                <Table.Row>
                  <Table.Head>Nama</Table.Head>
                  <Table.Head>Ukuran</Table.Head>
                  <Table.Head>
                    <span className="sr-only">Aksi</span>
                  </Table.Head>
                </Table.Row>
              </Table.Header>
              <Table.Body>
                {files.map((f) => (
                  <Table.Row key={f.name}>
                    <Table.Cell>
                      <div className="flex items-center gap-3">
                        {f.image ? (
                          <a href={f.view} target="_blank" rel="noopener" aria-label={`Lihat ${f.name}`}>
                            <img src={f.view} alt="" width="40" height="40" className="h-10 w-10 rounded-md border border-kumo-hairline object-cover" />
                          </a>
                        ) : null}
                        <div className="min-w-0">
                          <p className="max-w-[11rem] truncate">{f.name}</p>
                          <p className="max-w-[11rem] truncate font-mono text-xs text-kumo-subtle" title={f.key}>{f.key}</p>
                        </div>
                      </div>
                    </Table.Cell>
                    <Table.Cell className="whitespace-nowrap">{kb(f.size)}</Table.Cell>
                    <Table.Cell>
                      <div className="flex justify-end gap-2">
                        <Button variant="ghost" size="sm" shape="square" icon={Eye} aria-label={`Lihat ${f.name}`} onClick={() => window.open(f.view, "_blank", "noopener")} />
                        <Button variant="ghost" size="sm" shape="square" icon={DownloadSimple} aria-label={`Unduh ${f.name}`} onClick={() => window.open(f.url, "_blank", "noopener")} />
                        <Button variant="ghost" size="sm" shape="square" icon={Trash} aria-label={`Hapus ${f.name}`} disabled={busy} onClick={() => remove(f.name)} />
                      </div>
                    </Table.Cell>
                  </Table.Row>
                ))}
              </Table.Body>
            </Table>
          )}
          <div role="status" aria-live="polite">
            {msg && <Banner variant={msg.ok ? "default" : "error"} icon={msg.ok ? <CheckCircle weight="fill" /> : <WarningCircle weight="fill" />} description={msg.message} />}
          </div>
        </Surface>
        <Surface className="rounded-xl p-6">
          <p className="mb-3 text-sm font-medium text-kumo-default">Panggilan S3 terakhir</p>
          {ops.length === 0 ? (
            <Text variant="secondary" size="sm">Belum ada panggilan.</Text>
          ) : (
            <ol className="space-y-2 font-mono text-xs">
              {ops.map((o, i) => (
                <li key={i} className="rounded-md bg-kumo-recessed p-2">
                  <span className="font-semibold text-kumo-default">{o.api}</span>
                  <span className="block break-all text-kumo-subtle">{o.detail}</span>
                </li>
              ))}
            </ol>
          )}
          {info.bucket && <p className="mt-4 break-all font-mono text-xs text-kumo-subtle">Bucket: {info.bucket}</p>}
        </Surface>
      </div>
    </section>
  );
}

const sec = (a, b) => (a && b ? `${((new Date(a) - new Date(b)) / 1000).toFixed(1)} dtk` : "");

function EmailPlayground({ boot }) {
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [job, setJob] = useState(null);
  const [ops, setOps] = useState([]);
  const [msg, setMsg] = useState(null);
  const timer = useRef(null);

  useEffect(() => {
    visitorId(); // mulai hitung fingerprint lebih awal
    return () => clearTimeout(timer.current);
  }, []);

  async function poll(id, started) {
    const d = await call(`/email-playground/jobs/${id}`, boot.csrf);
    if (!d.ok) return;
    setJob(d);
    if (!d.final && Date.now() - started < 90000) timer.current = setTimeout(() => poll(id, started), 1500);
  }

  async function submit(e) {
    e.preventDefault();
    clearTimeout(timer.current);
    setBusy(true);
    setMsg(null);
    setJob(null);
    const body = new FormData();
    body.set("email", email);
    body.set("fingerprint", await visitorId());
    const d = await call("/email-playground/send", boot.csrf, { method: "POST", body });
    setBusy(false);
    if (!d.ok) {
      setMsg({ ok: false, message: d.message });
      return;
    }
    setOps(d.ops);
    poll(d.job, Date.now());
  }

  const steps = job
    ? [
        { api: "SendMessage", text: "Masuk antrean SQS", done: true, at: job.created },
        { api: "ReceiveMessage", text: job.attempts > 1 ? `Worker mengambil pesan (percobaan ${job.attempts} dari ${job.maxAttempts})` : "Worker mengambil pesan", done: !!job.received, at: job.received },
        { api: "SMTP SES", text: job.error && !job.sent ? `Gagal kirim: ${job.error}` : "Email dikirim lewat SMTP", done: !!job.sent, failed: !!job.error && !job.sent, at: job.sent },
        { api: "DeleteMessage", text: "Pesan dihapus dari antrean", done: !!job.deleted, at: job.deleted },
      ]
    : [];

  return (
    <section id="email-playground" className={`${wrap} py-14`} aria-labelledby="ep-h">
      <h2 id="ep-h" className={h2}>Coba kirim email lewat antrean</h2>
      {!boot.emailQueue ? (
        <Surface className="mt-8 rounded-xl p-8">
          <Empty title="Playground email belum aktif" />
        </Surface>
      ) : (
        <div className="mt-8 grid gap-6 lg:grid-cols-2">
          <Surface className="rounded-xl p-6">
            <form onSubmit={submit} className="space-y-4">
              <Input label="Email tujuan" type="email" required maxLength={120} autoComplete="email" inputMode="email" value={email} onChange={(e) => setEmail(e.target.value)} />
              <Button type="submit" variant="primary" loading={busy}>Kirim email uji</Button>
              <div role="status" aria-live="polite" className="space-y-3">
                {msg && <Banner variant="error" icon={<WarningCircle weight="fill" />} description={msg.message} />}
                {job?.status === "terkirim" && <Banner icon={<CheckCircle weight="fill" />} description={`Email terkirim ke ${job.email}. Cek inbox dan folder spam.`} />}
                {job?.status === "gagal" && <Banner variant="error" icon={<WarningCircle weight="fill" />} description={`Email gagal dikirim setelah ${job.attempts} percobaan. Pesan dipindah ke dead-letter queue.`} />}
              </div>
            </form>
          </Surface>
          <Surface className="rounded-xl p-6">
            <p className="mb-3 text-sm font-medium text-kumo-default">Jalur pesan</p>
            {steps.length === 0 ? (
              <Text variant="secondary" size="sm">Belum ada pesan.</Text>
            ) : (
              <ol className="space-y-3">
                {steps.map((st, i) => (
                  <li key={st.api} className="flex items-start gap-3">
                    {st.failed ? (
                      <WarningCircle weight="fill" className="mt-0.5 shrink-0 text-kumo-danger" size={20} />
                    ) : st.done ? (
                      <CheckCircle weight="fill" className="mt-0.5 shrink-0 text-kumo-success" size={20} />
                    ) : (
                      <span className="mt-1 h-4 w-4 shrink-0 animate-pulse rounded-full border-2 border-kumo-line" aria-hidden="true" />
                    )}
                    <div className="min-w-0">
                      <p className="text-sm text-kumo-default">{st.text}</p>
                      <p className="font-mono text-xs text-kumo-subtle">
                        {st.api}
                        {st.at ? ` · +${sec(st.at, job.created) || "0.0 dtk"}` : ""}
                      </p>
                    </div>
                  </li>
                ))}
              </ol>
            )}
            {job && job.depth != null && !job.final && <p className="mt-4 font-mono text-xs text-kumo-subtle">Pesan menunggu di antrean: {job.depth}</p>}
            {ops.length > 0 && <p className="mt-4 break-all font-mono text-xs text-kumo-subtle">{ops[0].detail}</p>}
          </Surface>
        </div>
      )}
    </section>
  );
}

function CancelPage({ cancel, csrf }) {
  const [state, setState] = useState(null);
  const [busy, setBusy] = useState(false);

  async function confirm() {
    setBusy(true);
    setState(await call(`/batal/${cancel.token}`, csrf, { method: "POST" }));
    setBusy(false);
  }

  return (
    <main className={`${wrap} flex min-h-[60vh] flex-col items-start justify-center gap-5`}>
      <h1 className="text-3xl font-semibold text-kumo-default">Batalkan pendaftaran</h1>
      {!cancel.valid ? (
        <Banner variant="error" icon={<WarningCircle weight="fill" />} description="Link sudah kedaluwarsa atau tidak valid. Minta link baru dari halaman pendaftaran." />
      ) : state?.ok ? (
        <Banner icon={<CheckCircle weight="fill" />} description={state.message} />
      ) : (
        <>
          <p className="text-kumo-subtle">Pendaftaran untuk <strong className="text-kumo-default">{cancel.email}</strong> akan dibatalkan dan datanya dihapus.</p>
          {state && <Banner variant="error" icon={<WarningCircle weight="fill" />} description={state.message} />}
          <div className="flex gap-3">
            <Button variant="destructive" loading={busy} onClick={confirm}>Ya, batalkan</Button>
            <Button variant="secondary" onClick={() => (window.location.href = "/")}>Kembali</Button>
          </div>
        </>
      )}
    </main>
  );
}

function CancelRequest({ csrf }) {
  const [open, setOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    const body = new FormData();
    body.set("email", email);
    setResult(await call("/batal", csrf, { method: "POST", body }));
    setBusy(false);
  }

  if (!open) {
    return <Button variant="ghost" size="sm" onClick={() => setOpen(true)}>Batalkan pendaftaran</Button>;
  }
  return (
    <form onSubmit={submit} className="space-y-3 border-t border-kumo-hairline pt-4">
      <p className="text-sm text-kumo-subtle">Tulis email yang kamu daftarkan. Kami kirim link untuk membatalkan.</p>
      <Input label="Email" type="email" required maxLength={120} autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
      <Button type="submit" variant="secondary" loading={busy}>Kirim link pembatalan</Button>
      {result && <Banner variant={result.ok ? "default" : "error"} icon={result.ok ? <CheckCircle weight="fill" /> : <WarningCircle weight="fill" />} description={result.message} />}
    </form>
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
          <div className="mt-4">
            <CancelRequest csrf={boot.csrf} />
          </div>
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
      ) : boot.cancel ? (
        <CancelPage cancel={boot.cancel} csrf={boot.csrf} />
      ) : (
        <main>
          <Hero boot={boot} />
          <Topics />
          <Sesi />
          <Playground csrf={boot.csrf} />
          <EmailPlayground boot={boot} />
          <Demo />
          <Form boot={boot} />
        </main>
      )}
      <Footer />
    </div>
  );
}
