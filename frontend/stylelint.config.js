export default {
  extends: "stylelint-config-standard",
  rules: {
    // Tailles de texte en rem uniquement (accessibilité)
    "declaration-property-unit-disallowed-list": { "font-size": ["px"] },
    "value-keyword-case": null,
    // Couleurs : seulement les variables définies dans theme.css
    "color-no-hex": true,
    "color-named": "never",
    "function-disallowed-list": ["rgb", "rgba", "hsl", "hsla"],
    // Polices : uniquement les variables de fonts.css
    "declaration-property-value-allowed-list": {
      "font-family": ["/^var\\(--font-/"],
},
"property-disallowed-list": ["font"],
  },
  overrides: [
    {
      // theme.css est le seul fichier qui a le droit d'écrire des couleurs en dur
      files: ["src/styles/theme.css"],
      rules: {
        "color-no-hex": null,
        "function-disallowed-list": null,
      },
    },
    {
      // fonts.css est le seul fichier qui définit les polices
      files: ["src/styles/fonts.css"],
      rules: {
        "declaration-property-value-allowed-list": null,
      },
    },
  ],
};