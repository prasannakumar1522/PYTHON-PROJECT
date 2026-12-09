const api = async (path, options = {}) => {
  const response = await fetch(`/api/${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) }
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'Request failed');
  return result;
};

const titles = {
  dashboard: ['Overview', 'SERVICE OPERATIONS', 'A clear view of today’s workshop and business performance.'],
  appointments: ['Appointments', 'CUSTOMER CARE', 'Manage incoming service bookings and vehicle drop-offs.'],
  jobs: ['Job cards', 'WORKSHOP', 'Track service work, mechanics, parts and completion.'],
  customers: ['Customers', 'DIRECTORY', 'Keep customer contacts and service relationships current.'],
  vehicles: ['Vehicles', 'DIRECTORY', 'Manage registered vehicles and their ownership details.'],
  mechanics: ['Mechanics', 'WORKSHOP TEAM', 'Maintain your team roster and assigned workload.'],
  parts: ['Parts inventory', 'INVENTORY', 'Manage on-hand stock, pricing and parts used in jobs.'],
  invoices: ['Invoices', 'ACCOUNTS', 'Review completed work, issue invoices and print customer copies.'],
  reports: ['Reports', 'BUSINESS INTELLIGENCE', 'Service activity, revenue and stock performance from your records.']
};
const endpoints = { customers: 'customers', vehicles: 'vehicles', appointments: 'appointments', jobs: 'jobs', mechanics: 'mechanics', parts: 'parts', invoices: 'invoices' };
const state = { view: 'dashboard', data: {}, editing: null, toastTimer: null };
const root = document.querySelector('#viewRoot');
const fields = {
  customers: [
    { key: 'name', label: 'Customer name', required: true },
    { key: 'phone', label: 'Phone number', type: 'tel', required: true }
  ],
  vehicles: [
    { key: 'customer_id', label: 'Vehicle owner', type: 'select', source: 'customers', required: true },
    { key: 'registration_number', label: 'Registration number', required: true },
    { key: 'model', label: 'Vehicle model', required: true },
    { key: 'kilometres', label: 'Kilometres driven', type: 'number', min: 0, required: true }
  ],
  appointments: [
    { key: 'vehicle_id', label: 'Vehicle', type: 'select', source: 'vehicles', required: true },
    { key: 'service_date', label: 'Service date', type: 'date', required: true },
    { key: 'complaint', label: 'Customer complaint', type: 'textarea', full: true, required: true }
  ],
  jobs: [
    { key: 'vehicle_id', label: 'Vehicle', type: 'select', source: 'vehicles', required: true },
    { key: 'service_date', label: 'Service date', type: 'date', required: true },
    { key: 'complaint', label: 'Service complaint', type: 'textarea', full: true, required: true },
    { key: 'mechanic', label: 'Assigned mechanic', type: 'select', source: 'mechanics', required: false },
    { key: 'labour_charge', label: 'Labour charge', type: 'number', min: 0, required: false },
    { key: 'status', label: 'Job status', type: 'select-static', options: ['Pending', 'In Progress', 'Completed'] }
  ],
  mechanics: [{ key: 'name', label: 'Mechanic name', required: true }],
  parts: [
    { key: 'name', label: 'Part name', required: true },
    { key: 'price', label: 'Unit price', type: 'number', min: 0, step: '0.01', required: true },
    { key: 'quantity', label: 'Available quantity', type: 'number', min: 0, required: true }
  ],
  invoices: [{ key: 'job_id', label: 'Completed job', type: 'select', source: 'completedJobs', required: true }],
  usePart: [
    { key: 'part_id', label: 'Spare part', type: 'select', source: 'parts', required: true },
    { key: 'quantity', label: 'Quantity to use', type: 'number', min: 1, required: true }
  ],
  assignment: [
    { key: 'mechanic', label: 'Assigned mechanic', type: 'select', source: 'mechanics', required: true },
    { key: 'labour_charge', label: 'Labour charge', type: 'number', min: 0, step: '0.01', required: true }
  ]
};

function escapeHtml(value = '') {
  return String(value).replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]));
}
function money(value) { return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(Number(value || 0)); }
function dateLabel(value) {
  if (!value) return '—';
  const parsed = new Date(`${value}T12:00:00`);
  return Number.isNaN(parsed.valueOf()) ? escapeHtml(value) : parsed.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}
function icon(name) { return `<i data-lucide="${name}"></i>`; }
function refreshIcons() { if (window.lucide) window.lucide.createIcons(); }
function notify(message, error = false) {
  const toast = document.querySelector('#toast');
  toast.textContent = message;
  toast.classList.toggle('error', error);
  toast.classList.add('show');
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => toast.classList.remove('show'), 2800);
}
function statusPill(status) {
  return `<span class="status-pill ${String(status || '').toLowerCase().replaceAll(' ', '-')}">${escapeHtml(status || 'Pending')}</span>`;
}
function pageHeading(view, button = '') {
  const [title, eyebrow, description] = titles[view];
  return `<div class="page-heading"><div><span class="eyebrow">${eyebrow}</span><h1>${title}</h1><p>${description}</p></div>${button}</div>`;
}
function tableMarkup(columns, rows, empty = 'No records to display yet.') {
  if (!rows.length) return `<div class="empty-state">${icon('inbox')}<strong>${empty}</strong></div>`;
  return `<div class="table-scroll"><table><thead><tr>${columns.map(col => `<th>${col.label}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div>`;
}
function rowActions(items) {
  return `<div class="row-actions">${items.map(([action, label, symbol, danger = false]) => `<button class="action-button ${danger ? 'delete' : ''}" data-action="${action}" title="${label}" aria-label="${label}">${icon(symbol)}</button>`).join('')}</div>`;
}
function personCell(name, id) { return `<span class="cell-strong">${escapeHtml(name)}</span><span class="cell-sub">${escapeHtml(id)}</span>`; }
function moduleHeader(view, label = 'Add record') {
  return pageHeading(view, `<button class="button button-primary" data-action="create">${icon('plus')}<span>${label}</span></button>`);
}
function searchToolbar(count, placeholder = 'Search records', view = '') {
  const filter = ['appointments', 'jobs'].includes(view)
    ? `<select class="filter-select" id="tableStatus" aria-label="Filter by status"><option value="">All statuses</option><option>Pending</option><option>In Progress</option><option>Completed</option></select>` : '';
  return `<div class="panel-toolbar"><span class="module-summary"><strong>${count}</strong> records</span><div style="display:flex;gap:8px;align-items:center"><label class="search-wrap">${icon('search')}<input class="search-input" id="tableSearch" placeholder="${placeholder}" autocomplete="off"></label>${filter}</div></div>`;
}

async function openView(view = state.view) {
  state.view = view;
  document.querySelectorAll('.nav-link').forEach(button => button.classList.toggle('active', button.dataset.view === view));
  document.querySelector('#pageTitle').textContent = titles[view][0];
  document.querySelector('#sidebar').classList.remove('open');
  root.innerHTML = '<div class="loading">Loading service data…</div>';
  try {
    if (view === 'dashboard') await renderDashboard();
    else if (view === 'reports') await renderReports();
    else await renderModule(view);
  } catch (error) {
    root.innerHTML = `<div class="panel empty-state">${icon('triangle-alert')}<strong>Unable to load this view</strong><p>${escapeHtml(error.message)}</p><button class="button button-quiet" data-action="refresh">Try again</button></div>`;
  }
  refreshIcons();
}

async function renderDashboard() {
  const data = await api('dashboard');
  state.data.dashboard = data;
  document.querySelector('#pendingBadge').textContent = data.totals.pending;
  const cards = [
    ['Customers', data.totals.customers, 'users-round', 'All registered customers'],
    ['Vehicles', data.totals.vehicles, 'car-front', 'Vehicles in the directory'],
    ['Service jobs', data.totals.jobs, 'clipboard-list', `${data.totals.completed} completed to date`],
    ['Pending jobs', data.totals.pending, 'clock-3', 'Awaiting workshop completion'],
    ['Completed jobs', data.totals.completed, 'badge-check', 'Ready for invoicing or collected'],
    ['Total revenue', money(data.totals.revenue), 'banknote', 'From generated invoices'],
    ['Parts on hand', data.totals.parts, 'boxes', 'Units currently available']
  ];
  root.innerHTML = `${pageHeading('dashboard', '<button class="button button-primary" data-action="quick-book">'+icon('plus')+'<span>New appointment</span></button>')}
    <div class="stats-grid">${cards.map((card, index) => `<article class="stat-card ${index === 5 ? 'accent' : ''}" style="animation-delay:${index * 35}ms"><div class="stat-top"><span>${card[0]}</span><span class="stat-icon">${icon(card[2])}</span></div><div class="stat-value">${card[1]}</div><div class="stat-note">${card[3]}</div></article>`).join('')}</div>
    <div class="dashboard-grid"><section class="panel"><div class="panel-head"><div><h2>Revenue performance</h2><p>Monthly invoiced revenue</p></div><span class="eyebrow">LAST 6 MONTHS</span></div><div class="chart-wrap"><canvas id="revenueChart" aria-label="Monthly revenue chart"></canvas></div></section>
    <section class="panel"><div class="panel-head"><div><h2>Workshop status</h2><p>Current service workload</p></div>${icon('activity')}</div><div class="status-list">${statusRows(data.status, data.totals.jobs)}</div></section></div>
    <div class="dashboard-grid"><section class="panel table-panel"><div class="panel-head"><div><h2>Recent service activity</h2><p>Latest bookings and job cards</p></div><button class="text-link" data-view="jobs">All job cards ${icon('arrow-up-right')}</button></div>${tableMarkup([{label:'Job / vehicle'},{label:'Customer'},{label:'Service date'},{label:'Status'}], data.recent_jobs.map(job => `<tr><td>${personCell(job.job_id, job.vehicle_registration)}</td><td>${escapeHtml(job.customer_name)}</td><td>${dateLabel(job.service_date)}</td><td>${statusPill(job.status)}</td></tr>`), 'No service jobs have been booked.')}</section>
    <section class="panel"><div class="panel-head"><div><h2>Frequently used parts</h2><p>By units added to job cards</p></div>${icon('package')}</div><div class="stock-list">${data.popular_parts.length ? data.popular_parts.map(([name, qty]) => `<div class="stock-item"><strong>${escapeHtml(name)}</strong><span class="stock-qty">${qty}</span><small>${qty} units used</small><span class="stock-meter"><i style="width:${Math.min(100, qty * 10)}%"></i></span></div>`).join('') : '<div class="empty-state">No part usage recorded yet.</div>'}</div></section></div>`;
  drawChart(document.querySelector('#revenueChart'), data.revenue.labels, data.revenue.values, '#226b51');
}
function statusRows(status, total) {
  const items = [['Pending', 'pending'], ['In Progress', 'in-progress'], ['Completed', 'completed']];
  return items.map(([name, key]) => `<div class="status-row"><span class="status-dot ${key}" style="background:${key === 'pending' ? '#e47b45' : key === 'completed' ? '#85b95c' : '#7094c2'}"></span><span class="status-label">${name}</span><strong class="status-count">${status[name] || 0}</strong><span class="status-track ${key}"><i style="width:${total ? ((status[name] || 0) / total * 100) : 0}%"></i></span></div>`).join('');
}
function drawChart(canvas, labels, values, color) {
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const width = canvas.clientWidth || 500;
  const height = canvas.clientHeight || 200;
  const ratio = window.devicePixelRatio || 1;
  canvas.width = width * ratio; canvas.height = height * ratio;
  ctx.scale(ratio, ratio);
  const pad = { top: 12, right: 12, bottom: 28, left: 45 };
  const chartW = width - pad.left - pad.right, chartH = height - pad.top - pad.bottom;
  const max = Math.max(100, ...values) * 1.15;
  ctx.font = '10px DM Sans'; ctx.textBaseline = 'middle';
  for (let i = 0; i < 4; i++) {
    const y = pad.top + chartH * i / 3;
    ctx.strokeStyle = '#edf1ed'; ctx.beginPath(); ctx.moveTo(pad.left, y); ctx.lineTo(width - pad.right, y); ctx.stroke();
    ctx.fillStyle = '#89948f'; ctx.textAlign = 'right'; ctx.fillText(money(max * (1 - i / 3)).replace('.00', ''), pad.left - 8, y);
  }
  const gap = chartW / Math.max(labels.length, 1);
  labels.forEach((label, index) => {
    const barW = Math.min(34, gap * .5), barH = Math.max(values[index] ? 4 : 0, chartH * values[index] / max);
    const x = pad.left + gap * index + (gap - barW) / 2, y = pad.top + chartH - barH;
    ctx.fillStyle = color; ctx.beginPath(); ctx.roundRect(x, y, barW, barH, [4, 4, 0, 0]); ctx.fill();
    ctx.fillStyle = '#89948f'; ctx.textAlign = 'center'; ctx.fillText(label.slice(5) || label, x + barW / 2, height - 12);
  });
}

async function renderModule(view) {
  const items = await api(endpoints[view]);
  state.data[view] = items;
  if (view === 'customers') {
    [state.data.vehicles, state.data.jobs] = await Promise.all([api('vehicles'), api('jobs')]);
  } else if (view === 'vehicles') {
    state.data.customers = await api('customers');
  } else if (view === 'jobs') {
    state.data.invoices = await api('invoices');
  }
  const content = view === 'customers' ? customerRows(items)
    : view === 'vehicles' ? vehicleRows(items)
    : view === 'appointments' ? appointmentRows(items)
    : view === 'jobs' ? jobRows(items)
    : view === 'mechanics' ? mechanicRows(items)
    : view === 'parts' ? partRows(items)
    : invoiceRows(items);
  const addLabel = view === 'appointments' ? 'Book appointment' : view === 'jobs' ? 'Create job card' : view === 'parts' ? 'Add spare part' : view === 'invoices' ? 'Generate invoice' : `Add ${view === 'customers' ? 'customer' : view === 'vehicles' ? 'vehicle' : view === 'mechanics' ? 'mechanic' : 'record'}`;
  root.innerHTML = `${moduleHeader(view, addLabel)}<section class="panel table-panel">${searchToolbar(items.length, `Search ${titles[view][0].toLowerCase()}…`, view)}<div id="moduleTable">${tableMarkup(content.columns, content.rows, content.empty)}</div></section>`;
  const search = document.querySelector('#tableSearch');
  const statusFilter = document.querySelector('#tableStatus');
  const applyFilters = () => {
    const query = search.value.toLowerCase();
    const status = statusFilter?.value || '';
    const filtered = items.filter(item => Object.values(item).join(' ').toLowerCase().includes(query)
      && (!status || item.status === status));
    const next = view === 'customers' ? customerRows(filtered) : view === 'vehicles' ? vehicleRows(filtered)
      : view === 'appointments' ? appointmentRows(filtered) : view === 'jobs' ? jobRows(filtered)
      : view === 'mechanics' ? mechanicRows(filtered) : view === 'parts' ? partRows(filtered) : invoiceRows(filtered);
    document.querySelector('#moduleTable').innerHTML = tableMarkup(next.columns, next.rows, next.empty);
    refreshIcons();
  };
  search.addEventListener('input', applyFilters);
  statusFilter?.addEventListener('change', applyFilters);
  document.querySelector('#pendingBadge').textContent = (await api('dashboard')).totals.pending;
}
function customerRows(items) { return { columns:[{label:'Customer'},{label:'Phone number'},{label:'Vehicles'},{label:'Service jobs'},{label:'Actions'}], empty:'No customers have been added.', rows:items.map(item=>`<tr data-row="${escapeHtml(item.customer_id)}"><td>${personCell(item.name,item.customer_id)}</td><td>${escapeHtml(item.phone)}</td><td>${(state.data.vehicles||[]).filter(v=>v.customer_id===item.customer_id).length}</td><td>${(state.data.jobs||[]).filter(j=>j.customer_id===item.customer_id).length}</td><td>${rowActions([['edit','Edit customer','pencil'],['delete','Delete customer','trash-2',true]])}</td></tr>`)}; }
function vehicleRows(items) { return { columns:[{label:'Vehicle'},{label:'Owner'},{label:'Model'},{label:'Kilometres'},{label:'Actions'}], empty:'No vehicles have been registered.', rows:items.map(item=>`<tr data-row="${escapeHtml(item.vehicle_id)}"><td>${personCell(item.registration_number,item.vehicle_id)}</td><td>${escapeHtml(item.customer_name || (state.data.customers||[]).find(c=>c.customer_id===item.customer_id)?.name || item.customer_id)}</td><td>${escapeHtml(item.model)}</td><td>${Number(item.kilometres).toLocaleString()} km</td><td>${rowActions([['edit','Edit vehicle','pencil'],['delete','Delete vehicle','trash-2',true]])}</td></tr>`)}; }
function appointmentRows(items) { return { columns:[{label:'Appointment'},{label:'Customer'},{label:'Vehicle'},{label:'Service date'},{label:'Complaint'},{label:'Status'},{label:'Actions'}], empty:'No appointments are booked.', rows:items.map(item=>`<tr data-row="${escapeHtml(item.appointment_id)}"><td class="cell-strong">${escapeHtml(item.appointment_id)}</td><td>${escapeHtml(item.customer_name)}</td><td>${escapeHtml(item.vehicle_registration)}</td><td>${dateLabel(item.service_date)}</td><td>${escapeHtml(item.complaint)}</td><td>${statusPill(item.status)}</td><td>${item.status==='Pending'?rowActions([['edit','Edit appointment','pencil'],['delete','Cancel appointment','x',true]]):'—'}</td></tr>`)}; }
function jobRows(items) { return { columns:[{label:'Job card'},{label:'Customer / vehicle'},{label:'Complaint'},{label:'Mechanic'},{label:'Labour'},{label:'Status'},{label:'Actions'}], empty:'No job cards are in the workshop.', rows:items.map(item=>`<tr data-row="${escapeHtml(item.job_id)}"><td>${personCell(item.job_id,dateLabel(item.service_date))}</td><td>${personCell(item.customer_name,item.vehicle_registration)}</td><td>${escapeHtml(item.complaint)}</td><td>${escapeHtml(item.assigned_mechanic || 'Unassigned')}</td><td>${money(item.labour_charge)}</td><td>${statusPill(item.status)}</td><td>${jobActions(item)}</td></tr>`)}; }
function jobActions(item) { const actions=[]; if(item.status!=='Completed') actions.push(['assign','Assign mechanic','user-round-cog']); if(item.status!=='Completed') actions.push(['use-part','Use part','package-plus']); if(item.status!=='Completed' && item.assigned_mechanic) actions.push(['complete','Complete job','badge-check']); if(item.status==='Completed' && !(state.data.invoices||[]).some(i=>i.job_id===item.job_id)) actions.push(['invoice-job','Generate invoice','receipt-text']); return rowActions(actions); }
function mechanicRows(items) { return { columns:[{label:'Mechanic'},{label:'Assigned jobs'},{label:'Actions'}], empty:'No mechanics have been added.', rows:items.map(item=>`<tr data-row="${escapeHtml(item.name)}"><td>${personCell(item.name,'WORKSHOP TECHNICIAN')}</td><td>${item.assigned_jobs}</td><td>${rowActions([['edit','Edit mechanic','pencil'],['delete','Delete mechanic','trash-2',true]])}</td></tr>`)}; }
function partRows(items) { return { columns:[{label:'Part'},{label:'Unit price'},{label:'Available stock'},{label:'Stock level'},{label:'Actions'}], empty:'No spare parts are in the inventory.', rows:items.map(item=>`<tr data-row="${escapeHtml(item.part_id)}"><td>${personCell(item.name,item.part_id)}</td><td>${money(item.price)}</td><td>${item.quantity}</td><td>${statusPill(Number(item.quantity) <= 3 ? 'Low stock' : 'In stock')}</td><td>${rowActions([['edit','Edit spare part','pencil'],['delete','Delete spare part','trash-2',true]])}</td></tr>`)}; }
function invoiceRows(items) { return { columns:[{label:'Invoice'},{label:'Customer'},{label:'Vehicle'},{label:'Job / date'},{label:'Labour'},{label:'Parts'},{label:'Total'},{label:'Actions'}], empty:'No invoices have been generated.', rows:items.map(item=>`<tr data-row="${escapeHtml(item.invoice_id)}"><td class="cell-strong">${escapeHtml(item.invoice_id)}</td><td>${escapeHtml(item.customer_name)}</td><td>${escapeHtml(item.vehicle_registration)}</td><td>${personCell(item.job_id,dateLabel(item.service_date))}</td><td>${money(item.labour_charge)}</td><td>${money(item.parts_total)}</td><td class="cell-strong">${money(item.grand_total)}</td><td>${rowActions([['print','Print invoice','printer']])}</td></tr>`)}; }

async function renderReports() {
  const report = await api('reports'); state.data.reports = report;
  const labels = Object.keys(report.monthly_revenue);
  const values = Object.values(report.monthly_revenue);
  root.innerHTML = `${pageHeading('reports')}<div class="report-grid"><section class="panel"><div class="panel-head"><div><h2>Monthly service revenue</h2><p>Generated invoices by service month</p></div>${icon('chart-column')}</div><div class="chart-wrap"><canvas id="reportChart"></canvas></div></section><section class="panel"><div class="panel-head"><div><h2>Service activity</h2><p>Current job card totals</p></div>${icon('activity')}</div><div class="report-kpis"><div class="report-kpi"><strong>${report.completed_jobs}</strong><span>Completed jobs</span></div><div class="report-kpi"><strong>${report.pending_jobs}</strong><span>Pending jobs</span></div><div class="report-kpi"><strong>${labels.length}</strong><span>Revenue months</span></div></div></section></div><div class="report-grid" style="margin-top:15px"><section class="panel table-panel"><div class="panel-head"><div><h2>Frequently used spare parts</h2><p>Usage recorded on service jobs</p></div></div>${tableMarkup([{label:'Part name'},{label:'Quantity used'}],report.parts_usage.map(item=>`<tr><td class="cell-strong">${escapeHtml(item.name)}</td><td>${item.quantity}</td></tr>`),'No parts usage recorded.')}</section><section class="panel table-panel"><div class="panel-head"><div><h2>Available stock</h2><p>Current inventory by part</p></div></div>${tableMarkup([{label:'Part'},{label:'Quantity'},{label:'Unit price'}],report.stock.map(item=>`<tr><td>${escapeHtml(item.name)}</td><td>${item.quantity}</td><td>${money(item.price)}</td></tr>`),'No stock records available.')}</section></div><section class="panel table-panel" style="margin-top:15px"><div class="panel-head"><div><h2>Customer service history</h2><p>Recorded jobs by customer</p></div></div>${tableMarkup([{label:'Customer'},{label:'Customer ID'},{label:'Service jobs'},{label:'Recent history'}],report.customer_history.map(item=>`<tr><td class="cell-strong">${escapeHtml(item.customer)}</td><td>${escapeHtml(item.customer_id)}</td><td>${item.jobs}</td><td>${item.history.slice(-2).map(job=>`${escapeHtml(job.job_id)} · ${dateLabel(job.service_date)} · ${escapeHtml(job.status)}`).join('<br>')}</td></tr>`),'No customer service history yet.')}</section>`;
  drawChart(document.querySelector('#reportChart'), labels, values, '#e47b45');
}

async function loadSelectData(source) {
  if (source === 'customers') return api('customers');
  if (source === 'vehicles') {
    const [vehicles, customers] = await Promise.all([api('vehicles'), api('customers')]);
    return vehicles.map(vehicle => ({ value: vehicle.vehicle_id, label: `${vehicle.registration_number} · ${customers.find(c=>c.customer_id===vehicle.customer_id)?.name || vehicle.customer_id}` }));
  }
  if (source === 'mechanics') return api('mechanics');
  if (source === 'parts') return api('parts');
  if (source === 'completedJobs') {
    const [jobs, invoices] = await Promise.all([api('jobs'), api('invoices')]);
    return jobs.filter(job => job.status === 'Completed' && !invoices.some(invoice=>invoice.job_id===job.job_id))
      .map(job=>({value:job.job_id,label:`${job.job_id} · ${job.customer_name} · ${job.vehicle_registration}`}));
  }
  return [];
}
async function showForm(type, record = {}, endpointView = state.view) {
  const schema = fields[type];
  if (!schema) return;
  state.editing = { type, record, endpointView };
  document.querySelector('#modalTitle').textContent = record && Object.keys(record).length ? `Edit ${titles[endpointView][0].replace(/s$/, '').toLowerCase()}` : (type === 'usePart' ? 'Add part to job' : type === 'assignment' ? 'Assign mechanic' : `Add ${titles[endpointView][0].replace(/s$/, '').toLowerCase()}`);
  document.querySelector('#modalEyebrow').textContent = titles[endpointView][1];
  document.querySelector('#formError').textContent = '';
  const rendered = await Promise.all(schema.map(async field => {
    const value = record[field.key] ?? '';
    let control = '';
    if (field.type === 'select' || field.type === 'select-static') {
      let options = field.type === 'select-static' ? field.options.map(item => ({value:item,label:item})) : await loadSelectData(field.source);
      if (field.source === 'customers') options = options.map(item=>({value:item.customer_id,label:`${item.name} · ${item.customer_id}`}));
      if (field.source === 'mechanics') options = options.map(item=>({value:item.name,label:item.name}));
      if (field.source === 'parts') options = options.map(item=>({value:item.part_id,label:`${item.name} · ${item.quantity} in stock`}));
      if (!options.length) return `<label class="field ${field.full?'full':''}"><span>${field.label}</span><select name="${field.key}" required disabled><option>No available options</option></select></label>`;
      control = `<select name="${field.key}" ${field.required ? 'required' : ''}><option value="">Select ${field.label.toLowerCase()}</option>${options.map(option=>`<option value="${escapeHtml(option.value)}" ${String(value)===String(option.value)?'selected':''}>${escapeHtml(option.label)}</option>`).join('')}</select>`;
    } else if (field.type === 'textarea') {
      control = `<textarea name="${field.key}" ${field.required?'required':''}>${escapeHtml(value)}</textarea>`;
    } else {
      control = `<input name="${field.key}" type="${field.type||'text'}" value="${escapeHtml(value)}" ${field.min!==undefined?`min="${field.min}"`:''} ${field.step?`step="${field.step}"`:''} ${field.required?'required':''}>`;
    }
    return `<label class="field ${field.full?'full':''}"><span>${field.label}</span>${control}</label>`;
  }));
  document.querySelector('#formFields').innerHTML = rendered.join('');
  const form = document.querySelector('#recordForm');
  form.dataset.type = type;
  document.querySelector('#modalBackdrop').hidden = false;
  refreshIcons();
  const first = form.querySelector('input,select,textarea'); if (first) first.focus();
}
function closeModal() { document.querySelector('#modalBackdrop').hidden = true; state.editing = null; }
function findRowRecord(button) {
  const row = button.closest('tr');
  const id = row?.dataset.row;
  const view = state.view;
  return (state.data[view] || []).find(item => String(item.customer_id || item.vehicle_id || item.appointment_id || item.job_id || item.name || item.part_id || item.invoice_id) === id);
}
async function submitForm(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const type = form.dataset.type;
  const payload = Object.fromEntries(new FormData(form).entries());
  for (const key of ['kilometres','quantity','price','labour_charge']) if (payload[key] !== undefined && payload[key] !== '') payload[key] = Number(payload[key]);
  const editing = state.editing;
  let path, method = editing?.record && Object.keys(editing.record).length ? 'PUT' : 'POST';
  try {
    if (type === 'usePart') path = `jobs/${encodeURIComponent(editing.jobId)}/parts`;
    else if (type === 'assignment') { path = `jobs/${encodeURIComponent(editing.jobId)}`; payload.status = 'In Progress'; method = 'PUT'; }
    else if (editing?.endpointView === 'invoices') path = 'invoices';
    else {
      const endpoint = endpoints[editing.endpointView];
      const idKey = {customers:'customer_id',vehicles:'vehicle_id',appointments:'appointment_id',jobs:'job_id',mechanics:'name',parts:'part_id'}[editing.endpointView];
      const id = editing.record?.[idKey];
      path = endpoint + (method === 'PUT' ? `/${encodeURIComponent(id)}` : '');
    }
    if (type === 'usePart') method = 'POST';
    const result = await api(path, { method, body: JSON.stringify(payload) });
    closeModal(); notify(type === 'usePart' ? 'Part added to job and stock updated.' : type === 'assignment' ? 'Mechanic assignment saved.' : 'Record saved successfully.');
    if (type === 'usePart' || type === 'assignment') state.view = editing.endpointView;
    await openView(state.view);
    if (type === 'invoices' && result.invoice_id) printInvoice(result);
  } catch (error) { document.querySelector('#formError').textContent = error.message; }
}
async function handleAction(event) {
  const button = event.target.closest('[data-action]');
  if (!button) {
    const view = event.target.closest('[data-view]')?.dataset.view;
    if (view) openView(view);
    return;
  }
  const action = button.dataset.action;
  if (action === 'close-modal') return closeModal();
  if (action === 'refresh') return openView();
  if (action === 'create') return showForm(state.view === 'invoices' ? 'invoices' : state.view);
  if (action === 'quick-book') { state.view = 'appointments'; return showForm('appointments', {}, 'appointments'); }
  if (action === 'edit') {
    const record = findRowRecord(button);
    return showForm(state.view, record, state.view);
  }
  if (action === 'assign' || action === 'use-part') {
    const record = findRowRecord(button);
    await showForm(action === 'assign' ? 'assignment' : 'usePart', {}, 'jobs');
    state.editing.jobId = record.job_id;
    state.editing.endpointView = 'jobs';
    return;
  }
  if (action === 'complete') {
    const record = findRowRecord(button);
    if (!confirm(`Mark ${record.job_id} as completed?`)) return;
    try { await api(`jobs/${encodeURIComponent(record.job_id)}`, {method:'PUT',body:JSON.stringify({status:'Completed'})}); notify('Job marked completed.'); await openView(); }
    catch(error) { notify(error.message,true); }
    return;
  }
  if (action === 'invoice-job') {
    const record = findRowRecord(button);
    try { const invoice = await api('invoices',{method:'POST',body:JSON.stringify({job_id:record.job_id})}); notify(`Invoice ${invoice.invoice_id} generated.`); await openView(); printInvoice(invoice); }
    catch(error) { notify(error.message,true); }
    return;
  }
  if (action === 'print') { const invoice=findRowRecord(button); return printInvoice(invoice); }
  if (action === 'delete') {
    const record = findRowRecord(button);
    const view = state.view;
    const prompts = {appointments:'Cancel this pending appointment?',customers:'Delete this customer?',vehicles:'Delete this vehicle?',mechanics:'Delete this mechanic?',parts:'Delete this spare part?'};
    if (!confirm(prompts[view] || 'Delete this record?')) return;
    const idKey={appointments:'appointment_id',customers:'customer_id',vehicles:'vehicle_id',mechanics:'name',parts:'part_id'}[view];
    try { await api(`${endpoints[view]}/${encodeURIComponent(record[idKey])}`,{method:'DELETE'}); notify(view==='appointments'?'Appointment cancelled.':'Record deleted.'); await openView(); }
    catch(error) { notify(error.message,true); }
  }
}
function printInvoice(invoice) {
  if (!invoice) return;
  const parts = (invoice.parts_used || []).map(part=>`<tr><td>${escapeHtml(part.name)}</td><td>${part.quantity}</td><td>${money(part.unit_price)}</td><td>${money(part.unit_price*part.quantity)}</td></tr>`).join('');
  const printWindow = window.open('', '_blank', 'width=850,height=700');
  if (!printWindow) { notify('Allow pop-ups to print invoices.', true); return; }
  printWindow.document.write(`<!doctype html><html><head><title>Invoice ${escapeHtml(invoice.invoice_id)}</title><style>body{font:14px Arial,sans-serif;color:#172522;margin:50px auto;max-width:760px}header{display:flex;justify-content:space-between;border-bottom:3px solid #226b51;padding-bottom:22px}h1{font-size:28px;margin:0}h2{font-size:15px;margin:28px 0 10px}small,.muted{color:#75817d}.invoice-number{text-align:right}section{display:flex;justify-content:space-between;margin:28px 0}table{width:100%;border-collapse:collapse;margin:15px 0}th,td{text-align:left;padding:11px 8px;border-bottom:1px solid #e4e9e5}th{font-size:10px;text-transform:uppercase;color:#75817d}.total{margin-left:auto;width:260px}.total div{display:flex;justify-content:space-between;padding:8px 0}.grand{border-top:2px solid #172522;font-size:18px;font-weight:bold}@media print{body{margin:20px auto}}</style></head><body><header><div><h1>NORTHLINE</h1><small>VEHICLE SERVICE CENTER</small></div><div class="invoice-number"><h1>INVOICE</h1><strong>${escapeHtml(invoice.invoice_id)}</strong><div class="muted">${dateLabel(invoice.service_date)}</div></div></header><section><div><small>BILLED TO</small><h2>${escapeHtml(invoice.customer_name)}</h2><div>${escapeHtml(invoice.vehicle_registration)}</div></div><div><small>SERVICE DETAILS</small><h2>Job ${escapeHtml(invoice.job_id)}</h2><div>${dateLabel(invoice.service_date)}</div></div></section><h2>Parts and labour</h2><table><thead><tr><th>Description</th><th>Qty</th><th>Unit price</th><th>Amount</th></tr></thead><tbody><tr><td>Labour</td><td>1</td><td>${money(invoice.labour_charge)}</td><td>${money(invoice.labour_charge)}</td></tr>${parts||'<tr><td colspan="4" class="muted">No spare parts charged</td></tr>'}</tbody></table><div class="total"><div><span>Parts subtotal</span><strong>${money(invoice.parts_total)}</strong></div><div><span>Labour</span><strong>${money(invoice.labour_charge)}</strong></div><div class="grand"><span>Total due</span><strong>${money(invoice.grand_total)}</strong></div></div><p class="muted" style="margin-top:55px">Thank you for choosing Northline Vehicle Service Center.</p><script>window.onload=()=>window.print()<\/script></body></html>`);
  printWindow.document.close();
}

document.querySelector('.main-nav').addEventListener('click', event => {
  const view = event.target.closest('[data-view]')?.dataset.view;
  if (view) openView(view);
});
root.addEventListener('click', handleAction);
document.querySelector('#recordForm').addEventListener('submit', submitForm);
document.querySelectorAll('[data-action="close-modal"]').forEach(button=>button.addEventListener('click',closeModal));
document.querySelector('#modalBackdrop').addEventListener('click',event=>{if(event.target.id==='modalBackdrop')closeModal();});
document.querySelector('#refreshButton').addEventListener('click',()=>openView());
document.querySelector('#menuToggle').addEventListener('click',()=>document.querySelector('#sidebar').classList.toggle('open'));
document.querySelector('#todayLabel').textContent = new Date().toLocaleDateString('en-US',{weekday:'short',month:'short',day:'numeric',year:'numeric'});
window.addEventListener('resize',()=>{ if(state.view==='dashboard'&&state.data.dashboard)drawChart(document.querySelector('#revenueChart'),state.data.dashboard.revenue.labels,state.data.dashboard.revenue.values,'#226b51'); });
openView('dashboard');