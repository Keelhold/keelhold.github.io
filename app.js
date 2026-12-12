// Keelhold page scripts. No AI, no server, nothing leaves the browser except a mailto the visitor sends.

// live day counters to real deadlines, in the visitor's own time zone
document.querySelectorAll('[data-until]').forEach(el => {
  const d = Math.ceil((new Date(el.dataset.until + 'T00:00:00') - new Date()) / 864e5);
  el.textContent = d > 0 ? d : '0';
});

// cost of a stalled review: delay = revenue pushed back; loss = revenue that never arrives
const $ = id => document.getElementById(id);
const usd = n => '$' + Math.round(n).toLocaleString('en-US');
function calc() {
  const deal = +$('c-deal').value || 0, deals = +$('c-deals').value || 0;
  const weeks = +$('c-weeks').value || 0, lost = Math.min(100, +$('c-lost').value || 0) / 100;
  $('c-delay').textContent = usd(deal * deals * (1 - lost) * Math.min(weeks, 52) / 52);
  $('c-loss').textContent = usd(deal * deals * lost);
}
if ($('c-deal')) {  // the calculator is on the home page only
  document.querySelectorAll('.inputs input').forEach(i => i.addEventListener('input', calc));
  calc();
}

// the guide: answers from this page by keyword; anything else becomes an email to the founder
const TOPICS = [
  { chip: 'What do I get?', keys: /what (do|will|would) (i|we) get|deliver|include|output|what.*report/, say: 'A clear picture of your AI and what it can reach, the gaps a reviewer will find, and evidence they can check on their own.', go: '#offer' },
  { chip: 'How long does it take?', keys: /long|time|week|days|fast|when/, say: 'About a week: a call on day 1, mapping on days 2–5, the report on day 6 and a walkthrough on day 7.', go: '#how' },
  { chip: 'What does it cost?', keys: /cost|price|\$|pay|budget|expensive|how much|fee|charge/, say: '$4,000, fixed. No subscription, and you keep everything.', go: '#price' },
  { chip: 'Is this an audit?', keys: /audit|certif|soc|iso|aiuc/, say: 'No. It is preparation for any auditor or customer review. Keelhold does not audit, so it can help you get ready.', go: '#faq' },
  { chip: 'Do you need access?', keys: /access|production|data|secure|safe|privacy/, say: 'No standing access. We work from read-only views your team provides, and you decide what we see.', go: '#faq' },
  { chip: 'What is a stall costing me?', keys: /loss|lose|lost|stall|delay|roi|worth|save/, say: 'Try the calculator with your own deal size and review delays.', go: '#cost' },
  { chip: 'Which deadlines matter?', keys: /deadline|law|regulat|eu|act|aicpa|2027/, say: 'The AICPA SOC 2 update and the EU AI Act both land in 2027. The counters show the days left.', go: '.clocks' },
  { chip: 'How do I start?', keys: /start|begin|onboard|prepare|ready|help|support|setup|set up/, say: 'Book a free 20-minute call, tell us about the review, agree a fixed scope, and get your report in about a week.', go: 'help.html' },
  { chip: 'Talk to the founder', keys: /talk|call|human|person|founder|meet|demo|sai/, say: 'Sai answers every email personally. <a href="mailto:keelhold.partners@gmail.com?subject=20%20minutes">Book 20 minutes</a>.' },
];
const box = $('guide'), log = box.querySelector('.log'), open = document.querySelector('.guide-open');
function say(html, who = 'bot') { const p = document.createElement('p'); p.className = who; p[who === 'bot' ? 'innerHTML' : 'textContent'] = html; log.append(p); log.scrollTop = log.scrollHeight; }
function answer(q) {
  const t = TOPICS.find(x => x.keys.test(q.toLowerCase()));
  if (t) { say(t.say + (t.go ? ` <a href="${t.go}">Show me</a>` : '')); return; }
  say(`I will pass that to Sai. <a href="mailto:keelhold.partners@gmail.com?subject=${encodeURIComponent('Question from the website')}&body=${encodeURIComponent(q)}">Send it as an email</a>`);
}
const chips = box.querySelector('.chips');
TOPICS.forEach((t, i) => {  // four questions first; the rest behind "More questions" so the chat stays readable
  const b = document.createElement('button'); b.textContent = t.chip; b.hidden = i > 3;
  b.onclick = () => { say(t.chip, 'me'); answer(t.chip); }; chips.append(b);
});
const more = document.createElement('button'); more.className = 'more'; more.textContent = 'More questions';
more.onclick = () => { chips.querySelectorAll('[hidden]').forEach(b => b.hidden = false); more.remove(); }; chips.append(more);
box.querySelector('.ask').addEventListener('submit', e => { e.preventDefault(); const i = $('q'); if (!i.value.trim()) return; say(i.value, 'me'); answer(i.value); i.value = ''; });
function toggle(show) { box.hidden = !show; open.hidden = show; open.setAttribute('aria-expanded', show); if (show) { if (!log.children.length) say('Hi, I am the Keelhold guide. Ask about your review, or pick a question below.'); $('q').focus(); } else open.focus(); }
open.onclick = () => toggle(true);
box.querySelector('.guide-x').onclick = () => toggle(false);
document.addEventListener('keydown', e => { if (e.key === 'Escape' && !box.hidden) toggle(false); });
box.addEventListener('click', e => { if (e.target.matches('a[href^="#"], a[href^="."]') && !e.target.getAttribute('href').endsWith('.html')) { const el = document.querySelector(e.target.getAttribute('href')); if (el) { e.preventDefault(); el.scrollIntoView({ behavior: 'smooth' }); } } });
