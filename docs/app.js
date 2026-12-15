import { icon } from './icons.js';
import { score } from './score.js';

const $ = (selector) => document.querySelector(selector);
const percent = (value) => (100 * value).toFixed(1) + '%';
const number = (value) => value.toLocaleString('en-US');
const names = {
  contact: 'Contact channel',
  day_of_week: 'Day of week',
  month: 'Contact month',
  campaign: 'Call attempt',
  poutcome: 'Previous outcome',
  euribor3m: '3-month Euribor',
};
const labels = {
  cellular: 'Cellular',
  telephone: 'Telephone',
  nonexistent: 'No history',
  failure: 'Failure',
  success: 'Success',
  mar: 'March',
  apr: 'April',
  may: 'May',
  jun: 'June',
  jul: 'July',
  aug: 'August',
  sep: 'September',
  oct: 'October',
  nov: 'November',
  dec: 'December',
  mon: 'Monday',
  tue: 'Tuesday',
  wed: 'Wednesday',
  thu: 'Thursday',
  fri: 'Friday',
};
const presets = [
  {
    contact: 'cellular',
    month: 'apr',
    day_of_week: 'wed',
    poutcome: 'success',
    campaign: 1,
    euribor3m: 1.45,
  },
  {
    contact: 'cellular',
    month: 'jun',
    day_of_week: 'tue',
    poutcome: 'nonexistent',
    campaign: 1,
    euribor3m: 1.25,
  },
  {
    contact: 'telephone',
    month: 'may',
    day_of_week: 'mon',
    poutcome: 'failure',
    campaign: 3,
    euribor3m: 4.86,
  },
];

function node(tag, text, className = '') {
  const element = document.createElement(tag);
  element.textContent = text;
  element.className = className;
  return element;
}

function rangeFill(input) {
  const fraction = (input.valueAsNumber - input.min) / (input.max - input.min);
  input.style.setProperty('--fill', 100 * fraction + '%');
}

function setupPage() {
  document.querySelectorAll('[data-icon]').forEach((el) => el.replaceWith(icon(el.dataset.icon)));
  document.querySelectorAll('.help').forEach((button) => {
    button.append(icon('info'));
    button.setAttribute('aria-description', button.dataset.tip);
    button.addEventListener('click', () => button.focus());
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && document.activeElement.matches('.help')) {
      document.activeElement.blur();
    }
  });
  $('.skip').onclick = (event) => {
    event.preventDefault();
    $('#main').tabIndex = -1;
    $('#main').focus();
  };
  const toggle = $('#theme');
  toggle.onclick = () => {
    const dark = document.body.classList.toggle('dark');
    toggle.replaceChildren(icon(dark ? 'sun' : 'moon'));
    toggle.title = 'Switch to ' + (dark ? 'light' : 'dark') + ' theme';
    toggle.setAttribute('aria-label', toggle.title);
  };
}

function navigate() {
  const links = [...document.querySelectorAll('nav a')];
  const active = links.find((a) => a.hash === location.hash) || links[0];
  for (const link of links) {
    $(link.hash).hidden = link !== active;
    if (link === active) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  document.title = $(active.hash + ' h1').textContent + ' · DepositDesk';
  window.scrollTo(0, 0);
}

function displayValue(key, value) {
  return key === 'euribor3m' ? value.toFixed(3) + '%' : (labels[value] ?? value);
}

function showEffects(effects, values) {
  const items = Object.entries(effects).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
  const expanded = $('#expand').getAttribute('aria-expanded') === 'true';
  const max = Math.max(0.01, Math.abs(items[0][1]));
  $('#effects').replaceChildren(
    ...items.slice(0, expanded ? 6 : 3).map(([key, value]) => {
      const row = node('div', '', 'driver' + (value < 0 ? ' negative' : ''));
      const track = node('div', '', 'track');
      const bar = node('div', '');
      bar.style.width = (49 * Math.abs(value)) / max + '%';
      track.append(bar);
      const sign = value < 0 ? '−' : '+';
      const magnitude = Math.abs(value).toFixed(Math.abs(value) < 0.005 ? 3 : 2);
      const label = node('span', names[key]);
      label.append(node('small', displayValue(key, values[key])));
      row.append(label, track, node('strong', sign + magnitude));
      return row;
    }),
  );
}

function showComparison(pinned, current) {
  $('#comparison').hidden = !pinned;
  if (!pinned) return;
  const delta = (current.probability - pinned.probability) * 100;
  $('#difference').textContent =
    Math.abs(delta) < 0.05
      ? 'Change the inputs or load another example to compare with the pinned score.'
      : `The current score is ${Math.abs(delta).toFixed(1)} percentage points ${delta > 0 ? 'above' : 'below'} the pinned score.`;
  const rows = $('#comparison tbody');
  rows.replaceChildren();
  for (const [key, label] of Object.entries({ probability: 'Probability', ...names })) {
    const show = (scenario) => {
      if (key === 'probability') return percent(scenario.probability);
      const value = scenario.fields[key];
      return displayValue(key, value);
    };
    const row = rows.insertRow();
    for (const value of [label, show(pinned), show(current)]) row.insertCell().textContent = value;
    row.classList.toggle('highlight', show(pinned) !== show(current));
  }
}

function setupPredictor({ model, history }) {
  const form = $('#scenario');
  const fields = form.elements;
  const rate = $('#rate');
  const slider = $('#rate-slider');
  const attempt = $('#attempt');
  const reference = history.all.hits / history.all.calls;
  let current;
  let pinned;

  for (const select of form.querySelectorAll('select')) {
    for (const key of Object.keys(model.effects[select.name])) {
      select.add(new Option(labels[key], key));
    }
  }
  for (const input of [rate, slider, attempt]) {
    const { min, max } = model.numeric[input === attempt ? 'campaign' : 'euribor3m'];
    input.min = min;
    input.max = max;
  }
  $('#min-rate').textContent = slider.min + '%';
  $('#max-rate').textContent = Number(slider.max).toFixed(3) + '%';
  $('.meter b').style.left = percent(reference);
  $('#reference').textContent = 'Historical average ' + percent(reference);

  function update() {
    $('#decrease').disabled = attempt.valueAsNumber <= +attempt.min;
    $('#increase').disabled = attempt.valueAsNumber >= +attempt.max;
    const values = Object.fromEntries(new FormData(form));
    values.campaign = attempt.valueAsNumber;
    values.euribor3m = rate.valueAsNumber;
    try {
      const { probability, effects, unusual } = score(model, values);
      if (!rate.validity.valid) throw new Error('Use up to three decimal places for Euribor.');
      current = { fields: values, probability };
      slider.value = rate.value;
      rangeFill(slider);
      $('.mobile-score strong').textContent = $('#probability').textContent = percent(probability);
      const ratio = probability / reference;
      $('#relative').textContent = (ratio < 0.05 ? '<0.05' : ratio.toFixed(1)) + '× historical average';
      $('.meter div').style.width = percent(probability);
      $('#warning').hidden = !unusual;
      $('#warning').textContent = unusual
        ? 'No training rate within 0.05 percentage points for this month. Treat this combination with caution.'
        : '';
      showEffects(effects, values);
      showComparison(pinned, current);
      $('#error').hidden = true;
      $('#pin').disabled = false;
    } catch (error) {
      current = null;
      $('#error').textContent = error.message;
      $('#error').hidden = false;
      $('#warning').hidden = $('#comparison').hidden = true;
      $('#pin').disabled = true;
      $('.mobile-score strong').textContent = $('#probability').textContent = '—';
      $('#relative').textContent = 'Check your inputs';
      $('.meter div').style.width = '0%';
      $('#effects').textContent = 'Enter valid inputs to see contributions.';
    }
  }
  function loadExample(index) {
    for (const [name, value] of Object.entries(presets[index])) fields[name].value = value;
    rate.value = rate.valueAsNumber.toFixed(3);
    update();
  }
  function pin(value) {
    pinned = value;
    $('#pin span').textContent = pinned ? 'Replace pinned scenario' : 'Pin for comparison';
    showComparison(pinned, current);
    if (pinned) $('#comparison').scrollIntoView({ block: 'nearest' });
  }
  form.onsubmit = (event) => event.preventDefault();
  form.oninput = (event) => {
    if (event.target === slider) rate.value = slider.valueAsNumber.toFixed(3);
    update();
  };
  $('#increase').onclick = () => {
    attempt.stepUp();
    update();
  };
  $('#decrease').onclick = () => {
    attempt.stepDown();
    update();
  };
  $('#reset').onclick = () => {
    pin(null);
    loadExample(0);
  };
  $('#pin').onclick = () => pin(current);
  $('#clear').onclick = () => {
    pin(null);
    $('#pin').focus();
  };
  $('#expand').onclick = (event) => {
    const button = event.currentTarget;
    const expanded = button.getAttribute('aria-expanded') !== 'true';
    button.setAttribute('aria-expanded', expanded);
    button.querySelector('span').textContent = expanded ? 'Show less' : 'Show all';
    update();
  };
  const menu = $('#presets');
  function showMenu(open) {
    menu.hidden = !open;
    $('#examples').setAttribute('aria-expanded', open);
  }
  $('#examples').onclick = () => showMenu(menu.hidden);
  menu.querySelectorAll('button').forEach((option) => {
    option.onclick = () => {
      loadExample(option.dataset.preset);
      showMenu(false);
      $('#examples').focus();
    };
  });
  for (const type of ['click', 'focusin']) {
    document.addEventListener(type, (event) => {
      if (!event.target.closest('.examples')) showMenu(false);
    });
  }
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !menu.hidden) {
      showMenu(false);
      $('#examples').focus();
    }
  });
  loadExample(0);
}

function metrics(element, rows) {
  element.replaceChildren(
    ...rows.map(([label, value, note]) => {
      const card = node('div', '', 'card');
      card.append(node('span', label), node('strong', value), node('small', note));
      return card;
    }),
  );
}

function bar(value) {
  const container = node('div', '', 'bar');
  const fill = node('div', '');
  fill.style.width = percent(value);
  container.append(fill);
  return container;
}

function setupHistory(history) {
  function render() {
    const data = history[$('#filter').value];
    const field = $('#group').value;
    metrics($('#historical'), [
      ['Campaign records', number(data.calls), 'After exact deduplication'],
      ['Subscriptions', number(data.hits), 'Recorded yes outcomes'],
      ['Subscription rate', percent(data.hits / data.calls), 'Within selected channels'],
    ]);
    $('#group-label').textContent = $('#group').selectedOptions[0].text;
    const table = $('#segments');
    table.replaceChildren();
    for (const [key, { hits, calls }] of Object.entries(data.groups[field])) {
      const row = table.insertRow();
      row.insertCell().textContent = labels[key];
      const ratio = row.insertCell();
      if (calls) ratio.append(bar(hits / calls), node('strong', percent(hits / calls)));
      else ratio.textContent = '—';
      row.insertCell().textContent = number(hits);
      row.insertCell().textContent = number(calls);
    }
  }
  $('#filter').onchange = $('#group').onchange = render;
  render();
}

function setupReport(report) {
  const { holdout, baseline, later } = report;
  $('#summary').textContent =
    `Grouped holdout · ${number(holdout.rows)} records with Euribor rates unseen in training.`;
  metrics($('#performance'), [
    ['ROC AUC', holdout.roc.toFixed(3), 'Random ranking scores 0.500'],
    ['Average precision', holdout.ap.toFixed(3), 'Constant baseline ' + baseline.ap.toFixed(3)],
    ['Brier score', holdout.brier.toFixed(3), 'Lower is better · baseline ' + baseline.brier.toFixed(3)],
  ]);
  const input = $('#threshold');
  function plan() {
    rangeFill(input);
    const { calls, hits } = report.thresholds[input.valueAsNumber - 1];
    $('#cutoff').textContent = input.value + '%';
    const rows = [
      ['Records selected', number(calls)],
      ['Subscriptions captured', number(hits) + ' of ' + number(report.positives)],
      ['Precision', calls ? percent(hits / calls) : '—'],
      ['Recall', percent(hits / report.positives)],
    ];
    $('#returns').replaceChildren(...rows.flatMap(([k, v]) => [node('dt', k), node('dd', v)]));
  }
  input.oninput = plan;
  plan();
  for (const [label, rate] of [
    ['Predicted', later.predicted],
    ['Observed', later.observed],
  ]) {
    const row = node('div', '', 'row');
    row.append(node('span', label), bar(rate), node('strong', percent(rate)));
    $('#drift').append(row);
  }
  for (const [name, scores] of Object.entries(report.comparison)) {
    const row = $('#candidates').insertRow();
    row.insertCell().textContent = name;
    for (const metric of ['roc', 'ap', 'brier'])
      row.insertCell().textContent = scores[metric].toFixed(4);
    row.classList.toggle('highlight', name === report.selected);
  }
}

async function start() {
  setupPage();
  try {
    const response = await fetch('model.json');
    if (!response.ok) throw new Error('Model request failed');
    const data = await response.json();
    if (data.version !== '1.0') throw new Error('Unsupported model');
    setupPredictor(data);
    setupHistory(data.history);
    setupReport(data.report);
    $('#version').textContent = 'Model v' + data.version;
    $('#loading').hidden = true;
    window.addEventListener('hashchange', navigate);
    navigate();
  } catch {
    $('#loading').textContent = 'Could not load the model. Serve the docs folder over HTTP and refresh.';
  }
}

start();
