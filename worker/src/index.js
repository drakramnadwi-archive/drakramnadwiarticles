// Email subscriptions for www.drakramnadwiarticles.com
// HTTP: /api/subscribe (POST), /confirm, /manage, /u (unsubscribe, incl. RFC 8058 one-click)
// Cron (every 10 min): pick up new posts from SITE/data/latest.json, send per-post emails
// (waiting up to 24 h for the reader's language), daily digests (07:00 UK) and weekly digests (Fri 07:00 UK).

const DAY = 86400000;
const BATCH = 40;               // emails per cron run (stays under Worker subrequest limits)
const WAIT_FOR_TRANSLATION = DAY;

// ---------- strings ----------
const S = {
  en: {
    name: 'Dr Mohammad Akram Nadwi — Article archive', dir: 'ltr',
    confirmSubj: 'Please confirm your subscription', confirmBody: 'Please confirm that you would like to receive emails from the article archive of Dr Mohammad Akram Nadwi.',
    confirmBtn: 'Confirm subscription', ignore: 'If you did not ask for this, ignore this email and nothing will happen.',
    manageSubj: 'Your subscription settings', manageBody: 'Someone (hopefully you) asked to subscribe this address, which is already subscribed. Use the link below to change how often you get emails, or to unsubscribe.',
    manageBtn: 'Manage subscription',
    confirmed: 'You are subscribed', confirmedTx: 'Thank you. New articles will arrive by email as you chose.',
    bad: 'This link is no longer valid', badTx: 'It may have expired or already been used.',
    freq: 'How often', post: 'Each new article', daily: 'Daily digest', weekly: 'Weekly digest (Fridays)',
    lang: 'Language', orig: 'As originally written', save: 'Save', saved: 'Your settings have been saved.',
    unsub: 'Unsubscribe', unsubQ: 'Unsubscribe from all emails?', unsubbed: 'You have been unsubscribed', unsubbedTx: 'You will not receive any more emails. You can subscribe again at any time on the archive.',
    newSubj: t => `New article: ${t}`, newSubjN: n => `${n} new articles`, dailySubj: 'Daily digest', weeklySubj: 'Weekly digest',
    read: 'Read', mt: 'Machine translation', origNote: 'Not yet translated — shown in the original language',
    footer: 'You receive these emails because you subscribed on the archive.', back: 'Back to the archive',
  },
  ar: {
    name: 'أرشيف مقالات الدكتور محمد أكرم الندوي', dir: 'rtl',
    confirmSubj: 'يرجى تأكيد اشتراكك', confirmBody: 'يرجى تأكيد رغبتك في تلقي رسائل أرشيف مقالات الدكتور محمد أكرم الندوي.',
    confirmBtn: 'تأكيد الاشتراك', ignore: 'إذا لم تطلب ذلك فتجاهل هذه الرسالة ولن يحدث شيء.',
    manageSubj: 'إعدادات اشتراكك', manageBody: 'طلب أحدهم (نرجو أن تكون أنت) الاشتراك بهذا العنوان، وهو مشترك بالفعل. استخدم الرابط أدناه لتغيير عدد الرسائل أو لإلغاء الاشتراك.',
    manageBtn: 'إدارة الاشتراك',
    confirmed: 'تم اشتراكك', confirmedTx: 'شكرًا لك. ستصلك المقالات الجديدة بالبريد كما اخترت.',
    bad: 'هذا الرابط لم يعد صالحًا', badTx: 'ربما انتهت صلاحيته أو استُخدم من قبل.',
    freq: 'عدد الرسائل', post: 'رسالة لكل مقال جديد', daily: 'ملخص يومي', weekly: 'ملخص أسبوعي (يوم الجمعة)',
    lang: 'اللغة', orig: 'بلغة كتابتها الأصلية', save: 'حفظ', saved: 'تم حفظ إعداداتك.',
    unsub: 'إلغاء الاشتراك', unsubQ: 'هل تريد إلغاء الاشتراك في جميع الرسائل؟', unsubbed: 'تم إلغاء اشتراكك', unsubbedTx: 'لن تصلك رسائل أخرى، ويمكنك الاشتراك مجددًا في أي وقت من الأرشيف.',
    newSubj: t => `مقال جديد: ${t}`, newSubjN: n => `مقالات جديدة (${n})`, dailySubj: 'الملخص اليومي', weeklySubj: 'الملخص الأسبوعي',
    read: 'اقرأ', mt: 'ترجمة آلية', origNote: 'لم يُترجم بعد — معروض بلغته الأصلية',
    footer: 'تصلك هذه الرسائل لأنك اشتركت في الأرشيف.', back: 'العودة إلى الأرشيف',
  },
  ur: {
    name: 'ڈاکٹر محمد اکرم ندوی کے مضامین کا آرکائیو', dir: 'rtl',
    confirmSubj: 'براہِ کرم اپنی رکنیت کی تصدیق کریں', confirmBody: 'براہِ کرم تصدیق کریں کہ آپ ڈاکٹر محمد اکرم ندوی کے مضامین کے آرکائیو سے ای میل حاصل کرنا چاہتے ہیں۔',
    confirmBtn: 'رکنیت کی تصدیق کریں', ignore: 'اگر آپ نے یہ درخواست نہیں کی تو اس ای میل کو نظر انداز کر دیں۔',
    manageSubj: 'آپ کی رکنیت کی ترتیبات', manageBody: 'کسی نے (امید ہے آپ نے) اس پتے کو رکن بنانے کی درخواست کی، جو پہلے سے رکن ہے۔ ای میلز کی تعداد بدلنے یا رکنیت ختم کرنے کے لیے نیچے کا لنک استعمال کریں۔',
    manageBtn: 'رکنیت کا انتظام',
    confirmed: 'آپ کی رکنیت فعال ہو گئی', confirmedTx: 'شکریہ۔ نئے مضامین آپ کے انتخاب کے مطابق ای میل سے آئیں گے۔',
    bad: 'یہ لنک اب درست نہیں', badTx: 'ممکن ہے اس کی مدت ختم ہو گئی ہو یا یہ پہلے استعمال ہو چکا ہو۔',
    freq: 'کتنی بار', post: 'ہر نئے مضمون پر', daily: 'روزانہ خلاصہ', weekly: 'ہفتہ وار خلاصہ (جمعہ)',
    lang: 'زبان', orig: 'اصل زبان میں', save: 'محفوظ کریں', saved: 'آپ کی ترتیبات محفوظ ہو گئیں۔',
    unsub: 'رکنیت ختم کریں', unsubQ: 'کیا آپ تمام ای میلز سے رکنیت ختم کرنا چاہتے ہیں؟', unsubbed: 'آپ کی رکنیت ختم ہو گئی', unsubbedTx: 'اب آپ کو مزید ای میلز نہیں آئیں گی۔ آپ کسی بھی وقت آرکائیو پر دوبارہ رکن بن سکتے ہیں۔',
    newSubj: t => `نیا مضمون: ${t}`, newSubjN: n => `${n} نئے مضامین`, dailySubj: 'روزانہ خلاصہ', weeklySubj: 'ہفتہ وار خلاصہ',
    read: 'پڑھیں', mt: 'مشینی ترجمہ', origNote: 'ابھی ترجمہ نہیں ہوا — اصل زبان میں',
    footer: 'یہ ای میلز آپ کو اس لیے آتی ہیں کہ آپ نے آرکائیو پر رکنیت لی۔', back: 'آرکائیو پر واپس',
  },
};
const LANG_NAMES = { en: { en: 'English', ar: 'Arabic', ur: 'Urdu' }, ar: { en: 'الإنجليزية', ar: 'العربية', ur: 'الأردية' }, ur: { en: 'انگریزی', ar: 'عربی', ur: 'اردو' } };
const FREQS = ['post', 'daily', 'weekly'];
const LANGS = ['orig', 'en', 'ar', 'ur'];
const uiOf = u => (S[u] ? u : 'en');

// ---------- helpers ----------
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const token = () => [...crypto.getRandomValues(new Uint8Array(24))].map(b => b.toString(16).padStart(2, '0')).join('');
const site = env => (env.SITE_URL || 'https://www.drakramnadwiarticles.com').replace(/\/$/, '');
const base = (env, req) => (env.BASE_URL || new URL(req?.url || 'https://x').origin).replace(/\/$/, '');
const cors = env => ({ 'Access-Control-Allow-Origin': site(env), 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS', 'Access-Control-Allow-Headers': 'content-type', 'Vary': 'Origin' });
const json = (env, obj, status = 200) => new Response(JSON.stringify(obj), { status, headers: { 'content-type': 'application/json', ...cors(env) } });
const fontFor = l => (l === 'ur' ? "'Noto Nastaliq Urdu','Jameel Noori Nastaleeq',serif" : l === 'ar' ? "'Noto Naskh Arabic','Amiri',serif" : "'Open Sans',Arial,sans-serif");

async function meta(env, k, v) {
  if (v === undefined) return (await env.DB.prepare('SELECT v FROM meta WHERE k=?').bind(k).first())?.v ?? null;
  await env.DB.prepare('INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v').bind(k, String(v)).run();
}

// ---------- email ----------
async function sendMail(env, { to, subject, html, text, headers }) {
  const fromEmail = env.FROM_EMAIL || 'updates@drakramnadwiarticles.com';
  const fromName = env.FROM_NAME || 'Dr Akram Nadwi Articles';
  if (env.DRY_RUN) {   // local testing only
    await env.DB.prepare('INSERT INTO meta(k,v) VALUES(?,?)').bind(`mail:${Date.now()}:${Math.random()}`, JSON.stringify({ to, subject, text, headers })).run();
    return;
  }
  if (env.EMAIL) {
    return env.EMAIL.send({ to, from: { email: fromEmail, name: fromName }, subject, html, text, headers });
  }
  if (env.BREVO_API_KEY) {
    const r = await fetch('https://api.brevo.com/v3/smtp/email', {
      method: 'POST', headers: { 'api-key': env.BREVO_API_KEY, 'content-type': 'application/json', accept: 'application/json' },
      body: JSON.stringify({ sender: { email: fromEmail, name: fromName }, to: [{ email: to }], subject, htmlContent: html, textContent: text, headers }),
    });
    if (!r.ok) throw new Error(`brevo ${r.status} ${(await r.text()).slice(0, 200)}`);
    return;
  }
  if (env.RESEND_API_KEY) {
    const r = await fetch('https://api.resend.com/emails', {
      method: 'POST', headers: { authorization: `Bearer ${env.RESEND_API_KEY}`, 'content-type': 'application/json' },
      body: JSON.stringify({ from: `${fromName} <${fromEmail}>`, to: [to], subject, html, text, headers }),
    });
    if (!r.ok) throw new Error(`resend ${r.status} ${(await r.text()).slice(0, 200)}`);
    return;
  }
  throw new Error('no email provider configured');
}

function layout(ui, inner, footer = '') {
  const s = S[ui];
  return `<!doctype html><html lang="${ui}" dir="${s.dir}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;background:#f4f5f7;font-family:${fontFor(ui)};color:#212d39">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f4f5f7"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:620px;background:#fff;border-radius:6px;overflow:hidden" dir="${s.dir}">
<tr><td style="background:#212d39;padding:18px 24px;border-bottom:4px solid #ffa600"><span style="color:#fff;font-size:18px;font-weight:600;font-family:${fontFor(ui)}">${esc(s.name)}</span></td></tr>
<tr><td style="padding:24px;font-size:16px;line-height:1.6">${inner}</td></tr>
${footer ? `<tr><td style="padding:16px 24px;border-top:1px solid #e5e7eb;font-size:13px;color:#6b7280;line-height:1.6">${footer}</td></tr>` : ''}
</table></td></tr></table></body></html>`;
}
const button = (href, label) => `<p style="margin:24px 0"><a href="${esc(href)}" style="background:#ffa600;color:#212d39;text-decoration:none;font-weight:700;padding:12px 22px;border-radius:4px;display:inline-block">${esc(label)}</a></p>`;

function pick(post, lang) {
  // returns {title, ex, lang, note} in the reader's language, falling back to the original
  if (lang !== 'orig' && lang !== post.lang && post.v[lang]) return { ...post.v[lang], lang, mt: true };
  return { ...post.v.o, lang: post.lang, mt: false, fallback: lang !== 'orig' && lang !== post.lang };
}

function postEmail(env, sub, posts, kind) {
  const ui = uiOf(sub.ui), s = S[ui], B = env._base;
  const manage = `${B}/manage?t=${sub.token}`, unsub = `${B}/u?t=${sub.token}`;
  const items = posts.map(p => {
    const v = pick(p, sub.lang), d = ['ar', 'ur'].includes(v.lang) ? 'rtl' : 'ltr';
    const link = `${site(env)}/#a-${p.id}`;
    const note = v.mt ? s.mt : v.fallback ? s.origNote : '';
    return { v, link, html: `<div style="margin:0 0 26px" dir="${d}">
<div style="font-size:13px;color:#6b7280" dir="${s.dir}">${esc(p.date.slice(0, 10))}${note ? ` · ${esc(note)}` : ''}</div>
<h2 style="margin:4px 0 8px;font-size:20px;line-height:1.5;font-family:${fontFor(v.lang)}" lang="${v.lang}"><a href="${link}" style="color:#212d39;text-decoration:none">${esc(v.title)}</a></h2>
<p style="margin:0 0 8px;font-family:${fontFor(v.lang)};line-height:${v.lang === 'ur' ? 2.1 : 1.7}" lang="${v.lang}">${esc(v.ex)}</p>
<a href="${link}" style="color:#c27c00;font-weight:600">${esc(s.read)} →</a></div>` };
  });
  const subject = kind === 'post' ? (posts.length === 1 ? s.newSubj(items[0].v.title.slice(0, 90)) : s.newSubjN(posts.length))
    : kind === 'daily' ? `${s.dailySubj} — ${posts.length}` : `${s.weeklySubj} — ${posts.length}`;
  const footer = `${esc(s.footer)}<br><a href="${manage}" style="color:#6b7280">${esc(s.manageBtn)}</a> · <a href="${unsub}" style="color:#6b7280">${esc(s.unsub)}</a>`;
  const html = layout(ui, items.map(i => i.html).join(''), footer);
  const text = items.map(i => `${i.v.title}\n${i.v.ex}\n${i.link}\n`).join('\n') + `\n--\n${s.footer}\n${s.manageBtn}: ${manage}\n${s.unsub}: ${unsub}\n`;
  return {
    to: sub.email, subject, html, text,
    headers: { 'List-Unsubscribe': `<${B}/u?t=${sub.token}&one=1>`, 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click' },
  };
}

// ---------- pages ----------
function page(env, ui, title, body, status = 200) {
  const s = S[uiOf(ui)];
  const html = `<!doctype html><html lang="${ui}" dir="${s.dir}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>${esc(title)}</title>
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@500;600&family=Open+Sans:wght@400;600&family=Noto+Naskh+Arabic:wght@400;600&family=Noto+Nastaliq+Urdu&display=swap" rel="stylesheet">
<style>body{margin:0;background:#f4f5f7;font-family:${fontFor(ui)};color:#212d39}header{background:#212d39;color:#fff;padding:18px 24px;border-bottom:4px solid #ffa600;font:600 18px ${ui === 'en' ? 'Poppins,sans-serif' : fontFor(ui)}}
main{max-width:560px;margin:32px auto;background:#fff;border-radius:6px;padding:28px}h1{font-size:22px;margin:0 0 12px;line-height:1.5}fieldset{border:0;padding:0;margin:0 0 18px}legend{font-weight:600;margin-bottom:6px}
label{display:block;padding:4px 0}button{background:#ffa600;color:#212d39;border:0;border-radius:4px;padding:11px 20px;font:inherit;font-weight:700;cursor:pointer}.sec{background:#fff;border:1px solid #d1d5db;color:#374151}
a{color:#c27c00}.ok{background:#ecfdf5;border-radius:4px;padding:10px 12px;margin-bottom:16px}</style></head>
<body><header>${esc(s.name)}</header><main><h1>${esc(title)}</h1>${body}<p style="margin-top:28px"><a href="${site(env)}">${esc(s.back)}</a></p></main></body></html>`;
  return new Response(html, { status, headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' } });
}

async function bySubToken(env, t) {
  if (!t || !/^[0-9a-f]{48}$/.test(t)) return null;
  return env.DB.prepare('SELECT * FROM subscribers WHERE token=?').bind(t).first();
}

function manageForm(sub, msg) {
  const s = S[uiOf(sub.ui)], ln = LANG_NAMES[uiOf(sub.ui)];
  const r = (name, val, label, cur) => `<label><input type="radio" name="${name}" value="${val}" ${cur === val ? 'checked' : ''}> ${esc(label)}</label>`;
  return `${msg ? `<div class="ok">${esc(msg)}</div>` : ''}<p dir="ltr" style="text-align:start">${esc(sub.email)}</p>
<form method="post"><fieldset><legend>${esc(s.freq)}</legend>${FREQS.map(f => r('freq', f, s[f], sub.freq)).join('')}</fieldset>
<fieldset><legend>${esc(s.lang)}</legend>${r('lang', 'orig', s.orig, sub.lang)}${['en', 'ar', 'ur'].map(l => r('lang', l, ln[l], sub.lang)).join('')}</fieldset>
<button name="act" value="save">${esc(s.save)}</button></form>
<form method="post" style="margin-top:22px"><button class="sec" name="act" value="unsub">${esc(s.unsub)}</button></form>`;
}

// ---------- HTTP ----------
async function subscribe(req, env) {
  let b;
  try { b = await req.json(); } catch { return json(env, { ok: false, error: 'bad request' }, 400); }
  if (b.hp) return json(env, { ok: true });                                 // honeypot: bots fill hidden fields
  const email = String(b.email || '').trim().toLowerCase();
  if (email.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) return json(env, { ok: false, error: 'email' }, 400);
  const freq = FREQS.includes(b.freq) ? b.freq : 'weekly', lang = LANGS.includes(b.lang) ? b.lang : 'orig', ui = uiOf(b.ui);
  const now = Date.now(), ip = req.headers.get('cf-connecting-ip') || '?';
  const hits = await env.DB.prepare('SELECT COUNT(*) n FROM hits WHERE ip=? AND ts>?').bind(ip, now - 3600000).first();
  if (hits.n >= 6) return json(env, { ok: false, error: 'rate' }, 429);
  await env.DB.prepare('INSERT INTO hits(ip,ts) VALUES(?,?)').bind(ip, now).run();

  let sub = await env.DB.prepare('SELECT * FROM subscribers WHERE email=?').bind(email).first();
  if (sub && sub.mailed_at > now - 10 * 60000) return json(env, { ok: true });   // don't flood one inbox
  const B = env._base;
  if (sub && sub.status === 'active') {
    await env.DB.prepare('UPDATE subscribers SET mailed_at=? WHERE id=?').bind(now, sub.id).run();
    const s = S[uiOf(sub.ui)];
    await sendMail(env, { to: email, subject: s.manageSubj, text: `${s.manageBody}\n\n${B}/manage?t=${sub.token}`,
      html: layout(uiOf(sub.ui), `<p>${esc(s.manageBody)}</p>${button(`${B}/manage?t=${sub.token}`, s.manageBtn)}`) });
    return json(env, { ok: true });
  }
  const t = token();
  if (sub) await env.DB.prepare("UPDATE subscribers SET status='pending',freq=?,lang=?,ui=?,token=?,created=?,mailed_at=? WHERE id=?").bind(freq, lang, ui, t, now, now, sub.id).run();
  else await env.DB.prepare("INSERT INTO subscribers(email,freq,lang,ui,token,status,created,mailed_at) VALUES(?,?,?,?,?,'pending',?,?)").bind(email, freq, lang, ui, t, now, now).run();
  const s = S[ui];
  await sendMail(env, { to: email, subject: s.confirmSubj, text: `${s.confirmBody}\n\n${B}/confirm?t=${t}\n\n${s.ignore}`,
    html: layout(ui, `<p>${esc(s.confirmBody)}</p>${button(`${B}/confirm?t=${t}`, s.confirmBtn)}<p style="color:#6b7280;font-size:14px">${esc(s.ignore)}</p>`) });
  return json(env, { ok: true });
}

async function report(req, env) {
  let b;
  try { b = await req.json(); } catch { return json(env, { ok: false }, 400); }
  const id = Number(b.id), text = String(b.text || '').trim().slice(0, 4000), lang = String(b.lang || '').slice(0, 8);
  const email = String(b.email || '').trim().slice(0, 254), ui = uiOf(b.ui);
  if (!Number.isInteger(id) || !text) return json(env, { ok: false }, 400);
  const now = Date.now(), ip = req.headers.get('cf-connecting-ip') || '?';
  const hits = await env.DB.prepare('SELECT COUNT(*) n FROM hits WHERE ip=? AND ts>?').bind(ip, now - 3600000).first();
  if (hits.n >= 10) return json(env, { ok: false, error: 'rate' }, 429);
  await env.DB.batch([
    env.DB.prepare('INSERT INTO hits(ip,ts) VALUES(?,?)').bind(ip, now),
    env.DB.prepare('INSERT INTO reports(post_id,lang,text,email,ui,ts) VALUES(?,?,?,?,?,?)').bind(id, lang, text, email, ui, now),
  ]);
  if (env.ADMIN_EMAIL) {
    const link = `${site(env)}/#a-${id}`;
    try {
      await sendMail(env, { to: env.ADMIN_EMAIL, subject: `Translation report: article ${id} (${lang})`,
        text: `${text}\n\nArticle: ${link}\nLanguage tab: ${lang}\nFrom: ${email || '(no email given)'}`,
        html: layout('en', `<p><b>Article ${id}</b>, ${esc(lang)} translation</p><blockquote style="border-left:3px solid #ffa600;margin:0;padding:6px 12px;white-space:pre-wrap" dir="auto">${esc(text)}</blockquote><p>From: ${esc(email || '(no email given)')}</p>${button(link, 'Open the article')}`) });
    } catch (e) { console.log('report mail failed', e.message); }
  }
  return json(env, { ok: true });
}

async function weeklyReport(env, now) {
  if (!env.ADMIN_EMAIL) return;
  const parts = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', weekday: 'short', hour: '2-digit', hour12: false, year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(new Date(now)).map(x => [x.type, x.value]));
  if (!env.FORCE_WEEKLY && (parts.weekday !== 'Mon' || +parts.hour % 24 < 8)) return;
  const today = `${parts.year}-${parts.month}-${parts.day}`;
  if (!env.FORCE_WEEKLY && await meta(env, 'weekly_report') === today) return;
  await meta(env, 'weekly_report', today);
  const wk = now - 7 * DAY, since = new Date(wk).toISOString().slice(0, 10);
  const q = (sql, ...a) => env.DB.prepare(sql).bind(...a).all().then(r => r.results);
  const [byFreq, byLang, newSubs, unsubs, pending, reads, top, reports] = await Promise.all([
    q("SELECT freq k, COUNT(*) n FROM subscribers WHERE status='active' GROUP BY freq"),
    q("SELECT lang k, COUNT(*) n FROM subscribers WHERE status='active' GROUP BY lang"),
    q("SELECT COUNT(*) n FROM subscribers WHERE status='active' AND confirmed > ?", wk),
    q("SELECT COUNT(*) n FROM subscribers WHERE status='unsub' AND unsubbed > ?", wk),
    q("SELECT COUNT(*) n FROM subscribers WHERE status='pending'"),
    q('SELECT COALESCE(SUM(n),0) n FROM reads WHERE day >= ?', since),
    q('SELECT post_id, SUM(n) n FROM reads WHERE day >= ? GROUP BY post_id ORDER BY n DESC LIMIT 10', since),
    q('SELECT post_id, lang, text, email FROM reports WHERE ts > ? ORDER BY ts', wk),
  ]);
  const total = byFreq.reduce((a, r) => a + r.n, 0);
  const names = { post: 'each article', daily: 'daily digest', weekly: 'weekly digest', orig: 'original', en: 'English', ar: 'Arabic', ur: 'Urdu' };
  const titles = await Promise.all(top.map(r => fetch(`${site(env)}/a/${r.post_id}/`).then(x => x.ok ? x.text() : '').then(h => (h.match(/<title>([^<]*?)(?: — [^<]*)?<\/title>/) || [, `Article ${r.post_id}`])[1]).catch(() => `Article ${r.post_id}`)));
  const li = arr => arr.map(r => `<li>${esc(names[r.k] || r.k)}: <b>${r.n}</b></li>`).join('') || '<li>none yet</li>';
  const html = layout('en', `<h2 style="margin:0 0 12px;font-size:20px">Weekly report — week to ${today}</h2>
<h3 style="font-size:16px;margin:18px 0 6px">Subscribers</h3><p style="margin:0">Active: <b>${total}</b> · new this week: <b>${newSubs[0].n}</b> · unsubscribed: <b>${unsubs[0].n}</b> · awaiting confirmation: <b>${pending[0].n}</b></p>
<ul style="margin:6px 0">${li(byFreq)}</ul><ul style="margin:6px 0">${li(byLang)}</ul>
<h3 style="font-size:16px;margin:18px 0 6px">Most read this week</h3><p style="margin:0">Article opens: <b>${reads[0].n}</b></p>
<ol style="margin:6px 0">${top.map((r, i) => `<li><a href="${site(env)}/a/${r.post_id}/" style="color:#212d39" dir="auto">${esc(titles[i])}</a> — ${r.n}</li>`).join('') || '<li>no reads recorded yet</li>'}</ol>
<h3 style="font-size:16px;margin:18px 0 6px">Translation reports (${reports.length})</h3>
${reports.map(r => `<p style="margin:6px 0"><a href="${site(env)}/#a-${r.post_id}" style="color:#212d39">Article ${r.post_id}</a> (${esc(r.lang)}): <span dir="auto">${esc(r.text.slice(0, 300))}</span></p>`).join('') || '<p style="margin:0">None this week.</p>'}
<p style="color:#6b7280;font-size:13px;margin-top:20px">Visitor numbers (people, countries, devices) are in Cloudflare: Analytics → Web Analytics.</p>`);
  await sendMail(env, { to: env.ADMIN_EMAIL, subject: `Archive weekly report — ${total} subscribers, ${reads[0].n} article opens`, html,
    text: `Subscribers: ${total} active, ${newSubs[0].n} new, ${unsubs[0].n} unsubscribed.\nArticle opens this week: ${reads[0].n}.\nTranslation reports: ${reports.length}.` });
}

async function handle(req, env) {
  const url = new URL(req.url), p = url.pathname, t = url.searchParams.get('t');
  if (req.method === 'OPTIONS') return new Response(null, { headers: cors(env) });
  if (p === '/api/subscribe' && req.method === 'POST') return subscribe(req, env);
  if (p === '/api/hit') {
    const id = Number(url.searchParams.get('id'));
    if (Number.isInteger(id) && id > 0 && id < 1e9) {
      const day = new Date().toISOString().slice(0, 10);
      await env.DB.prepare('INSERT INTO reads(post_id,day,n) VALUES(?,?,1) ON CONFLICT(post_id,day) DO UPDATE SET n=n+1').bind(id, day).run();
    }
    return new Response(null, { status: 204, headers: cors(env) });
  }
  if (p === '/api/report' && req.method === 'POST') return report(req, env);
  if (p === '/health') return json(env, { ok: true, provider: env.EMAIL ? 'cloudflare' : env.BREVO_API_KEY ? 'brevo' : env.RESEND_API_KEY ? 'resend' : 'none' });

  if (p === '/confirm') {
    const sub = await bySubToken(env, t);
    if (!sub || sub.status === 'unsub' || (sub.status === 'pending' && sub.created < Date.now() - 7 * DAY)) return page(env, 'en', S.en.bad, `<p>${S.en.badTx}</p>`, 404);
    if (sub.status === 'pending') await env.DB.prepare("UPDATE subscribers SET status='active',confirmed=? WHERE id=?").bind(Date.now(), sub.id).run();
    const s = S[uiOf(sub.ui)];
    return page(env, uiOf(sub.ui), s.confirmed, `<p>${esc(s.confirmedTx)}</p><p><a href="${env._base}/manage?t=${sub.token}">${esc(s.manageBtn)}</a></p>`);
  }
  if (p === '/manage' || p === '/u') {
    const sub = await bySubToken(env, t);
    if (!sub) return page(env, 'en', S.en.bad, `<p>${S.en.badTx}</p>`, 404);
    const ui = uiOf(sub.ui), s = S[ui];
    if (req.method === 'POST') {
      let act = p === '/u' ? 'unsub' : 'save', form = null;
      const ct = req.headers.get('content-type') || '';
      if (ct.includes('form')) { form = await req.formData(); act = form.get('act') || act; if (form.get('List-Unsubscribe')) act = 'unsub'; }
      if (act === 'unsub') {
        await env.DB.prepare("UPDATE subscribers SET status='unsub',unsubbed=? WHERE id=?").bind(Date.now(), sub.id).run();
        return page(env, ui, s.unsubbed, `<p>${esc(s.unsubbedTx)}</p>`);
      }
      const freq = FREQS.includes(form?.get('freq')) ? form.get('freq') : sub.freq;
      const lang = LANGS.includes(form?.get('lang')) ? form.get('lang') : sub.lang;
      // saving settings from a valid link (re)activates the subscription
      await env.DB.prepare("UPDATE subscribers SET freq=?,lang=?,status='active',confirmed=COALESCE(confirmed,?) WHERE id=?").bind(freq, lang, Date.now(), sub.id).run();
      return page(env, ui, s.manageBtn, manageForm({ ...sub, freq, lang }, s.saved));
    }
    if (p === '/u') return page(env, ui, s.unsub, `<p>${esc(s.unsubQ)}</p><form method="post"><button name="act" value="unsub">${esc(s.unsub)}</button></form>`);
    return page(env, ui, s.manageBtn, manageForm(sub));
  }
  if (p === '/') return Response.redirect(site(env), 302);
  return new Response('Not found', { status: 404 });
}

// ---------- cron ----------
function london(ts) {
  const parts = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false, weekday: 'short' })
    .formatToParts(new Date(ts)).map(x => [x.type, x.value]));
  const y = +parts.year, m = +parts.month, d = +parts.day, h = +parts.hour % 24, mi = +parts.minute;
  const offset = Date.UTC(y, m - 1, d, h, mi) - (ts - (ts % 60000));                    // local - UTC
  const wd = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].indexOf(parts.weekday);
  const today7 = Date.UTC(y, m - 1, d, 7) - offset;                                    // today 07:00 UK, as UTC ms
  const daily = h >= 7 ? today7 : today7 - DAY;
  let back = (wd - 5 + 7) % 7; if (back === 0 && h < 7) back = 7;
  return { daily, weekly: today7 - back * DAY };
}

async function syncPosts(env, now) {
  const r = await fetch(`${site(env)}/data/latest.json?ts=${now}`, { cf: { cacheTtl: 0 } });
  if (!r.ok) throw new Error(`latest.json ${r.status}`);
  const latest = await r.json();
  const maxSeen = Number(await meta(env, 'max_id') ?? 0);
  const first = maxSeen === 0;
  const stmts = [];
  let max = maxSeen;
  for (const p of latest) {
    const langs = [p.lang, ...Object.keys(p.v).filter(k => k !== 'o')].join(',');
    if (p.id > maxSeen) {
      stmts.push(env.DB.prepare('INSERT OR IGNORE INTO posts(id,added,langs,data) VALUES(?,?,?,?)').bind(p.id, first ? 0 : now, langs, JSON.stringify(p)));
      max = Math.max(max, p.id);
    }
    stmts.push(env.DB.prepare('UPDATE posts SET langs=?,data=? WHERE id=?').bind(langs, JSON.stringify(p), p.id));   // pick up new translations
  }
  if (stmts.length) await env.DB.batch(stmts);
  if (max !== maxSeen) await meta(env, 'max_id', max);
}

async function sendPerPost(env, now, budget) {
  const rows = (await env.DB.prepare(`SELECT s.id sid, p.id pid FROM subscribers s JOIN posts p ON p.added > 0 AND p.added >= s.confirmed
    WHERE s.status='active' AND s.freq='post' AND NOT EXISTS (SELECT 1 FROM sends x WHERE x.sub_id=s.id AND x.post_id=p.id)
      AND (s.lang='orig' OR instr(p.langs, s.lang) > 0 OR p.added < ?) ORDER BY s.id, p.id LIMIT 3000`).bind(now - WAIT_FOR_TRANSLATION).all()).results;
  const bySub = new Map();
  for (const r of rows) { if (!bySub.has(r.sid)) bySub.set(r.sid, []); bySub.get(r.sid).push(r.pid); }
  let sent = 0;
  for (const [sid, pids] of bySub) {
    if (sent >= budget) break;
    const sub = await env.DB.prepare('SELECT * FROM subscribers WHERE id=?').bind(sid).first();
    const posts = (await env.DB.prepare(`SELECT data FROM posts WHERE id IN (${pids.map(() => '?').join(',')}) ORDER BY id`).bind(...pids).all()).results.map(r => JSON.parse(r.data));
    try { await sendMail(env, postEmail(env, sub, posts, 'post')); sent++; }
    catch (e) { console.log('send failed', sid, e.message); if (/LIMIT|429/.test(e.message + (e.code || ''))) return budget; continue; }
    await env.DB.batch(pids.map(pid => env.DB.prepare('INSERT OR IGNORE INTO sends(sub_id,post_id,ts) VALUES(?,?,?)').bind(sid, pid, now)));
  }
  return sent;
}

async function sendDigests(env, now, budget) {
  const due = london(now);
  let sent = 0;
  for (const freq of ['daily', 'weekly']) {
    const boundary = due[freq];
    const subs = (await env.DB.prepare(`SELECT * FROM subscribers WHERE status='active' AND freq=? AND COALESCE(last_digest, confirmed) < ? LIMIT ?`).bind(freq, boundary, budget - sent).all()).results;
    for (const sub of subs) {
      const since = Math.max(sub.last_digest || sub.confirmed, boundary - (freq === 'daily' ? 2 : 8) * DAY);
      const posts = (await env.DB.prepare('SELECT data FROM posts WHERE added > ? AND added <= ? ORDER BY id').bind(since, boundary).all()).results.map(r => JSON.parse(r.data));
      if (posts.length) {
        try { await sendMail(env, postEmail(env, sub, posts, freq)); sent++; }
        catch (e) { console.log('digest failed', sub.id, e.message); if (/LIMIT|429/.test(e.message + (e.code || ''))) return sent; continue; }
      }
      await env.DB.prepare('UPDATE subscribers SET last_digest=? WHERE id=?').bind(boundary, sub.id).run();
      if (sent >= budget) return sent;
    }
  }
  return sent;
}

async function tick(env) {
  const now = Date.now();
  await syncPosts(env, now);
  try { await weeklyReport(env, now); } catch (e) { console.log('weekly report failed', e.message); }
  let left = BATCH;
  left -= await sendPerPost(env, now, left);
  if (left > 0) await sendDigests(env, now, left);
  await env.DB.batch([
    env.DB.prepare("DELETE FROM subscribers WHERE status='pending' AND created < ?").bind(now - 14 * DAY),
    env.DB.prepare('DELETE FROM hits WHERE ts < ?').bind(now - DAY),
    env.DB.prepare('DELETE FROM reads WHERE day < ?').bind(new Date(now - 400 * DAY).toISOString().slice(0, 10)),
    env.DB.prepare('DELETE FROM sends WHERE ts < ?').bind(now - 60 * DAY),
    env.DB.prepare('DELETE FROM posts WHERE added < ? AND id < (SELECT MAX(id) FROM posts)').bind(now - 30 * DAY),
  ]);
}

export default {
  async fetch(req, env) { env._base = base(env, req); return handle(req, env); },
  async scheduled(ev, env, ctx) { env._base = base(env); ctx.waitUntil(tick(env)); },
};
