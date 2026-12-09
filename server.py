#!/usr/bin/env python3
"""Dashboard lokal Instagram — upload/jadwal tanpa CLI.

Jalan:  venv/Scripts/python.exe server.py
Buka:   http://127.0.0.1:8877

Server hanya mengantarkan file + parameter ke upload.py (mesin yang sudah teruji),
lalu menampilkan log prosesnya secara live. Satu job pada satu waktu.
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Flask, Response, jsonify, request

from account_store import get_account, has_profile, load_accounts, profile_dir, save_accounts

HERE = Path(__file__).resolve().parent
UPLOAD_DIR = HERE / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
PORT = 8877
SCHEDULE_FILE = HERE / "scheduled.json"
WIB = timezone(timedelta(hours=7))

jobs = {}          # job_id -> {"log": [...], "running": bool, "exit": int|None}
jobs_lock = threading.Lock()
schedule_lock = threading.Lock()

HTML = """<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>IG Uploader</title>
<style>
  :root{color-scheme:dark;--bg:#090b10;--panel:rgba(17,22,31,.82);--panel2:#121923;--line:#273142;
    --text:#f3f5f7;--muted:#8e9aaa;--soft:#b9c2ce;--purple:#8b5cf6;--blue:#38bdf8;
    --good:#34d399;--danger:#fb7185}
  *{box-sizing:border-box}
  body{font-family:Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
    background:radial-gradient(circle at 12% 0%,rgba(139,92,246,.18),transparent 32rem),
      radial-gradient(circle at 92% 8%,rgba(56,189,248,.12),transparent 28rem),var(--bg);
    color:var(--text);margin:0;padding:38px 24px 38px 278px;min-height:100vh;overflow-x:hidden}
  .sidebar{position:fixed;z-index:30;left:0;top:0;bottom:0;width:238px;padding:28px 16px;
    background:rgba(10,13,19,.92);border-right:1px solid rgba(76,88,108,.32);backdrop-filter:blur(18px)}
  .side-brand{display:flex;align-items:center;gap:10px;padding:0 10px 28px}
  .side-brand .brandmark{width:36px;height:36px;border-radius:11px;font-size:12px}
  .side-brand strong{font-size:14px;letter-spacing:-.02em}.side-brand small{display:block;color:#718096;font-size:10px;margin-top:2px}
  .side-label{color:#657287;text-transform:uppercase;letter-spacing:.13em;font-size:10px;font-weight:800;padding:0 11px;margin:5px 0 9px}
  .side-nav{display:grid;gap:5px}.side-link{display:flex;align-items:center;gap:10px;color:#9aa7b8;text-decoration:none;padding:11px 12px;border-radius:10px;font-size:13px;font-weight:650;transition:background .16s,color .16s}
  .side-link:hover{background:#171f2c;color:#e8edf3}.side-link.active{background:linear-gradient(135deg,rgba(124,58,237,.24),rgba(79,70,229,.13));color:#ddd6fe;border:1px solid rgba(139,92,246,.3)}
  .side-icon{width:18px;text-align:center;color:#a78bfa;font-size:14px}.side-note{position:absolute;left:16px;right:16px;bottom:22px;color:#69778a;font-size:11px;line-height:1.5;border-top:1px solid #202a39;padding:14px 10px 0}
  .wrap{max-width:820px;margin:0 auto}
  .topbar{display:flex;align-items:flex-start;gap:14px;margin:0 0 28px}
  .brandmark{width:44px;height:44px;border-radius:14px;display:grid;place-items:center;flex:none;
    background:linear-gradient(135deg,#f97316,#ec4899 48%,#8b5cf6);box-shadow:0 10px 28px rgba(236,72,153,.23);
    color:#fff;font-weight:800;font-size:15px;letter-spacing:-.04em}
  .eyebrow{font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:#a78bfa;font-weight:700;margin:1px 0 5px}
  h1{font-size:28px;letter-spacing:-.04em;line-height:1.1;margin:0;font-weight:750}
  .subtitle{color:var(--muted);font-size:13px;margin:7px 0 0}
  .top-actions{margin-left:auto;display:flex;align-items:center;gap:8px;flex-wrap:wrap;justify-content:flex-end}
  .nav-link{color:#c4b5fd;text-decoration:none;border:1px solid rgba(124,92,230,.45);background:rgba(124,92,230,.09);
    border-radius:9px;padding:8px 10px;font-size:12px;font-weight:700;white-space:nowrap;transition:background .16s,border-color .16s}
  .nav-link:hover{background:rgba(124,92,230,.18);border-color:#8b5cf6}
  .nav-link.subtle{color:#9aa7b8;border-color:#344054;background:transparent}
  #badge{margin-left:auto;font-size:12px;font-weight:700;padding:6px 11px;border-radius:999px;
    background:rgba(22,101,52,.25);color:#86efac;border:1px solid #15803d;white-space:nowrap}
  #badge.ready{background:rgba(22,101,52,.25);border-color:#15803d;color:#86efac}
  #badge.run{background:rgba(161,98,7,.25);border-color:#a16207;color:#fde68a}
  #badge.ok{background:rgba(22,101,52,.25);border-color:#15803d;color:#86efac}
  #badge.err{background:rgba(127,29,29,.35);border-color:#be123c;color:#fda4af}
  .card{background:linear-gradient(145deg,rgba(22,28,39,.92),rgba(13,17,24,.92));
    border:1px solid rgba(76,88,108,.38);border-radius:18px;padding:22px;margin-bottom:16px;
    box-shadow:0 18px 55px rgba(0,0,0,.22),inset 0 1px rgba(255,255,255,.025)}
  pre{background:#080b10;border:1px solid #293447;border-radius:11px;padding:13px;margin:12px 0 0;
    font-family:"SFMono-Regular",Consolas,"Liberation Mono",monospace;font-size:12px;line-height:1.55;
    white-space:pre-wrap;overflow-wrap:anywhere;word-break:break-word;min-height:60px;max-height:420px;overflow:auto;color:#d9e2ef}
  .card h2{font-size:16px;letter-spacing:-.015em;margin:0 0 14px}
  .card h2:before{content:"";display:inline-block;width:6px;height:6px;border-radius:50%;background:var(--purple);
    box-shadow:0 0 12px rgba(139,92,246,.8);margin:0 8px 2px 0}
  label{display:block;font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);font-weight:700;margin:17px 0 7px}
  input[type=text],input[type=password],select,textarea{width:100%;box-sizing:border-box;background:rgba(8,11,16,.72);
    color:var(--text);border:1px solid var(--line);border-radius:10px;padding:11px 12px;font-size:14px;
    outline:none;transition:border-color .18s,box-shadow .18s,background .18s}
  input[type=text]:focus,input[type=password]:focus,select:focus,textarea:focus{border-color:#7c5ce6;
    box-shadow:0 0 0 3px rgba(139,92,246,.14);background:#0c1119}
  textarea{resize:vertical;min-height:84px;font-family:inherit;line-height:1.5}
  button{font-family:inherit;border:1px solid transparent;border-radius:10px;padding:10px 13px;
    background:linear-gradient(135deg,#7c3aed,#4f46e5);color:#fff;font-size:13px;font-weight:700;cursor:pointer;
    transition:transform .16s,filter .16s,background .16s,border-color .16s}
  button:hover:not(:disabled){filter:brightness(1.12);transform:translateY(-1px)}
  button:active:not(:disabled){transform:translateY(0)}
  button:disabled{opacity:.45;cursor:not-allowed;transform:none}
  #go{width:100%;margin-top:21px;padding:13px 22px;font-size:14px;box-shadow:0 10px 25px rgba(79,70,229,.2)}
  #go:disabled{background:#252d3b;color:#778295;box-shadow:none}
  .hint{font-size:12px;color:#7f8b9d;line-height:1.5;margin-top:7px}
  .row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
  .row>select{min-width:0}
  input[type=checkbox]{width:auto}
  #headless{width:22px;height:22px;accent-color:#8b5cf6;margin:0;cursor:pointer;flex:none}
  .ghost{background:transparent;border-color:#344054;color:#b7c0cc;font-weight:600}
  .ghost:hover:not(:disabled){background:#1a2230;border-color:#59677d}
  #accountActions{gap:8px}
  /* pemilih jadwal */
  #schRow{position:relative;display:flex;gap:8px;align-items:center}
  .pick{flex:1;background:rgba(8,11,16,.72);color:var(--text);border-color:var(--line);
    padding:11px 12px;font-size:14px;cursor:pointer;text-align:left;font-weight:500}
  .pick.set{color:#c4b5fd;border-color:#7c5ce6;background:rgba(124,92,230,.1)}
  .pop{position:absolute;top:calc(100% + 8px);left:0;z-index:20;background:#151b26;
    border:1px solid #344054;border-radius:14px;padding:13px;width:268px;box-shadow:0 18px 45px rgba(0,0,0,.58)}
  .hidden{display:none!important}
  .pophead{display:flex;justify-content:space-between;align-items:center;font-size:14px;margin-bottom:8px}
  .pophead button{background:none;border:0;color:#e6e8eb;font-size:18px;cursor:pointer;padding:0 8px}
  .pophead button:disabled{color:#3f4653;cursor:default}
  .grid{display:grid;grid-template-columns:repeat(7,1fr);gap:2px;font-size:13px}
  .grid span{color:#778397;text-align:center;padding:4px 0;font-size:11px;font-weight:700}
  .grid button{background:none;border:0;color:#e6e8eb;border-radius:7px;padding:7px 0;font-size:13px;cursor:pointer}
  .grid button:hover{background:#293449}
  .grid button.sel{background:#7c3aed;color:#fff;font-weight:700}
  .timerow{display:flex;gap:6px;align-items:center;justify-content:center;margin-top:13px;font-size:15px;color:#9aa7b8}
  .timerow select{width:auto;padding:7px 8px;font-size:13px}
  .popfoot{display:flex;justify-content:space-between;align-items:center;margin-top:13px;gap:8px}
  .popfoot button{background:#7c3aed;color:#fff;border:0;border-radius:8px;padding:8px 16px;font-size:13px;font-weight:700}
  .popfoot button.ghost{background:transparent;border:1px solid #2b3545;color:#9aa3b2;font-weight:400}
  #schErr{color:#fda4af;font-size:12px}
  /* area file: klik atau drag & drop */
  .drop{border:1px dashed #445168;border-radius:14px;padding:28px 16px;text-align:center;
    color:#9aa7b8;font-size:14px;cursor:pointer;background:rgba(8,11,16,.48);transition:border-color .18s,background .18s,color .18s}
  .drop:before{content:"↥";display:block;color:#a78bfa;font-size:23px;font-weight:700;line-height:1;margin-bottom:9px}
  .drop:hover{border-color:#7c5ce6;background:rgba(124,92,230,.07);color:#d8d1ff}
  .drop.over{border-color:#38bdf8;color:#bae6fd;background:rgba(14,116,144,.12)}
  .flist{list-style:none;padding:0;margin:12px 0 0}
  .flist li{display:flex;align-items:center;gap:10px;background:rgba(8,11,16,.55);border:1px solid #293447;
    border-radius:10px;padding:9px 10px;margin-bottom:7px;font-size:13px}
  .flist li:before{content:"▣";color:#a78bfa;font-size:12px}
  .flist .nm{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .flist .sz{color:#7f8b9d;font-size:12px;flex:none}
  .flist .rm{background:transparent;border:0;color:#8290a3;cursor:pointer;font-size:15px;padding:2px 5px}
  .flist .rm:hover{color:#fda4af;filter:none}
  #sessionLog{margin-bottom:0}
  #log{border-color:#293447;background:#080b10}
  @media(max-width:700px){body{padding:24px 18px}.sidebar{position:static;width:auto;padding:14px;border-right:0;border-bottom:1px solid rgba(76,88,108,.32);margin:-24px -18px 24px}.side-brand{padding:0 5px 12px}.side-nav{display:flex;flex-wrap:wrap}.side-link{padding:8px 10px}.side-note{display:none}}
  @media(max-width:600px){body{padding:24px 13px}.card{padding:17px;border-radius:15px}.topbar{margin-bottom:22px}.brandmark{width:40px;height:40px;border-radius:12px}h1{font-size:23px}.subtitle{font-size:12px}#badge{font-size:11px;padding:5px 8px}.row>button{width:100%}#schRow{align-items:stretch;flex-direction:column}.pop{width:min(268px,calc(100vw - 44px))}.timerow select{flex:1}.timerow{gap:4px}}

</style>
</head>
<body>
<aside class="sidebar">
  <div class="side-brand"><div class="brandmark">IG</div><div><strong>IG Uploader</strong><small>Local creator studio</small></div></div>
  <div class="side-label">Workspace</div>
  <nav class="side-nav">
    <a class="side-link active" href="/"><span class="side-icon">⌂</span>Dashboard utama</a>
    <a class="side-link" href="/scheduled"><span class="side-icon">▦</span>Kalender lokal</a>
    <a class="side-link" href="#" onclick="openInstagramCalendar(event)"><span class="side-icon">↗</span>Kalender Instagram</a>
  </nav>
  <div class="side-note">Sesi, file, dan jadwal diproses secara lokal di komputer ini.</div>
</aside>
<div class="wrap">
  <div class="topbar">
    <div class="brandmark">IG</div>
    <div>
      <div class="eyebrow">Local creator studio</div>
      <h1>Instagram Uploader</h1>
      <p class="subtitle">Upload dan jadwalkan konten dari satu tempat.</p>
    </div>
    <span id="badge" class="ready">siap</span>
  </div>

  <div class="card" id="sessionCard">
    <h2 style="font-size:16px;margin:0 0 12px">Sesi akun Instagram</h2>
    <div class="row">
      <select id="account" style="flex:1" onchange="accountChanged()">
        <option value="">Belum ada akun</option>
      </select>
      <button type="button" class="ghost" onclick="showAddAccount()">Tambah akun</button>
    </div>
    <div id="accountState" class="hint">Tambahkan akun lalu login untuk mulai.</div>
    <div id="addAccount" class="hidden" style="margin-top:12px">
      <input id="accountId" type="text" placeholder="Label lokal, contoh: akun_kedua" autocomplete="off">
      <input id="accountUsername" type="text" placeholder="Username Instagram, contoh: namaakun" autocomplete="off" style="margin-top:8px">
      <div class="row" style="margin-top:8px">
        <button type="button" id="saveAccount" onclick="addAccount()">Simpan akun</button>
        <button type="button" class="ghost" onclick="hideAddAccount()">Batal</button>
      </div>
    </div>
    <div id="accountActions" class="hidden" style="margin-top:12px">
      <button type="button" onclick="loginAccount()">Login dengan Chrome</button>
      <button type="button" class="ghost" onclick="showManualSession()">Masukkan sessionid manual</button>
      <button type="button" class="ghost" onclick="removeSession()">Hapus akun &amp; sesi</button>
    </div>
    <div id="manualSession" class="hidden" style="margin-top:10px">
      <input id="sessionid" type="password" placeholder="Tempel sessionid di sini" autocomplete="off">
      <div class="hint">Dipakai sekali untuk profil akun terpilih, lalu tidak disimpan sebagai file teks.</div>
      <div class="row" style="margin-top:8px">
        <button type="button" onclick="importSession()">Verifikasi &amp; simpan sesi</button>
        <button type="button" class="ghost" onclick="hideManualSession()">Batal</button>
      </div>
    </div>
    <pre id="sessionLog" class="hidden" style="min-height:60px;max-height:180px;margin-top:12px">—</pre>
  </div>

  <div class="card">
    <label>File (foto/video, boleh lebih dari satu = carousel)</label>
    <div id="drop" class="drop">
      <input type="file" id="files" multiple accept="image/*,video/*" hidden>
      Klik untuk pilih file, atau tarik &amp; lepas file ke sini
    </div>
    <ul id="flist" class="flist"></ul>
    <div class="hint">Klik lagi untuk menambah file — pilihan sebelumnya tidak diganti. Urutan di bawah = urutan slide. Klik ✕ untuk membuang satu file.</div>

    <label>Caption</label>
    <textarea id="caption"></textarea>

    <label>Jadwal (opsional, kosong = langsung upload)</label>
    <div id="schRow">
      <button type="button" id="schBtn" class="pick" onclick="togglePop()">Pilih tanggal &amp; jam</button>
      <button type="button" id="schClear" class="ghost" onclick="clearSch()">hapus</button>

      <div id="schPop" class="pop hidden">
        <div class="pophead">
          <span id="mLabel"></span>
        </div>
        <div class="grid" id="days"></div>
        <div class="timerow">
          <select id="hh" onchange="timeChanged()"></select> :
          <select id="mm" onchange="timeChanged()"></select>
          <select id="ap" onchange="timeChanged()"></select>
        </div>
        <div class="popfoot">
          <span id="schErr"></span>
          <span><button type="button" onclick="confirmSch()">Pakai</button></span>
        </div>
      </div>
    </div>
    <div class="hint">Klik untuk memilih tanggal &amp; jam (WIB). Minimal 22 menit dari sekarang, dan hanya bulan ini — kalender Instagram belum mengizinkan bulan berikutnya.</div>

    <label>Rasio crop</label>
    <select id="ratio">
      <option value="Original" selected>Original (ikuti file)</option>
      <option value="1:1">1:1</option>
      <option value="9:16">9:16</option>
      <option value="16:9">16:9</option>
      <option value="4:5">4:5</option>
    </select>

    <label style="margin-top:16px">Browser</label>
    <div class="row" style="gap:8px">
      <input type="checkbox" id="headless">
      <label for="headless" style="margin:0;cursor:pointer">Headless — tanpa jendela Chrome yang terlihat</label>
    </div>
    <div class="hint">Headless lebih minim gangguan, tapi tidak bisa melihat prosesnya dan beberapa akun lebih sering diminta verifikasi. Default: jendela terbuka.</div>

    <button id="go" onclick="submit()">Upload / Jadwalkan</button>
    <div class="hint">Chrome akan terbuka otomatis (kecuali headless aktif) — jangan resize atau zoom jendelanya selama proses.</div>
  </div>

  <div class="card">
    <div class="row"><label style="margin:0">Log proses</label></div>
    <pre id="log">—</pre>
  </div>
</div>

<script>
let cur = null, timer = null;
let picked = [];   // File[] yang akan diupload
let accountRows = [], sessionTimer = null;

function badge(txt, cls){ const b = document.getElementById('badge'); b.textContent = txt; b.className = cls || 'ready'; }

// ---- manajemen sesi akun ----
function selectedAccount(){
  return accountRows.find(a => a.id === document.getElementById('account').value) || null;
}
function refreshAccounts(){
  fetch('/api/accounts').then(r => r.json()).then(d => {
    accountRows = d.accounts || [];
    const sel = document.getElementById('account'), old = sel.value, saved = localStorage.getItem('selectedAccount');
    sel.innerHTML = '';
    if (!accountRows.length) sel.add(new Option('Belum ada akun', ''));
    for (const a of accountRows) sel.add(new Option('@' + a.username + (a.profile ? ' — profil sesi tersimpan' : ' — belum login'), a.id));
    sel.value = accountRows.some(a => a.id === old) ? old : (accountRows.some(a => a.id === saved) ? saved : (accountRows[0]?.id || ''));
    accountChanged();
  }).catch(e => { document.getElementById('accountState').textContent = 'Gagal membaca daftar akun: ' + e; });
}
function accountChanged(){
  const a = selectedAccount(), state = document.getElementById('accountState');
  document.getElementById('accountActions').classList.toggle('hidden', !a);
  document.getElementById('go').disabled = !a || !a.profile;
  if (!a) state.textContent = 'Tambahkan akun lalu login untuk mulai.';
  else { localStorage.setItem('selectedAccount', a.id); state.textContent = a.profile ? 'Profil sesi tersimpan. Proses login/import melakukan verifikasi ke Instagram.' : 'Akun belum memiliki sesi. Pilih login biasa atau input sessionid manual.'; }
}
function openInstagramCalendar(e){
  if(e) e.preventDefault();
  const id = document.getElementById('account')?.value || localStorage.getItem('selectedAccount');
  if(!id){ alert('Pilih akun Instagram terlebih dahulu.'); return; }
  fetch('/api/accounts/' + encodeURIComponent(id) + '/open-instagram', {method:'POST'})
    .then(r => r.json().then(d => ({ok:r.ok,d}))).then(({ok,d}) => {
      if(!ok) alert(d.msg || 'Tidak bisa membuka kalender Instagram');
    });
}
function showAddAccount(){ document.getElementById('addAccount').classList.remove('hidden'); }
function hideAddAccount(){ document.getElementById('addAccount').classList.add('hidden'); }
function addAccount(){
  const id = document.getElementById('accountId').value.trim(), username = document.getElementById('accountUsername').value.trim();
  fetch('/api/accounts', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({id, username})})
    .then(r => r.json().then(d => ({ok:r.ok, d}))).then(({ok,d}) => {
      if(!ok){ alert(d.msg || 'Gagal menambah akun'); return; }
      document.getElementById('accountId').value = ''; document.getElementById('accountUsername').value = '';
      hideAddAccount(); refreshAccounts();
    });
}
function showManualSession(){ document.getElementById('manualSession').classList.remove('hidden'); document.getElementById('sessionid').focus(); }
function hideManualSession(){ document.getElementById('manualSession').classList.add('hidden'); document.getElementById('sessionid').value = ''; }
function startSession(path, options){
  fetch(path, options).then(r => r.json().then(d => ({ok:r.ok, d}))).then(({ok,d}) => {
    if(!ok){ alert(d.msg || 'Gagal memulai proses sesi'); return; }
    document.getElementById('sessionLog').classList.remove('hidden');
    document.getElementById('sessionLog').textContent = '—';
    sessionTimer = setInterval(() => pollSession(d.job_id), 1500);
  });
}
function pollSession(jobId){
  fetch('/api/status/' + jobId).then(r => r.json()).then(d => {
    const out = document.getElementById('sessionLog'); out.textContent = d.log || '—'; out.scrollTop = out.scrollHeight;
    if(!d.running){ clearInterval(sessionTimer); sessionTimer = null; refreshAccounts(); }
  });
}
function loginAccount(){
  const a = selectedAccount(); if(!a) return;
  startSession('/api/accounts/' + encodeURIComponent(a.id) + '/login', {method:'POST'});
}
function importSession(){
  const a = selectedAccount(), value = document.getElementById('sessionid').value;
  if(!a || !value){ alert('Pilih akun dan isi sessionid.'); return; }
  const fd = new FormData(); fd.append('sessionid', value); hideManualSession();
  startSession('/api/accounts/' + encodeURIComponent(a.id) + '/manual-session', {method:'POST', body:fd});
}
function removeSession(){
  const a = selectedAccount(); if(!a) return;
  if(!confirm('Hapus akun @'+a.username+' beserta profil, sesi, dan jadwal lokalnya?\\n\\nIni tidak bisa dibatalkan. Akun akan hilang dari daftar; untuk memakainya lagi harus ditambah ulang.')) return;
  fetch('/api/accounts/' + encodeURIComponent(a.id) + '/session', {method:'DELETE'})
    .then(r => r.json().then(d => ({ok:r.ok,d}))).then(({ok,d}) => {
      if(!ok){ alert(d.msg || 'Gagal menghapus akun'); return; }
      if(localStorage.getItem('selectedAccount') === a.id) localStorage.removeItem('selectedAccount');
      refreshAccounts();
    });
}

refreshAccounts();

// ---- area file: klik / drag & drop + list ----
(function initDrop(){
  const drop = document.getElementById('drop'), fi = document.getElementById('files');
  drop.onclick = () => fi.click();
  fi.onchange = () => { addFiles(fi.files); fi.value = ''; };
  drop.addEventListener('dragover', e => { e.preventDefault(); drop.classList.add('over'); });
  drop.addEventListener('dragleave', () => drop.classList.remove('over'));
  drop.addEventListener('drop', e => { e.preventDefault(); drop.classList.remove('over'); addFiles(e.dataTransfer.files); });
})();

function addFiles(list){
  for (const f of list){
    if (!(f.type.startsWith('image/') || f.type.startsWith('video/'))) continue;
    if (picked.some(p => p.name === f.name && p.size === f.size)) continue;
    picked.push(f);
  }
  renderList();
}
function renderList(){
  const ul = document.getElementById('flist'); ul.innerHTML = '';
  picked.forEach((f, i) => {
    const li = document.createElement('li');
    const nm = document.createElement('span'); nm.className = 'nm'; nm.textContent = (i+1) + '. ' + f.name;
    const sz = document.createElement('span'); sz.className = 'sz'; sz.textContent = (f.size/1048576).toFixed(1) + ' MB';
    const rm = document.createElement('button'); rm.type = 'button'; rm.className = 'rm'; rm.textContent = '\u2715';
    rm.onclick = () => { picked.splice(i, 1); renderList(); };
    li.append(nm, sz, rm); ul.appendChild(li);
  });
}

// ---- pemilih jadwal: kalender + jam dalam satu popup ----
const MON = ['Januari','Februari','Maret','April','Mei','Juni','Juli','Agustus','September','Oktober','November','Desember'];
const HARI = ['Minggu','Senin','Selasa','Rabu','Kamis','Jumat','Sabtu'];
const p2 = n => String(n).padStart(2, '0');
let sel = null;

(function initPicker(){
  const hh = document.getElementById('hh'), mm = document.getElementById('mm'), ap = document.getElementById('ap');
  for (let i = 1; i <= 12; i++) hh.add(new Option(i, i));
  for (let i = 0; i < 60; i++) mm.add(new Option(p2(i), i));
  ap.add(new Option('AM', 'AM')); ap.add(new Option('PM', 'PM'));
})();

function h24(){
  return (+document.getElementById('hh').value % 12) + (document.getElementById('ap').value === 'PM' ? 12 : 0);
}

function togglePop(){
  const pop = document.getElementById('schPop');
  if (pop.classList.contains('hidden')) openPop(); else pop.classList.add('hidden');
}

function openPop(){
  const d = sel || new Date(Date.now() + 30 * 60000);
  document.getElementById('hh').value = (d.getHours() % 12) || 12;
  document.getElementById('mm').value = d.getMinutes();
  document.getElementById('ap').value = d.getHours() < 12 ? 'AM' : 'PM';
  document.getElementById('schErr').textContent = '';
  drawCal();
  document.getElementById('schPop').classList.remove('hidden');
}

// Kalender dikunci di bulan berjalan: Instagram menonaktifkan tombol "bulan berikutnya".
function drawCal(){
  const now = new Date(), viewY = now.getFullYear(), viewM = now.getMonth();
  document.getElementById('mLabel').textContent = MON[viewM] + ' ' + viewY;
  const g = document.getElementById('days');
  g.innerHTML = '';
  for (const t of ['M','S','S','R','K','J','S']) {
    const s = document.createElement('span'); s.textContent = t; g.appendChild(s);
  }
  const first = (new Date(viewY, viewM, 1).getDay() + 6) % 7;   // Senin = kolom pertama
  const total = new Date(viewY, viewM + 1, 0).getDate();
  for (let i = 0; i < first; i++) g.appendChild(document.createElement('span'));
  for (let d = 1; d <= total; d++) {
    const b = document.createElement('button');
    b.type = 'button'; b.textContent = d;
    if (sel && sel.getFullYear() === viewY && sel.getMonth() === viewM && sel.getDate() === d) b.className = 'sel';
    // stopPropagation: drawCal() membangun ulang grid, jadi tombol ini lepas dari DOM
    // dan listener klik-document akan mengira klik terjadi di luar popup.
    b.onclick = (e) => { e.stopPropagation(); sel = new Date(viewY, viewM, d, h24(), +document.getElementById('mm').value); drawCal(); };
    g.appendChild(b);
  }
}

function timeChanged(){
  if (sel) sel.setHours(h24(), +document.getElementById('mm').value, 0, 0);
}

function confirmSch(){
  const err = document.getElementById('schErr');
  if (!sel) { err.textContent = 'pilih tanggal dulu'; return; }
  if (sel.getTime() < Date.now() + 22 * 60000) { err.textContent = 'minimal 22 menit dari sekarang'; return; }
  const btn = document.getElementById('schBtn');
  btn.textContent = HARI[sel.getDay()] + ', ' + sel.getDate() + ' ' + MON[sel.getMonth()].slice(0,3) + ' ' +
                    sel.getFullYear() + ' · ' + p2(sel.getHours()) + ':' + p2(sel.getMinutes()) + ' WIB';
  btn.dataset.v = sel.getFullYear() + '-' + p2(sel.getMonth()+1) + '-' + p2(sel.getDate()) + 'T' +
                  p2(sel.getHours()) + ':' + p2(sel.getMinutes());
  btn.classList.add('set');
  document.getElementById('schPop').classList.add('hidden');
}

function clearSch(){
  sel = null;
  const btn = document.getElementById('schBtn');
  btn.textContent = 'Pilih tanggal & jam';
  delete btn.dataset.v;
  btn.classList.remove('set');
  document.getElementById('schPop').classList.add('hidden');
}

document.addEventListener('click', e => {
  if (!document.getElementById('schRow').contains(e.target)) document.getElementById('schPop').classList.add('hidden');
});

function submit(){
  if(!picked.length){ badge('pilih file dulu','err'); return; }
  const s = document.getElementById('schBtn').dataset.v || '';
  if (s && new Date(s).getTime() < Date.now() + 22 * 60000) { badge('jadwal terlalu cepat','err'); return; }
  const fd = new FormData();
  for(const f of picked) fd.append('files', f, f.name);
  fd.append('caption', document.getElementById('caption').value);
  fd.append('schedule', s);
  fd.append('ratio', document.getElementById('ratio').value);
  fd.append('headless', document.getElementById('headless').checked ? '1' : '0');
  fd.append('account', document.getElementById('account').value);
  document.getElementById('go').disabled = true;
  badge('mengirim...','run');
  document.getElementById('log').textContent = '—';
  fetch('/api/submit', {method:'POST', body:fd})
    .then(r => r.json())
    .then(d => {
      if(!d.ok){ badge('gagal','err'); document.getElementById('go').disabled = false;
                 document.getElementById('log').textContent = d.msg || 'gagal'; return; }
      cur = d.job_id; badge('berjalan','run');
      picked = []; renderList();
      timer = setInterval(poll, 2000);
    })
    .catch(e => { badge('gagal','err'); document.getElementById('go').disabled = false;
                  document.getElementById('log').textContent = String(e); });
}

function poll(){
  fetch('/api/status/' + cur).then(r => r.json()).then(d => {
    document.getElementById('log').textContent = d.log || '—';
    const el = document.getElementById('log'); el.scrollTop = el.scrollHeight;
    if(!d.running){
      clearInterval(timer); timer = null;
      document.getElementById('go').disabled = false;
      badge(d.exit === 0 ? 'selesai' : 'gagal', d.exit === 0 ? 'ok' : 'err');
    }
  });
}
</script>
</body>
</html>"""

SCHEDULED_HTML = """<!doctype html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Kalender Jadwal — IG Uploader</title>
<style>
:root{color-scheme:dark;--bg:#090b10;--card:#111720;--line:#2a3547;--text:#f3f5f7;--muted:#8e9aaa;--purple:#8b5cf6;--cyan:#38bdf8}*{box-sizing:border-box}body{font-family:Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--text);background:radial-gradient(circle at 10% 0%,rgba(139,92,246,.18),transparent 32rem),radial-gradient(circle at 90% 5%,rgba(56,189,248,.11),transparent 28rem),var(--bg);margin:0;padding:38px 24px 38px 278px;min-height:100vh;overflow-x:hidden}.side{position:fixed;z-index:30;left:0;top:0;bottom:0;width:238px;padding:28px 16px;background:rgba(10,13,19,.92);border-right:1px solid rgba(76,88,108,.32);backdrop-filter:blur(18px)}.side-brand{display:flex;align-items:center;gap:10px;padding:0 10px 28px}.side-brand strong{font-size:14px}.side-brand small{display:block;color:#718096;font-size:10px;margin-top:2px}.side-label{color:#657287;text-transform:uppercase;letter-spacing:.13em;font-size:10px;font-weight:800;padding:0 11px;margin:5px 0 9px}.side-nav{display:grid;gap:5px}.side-link{display:flex;align-items:center;gap:10px;color:#9aa7b8;text-decoration:none;padding:11px 12px;border-radius:10px;font-size:13px;font-weight:650}.side-link:hover{background:#171f2c;color:#e8edf3}.side-link.active{background:linear-gradient(135deg,rgba(124,58,237,.24),rgba(79,70,229,.13));color:#ddd6fe;border:1px solid rgba(139,92,246,.3)}.side-icon{width:18px;text-align:center;color:#a78bfa}.side-note{position:absolute;left:16px;right:16px;bottom:22px;color:#69778a;font-size:11px;line-height:1.5;border-top:1px solid #202a39;padding:14px 10px 0}.wrap{max-width:980px;margin:auto}a{color:#c4b5fd;text-decoration:none}.top{display:flex;align-items:flex-start;gap:14px;margin-bottom:26px}.mark{width:44px;height:44px;border-radius:14px;display:grid;place-items:center;background:linear-gradient(135deg,#f97316,#ec4899 48%,#8b5cf6);font-weight:800;flex:none}.eyebrow{font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:#a78bfa;font-weight:700;margin:1px 0 5px}h1{font-size:28px;letter-spacing:-.04em;line-height:1.1;margin:0}.sub{color:var(--muted);font-size:13px;margin:7px 0 0}.toplinks{margin-left:auto;display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end}.link{border:1px solid #3c315f;background:rgba(124,92,230,.1);border-radius:9px;padding:8px 10px;font-size:12px;font-weight:700}.link.alt{color:#a7b1bf;border-color:#344054;background:transparent}.card{background:linear-gradient(145deg,rgba(22,28,39,.92),rgba(13,17,24,.92));border:1px solid rgba(76,88,108,.38);border-radius:18px;padding:20px;box-shadow:0 18px 55px rgba(0,0,0,.22)}.calendar-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:16px}.calendar-head h2{font-size:18px;margin:0;letter-spacing:-.02em}.navbtn{border:1px solid #344054;background:#182131;color:#d9e0e9;border-radius:9px;padding:8px 12px;cursor:pointer;font-size:13px}.navbtn:hover{border-color:#7c5ce6;background:#202b3d}.month{display:flex;align-items:center;gap:8px}.grid{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:6px}.dow{text-align:center;color:#768397;text-transform:uppercase;font-size:10px;font-weight:800;letter-spacing:.08em;padding:5px 0}.day{min-height:112px;background:rgba(8,11,16,.52);border:1px solid #273347;border-radius:11px;padding:8px;overflow:hidden}.day.empty{background:transparent;border-color:transparent}.day.today{border-color:#7c5ce6;box-shadow:inset 0 0 0 1px rgba(139,92,246,.3)}.num{font-size:12px;color:#9aa7b8;font-weight:700;margin-bottom:7px}.today .num{color:#c4b5fd}.event{display:block;background:linear-gradient(135deg,rgba(124,58,237,.85),rgba(79,70,229,.8));border-radius:7px;padding:5px 6px;margin-top:5px;color:#fff;font-size:11px;line-height:1.25;overflow:hidden}.event small{display:block;color:#ddd6fe;font-size:10px;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.more{color:#9aa7b8;font-size:10px;margin-top:5px}.list-head{display:flex;align-items:center;justify-content:space-between;margin:24px 0 10px}.list-head h2{font-size:16px;margin:0}.muted{color:var(--muted);font-size:12px}.items{display:grid;gap:8px}.item{display:flex;align-items:center;gap:12px;background:rgba(8,11,16,.52);border:1px solid #273347;border-radius:11px;padding:11px 12px}.dot{width:8px;height:8px;background:#a78bfa;border-radius:50%;box-shadow:0 0 12px rgba(167,139,250,.8);flex:none}.item-main{flex:1;min-width:0}.item-time{color:#c4b5fd;font-weight:750;font-size:13px}.item-caption{color:#c2cad5;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:3px}.item-account{color:#7f8b9d;font-size:11px;margin-top:3px}.empty{padding:28px;text-align:center;color:#7f8b9d;border:1px dashed #344054;border-radius:12px}.empty strong{display:block;color:#c7d0dc;margin-bottom:5px}@media(max-width:700px){body{padding:24px 18px}.side{position:static;width:auto;padding:14px;border-right:0;border-bottom:1px solid rgba(76,88,108,.32);margin:-24px -18px 24px}.side-brand{padding:0 5px 12px}.side-nav{display:flex;flex-wrap:wrap}.side-link{padding:8px 10px}.side-note{display:none}}@media(max-width:650px){body{padding:24px 13px}.top{margin-bottom:20px}.mark{width:40px;height:40px;border-radius:12px}h1{font-size:23px}.toplinks{width:100%;margin:13px 0 0}.top{flex-wrap:wrap}.link{flex:1;text-align:center}.card{padding:14px;border-radius:15px}.grid{gap:3px}.day{min-height:78px;padding:5px;border-radius:8px}.event{padding:4px;font-size:10px}.event small{display:none}.num{margin-bottom:4px}}
</style></head><body><aside class="side"><div class="side-brand"><div class="mark">IG</div><div><strong>IG Uploader</strong><small>Local creator studio</small></div></div><div class="side-label">Workspace</div><nav class="side-nav"><a class="side-link" href="/"><span class="side-icon">⌂</span>Dashboard utama</a><a class="side-link active" href="/scheduled"><span class="side-icon">▦</span>Kalender lokal</a><a class="side-link" href="#" onclick="openInstagramCalendar(event)"><span class="side-icon">↗</span>Kalender Instagram</a></nav><div class="side-note">Sesi, file, dan jadwal diproses secara lokal di komputer ini.</div></aside><div class="wrap"><header class="top"><div class="mark">IG</div><div><div class="eyebrow">Content planner</div><h1>Kalender jadwal</h1><p class="sub">Daftar ini hanya berisi postingan yang masih menunggu dipublikasikan.</p></div></header><section class="card"><div class="calendar-head"><div class="month"><button class="navbtn" onclick="moveMonth(-1)">←</button><h2 id="monthTitle"></h2><button class="navbtn" onclick="moveMonth(1)">→</button></div><span class="muted">WIB (UTC+7)</span></div><div id="calendar" class="grid"></div></section><section class="list-head"><h2>Postingan mendatang</h2><span id="count" class="muted"></span></section><section id="items" class="items"></section></div><script>
function openInstagramCalendar(e){if(e)e.preventDefault();const id=localStorage.getItem('selectedAccount');if(!id){alert('Pilih akun dari Dashboard utama terlebih dahulu.');return;}fetch('/api/accounts/'+encodeURIComponent(id)+'/open-instagram',{method:'POST'}).then(r=>r.json().then(d=>({ok:r.ok,d}))).then(({ok,d})=>{if(!ok)alert(d.msg||'Tidak bisa membuka kalender Instagram');});}
const MONTH=['Januari','Februari','Maret','April','Mei','Juni','Juli','Agustus','September','Oktober','November','Desember'];const DOW=['Sen','Sel','Rab','Kam','Jum','Sab','Min'];let rows=[],view=new Date();
function parts(s){const [date,time]=s.split(' ');const [y,m,d]=date.split('-').map(Number);const [hh,mm]=time.split(':').map(Number);return{y,m:m-1,d,hh,mm,date};}function fmt(r){const p=parts(r.schedule);return String(p.d).padStart(2,'0')+' '+MONTH[p.m]+' '+p.y+' · '+String(p.hh).padStart(2,'0')+':'+String(p.mm).padStart(2,'0')+' WIB';}function text(el,value,cls){const n=document.createElement(el);if(cls)n.className=cls;n.textContent=value;return n;}
function render(){document.getElementById('monthTitle').textContent=MONTH[view.getMonth()]+' '+view.getFullYear();const cal=document.getElementById('calendar');cal.innerHTML='';DOW.forEach(x=>cal.appendChild(text('div',x,'dow')));const first=(new Date(view.getFullYear(),view.getMonth(),1).getDay()+6)%7,total=new Date(view.getFullYear(),view.getMonth()+1,0).getDate();for(let i=0;i<first;i++)cal.appendChild(text('div','','day empty'));for(let d=1;d<=total;d++){const cell=text('div','','day'),iso=view.getFullYear()+'-'+String(view.getMonth()+1).padStart(2,'0')+'-'+String(d).padStart(2,'0');if(iso===new Date().toISOString().slice(0,10))cell.classList.add('today');cell.appendChild(text('div',d,'num'));const events=rows.filter(r=>r.schedule.slice(0,10)===iso);events.slice(0,3).forEach(r=>{const p=parts(r.schedule),e=text('div',String(p.hh).padStart(2,'0')+':'+String(p.mm).padStart(2,'0'),'event');e.appendChild(text('small','@'+r.username));cell.appendChild(e);});if(events.length>3)cell.appendChild(text('div','+'+(events.length-3)+' lagi','more'));cal.appendChild(cell);}const list=document.getElementById('items');list.innerHTML='';document.getElementById('count').textContent=rows.length+' jadwal';if(!rows.length){const e=text('div','','empty');e.appendChild(text('strong','Belum ada postingan terjadwal'));e.appendChild(text('span','Jadwal baru akan muncul setelah proses upload berhasil diverifikasi Instagram.'));list.appendChild(e);return;}rows.forEach(r=>{const item=text('div','','item');item.appendChild(text('span','','dot'));const main=text('div','','item-main');main.appendChild(text('div',fmt(r),'item-time'));main.appendChild(text('div',r.caption||'(tanpa caption)','item-caption'));main.appendChild(text('div','@'+r.username+' · '+r.files.length+' file','item-account'));item.appendChild(main);list.appendChild(item);});}
function moveMonth(n){view.setMonth(view.getMonth()+n);render();}fetch('/api/scheduled').then(r=>r.json()).then(d=>{rows=d.scheduled||[];rows.sort((a,b)=>a.schedule.localeCompare(b.schedule));render();}).catch(()=>{rows=[];render();});
</script></body></html>"""


def load_scheduled_records():
    if not SCHEDULE_FILE.exists():
        return []
    try:
        data = json.loads(SCHEDULE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def save_scheduled_records(records):
    tmp = SCHEDULE_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, SCHEDULE_FILE)


def purge_scheduled_records():
    now = datetime.now(WIB)
    with schedule_lock:
        records = load_scheduled_records()
        keep = []
        for record in records:
            try:
                when = datetime.strptime(record["schedule"], "%Y-%m-%d %H:%M").replace(tzinfo=WIB)
            except (KeyError, TypeError, ValueError):
                continue
            if when > now:
                keep.append(record)
        if len(keep) != len(records):
            save_scheduled_records(keep)
        return sorted(keep, key=lambda r: r["schedule"])


def remember_schedule(record):
    with schedule_lock:
        records = [r for r in load_scheduled_records() if r.get("job_id") != record.get("job_id")]
        records.append(record)
        save_scheduled_records(records)


def save_job_schedule(job_id):
    with jobs_lock:
        record = jobs[job_id].get("schedule_record")
    if record:
        remember_schedule(record)


def log(job_id, line):
    job_dir = UPLOAD_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    with jobs_lock:
        jobs[job_id]["log"].append(line)
    with open(job_dir / "log.txt", "a", encoding="utf-8", errors="replace") as fh:
        fh.write(line + "\n")


def run_job(job_id, args):
    proc = subprocess.Popen(
        [sys.executable, str(HERE / "upload.py"), *args],
        cwd=str(HERE),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    for line in proc.stdout:
        log(job_id, line.rstrip("\r\n"))
    code = proc.wait()
    with jobs_lock:
        jobs[job_id]["running"] = False
        jobs[job_id]["exit"] = code
    if code == 0:
        save_job_schedule(job_id)
    log(job_id, f"[exit {code}]")


def run_session_job(job_id, command, sessionid=None):
    proc = subprocess.Popen(
        command,
        cwd=str(HERE),
        stdin=subprocess.PIPE if sessionid is not None else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if sessionid is not None:
        proc.stdin.write(sessionid)
        proc.stdin.close()
    for line in proc.stdout:
        log(job_id, line.rstrip("\r\n"))
    code = proc.wait()
    with jobs_lock:
        jobs[job_id]["running"] = False
        jobs[job_id]["exit"] = code
    log(job_id, f"[exit {code}]")


def new_job(label):
    job_id = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:4]
    with jobs_lock:
        jobs[job_id] = {"log": [label], "running": True, "exit": None}
    (UPLOAD_DIR / job_id).mkdir(parents=True, exist_ok=True)
    return job_id


def any_job_running():
    with jobs_lock:
        return any(j["running"] for j in jobs.values())


app = Flask(__name__)


@app.get("/api/accounts")
def accounts():
    rows = []
    for account in load_accounts():
        rows.append({**account, "profile": has_profile(account["id"])})
    return jsonify(ok=True, accounts=rows)


@app.post("/api/accounts")
def add_account():
    data = request.get_json(silent=True) or {}
    account_id = str(data.get("id", "")).strip()
    username = str(data.get("username", "")).strip().lstrip("@").strip()
    if not account_id or not username:
        return jsonify(ok=False, msg="Label akun dan username wajib diisi."), 400
    try:
        accounts = load_accounts()
        if any(a["id"] == account_id for a in accounts):
            return jsonify(ok=False, msg="Label akun sudah ada."), 409
        from account_store import _validate
        _validate(account_id)
        accounts.append({"id": account_id, "username": username})
        save_accounts(accounts)
    except (ValueError, OSError) as exc:
        return jsonify(ok=False, msg=str(exc)), 400
    return jsonify(ok=True)


@app.post("/api/accounts/<account_id>/login")
def start_login(account_id):
    account = get_account(account_id)
    if not account:
        return jsonify(ok=False, msg="Akun tidak ditemukan."), 404
    if any_job_running():
        return jsonify(ok=False, msg="Job lain masih berjalan — tunggu selesai."), 409
    job_id = new_job(f"$ login.py --account {account_id}")
    log(job_id, "⏳ Mohon tunggu hingga Chrome terbuka...")
    command = [sys.executable, str(HERE / "login.py"), "--account", account_id]
    threading.Thread(target=run_session_job, args=(job_id, command), daemon=True).start()
    return jsonify(ok=True, job_id=job_id)


@app.post("/api/accounts/<account_id>/manual-session")
def start_manual_session(account_id):
    account = get_account(account_id)
    if not account:
        return jsonify(ok=False, msg="Akun tidak ditemukan."), 404
    sessionid = request.form.get("sessionid", "").strip()
    if not sessionid or any(ch.isspace() for ch in sessionid):
        return jsonify(ok=False, msg="sessionid kosong atau berisi spasi/baris baru."), 400
    if any_job_running():
        return jsonify(ok=False, msg="Job lain masih berjalan — tunggu selesai."), 409
    job_id = new_job(f"$ import_session.py --account {account_id} --session-stdin")
    command = [sys.executable, str(HERE / "import_session.py"),
               "--account", account_id, "--session-stdin"]
    threading.Thread(target=run_session_job, args=(job_id, command, sessionid), daemon=True).start()
    return jsonify(ok=True, job_id=job_id)


@app.delete("/api/accounts/<account_id>/session")
def delete_session(account_id):
    if not get_account(account_id):
        return jsonify(ok=False, msg="Akun tidak ditemukan."), 404
    if any_job_running():
        return jsonify(ok=False, msg="Job lain masih berjalan — tunggu selesai."), 409
    target = profile_dir(account_id)
    if target.exists():
        shutil.rmtree(target)
    save_accounts([a for a in load_accounts() if a["id"] != account_id])
    records = [r for r in load_scheduled_records() if r.get("account_id") != account_id]
    if len(records) != len(load_scheduled_records()):
        save_scheduled_records(records)
    return jsonify(ok=True)


@app.post("/api/accounts/<account_id>/open-instagram")
def open_instagram_calendar(account_id):
    account = get_account(account_id)
    if not account:
        return jsonify(ok=False, msg="Akun tidak ditemukan."), 404
    if not has_profile(account_id):
        return jsonify(ok=False, msg="Akun belum memiliki sesi login."), 409
    if any_job_running():
        return jsonify(ok=False, msg="Job lain masih berjalan — tutup atau tunggu proses selesai."), 409

    kwargs = {
        "cwd": str(HERE),
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        kwargs["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | NEW_PROCESS_GROUP
    subprocess.Popen(
        [sys.executable, str(HERE / "open_scheduled.py"), "--account", account_id],
        **kwargs,
    )
    return jsonify(ok=True, username=account["username"])


@app.get("/scheduled")
def scheduled_page():
    purge_scheduled_records()
    return Response(SCHEDULED_HTML, mimetype="text/html")


@app.get("/api/scheduled")
def scheduled_api():
    return jsonify(ok=True, scheduled=purge_scheduled_records())


@app.get("/")
def index():
    return Response(HTML, mimetype="text/html")


@app.post("/api/submit")
def submit():
    if any_job_running():
        return jsonify(ok=False, msg="Job lain masih berjalan — tunggu selesai."), 409

    files = request.files.getlist("files")
    caption = request.form.get("caption", "").strip()
    schedule = request.form.get("schedule", "").strip()
    ratio = request.form.get("ratio", "Original")
    headless = request.form.get("headless") == "1"
    account_id = request.form.get("account", "").strip()

    account = get_account(account_id)
    if not account:
        return jsonify(ok=False, msg="Pilih akun yang sudah terdaftar."), 400
    if not has_profile(account_id):
        return jsonify(ok=False, msg="Akun belum login. Login dulu sebelum upload."), 409

    if not files or not any(f.filename for f in files):
        return jsonify(ok=False, msg="File tidak diberikan."), 400

    job_id = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:4]
    job_dir = UPLOAD_DIR / job_id
    job_dir.mkdir(parents=True)

    args = []
    file_names = []
    for f in files:
        safe_name = Path(f.filename).name
        dest = job_dir / safe_name
        f.save(dest)
        file_names.append(safe_name)
        args.append(str(dest.relative_to(HERE)))
    if caption:
        args.append(caption)
    schedule_wall = ""
    if schedule:
        schedule_wall = datetime.fromisoformat(schedule).strftime("%Y-%m-%d %H:%M")
        args += ["--schedule", schedule_wall]
    args += ["--ratio", ratio, "--account", account_id]
    if headless:
        args.append("--headless")

    schedule_record = None
    if schedule_wall:
        schedule_record = {
            "job_id": job_id,
            "account_id": account_id,
            "username": account["username"],
            "schedule": schedule_wall,
            "caption": caption,
            "files": file_names,
        }
    with jobs_lock:
        jobs[job_id] = {"log": [f"$ upload.py {' '.join(a if ' ' not in a else chr(34)+a+chr(34) for a in args)}"],
                        "running": True, "exit": None, "schedule_record": schedule_record}
    threading.Thread(target=run_job, args=(job_id, args), daemon=True).start()
    return jsonify(ok=True, job_id=job_id)


@app.get("/api/status/<job_id>")
def status(job_id):
    with jobs_lock:
        j = jobs.get(job_id)
        if not j:
            return jsonify(ok=False), 404
        return jsonify(ok=True, running=j["running"], exit=j["exit"], log="\n".join(j["log"]))


def schedule_cleanup_loop():
    while True:
        threading.Event().wait(60)
        try:
            purge_scheduled_records()
        except OSError:
            pass


if __name__ == "__main__":
    purge_scheduled_records()
    threading.Thread(target=schedule_cleanup_loop, daemon=True).start()
    print(f"🌐 Dashboard: http://127.0.0.1:{PORT}")
    app.run(host="127.0.0.1", port=PORT, threaded=True)