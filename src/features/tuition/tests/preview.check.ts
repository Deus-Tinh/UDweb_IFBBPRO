import { previewDiscount } from '../utils/preview.ts';
const half = previewDiscount(101, 60, 'percent', 50);
if (half?.amount !== 51 || half.after !== 50 || half.balance !== 9)
  throw Error('Percentage rounding or base');
if (previewDiscount(100, 60, 'fixed', 60)?.balance !== 0) throw Error('Exact balance');
for (const invalid of [0, -1, 1.2, 101, NaN]) {
  if (previewDiscount(100, 100, 'percent', invalid)) throw Error('Invalid percentage');
}
if (
  previewDiscount(100, 60, 'fixed', 61) ||
  previewDiscount(100, 60, 'percent', 70) ||
  previewDiscount(1, 1, 'percent', 1)
)
  throw Error('Balance or rounding guard');
