// Les initiales d'un nom pour une pastille : "Projet Discord" -> "PD"
export const initials = (name) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0].toUpperCase())
    .join("");
