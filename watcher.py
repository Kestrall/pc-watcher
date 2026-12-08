#!/usr/bin/env python3
"""Mini dashboard des mises à jour. Lance: python3 watcher.py -> http://localhost:8765"""
import json, os, re, shutil, subprocess as sp, time
from urllib.parse import urlparse, parse_qs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HELPER = "/usr/local/sbin/pcw-upgrade"
LOG = os.environ.get("PCW_LOG", "/var/log/pcw-upgrade.log")

def run(*a):
    try: return sp.run(a, capture_output=True, text=True, timeout=60).stdout
    except Exception: return ""

def apt():
    out = []
    for l in run("apt", "list", "--upgradable").splitlines():
        m = re.match(r"([^/]+)/(\S+) (\S+) .*\[upgradable from: (\S+)\]", l)
        if m: out.append(dict(name=m[1], repo=m[2], new=m[3], old=m[4], security="security" in m[2]))
    return out

def flatpak():
    return [l.split("\t")[0] for l in run("flatpak", "remote-ls", "--updates", "--columns=name").splitlines() if l.strip()] if shutil.which("flatpak") else []

def last_upgrade():
    try:
        t = open("/var/log/apt/history.log").read().split("\n\n")
        for b in reversed(t):
            if "Upgrade:" in b:
                return re.search(r"Start-Date: (.*)", b)[1]
    except Exception: pass
    return "inconnue"

def timer():
    for l in run("systemctl", "list-timers", "apt-daily-upgrade.timer", "--no-pager").splitlines()[1:2]:
        return " ".join(l.split()[:4])
    return "?"

def progress():
    """Lit le log de l'installation: commandes lancées + avancement par paquet (0 / 33 télécharge / 66 décompresse / 100 configuré)."""
    try: lines = open(LOG).read().splitlines()
    except OSError: return None
    pk, cmds, listing = {}, [], False
    def bump(n, v): n = n.split(":")[0]; pk[n] = max(pk.get(n, 0), v)
    for l in lines:
        if l.startswith("$ "): cmds.append(l[2:])
        if l.startswith("The following") and l.endswith(("upgraded:", "installed:")): listing = True; continue
        if listing:
            if l.startswith(" "): [bump(n, 0) for n in l.split()]; continue
            listing = False
        for rx, v in ((r"^Get:\d+ \S+ \S+ \S+ (\S+)", 33), (r"^Unpacking (\S+)", 66), (r"^Setting up (\S+)", 100)):
            m = re.match(rx, l)
            if m: bump(m[1], v)
    return dict(cmds=cmds, pkgs=sorted(pk.items()), tail=lines[-14:], done="== terminé ==" in lines, running=job().startswith("en cours"), mtime=int(os.path.getmtime(LOG)))

def job():
    if run("systemctl", "is-active", "pcw-upgrade.service").strip() in ("active", "activating"): return "en cours…"
    for l in run("systemctl", "list-timers", "pcw-later.timer", "--no-pager").splitlines()[1:2]:
        if "pcw-later" in l: return "prévue " + " ".join(l.split()[:3])
    return ""

def status():
    d = shutil.disk_usage("/")
    return dict(apt=apt(), flatpak=flatpak(), last=last_upgrade(), next=timer(),
                reboot=os.path.exists("/var/run/reboot-required"),
                unattended=bool(run("dpkg-query", "-W", "-f=${Status}", "unattended-upgrades").count("installed")),
                disk=round(d.used / d.total * 100), load=os.getloadavg()[0],
                uptime=run("uptime", "-p").strip(), job=job(), checked=time.strftime("%H:%M:%S"))

PAGE = """<!doctype html><meta charset=utf-8><title>PC Watcher</title>
<style>
body{margin:0;font:15px system-ui;background:#0f1419;color:#e6e6e6;padding:2rem;max-width:960px;margin:auto}
h1{font-weight:600}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:1rem;margin:1.5rem 0}
.c{background:#1a212b;border-radius:12px;padding:1rem 1.2rem}.c b{display:block;font-size:2rem}.c span{color:#8b98a8;font-size:.8rem}
.ok b{color:#4ade80}.warn b{color:#fbbf24}.bad b{color:#f87171}
table{width:100%;border-collapse:collapse}td{padding:.4rem .6rem;border-bottom:1px solid #26303c}
.sec{color:#f87171;font-weight:600}button,input{background:#2563eb;color:#fff;border:0;border-radius:8px;padding:.6rem 1rem;font:inherit;margin-right:.5rem}input{background:#26303c}button{cursor:pointer}.pk{display:grid;grid-template-columns:260px 1fr 140px;gap:.8rem;align-items:center;padding:.25rem 0}.pk .bar{margin:0}.pk .ok2{color:#4ade80}pre{background:#0a0e13;border-radius:8px;padding:.8rem;overflow:auto;font-size:12px;color:#9fb0c3}code{color:#60a5fa}.bar{height:6px;background:#26303c;border-radius:3px;margin-top:.5rem}.bar i{display:block;height:100%;border-radius:3px;background:#60a5fa}
</style><h1>🖥️ PC Watcher</h1><div id=app>chargement…</div><div id=run></div><div id=list></div>
<script>
async function go(){const s=await (await fetch('/api')).json(),sec=s.apt.filter(p=>p.security).length;
const cls=n=>n==0?'ok':'warn';
app.innerHTML=`<div class=grid>
<div class="c ${cls(s.apt.length)}"><span>Paquets APT à mettre à jour</span><b>${s.apt.length}</b></div>
<div class="c ${sec?'bad':'ok'}"><span>Dont sécurité</span><b>${sec}</b></div>
<div class="c ${cls(s.flatpak.length)}"><span>Flatpak</span><b>${s.flatpak.length}</b></div>
<div class="c ${s.reboot?'bad':'ok'}"><span>Redémarrage requis</span><b>${s.reboot?'OUI':'non'}</b></div>
<div class="c ${s.unattended?'ok':'bad'}"><span>Mises à jour auto de nuit</span><b>${s.unattended?'actives':'inactives'}</b></div>
<div class=c><span>Prochaine passe auto</span><b style="font-size:1.1rem">${s.next}</b></div>
<div class=c><span>Dernière mise à jour</span><b style="font-size:1.1rem">${s.last}</b></div>
<div class=c><span>Disque /</span><b>${s.disk}%</b><div class=bar><i style="width:${s.disk}%"></i></div></div>
</div><p>${s.job?'⏳ Mise à jour '+s.job:`<button onclick="act('now')">Installer maintenant</button>
<input id=t type=time value=03:00><button onclick="act('later',t.value)">Installer plus tard</button>`}</p>
<p style="color:#8b98a8">${s.uptime} · charge ${s.load.toFixed(2)} · vérifié à ${s.checked}</p>
`;list.innerHTML=`<table>${s.apt.map(p=>`<tr><td class="${p.security?'sec':''}">${p.name}${p.security?' 🔒':''}</td><td>${p.old}</td><td>→ ${p.new}</td></tr>`).join('')}</table>`}
let was=null,tm;
const stage=v=>v>=100?'<span class=ok2>✔ installé</span>':v>=66?'configuration…':v>=33?'décompression…':'en attente';
async function runLoop(){const r=await (await fetch('/run')).json();
if(r&&(r.running||localStorage.dis!=r.mtime)){const n=r.pkgs.length,avg=n?Math.round(r.pkgs.reduce((a,p)=>a+p[1],0)/n):0;
run.innerHTML=`<h2>${r.running?'⏳ Installation en cours':`Dernière installation <button onclick="localStorage.dis=${r.mtime};run.innerHTML=''">Effacer</button>`}</h2>
<p>${r.cmds.map(c=>'<code>$ '+c+'</code>').join('<br>')}</p>
<div class=pk><b>Total (${r.pkgs.filter(p=>p[1]>=100).length}/${n} paquets)</b><div class=bar><i style="width:${avg}%"></i></div><span>${avg}%</span></div>
${r.pkgs.map(p=>`<div class=pk><span>${p[0]}</span><div class=bar><i style="width:${p[1]}%;${p[1]>=100?'background:#4ade80':''}"></i></div><span>${stage(p[1])}</span></div>`).join('')}
<details ${r.running?'open':''}><summary>Sortie des commandes</summary><pre>${r.tail.join('\\n').replace(/</g,'&lt;')}</pre></details>`;
if(was!==null&&was!==r.running)go();was=r.running;list.style.display=r.running?'none':''}else run.innerHTML=''
setTimeout(runLoop,r&&r.running?1500:15000)}
runLoop();
async function act(a,t){const r=await fetch('/'+a+(t?'?t='+t:''),{method:'POST'});if(!r.ok)alert(await r.text());go()}
go();setInterval(go,60000)</script>"""

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        body, ct = (json.dumps(status()), "application/json") if self.path == "/api" else (json.dumps(progress()), "application/json") if self.path == "/run" else (PAGE, "text/html; charset=utf-8")
        self.send_response(200); self.send_header("Content-Type", ct); self.end_headers(); self.wfile.write(body.encode())
    def do_POST(self):
        u = urlparse(self.path)
        # anti-CSRF / DNS rebinding: seule la page elle-même peut déclencher
        if self.headers.get("Host") != "localhost:8765" or self.headers.get("Origin", "http://localhost:8765") != "http://localhost:8765" or u.path not in ("/now", "/later"):
            return self.send_error(403)
        args = [u.path[1:]] + parse_qs(u.query).get("t", [])
        r = sp.run(["sudo", "-n", HELPER, *args], capture_output=True, text=True)
        self.send_response(200 if r.returncode == 0 else 500); self.end_headers()
        self.wfile.write((r.stdout + r.stderr).encode())
    def log_message(self, *a): pass

if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8765), H).serve_forever()  # localhost only: pas d'auth
