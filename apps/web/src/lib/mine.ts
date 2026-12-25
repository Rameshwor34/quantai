// Deterministic miner margin formulas and a browser-side Monte Carlo that mirrors
// quantai/mine/simulator.py (same equations, seeded PRNG). Simulation only.

export interface Rig {
  id: string;
  name: string;
  hashrate_ths: number;
  efficiency_j_th: number;
}

export const RIGS: Rig[] = [
  { id: "s19j_pro", name: "Antminer S19j Pro", hashrate_ths: 104, efficiency_j_th: 29.5 },
  { id: "s21_pro", name: "Antminer S21 Pro", hashrate_ths: 234, efficiency_j_th: 15.0 },
  { id: "s21_xp", name: "Antminer S21 XP", hashrate_ths: 270, efficiency_j_th: 13.5 },
];

export const DEFAULTS = {
  price: 47400,
  difficulty: 134.68e12,
  tariff: 0.06,
  subsidy: 3.125,
  feeShare: 0.011,
  poolFee: 0.01,
  volatility: 0.55,
  drift: 0.0,
  diffTrend: 0.01,
  diffPriceBeta: 0.35,
  diffShockVol: 0.03,
  halvingMonth: 16,
  halvingDiffDrop: -0.1,
  horizonMonths: 24,
  nPaths: 2000,
};

const SECONDS_PER_DAY = 86400;
const HASHES_PER_TH = 1e12;
const TWO_POW_32 = 4294967296;
const KWH_PER_THS_DAY_PER_JTH = 0.024;

export function revenuePerThsDay(
  price: number,
  difficulty: number,
  subsidy = DEFAULTS.subsidy,
  feeShare = DEFAULTS.feeShare,
  poolFee = DEFAULTS.poolFee,
): number {
  const fees = feeShare * subsidy;
  return (
    (SECONDS_PER_DAY * HASHES_PER_TH * (subsidy + fees) * price * (1 - poolFee)) /
    (difficulty * TWO_POW_32)
  );
}

export function kwhPerThsDay(efficiencyJTh: number): number {
  return efficiencyJTh * KWH_PER_THS_DAY_PER_JTH;
}

export interface MarginResult {
  rig: Rig;
  price: number;
  difficulty: number;
  tariff: number;
  revenuePerThsDay: number;
  revenueUsdDay: number;
  kwhDay: number;
  kwhPerThsDay: number;
  powerCostUsdDay: number;
  marginUsdDay: number;
  marginPerThsDay: number;
  breakevenTariff: number;
  profitable: boolean;
}

export function minerMargin(price: number, difficulty: number, tariff: number, rig: Rig): MarginResult {
  const revThs = revenuePerThsDay(price, difficulty);
  const kwhThs = kwhPerThsDay(rig.efficiency_j_th);
  const revenue = rig.hashrate_ths * revThs;
  const kwh = rig.hashrate_ths * kwhThs;
  const powerCost = kwh * tariff;
  const margin = revenue - powerCost;
  const be = kwhThs > 0 ? revThs / kwhThs : 0;
  return {
    rig,
    price,
    difficulty,
    tariff,
    revenuePerThsDay: revThs,
    revenueUsdDay: revenue,
    kwhDay: kwh,
    kwhPerThsDay: kwhThs,
    powerCostUsdDay: powerCost,
    marginUsdDay: margin,
    marginPerThsDay: rig.hashrate_ths > 0 ? margin / rig.hashrate_ths : 0,
    breakevenTariff: be,
    profitable: margin > 0,
  };
}

export function halvingScenario(price: number, difficulty: number, tariff: number, rig: Rig) {
  const kwhThs = kwhPerThsDay(rig.efficiency_j_th);
  const kwhDay = rig.hashrate_ths * kwhThs;
  const revBefore = revenuePerThsDay(price, difficulty, DEFAULTS.subsidy);
  const revAfter = revenuePerThsDay(price, difficulty * (1 + DEFAULTS.halvingDiffDrop), DEFAULTS.subsidy / 2);
  const before = rig.hashrate_ths * revBefore - kwhDay * tariff;
  const after = rig.hashrate_ths * revAfter - kwhDay * tariff;
  return {
    before,
    after,
    change: after - before,
    breakevenBefore: revBefore / kwhThs,
    breakevenAfter: revAfter / kwhThs,
    revenueBefore: revBefore,
    revenueAfter: revAfter,
  };
}

// ---- seeded PRNG + normal ----
function mulberry32(seed: number) {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function makeNormal(rand: () => number) {
  let spare: number | null = null;
  return () => {
    if (spare !== null) {
      const v = spare;
      spare = null;
      return v;
    }
    let u = 0;
    let v = 0;
    let s = 0;
    do {
      u = rand() * 2 - 1;
      v = rand() * 2 - 1;
      s = u * u + v * v;
    } while (s >= 1 || s === 0);
    const m = Math.sqrt((-2 * Math.log(s)) / s);
    spare = v * m;
    return u * m;
  };
}

export interface SimResult {
  months: number[];
  p10: number[];
  p50: number[];
  p90: number[];
  lossProbability: number;
  probLossFirstMonth: number;
  probLossFinalMonth: number;
  probAnyMonthLoss: number;
}

/** Browser simulation: lagged-difficulty-v2 recurrence, browser-specific seeded PRNG; not Python RNG parity. */
export function simulate(
  price: number,
  difficulty: number,
  tariff: number,
  rig: Rig,
  opts: { nPaths?: number; horizonMonths?: number; seed?: number; halvingMonth?: number;
    subsidy?: number; feeShare?: number; poolFee?: number; uptime?: number; auxiliaryPowerFraction?: number;
    fixedCostUsdDay?: number; volatility?: number; drift?: number; diffTrend?: number;
    diffPriceBeta?: number; diffShockVol?: number; halvingDiffDrop?: number; initialPriceLogReturn?: number } = {},
): SimResult {
  const nPaths = opts.nPaths ?? 1200;
  const h = opts.horizonMonths ?? DEFAULTS.horizonMonths;
  const seed = opts.seed ?? 42;
  const halvingMonth = opts.halvingMonth ?? DEFAULTS.halvingMonth;
  const subsidy = opts.subsidy ?? DEFAULTS.subsidy, feeShare = opts.feeShare ?? DEFAULTS.feeShare;
  const poolFee = opts.poolFee ?? DEFAULTS.poolFee, uptime = opts.uptime ?? 1;
  const auxiliary = opts.auxiliaryPowerFraction ?? 0, fixed = opts.fixedCostUsdDay ?? 0;
  const volatility = opts.volatility ?? DEFAULTS.volatility, drift = opts.drift ?? DEFAULTS.drift;
  const diffTrend = opts.diffTrend ?? DEFAULTS.diffTrend, beta = opts.diffPriceBeta ?? DEFAULTS.diffPriceBeta;
  const diffShock = opts.diffShockVol ?? DEFAULTS.diffShockVol, drop = opts.halvingDiffDrop ?? DEFAULTS.halvingDiffDrop;
  const initialReturn = opts.initialPriceLogReturn ?? 0;
  if (![nPaths,h,halvingMonth,seed].every(Number.isSafeInteger) || nPaths<1 || h<1 || halvingMonth<1 ||
    seed<0 || seed>0xffffffff || h*nPaths>2_000_000) throw new Error("Invalid Monte Carlo size or seed");
  if (![price,difficulty,tariff,subsidy,feeShare,poolFee,uptime,auxiliary,fixed,volatility,drift,
    diffTrend,beta,diffShock,drop,initialReturn,rig.hashrate_ths,rig.efficiency_j_th].every(Number.isFinite) ||
    price<=0 || difficulty<=0 || tariff<0 || subsidy<0 || feeShare<0 || poolFee<0 || poolFee>1 ||
    uptime<0 || uptime>1 || auxiliary<0 || fixed<0 || volatility<0 || diffShock<0 ||
    drop<=-1 || drop>0 || rig.hashrate_ths<=0 || rig.efficiency_j_th<=0) throw new Error("Invalid Monte Carlo assumptions");
  const rand = mulberry32(seed * 7919 + 13);
  const norm = makeNormal(rand);
  const sigmaM = volatility / Math.sqrt(12);
  const muM = drift - 0.5 * sigmaM * sigmaM;
  const kwhDay = rig.hashrate_ths * kwhPerThsDay(rig.efficiency_j_th);

  const margins: Float64Array[] = Array.from({ length: h }, () => new Float64Array(nPaths));
  const drawP = new Float64Array(nPaths);
  const drawZ = new Float64Array(nPaths);
  const drawS = new Float64Array(nPaths);
  const logP = new Float64Array(nPaths).fill(Math.log(price));
  const logD = new Float64Array(nPaths).fill(Math.log(difficulty));
  const subs = new Float64Array(nPaths).fill(subsidy);
  const previousReturns = new Float64Array(nPaths).fill(initialReturn);

  for (let m = 0; m < h; m++) {
    const isHalving = m + 1 === halvingMonth;
    for (let p = 0; p < nPaths; p++) {
      const r = muM + sigmaM * norm();
      logP[p] += r;
      const dlog = diffTrend + beta * previousReturns[p] + diffShock * norm() + (isHalving ? Math.log1p(drop) : 0);
      previousReturns[p] = r;
      logD[p] += dlog;
      if (isHalving) subs[p] = subsidy / 2;
      drawP[p] = Math.exp(logP[p]);
      drawZ[p] = Math.exp(logD[p]);
      drawS[p] = subs[p];
    }
    const revThsArr = new Float64Array(nPaths);
    for (let p = 0; p < nPaths; p++) {
      const s = drawS[p];
      const fees = feeShare * s;
      revThsArr[p] =
        (SECONDS_PER_DAY * HASHES_PER_TH * (s + fees) * drawP[p] * (1 - poolFee)) /
        (drawZ[p] * TWO_POW_32);
      margins[m][p] = rig.hashrate_ths * revThsArr[p] * uptime - kwhDay * uptime * (1 + auxiliary) * tariff - fixed;
      if (!Number.isFinite(margins[m][p]) || !Number.isFinite(drawP[p]) || !Number.isFinite(drawZ[p]) ||
        drawP[p]<=0 || drawZ[p]<=0) throw new Error("Simulation generated unrepresentable paths");
    }
  }

  const quantile = (arr: Float64Array, q: number) => {
    const sorted = Array.from(arr).sort((a, b) => a - b);
    const pos = (sorted.length - 1) * q;
    const lo = Math.floor(pos);
    const hi = Math.ceil(pos);
    if (lo === hi) return sorted[lo];
    return sorted[lo] + (sorted[hi] - sorted[lo]) * (pos - lo);
  };

  const p10: number[] = [];
  const p50: number[] = [];
  const p90: number[] = [];
  let losses = 0;
  for (let m = 0; m < h; m++) {
    const row = margins[m];
    p10.push(quantile(row, 0.1));
    p50.push(quantile(row, 0.5));
    p90.push(quantile(row, 0.9));
    for (let p = 0; p < nPaths; p++) if (row[p] < 0) losses++;
  }
  let lossFirst = 0;
  let lossFinal = 0;
  let anyLoss = 0;
  for (let p = 0; p < nPaths; p++) {
    if (margins[0][p] < 0) lossFirst++;
    if (margins[h - 1][p] < 0) lossFinal++;
    if (margins.some(month => month[p] < 0)) anyLoss++;
  }
  const months = Array.from({ length: h }, (_, i) => i + 1);
  return {
    months,
    p10,
    p50,
    p90,
    lossProbability: losses / (nPaths * h),
    probLossFirstMonth: lossFirst / nPaths,
    probLossFinalMonth: lossFinal / nPaths,
    probAnyMonthLoss: anyLoss / nPaths,
  };
}

export function getRig(id: string): Rig {
  return RIGS.find((r) => r.id === id) || RIGS[1];
}
