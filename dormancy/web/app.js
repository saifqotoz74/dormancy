const view = document.getElementById('view');
const state = { status: 'all', letterStatus: 'pending' };
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money = n => '$' + Number(n || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const api = async (p, o) => { const r = await fetch(p, o); if (!r.ok) throw new Error(await r.text()); return r.json(); };

async function route() {
  const h = location.hash.replace(/^#\/?/, '') || 'overview';
  const [page, id] = h.split('/');
  document.querySelectorAll('#nav a').forEach(a => a.classList.toggle('active', a.dataset.route === page));
  view.innerHTML = '<div class="loading">Loading…</div>';
  try {
    if (page === 'overview') return overview();
    if (page === 'items') return items();
    if (page === 'letters') return letters();
    if (page === 'letter') return letter(id);
    if (page === 'filings') return filings();
    if (page === 'rules') return rules();
  } catch (e) { view.innerHTML = `<div class="panel"><h3>Error</h3><p>${esc(e.message)}</p></div>`; }
}

async function overview() {
  const d = await api('/api/overview');
  const total = d.totals.amount || 1;
  view.innerHTML = `
    <div class="eyebrow">Unclaimed property desk</div>
    <h1>What you are holding, when it must be reported, and where the law is not configured.</h1>
    <p class="sub">Every held item is aged against the dormancy period of the owner's state, using the statute for that state. Report deadlines, due diligence windows and filing cycles follow from the same rule — Florida's April deadline is not Texas's November one.</p>
    <div class="kpis">
      <div class="kpi"><div class="n">${d.totals.items}</div><div class="l">Held items</div><div class="h">${money(d.totals.amount)} total</div></div>
      <div class="kpi"><div class="n">${money(d.totals.reportable)}</div><div class="l">Reportable now</div><div class="h">dormant, due diligence or overdue</div></div>
      <div class="kpi"><div class="n">${d.letters_pending}</div><div class="l">Notices to send</div><div class="h">statutory due diligence</div></div>
      <div class="kpi"><div class="n">${money(d.totals.unconfigured)}</div><div class="l">In unconfigured states</div><div class="h">manual review required</div></div>
    </div>
    <div class="grid2">
      <div class="panel">
        <h3>Exposure by state</h3>
        <div class="bar">${d.by_state.map(s => `<span style="width:${(s.amount / total * 100).toFixed(1)}%;background:${['#1d3b53','#2f5f7d','#4a7f9c','#7ba3b8','#b7c9d3'][Math.min(4, Math.floor(Math.random()*1))]}" title="${esc(s.state)}"></span>`).join('')}</div>
        <table style="margin-top:10px"><thead><tr><th>State</th><th class="num">Items</th><th class="num">Held</th><th class="num">Reportable</th></tr></thead>
        <tbody>${d.by_state.map(s => `<tr><td class="mono">${esc(s.state)}</td><td class="num">${s.items}</td><td class="num">${money(s.amount)}</td><td class="num">${money(s.reportable_amount)}</td></tr>`).join('')}</tbody></table>
      </div>
      <div>
        <div class="panel"><h3>Next filing cycles</h3>
          ${d.upcoming.map(c => `<div class="row" style="justify-content:space-between;padding:7px 0;border-bottom:1px solid var(--rule)">
            <span><span class="tag">${esc(c.state)}</span> due ${esc(c.due)}</span><span class="mono">${c.items} · ${money(c.amount)}</span></div>`).join('') || '<div class="empty">Nothing scheduled.</div>'}
        </div>
        <div class="panel"><h3>Status</h3>
          ${Object.entries(d.statuses).map(([k, v]) => `<div class="row" style="justify-content:space-between;padding:5px 0"><span class="st ${esc(k)}">${esc(k)}</span><span class="mono">${v}</span></div>`).join('')}
        </div>
        <div class="panel"><h3>Rules in force</h3>
          ${Object.entries(d.rules).map(([k, r]) => `<div style="padding:6px 0;border-bottom:1px solid var(--rule)"><div class="mono">${esc(k)} · deadline ${esc(r.deadline)}</div><div class="meta">${esc(r.name)} · due diligence ≥ ${money(r.due_diligence.threshold)} · <a href="${esc(r.source)}" target="_blank" rel="noopener">source</a></div></div>`).join('')}
        </div>
      </div>
    </div>`;
}

async function items() {
  const d = await api(`/api/items?status=${state.status}`);
  const statuses = ['all','active','dormant','due_diligence','overdue','unconfigured','claimed'];
  view.innerHTML = `
    <div class="eyebrow">Held items</div>
    <h1>Every item, aged</h1>
    <p class="sub">The dormancy date is computed from the state's period for that property type, then the next filing deadline and the due diligence window follow from it.</p>
    <div class="chips">${statuses.map(s => `<button class="chip ${state.status === s ? 'on' : ''}" data-s="${s}">${s.replace('_',' ')}</button>`).join('')}</div>
    <div class="panel" style="padding:0"><table>
      <thead><tr><th>Owner</th><th>State</th><th>Type</th><th class="num">Amount</th><th>Last activity</th><th>Dormant on</th><th>Report due</th><th>Status</th><th></th></tr></thead>
      <tbody>${d.items.map(i => `<tr>
        <td><div class="t">${esc(i.owner)}</div><div class="meta">${esc(i.reference || '')}</div></td>
        <td class="mono">${esc(i.owner_state || '??')}</td>
        <td><span class="tag">${esc((d.types[i.property_type] || i.property_type))}</span></td>
        <td class="num">${money(i.amount)}</td>
        <td class="mono">${esc(i.last_activity || i.issue_date || '—')}</td>
        <td class="mono">${esc(i.dormancy_date || '—')}</td>
        <td class="mono">${esc(i.report_due || '—')}</td>
        <td><span class="st ${esc(i.status)}">${esc(i.status.replace('_',' '))}</span></td>
        <td>${i.status === 'due_diligence' ? `<button class="btn" onclick="makeLetter(${i.id})">draft notice</button>` : ''}</td>
      </tr>`).join('')}</tbody></table></div>`;
  document.querySelectorAll('[data-s]').forEach(b => b.onclick = () => { state.status = b.dataset.s; items(); });
}
async function makeLetter(id) { const r = await api(`/api/items/${id}/letter`, { method: 'POST' }); location.hash = `#/letter/${r.id}`; }
window.makeLetter = makeLetter;

async function letters() {
  const d = await api(`/api/letters?status=${state.letterStatus}`);
  view.innerHTML = `
    <div class="eyebrow">Due diligence</div>
    <h1>Statutory notices</h1>
    <p class="sub">A notice is only required above the state's threshold, inside its window before filing. The letter quotes the period, the dormancy date and the deadline, so the file shows the holder did what the statute asks.</p>
    <div class="chips">${['pending','sent','all'].map(s => `<button class="chip ${state.letterStatus === s ? 'on' : ''}" data-l="${s}">${s}</button>`).join('')}</div>
    <div class="panel" style="padding:0"><table>
      <thead><tr><th>Owner</th><th>State</th><th class="num">Amount</th><th>Report due</th><th>Created</th><th>Sent</th><th>Response</th></tr></thead>
      <tbody>${d.letters.map(l => `<tr onclick="location.hash='#/letter/${l.id}'" style="cursor:pointer">
        <td class="t">${esc(l.owner)}</td><td class="mono">${esc(l.owner_state)}</td>
        <td class="num">${money(l.amount)}</td><td class="mono">${esc(l.report_due || '—')}</td>
        <td class="mono">${esc((l.created_at || '').slice(0,10))}</td><td class="mono">${esc((l.sent_at || '').slice(0,10) || '—')}</td>
        <td>${esc(l.response || '—')}</td></tr>`).join('') || '<tr><td colspan="7" class="empty">No notices yet — draft one from an item in due diligence.</td></tr>'}</tbody></table></div>`;
  document.querySelectorAll('[data-l]').forEach(b => b.onclick = () => { state.letterStatus = b.dataset.l; letters(); });
}

async function letter(id) {
  const l = await api(`/api/letters/${id}`);
  view.innerHTML = `
    <div class="crumbs"><a href="#/letters">Due diligence</a> / notice ${l.id}</div>
    <h1>${esc(l.owner)} · ${esc(l.owner_state)}</h1>
    <div class="row" style="margin:8px 0 16px"><span class="tag">${esc(l.property_type)}</span><span class="mono">${money(l.amount)}</span><span class="mono">report due ${esc(l.report_due || '—')}</span></div>
    <div class="panel">
      <div class="row" style="margin-bottom:12px">
        <button class="btn primary" onclick="markLetter(${l.id},'sent')">Mark sent</button>
        <button class="btn" onclick="markLetter(${l.id},'responded')">Owner responded</button>
        <button class="btn ghost" onclick="markLetter(${l.id},'returned')">Returned undeliverable</button>
      </div>
      <div class="letter">${esc(l.body)}</div>
    </div>`;
}
async function markLetter(id, action) { await api(`/api/letters/${id}/mark`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action }) }); letter(id); }
window.markLetter = markLetter;

async function filings() {
  const d = await api('/api/filings');
  view.innerHTML = `
    <div class="eyebrow">Filings</div>
    <h1>Filing cycles by state</h1>
    <p class="sub">Each state gets its own deadline. The export is a flat file with the columns states ask for; it is a starting point for the state's upload portal, not a substitute for it.</p>
    <div class="panel" style="padding:0"><table>
      <thead><tr><th>State</th><th>Due</th><th class="num">Items</th><th class="num">Amount</th><th>Rule</th><th></th></tr></thead>
      <tbody>${d.cycles.map(c => `<tr>
        <td class="mono">${esc(c.state)} <span class="meta">${esc(c.state_name)}</span></td>
        <td class="mono">${esc(c.due)}</td><td class="num">${c.items}</td><td class="num">${money(c.amount)}</td>
        <td class="meta">${esc(c.deadline_note)}</td>
        <td><a class="btn" href="/api/filings/${esc(c.state)}/naupa" target="_blank">export</a></td></tr>`).join('') || '<tr><td colspan="6" class="empty">Nothing reportable.</td></tr>'}</tbody></table></div>`;
}

async function rules() {
  const d = await api('/api/rules');
  view.innerHTML = `
    <div class="eyebrow">State rules</div>
    <h1>Only what was checked against a statute</h1>
    <p class="sub">Each configured state carries the source the rule came from. States outside this list are reported as unconfigured and never guessed at, because a wrong dormancy period is a filing error with interest attached.</p>
    ${Object.entries(d.rules).map(([code, r]) => `
      <div class="panel">
        <div class="row"><div class="t">${esc(code)} — ${esc(r.name)}</div><span class="spacer"></span><a href="${esc(r.source)}" target="_blank" rel="noopener">source</a></div>
        <div class="meta" style="margin:6px 0 10px">${esc(r.source_note)}</div>
        <table><thead><tr><th>Property type</th><th class="num">Dormancy (years)</th></tr></thead>
        <tbody>${Object.entries(r.dormancy_years).map(([k, v]) => `<tr><td>${esc(d.types[k] || k)}</td><td class="num">${v}</td></tr>`).join('')}</tbody></table>
        <div class="meta" style="margin-top:8px">Filing: due ${esc(r.filing.deadline)} — ${esc(r.filing.note)}</div>
        <div class="meta">Due diligence: threshold ${money(r.due_diligence.threshold)}, ${r.due_diligence.window_days_before} days before filing — ${esc(r.due_diligence.note)}</div>
      </div>`).join('')}
    <h2>Not configured</h2>
    <div class="panel"><div class="row">${d.unconfigured.map(s => `<span class="tag">${esc(s)}</span>`).join('')}</div>
    <p class="meta" style="margin-top:10px">Items in these states are flagged <span class="st unconfigured">unconfigured</span> and excluded from filing totals.</p></div>`;
}

window.addEventListener('hashchange', route);
route();
