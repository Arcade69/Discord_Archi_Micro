import { useEffect, useRef } from "react";
import "./Modal.css";

// Modale générique basée sur <dialog> : Échap et le focus sont gérés par le navigateur.
export function Modal({ open, title, onClose, children }) {
  const dialogRef = useRef(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  // Un clic sur le fond (en dehors de la boîte) ferme la modale
  const handleClick = (event) => {
    if (event.target === dialogRef.current) onClose();
  };

  return (
    <dialog ref={dialogRef} className="modal" onClose={onClose} onClick={handleClick}>
      <div className="modal-box">
        <h2 className="modal-title">{title}</h2>
        {children}
      </div>
    </dialog>
  );
}

export default Modal;
