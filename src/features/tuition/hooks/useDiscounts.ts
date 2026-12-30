import { listDiscounts } from '../services/discounts';
import { useTuitionRequests } from './useTuitionRequests';

export function useDiscounts(onDataChanged?: () => Promise<void>) {
  return useTuitionRequests(listDiscounts, onDataChanged);
}
