// Keep this module DOM-free so the numerical contract can be tested independently.
export function score(model, fields) {
  const effects = {};
  for (const [key, options] of Object.entries(model.effects)) {
    if (!Object.hasOwn(options, fields[key])) throw new Error('Choose a listed option.');
    effects[key] = options[fields[key]];
  }
  for (const [key, spec] of Object.entries(model.numeric)) {
    const value = fields[key];
    const attempt = key === 'campaign';
    if (
      !Number.isFinite(value) ||
      value < spec.min ||
      value > spec.max ||
      (attempt && !Number.isInteger(value))
    ) {
      const field = attempt ? 'a whole call attempt' : 'a Euribor rate';
      throw new Error(`Enter ${field} between ${spec.min} and ${spec.max}.`);
    }
    effects[key] = ((attempt ? Math.log(value) : value) - spec.mean) * spec.weight;
  }
  const logOdds = Object.values(effects).reduce((sum, x) => sum + x, model.bias);
  const probability = 1 / (1 + Math.exp(-logOdds));
  if (!Number.isFinite(probability)) throw new Error('Model unavailable. Reload the page.');
  const unusual = !model.rates[fields.month].some((rate) => Math.abs(rate - fields.euribor3m) <= 0.05);
  return { probability, effects, unusual };
}
