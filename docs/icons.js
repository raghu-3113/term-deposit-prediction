// Small inline paths avoid an icon font and make stroke color follow the theme.
const icons = {
  sliders: 'M3 6h5m4 0h9M3 18h9m4 0h5M10 3v6m4 6v6',
  bars: 'M4 20h16M6 16v-5m6 5V4m6 12V8',
  report: 'M14 2H5v20h14V7zM14 2v6h5M9 12h6m-6 4h6',
  moon: 'M21 13A9 9 0 1 1 11 3a8 8 0 0 0 10 10Z',
  sun: 'M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
  github:
    'M9 22v-3c-4.5 1-4.5-2-6-2.5M15 22v-3.5c0-1-.3-1.6-.8-2 3.1-.4 6.3-1.6 6.3-7 0-1.5-.5-2.6-1.4-3.6.2-.5.6-1.8-.1-3.8 0 0-1.1-.4-3.9 1.4a13 13 0 0 0-6.2 0C6 1.7 5 2.1 5 2.1c-.7 2-.3 3.3-.1 3.8-.9 1-1.4 2.1-1.4 3.6 0 5.4 3.2 6.6 6.3 7-.5.4-.8 1.2-.8 2',
  external: 'M6 18 18 6M7 6h11v11',
  layers: 'M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
  down: 'm6 9 6 6 6-6',
  mobile: 'M7 2h10q2 0 2 2v16q0 2-2 2H7q-2 0-2-2V4q0-2 2-2M11 18h2',
  phone: 'M3 4q0-1 1-1h4l2 5-2 2q2 4 6 6l2-2 5 2v4q0 1-1 1C11 22 2 13 3 4Z',
  minus: 'M5 12h14',
  plus: 'M5 12h14M12 5v14',
  reset: 'M4 10a8 8 0 1 1 1 7M4 4v6h6',
  lock: 'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3m-4 5v2',
  activity: 'M2 12h5l3-9 4 18 3-9h5',
  pin: 'm14 3 7 7-3 1-4 4-1 4-8-8 4-1 4-4zM9 15l-6 6',
  info: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v5m0-9v.3',
  download: 'M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5',
};

export function icon(name) {
  const element = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  element.setAttribute('viewBox', '0 0 24 24');
  element.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS(element.namespaceURI, 'path');
  path.setAttribute('d', icons[name]);
  element.append(path);
  return element;
}
