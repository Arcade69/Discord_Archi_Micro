import "./Loader.css";

// Écran de chargement plein écran (pendant que Firebase vérifie la session)
export function Loader() {
  return (
    <div className="loader" role="status">
      <span className="loader-spinner" aria-hidden="true" />
      <span className="loader-text">Chargement…</span>
    </div>
  );
}

export default Loader;
