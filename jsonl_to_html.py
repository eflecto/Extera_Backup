#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Конвертер бэкапа Chat Backup (messages.jsonl) -> читаемый HTML.
Понимает и личку, и группы: каждый участник со своим цветом и именем.

Использование:
    python3 jsonl_to_html.py messages.jsonl [output.html] [names.json]

names.json (id -> имя) пишется новыми версиями плагина рядом с messages.jsonl.
Если в самих сообщениях уже есть поле from_name, names.json не обязателен.
"""
import sys
import os
import json


def load_messages(path):
    msgs = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                msgs.append(json.loads(line))
            except Exception:
                pass
    msgs.sort(key=lambda m: (m.get("date", 0), m.get("id", 0)))
    return msgs


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root {
    --bg:#0e1621; --panel:#17212b; --in:#182533; --out:#2b5278;
    --text:#e8eef4; --muted:#7d8e9e; --accent:#6ab3f3; --sep:#1b2733;
  }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--text);
    font-family:-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
    font-size:15px; line-height:1.45; }
  header { position:sticky; top:0; z-index:10; background:var(--panel);
    padding:12px 16px; border-bottom:1px solid var(--sep); }
  header h1 { margin:0 0 4px; font-size:16px; font-weight:600; }
  header .meta { color:var(--muted); font-size:12px; }
  .searchbar { margin-top:10px; display:flex; gap:8px; }
  .searchbar input { flex:1; background:var(--bg); border:1px solid var(--sep);
    color:var(--text); border-radius:18px; padding:8px 14px; font-size:14px; outline:none; }
  .searchbar input:focus { border-color:var(--accent); }
  .searchbar .count { color:var(--muted); font-size:12px; align-self:center; white-space:nowrap; }
  main { max-width:820px; margin:0 auto; padding:16px 12px 80px; }
  .daysep { text-align:center; margin:18px 0 12px; }
  .daysep span { background:var(--panel); color:var(--muted); font-size:12px;
    padding:4px 12px; border-radius:12px; }
  .row { display:flex; margin:2px 0; }
  .row.out { justify-content:flex-end; }
  .bubble { max-width:78%; padding:7px 11px; border-radius:14px; background:var(--in);
    position:relative; word-wrap:break-word; overflow-wrap:anywhere; white-space:pre-wrap; }
  .row.out .bubble { background:var(--out); }
  .name { font-size:12px; font-weight:600; margin-bottom:2px; }
  .reply { border-left:2px solid var(--accent); padding:2px 8px; margin-bottom:4px;
    font-size:12px; color:var(--muted); }
  .media { display:inline-block; margin:4px 0 2px; padding:6px 10px;
    background:rgba(255,255,255,0.06); border-radius:8px; font-size:13px; }
  .time { font-size:11px; color:var(--muted); margin-top:3px; text-align:right; }
  .row.out .time { color:#bcd6ee; }
  a { color:var(--accent); }
  .hidden { display:none !important; }
  mark { background:#f3d36a; color:#1a1a1a; border-radius:2px; }
  #empty { text-align:center; color:var(--muted); padding:40px 0; }
</style>
</head>
<body>
<header>
  <h1>__TITLE__</h1>
  <div class="meta">__META__</div>
  <div class="searchbar">
    <input id="q" type="search" placeholder="Поиск по сообщениям…" autocomplete="off">
    <span class="count" id="qcount"></span>
  </div>
</header>
<main id="chat"></main>
<div id="empty" class="hidden">Ничего не найдено</div>

<script id="data" type="application/json">__DATA__</script>
<script id="names" type="application/json">__NAMES__</script>
<script>
const MSGS = JSON.parse(document.getElementById('data').textContent);
const NAMES = JSON.parse(document.getElementById('names').textContent);
const SELF_LABEL = "Вы";
const PEER_LABEL = "Собеседник";
const PALETTE = ["#e17076","#7bc862","#e5ca77","#65aadd","#a695e7","#ee7aae","#6ec9cb","#f08d4f","#cf8aef","#74c0a8"];

function senderId(m){
  if(m.from) return m.from.user_id||m.from.chat_id||m.from.channel_id||0;
  return 0;
}
function senderName(m){
  if(m.out) return SELF_LABEL;
  if(m.from_name) return m.from_name;
  const id = senderId(m);
  if(NAMES[id]) return NAMES[id];
  return id ? ("id"+id) : PEER_LABEL;
}
function colorFor(key){
  let h=0; const s=String(key);
  for(let i=0;i<s.length;i++) h=(h*31 + s.charCodeAt(i))>>>0;
  return PALETTE[h % PALETTE.length];
}

// Групповой режим, если разных отправителей (кроме себя) больше одного.
const distinct = new Set();
for(const m of MSGS){ if(!m.out) distinct.add(senderId(m)||senderName(m)); }
const GROUP = distinct.size > 1;

function fmtBytes(n){
  if(!n) return "";
  if(n<1024) return n+" Б";
  if(n<1048576) return (n/1024).toFixed(1)+" КБ";
  return (n/1048576).toFixed(1)+" МБ";
}
function esc(s){ return (s||"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;"); }
function linkify(s){ return s.replace(/(https?:\/\/[^\s]+)/g,'<a href="$1" target="_blank" rel="noopener">$1</a>'); }
function mediaChip(m){
  if(!m) return "";
  const t=m.type||"";
  if(t.indexOf("WebPage")!==-1) return "";
  if(t.indexOf("Photo")!==-1) return '<div class="media">📷 Фото</div>';
  if(t.indexOf("Geo")!==-1) return '<div class="media">📍 Геолокация</div>';
  if(t.indexOf("Poll")!==-1) return '<div class="media">📊 Опрос</div>';
  if(t.indexOf("Contact")!==-1) return '<div class="media">👤 Контакт</div>';
  if(t.indexOf("Document")!==-1){
    const mime=m.mime||""; let icon="📎";
    if(mime.indexOf("video")===0) icon="🎬";
    else if(mime.indexOf("audio")===0) icon="🎵";
    else if(mime.indexOf("image")===0) icon="🖼";
    const name=esc(m.file_name||"файл");
    const size=m.size?" · "+fmtBytes(m.size):"";
    return '<div class="media">'+icon+' '+name+size+'</div>';
  }
  return '<div class="media">📄 '+esc(t.replace("TLRPC$TL_messageMedia",""))+'</div>';
}
function dayKey(d){ const x=new Date(d*1000); return x.getFullYear()+"-"+x.getMonth()+"-"+x.getDate(); }
function dayLabel(d){ return new Date(d*1000).toLocaleDateString(undefined,{day:'numeric',month:'long',year:'numeric'}); }
function timeLabel(d){ return new Date(d*1000).toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit'}); }

function render(filter){
  const chat=document.getElementById('chat');
  chat.innerHTML="";
  const f=(filter||"").trim().toLowerCase();
  let lastDay=null, shown=0, lastSender=null;
  for(const m of MSGS){
    const text=m.text||"";
    const nm=senderName(m);
    if(f && text.toLowerCase().indexOf(f)===-1 &&
       nm.toLowerCase().indexOf(f)===-1 &&
       !(m.media&&(m.media.file_name||"").toLowerCase().indexOf(f)!==-1)) continue;

    const dk=dayKey(m.date);
    if(dk!==lastDay){
      const sep=document.createElement('div');
      sep.className='daysep';
      sep.innerHTML='<span>'+dayLabel(m.date)+'</span>';
      chat.appendChild(sep);
      lastDay=dk; lastSender=null;
    }
    const out=!!m.out;
    const row=document.createElement('div');
    row.className='row'+(out?' out':'');
    const showName=(nm!==lastSender) && (out ? false : (GROUP || true));
    lastSender=nm;

    let body="";
    if(showName){
      const col = out ? '#a8d2f5' : colorFor(senderId(m)||nm);
      body+='<div class="name" style="color:'+col+'">'+esc(nm)+'</div>';
    }
    if(m.reply_to_msg_id) body+='<div class="reply">↩ ответ на #'+m.reply_to_msg_id+'</div>';
    body+=mediaChip(m.media);
    let t=linkify(esc(text));
    if(f){
      const re=new RegExp('('+f.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+')','ig');
      t=t.replace(re,'<mark>$1</mark>');
    }
    if(text) body+='<div class="txt">'+t+'</div>';
    body+='<div class="time">'+timeLabel(m.date)+'</div>';

    const bubble=document.createElement('div');
    bubble.className='bubble';
    bubble.innerHTML=body;
    row.appendChild(bubble);
    chat.appendChild(row);
    shown++;
  }
  document.getElementById('empty').classList.toggle('hidden', shown>0);
  document.getElementById('qcount').textContent =
    f ? (shown+" из "+MSGS.length) : (MSGS.length+" сообщений");
}

let tmr=null;
document.getElementById('q').addEventListener('input', e=>{
  clearTimeout(tmr);
  tmr=setTimeout(()=>render(e.target.value),150);
});
render("");
</script>
</body>
</html>"""


def build_html(msgs, title, names):
    import datetime
    n = len(msgs)
    if n:
        d0 = msgs[0].get("date", 0)
        d1 = msgs[-1].get("date", 0)
        def fmt(ts):
            return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%d.%m.%Y") if ts else "?"
        people = len(set((m.get("from") or {}).get("user_id") for m in msgs if not m.get("out")))
        meta = f"{n} сообщений · участников (кроме вас): {people} · период {fmt(d0)} – {fmt(d1)}"
    else:
        meta = "0 сообщений"

    data = json.dumps(msgs, ensure_ascii=False).replace("<", "\\u003c")
    names_json = json.dumps(names or {}, ensure_ascii=False).replace("<", "\\u003c")

    return (HTML_TEMPLATE
            .replace("__TITLE__", title)
            .replace("__META__", meta)
            .replace("__DATA__", data)
            .replace("__NAMES__", names_json))


def main():
    if len(sys.argv) < 2:
        print("Использование: python3 jsonl_to_html.py messages.jsonl [output.html] [names.json]")
        sys.exit(1)
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(src)[0] + ".html"
    names = {}
    # names.json: явным третьим аргументом или автоматически рядом с источником
    names_path = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(src)), "names.json")
    if os.path.exists(names_path):
        try:
            with open(names_path, "r", encoding="utf-8") as f:
                names = json.load(f)
        except Exception:
            pass
    msgs = load_messages(src)
    html = build_html(msgs, "Бэкап чата", names)
    with open(dst, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Готово: {dst} ({len(msgs)} сообщений, имён в карте: {len(names)})")


if __name__ == "__main__":
    main()
