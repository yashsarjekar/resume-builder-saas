/**
 * Single source of truth for prices shown anywhere on the frontend.
 *
 * Plans are one-time JOB-HUNT PASSES (no auto-renewal). Keys are the pass
 * length in months, matching `duration_months` sent to the payment API.
 *
 * MUST match:
 *   - backend/app/services/razorpay_service.py  PRICING      (INR, charged by Razorpay)
 *   - backend/app/services/dodo_service.py      PRICING_USD  (USD, informational)
 *   - the Dodo product prices in the Dodo dashboard (USD, what Dodo actually charges)
 */

export type PassLength = 1 | 3 | 6 | 12;
export type PaidPlan = 'starter' | 'pro';

export const PRICES: Record<PaidPlan, { INR: Record<PassLength, number>; USD: Record<PassLength, number> }> = {
  starter: {
    INR: { 1: 99, 3: 249, 6: 449, 12: 799 },
    USD: { 1: 5, 3: 12, 6: 22, 12: 39 },
  },
  pro: {
    INR: { 1: 199, 3: 499, 6: 899, 12: 1499 },
    USD: { 1: 9, 3: 19, 6: 35, 12: 59 },
  },
};

export const PASS_LABEL: Record<PassLength, string> = {
  1: '30-day pass',
  3: '90-day pass',
  6: '6-month pass',
  12: '12-month pass',
};

export const PASS_PERIOD: Record<PassLength, string> = {
  1: '30 days',
  3: '90 days',
  6: '6 months',
  12: '12 months',
};

/** % saved vs buying 30-day passes back to back (based on Pro INR). */
export function passSavingsPercent(months: PassLength, plan: PaidPlan = 'pro', currency: 'INR' | 'USD' = 'INR'): number {
  if (months === 1) return 0;
  const monthly = PRICES[plan][currency][1] * months;
  return Math.round((1 - PRICES[plan][currency][months] / monthly) * 100);
}

export function formatPrice(amount: number, currency: 'INR' | 'USD'): string {
  if (currency === 'INR') return `₹${amount}`;
  return Number.isInteger(amount) ? `$${amount}` : `$${amount.toFixed(2)}`;
}
