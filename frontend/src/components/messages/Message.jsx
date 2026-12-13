import { timePretty } from "../../utils/time"
import { useState } from "react"
import "./Message.css"
export function Message({message, isMine, onDelete, onEdit}){
    const [confirming, setConfirming] = useState(false);
    const [draft, setDraft] = useState(null);
    const [editError, setEditError] = useState("");

    const closeEdit = () => {
        setDraft(null);
        setEditError("");
    };

    const saveEdit = async () => {
        const content = draft.trim();
        if (!content) return;
        try {
            if (content !== message.content) await onEdit(message, content);
            closeEdit();
        } catch (err) {
            setEditError(err.message);
        }
    };

    const handleEditKeyDown = (e) => {
        if (e.key === "Escape") closeEdit();
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            saveEdit();
        }
    };

    return(
        <div className="message">
            <div className="user-avatar">
                {message.author_name?.[0]?.toUpperCase() || "?"}
            </div>
            <div className="message-text">
                <div className="message-header">
                    <span className="message-author"> {message.author_name}</span>
                    <span className="message-time">{timePretty(message.created_at)}</span>
                    {message.edited_at && (
                        <span className="message-edited">(edited)</span>
                    )}
                </div>
                {draft === null ? (
                    <div className="message-content">
                        {message.content}
                    </div>
                ) : (
                    <>
                        {editError && <p className="message-input-error">{editError}</p>}
                        <textarea
                            className="message-input-field"
                            value={draft}
                            onChange={(e) => setDraft(e.target.value)}
                            onKeyDown={handleEditKeyDown}
                            aria-label="Edit message"
                            maxLength={4000}
                            autoFocus
                        />
                        <button type="button" className="message-action" onClick={saveEdit}>Save</button>
                        <button type="button" className="message-action" onClick={closeEdit}>Cancel</button>
                    </>
                )}

                {isMine && draft === null && (
                <div className="message-actions">
                    {confirming ? (
                        <>
                            <button type="button" className="message-action message-action-danger"
                                onClick={() => onDelete(message)}>
                                Delete
                            </button>
                            <button type="button" className="message-action"
                                onClick={() => setConfirming(false)}>
                                Cancel
                            </button>
                        </>
                    ) : (
                        <>
                            <button type="button" className="message-action"
                                onClick={() => setDraft(message.content)}
                                aria-label="Edit message" title="Edit message">
                                ✏️
                            </button>
                            <button type="button" className="message-action"
                                onClick={() => setConfirming(true)}
                                aria-label="Delete message" title="Delete message">
                                🗑️
                            </button>
                        </>
                    )}
                </div>
            )}

            </div>

        </div>
    )
}