import { useRef, useState } from "react";
import { sendMessage } from "../../services/messages";
import "./MessageInput.css";

export function MessageInput({ channelId, channelName, onSent, sendTyping }) {
    const [content, setContent] = useState("");
    const [sending, setSending] = useState(false);
    const [error, setError] = useState("");
    const keyRef = useRef(null);
    const lastTypingRef = useRef(0);
    const fieldRef = useRef(null);

    const resize = () => {
        const el = fieldRef.current;
        if (!el) return;
        el.style.height = "auto";
        el.style.height = `${el.scrollHeight}px`;
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        const trimmed = content.trim();
        if (!trimmed || sending) return;

        keyRef.current ??= crypto.randomUUID();
        setSending(true);
        setError("");
        try {
            const message = await sendMessage(channelId, trimmed, keyRef.current);
            onSent?.(message);
            setContent("");
            resize();
            keyRef.current = null;
        } catch (err) {
            setError(err.message);
        } finally {
            setSending(false);
        }
    };

    const handleKeyDown = (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            e.currentTarget.form.requestSubmit();
        }
    };

    return (
        <form className="message-input" onSubmit={handleSubmit}>
            {error && <p className="message-input-error">{error}</p>}
            <textarea
                ref={fieldRef}
                className="message-input-field"
                value={content}
                onChange={(e) => {
                    const value = e.target.value;
                    setContent(value);
                    resize();
                    keyRef.current = null;

                    if (value.trim() !== "") {
                        const now = Date.now();
                        if (now - lastTypingRef.current > 3000) {
                            lastTypingRef.current = now;
                            sendTyping?.(channelId);
                        }
                    }
                }}
                onKeyDown={handleKeyDown}
                placeholder={channelName ? `Message #${channelName}` : "Message this channel"}
                maxLength={4000}
                rows={1}
                disabled={sending}
            />
        </form>
    );
}