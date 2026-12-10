// Thème clair / sombre : on pose data-theme sur <html>, theme.css fait le reste.
const STORAGE_KEY = "theme";

export function getInitialTheme() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === "light" || saved === "dark") return saved;
  } catch {
    // localStorage indisponible (navigation privée) : on suit le système
  }
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem(STORAGE_KEY, theme);
  } catch {
    // le choix ne sera juste pas mémorisé
  }
}
