// Cost of a stalled review: delay = revenue pushed back; loss = revenue that never arrives. Runs only in this browser.
const $ = id => document.getElementById(id);
const usd = n => '$' + Math.round(n).toLocaleString('en-US');
function calc() {
  const deal = +$('c-deal').value || 0, deals = +$('c-deals').value || 0;
  const weeks = Math.min(+$('c-weeks').value || 0, 52), lost = Math.min(100, Math.max(0, +$('c-lost').value || 0)) / 100;
  $('c-delay').textContent = usd(deal * deals * (1 - lost) * weeks / 52);
  $('c-loss').textContent = usd(deal * deals * lost);
}
document.querySelectorAll('.calc input').forEach(i => i.addEventListener('input', calc));
calc();
