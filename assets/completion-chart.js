'use strict';

function completionChart(days, monthly) {
  const chart = el('ol', undefined, 'completion-chart');
  chart.setAttribute('aria-label', monthly ? 'Completions by month' : 'Completions by day');
  const highest = Math.max(1, ...days.map(day => day.completed));
  const dateFormat = new Intl.DateTimeFormat(undefined, monthly ?
    {month:'short', year:'2-digit'} : {month:'short', day:'numeric'});
  const labelInterval = Math.ceil(days.length / 7);
  days.forEach(({day, completed:count}, index) => {
    const label = dateFormat.format(new Date(day + 'T12:00:00'));
    const point = el('li');
    const column = el('span', undefined, 'completion-column');
    const bar = el('span', undefined, 'completion-bar');
    const caption = el('span', label, 'completion-date');
    point.title = label + ' · ' + count + ' completed';
    point.setAttribute('aria-label', point.title);
    bar.style.setProperty('--value', count / highest * 100 + '%');
    bar.toggleAttribute('data-empty', !count);
    if (count && days.length <= 12) bar.append(el('span', count.toLocaleString(), 'completion-value'));
    column.append(bar);
    if (index % labelInterval !== 0 && index !== days.length - 1) caption.classList.add('sr-only');
    point.append(column, caption);
    chart.append(point);
  });
  return chart;
}

function monthlyCompletions(days) {
  const months = new Map();
  for (const {day, completed:count} of days) {
    const key = day.slice(0, 7) + '-01';
    months.set(key, (months.get(key) || 0) + count);
  }
  return [...months].map(([day, count]) => ({day, completed:count}));
}

function createCompletionHistory(stats, totalItems) {
  const timeline = topic('Completion history');
  const chartBody = el('div', undefined, 'chart-body');
  const controls = el('div', undefined, 'chart-controls');
  const total = el('p', undefined, 'completion-total');
  const value = el('strong');
  total.setAttribute('role', 'status');
  total.append(value, ' completed');
  const range = el('select');
  range.setAttribute('aria-label', 'Completion history date range');
  range.append(new Option('Last 7 days', '7'), new Option('Last 30 days', '30'), new Option('All time by month', 'all'));
  const plot = el('div');
  const undated = el('p', undefined, 'file-source');
  const months = monthlyCompletions([...stats.history, ...stats.days]);
  const draw = () => {
    const all = range.value === 'all';
    const days = all ? months : stats.days.slice(-Number(range.value));
    const dated = days.reduce((sum, day) => sum + day.completed, 0);
    value.textContent = (all ? totalItems : dated).toLocaleString();
    plot.replaceChildren(days.length ? completionChart(days, all) :
      el('p', 'No dated completions in this period.', 'chart-empty'));
    const older = totalItems - dated;
    undated.hidden = !all || older <= 0;
    undated.textContent = older === 1 ? '1 completion has no date.' : older.toLocaleString() + ' completions have no date.';
  };
  range.addEventListener('change', draw);
  draw();
  controls.append(total, range);
  chartBody.append(controls, plot, undated);
  timeline.append(chartBody);
  return timeline;
}
