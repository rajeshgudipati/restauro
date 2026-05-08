// In a real multi-tenant system this would come from user context / URL param.
// For Build 2-5 we use a static ID; Build 6+ will resolve from JWT tenant claim.
export function useRestaurantId(): number {
  return 1;
}
