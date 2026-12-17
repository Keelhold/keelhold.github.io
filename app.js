// Invictra page scripts. No AI, no server, nothing leaves the browser except a mailto the visitor sends.

// live day counters to real deadlines, in the visitor's own time zone
document.querySelectorAll('[data-until]').forEach(el => {
  const d = Math.ceil((new Date(el.dataset.until + 'T00:00:00') - new Date()) / 864e5);
  el.textContent = d > 0 ? d : '0';
});

// cost of a stalled review: delay = revenue pushed back; loss = revenue that never arrives
const $ = id => document.getElementById(id);
// what this visit has shown interest in: kept in memory only, gone when the tab closes, never sent anywhere
const visit = { seen: new Set(), touched: false, atRisk: 0, nudged: false };
const usd = n => '$' + Math.round(n).toLocaleString('en-US');
function calc() {
  const deal = +$('c-deal').value || 0, deals = +$('c-deals').value || 0;
  const weeks = +$('c-weeks').value || 0, lost = Math.min(100, +$('c-lost').value || 0) / 100;
  $('c-delay').textContent = usd(deal * deals * (1 - lost) * Math.min(weeks, 52) / 52);
  $('c-loss').textContent = usd(deal * deals * lost);
  visit.atRisk = deal * deals * (1 - lost) * Math.min(weeks, 52) / 52 + deal * deals * lost;
  const per = $('per-dollar');
  if (per) per.innerHTML = visit.atRisk >= 12500
    ? `Against ${visit.touched ? 'your' : 'the example'} numbers, each $1 of the report sits against <b>$${Math.round(visit.atRisk / 12500).toLocaleString('en-US')}</b> of revenue at risk a year.`
    : '';
}
if ($('c-deal')) {  // the calculator is on the home page only
  document.querySelectorAll('.inputs input').forEach(i => i.addEventListener('input', () => {
    visit.touched = true; calc(); clearTimeout(visit.t); visit.t = setTimeout(() => nudge('calc'), 4000);
  }));
  calc();
}

// the guide: answers from this page by keyword; anything else becomes an email to the Evidence Office
const TOPICS = [
  { chip: 'What do I get?', keys: /what (do|will|would) (i|we) get|deliver|include|output|what.*report/, say: 'A clear picture of your AI and what it can reach, the gaps a reviewer will find, and evidence they can check on their own.', go: '#offer' },
  { chip: 'How long does it take?', keys: /long|time|week|days|fast|when/, say: 'About a week: a call on day 1, mapping on days 2–5, the report on day 6 and a walkthrough on day 7.', go: '#how' },
  { chip: 'What does it cost?', keys: /cost|price|\$|pay|budget|expensive|how much|fee|charge/, say: 'The readiness report is $12,500, fixed, with one fresh run of the scan within 90 days of delivery. The starter scan and fix list is $4,000: you run it yourself, with no calls. No subscription, and you keep everything.', go: '#price' },
  { chip: 'Is this an audit?', keys: /audit|certif|soc|iso|aiuc/, say: 'No. It is preparation for any auditor or customer review. Invictra does not audit, so it can help you get ready.', go: '#faq' },
  { chip: 'Do you need access?', keys: /access|production|data|secure|safe|privacy/, say: 'No standing access. We work from read-only views your team provides, and you decide what we see.', go: '#faq' },
  { chip: 'What is a stall costing me?', keys: /loss|lose|lost|stall|delay|roi|worth|save/, say: 'Try the calculator with your own deal size and review delays.', go: '#cost' },
  { chip: 'Which deadlines matter?', keys: /deadline|law|regulat|eu|act|aicpa|2027/, say: 'If the AICPA finalizes its proposed SOC 2 update, it applies to audits starting on or after 31 December 2027, and firms may adopt it earlier. The EU AI Act high-risk rules start on 2 December 2027, and on 2 August 2028 for AI built into regulated products. The counters show the days left.', go: '.clocks' },
  { chip: 'How do I start?', keys: /start|begin|onboard|prepare|ready|help|support|setup|set up/, say: 'Book a free 20-minute call, tell us about the review, agree a fixed scope, and get your report in about a week.', go: 'help.html' },
  { chip: 'Talk to a person', keys: /talk|call|human|person|founder|meet|demo/, say: 'A person at the Evidence Office answers every email. <a href="mailto:contact@invictra.dev?subject=20%20minutes">Book 20 minutes</a>.' },
];
const box = $('guide'), log = box.querySelector('.log'), open = document.querySelector('.guide-open');
function say(html, who = 'bot') { const p = document.createElement('p'); p.className = who; p[who === 'bot' ? 'innerHTML' : 'textContent'] = html; log.append(p); log.scrollTop = log.scrollHeight; }
function answer(q) {
  const t = TOPICS.find(x => x.keys.test(q.toLowerCase()));
  if (t) { say(t.say + (t.go ? ` <a href="${t.go}">Show me</a>` : '')); return; }
  say(`I will pass that to the Evidence Office. <a href="mailto:contact@invictra.dev?subject=${encodeURIComponent('Question from the website')}&body=${encodeURIComponent(q)}">Send it as an email</a>`);
}
const chips = box.querySelector('.chips');
TOPICS.forEach((t, i) => {  // four questions first; the rest behind "More questions" so the chat stays readable
  const b = document.createElement('button'); b.textContent = t.chip; b.hidden = i > 3;
  b.onclick = () => { say(t.chip, 'me'); answer(t.chip); }; chips.append(b);
});
const more = document.createElement('button'); more.className = 'more'; more.textContent = 'More questions';
more.onclick = () => { chips.querySelectorAll('[hidden]').forEach(b => b.hidden = false); more.remove(); }; chips.append(more);
box.querySelector('.ask').addEventListener('submit', e => { e.preventDefault(); const i = $('q'); if (!i.value.trim()) return; say(i.value, 'me'); answer(i.value); i.value = ''; });
// seller moves: one gentle nudge per visit, chosen from what the visitor actually did. No pressure, no fake urgency.
const io = new IntersectionObserver(es => es.forEach(e => e.isIntersecting && visit.seen.add(e.target.id)), { threshold: .3 });
document.querySelectorAll('main > section[id]').forEach(s => io.observe(s));
function nudge(why) {
  const n = document.querySelector('.nudge');
  if (!n || visit.nudged || !box.hidden) return;
  const text = why === 'calc' && visit.atRisk > 0
    ? `Your numbers put ${usd(visit.atRisk)} a year at risk in reviews. Want 20 minutes with us about your next one?`
    : visit.seen.has('price') ? 'Questions about your own review before you decide? Ask here.'
    : 'Facing a security review? Tell us which one and we will point you to what matters.';
  visit.nudged = true; n.textContent = text; n.hidden = false;
  n.onclick = () => { n.hidden = true; toggle(true); say(text); };
}
setTimeout(() => (visit.seen.has('price') || visit.seen.has('cost')) && nudge('time'), 40000);
function toggle(show) { box.hidden = !show; open.hidden = show; open.setAttribute('aria-expanded', show); if (show) { const n = document.querySelector('.nudge'); if (n) n.hidden = true; visit.nudged = true;
    if (!log.children.length) say(visit.touched && visit.atRisk > 0 ? `Hi. Your numbers put ${usd(visit.atRisk)} a year at risk in reviews. Ask how the report answers that, or pick a question below.` : 'Hi, I am the Invictra guide. Ask about your review, or pick a question below.'); $('q').focus(); } else open.focus(); }
open.onclick = () => toggle(true);
box.querySelector('.guide-x').onclick = () => toggle(false);
document.addEventListener('keydown', e => { if (e.key === 'Escape' && !box.hidden) toggle(false); });
box.addEventListener('click', e => { if (e.target.matches('a[href^="#"], a[href^="."]') && !e.target.getAttribute('href').endsWith('.html')) { const el = document.querySelector(e.target.getAttribute('href')); if (el) { e.preventDefault(); el.scrollIntoView({ behavior: 'smooth' }); } } });
