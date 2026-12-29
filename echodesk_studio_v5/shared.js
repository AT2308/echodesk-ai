const $=id=>document.getElementById(id)
const icons={
Printer:'M6 8V3h12v5M6 17H3V8h18v9h-3M6 14h12v7H6zM17 11h1',
Teams:'M2 6h13v12H2zM15 10l7-4v12l-7-4z',
'Sign-in':'M10 4H4v16h6M9 12h12m-5-5 5 5-5 5', 
sound:'M3 10v4M7.5 6v12M12 2v20M16.5 7v10M21 9v6',
mic:'M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0zM5 11a7 7 0 0 0 14 0M12 18v4M9 22h6',
settings:'M3 7h4m4 0h10M3 17h10m4 0h4M7 7a2 2 0 1 0 4 0a2 2 0 1 0-4 0M13 17a2 2 0 1 0 4 0a2 2 0 1 0-4 0',
VPN:'M12 2 3 6v5q0 7 9 11 9-4 9-11V6z M8 12l3 3 5-6',
email:'M2 5h20v14H2z M2 6l10 7 10-7','Wi-Fi':'M2 8q10-9 20 0 M5 12q7-7 14 0 M8 16q4-4 8 0 M12 20v.1',
send:'M12 20V4M5 11l7-7 7 7',arrow:'M4 12h16m-6-6 6 6-6 6',
reports:'M3 4h18v13H9l-6 4zM8 9h8m-8 4h5',incidents:'m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
flag:'M12 3 1 21h22zM12 10v4m0 3v.1',link:'M10 14l4-4M8 10l-3 3a4.25 4.25 0 0 0 6 6l3-3M10 8l3-3a4.25 4.25 0 0 1 6 6l-3 3',
lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3',close:'M6 6l12 12M6 18 18 6',
search:'M17 10a7 7 0 1 1-14 0a7 7 0 1 1 14 0M15 15l6 6',
exit:'M10 4H4v16h6M9 12h12m-5-5 5 5-5 5',next:'M9 6l6 6-6 6'}
function icon(name){return '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+(icons[name]||icons.sound)+'"/></svg>'}
document.querySelectorAll('[data-icon]').forEach(e=>e.innerHTML=icon(e.dataset.icon))
function node(p,tag,cls='',txt=''){const e=document.createElement(tag);e.className=cls;e.textContent=txt;p.append(e);return e}
