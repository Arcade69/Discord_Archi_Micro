let registering = false;
const listeners = new Set();

export const isRegistering = () => registering;

export function setRegistering(value) {
  registering = value;
  listeners.forEach((fn) => fn(value));
}

export function onRegisteringChange(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}