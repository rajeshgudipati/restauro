/* Minimal React Native mock for Jest (Node env). */
export default {};
export const Platform = { OS: "ios" as const };
export const StyleSheet = {
  create: <T extends Record<string, unknown>>(styles: T): T => styles,
};
export const Alert = {
  alert: (_title: string, _msg?: string) => {},
};
export const AppState = {
  currentState: "active",
  addEventListener: () => ({ remove: () => {} }),
};
