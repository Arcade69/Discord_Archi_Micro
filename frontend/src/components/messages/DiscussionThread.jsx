import { useMessages } from "../../hooks/useMessages";
import { Message } from "./Message";
import { useCallback, useEffect, useRef, useLayoutEffect, useState } from "react";
import "./DiscussionThread.css";
import Loader from "../Loader";
import { MessageInput } from "./MessageInput";
import { deleteMessage, editMessage } from "../../services/messages";

const TYPING_TIMEOUT = 5000; 

export function DiscussionThread({ channelId, channelName, subscribe, addListener, reconnectCount, me, sendTyping }) {
    const { messages, messagesLoading, error, nextCursor, loadOlder, olderError, addMessage, updateMessage, removeMessage, refresh } = useMessages(channelId);
    const label = channelName ? `#${channelName}` : "this channel";
    const bottomRef = useRef(null);
    const topRef = useRef(null);
    const listRef = useRef(null);
    const prevHeightRef = useRef(null);
    const scrollToBottomRef = useRef(false);
    const initialReconnectRef = useRef(reconnectCount);
    const [typingUsers, setTypingUsers] = useState({});
    const typingTimersRef = useRef(new Map());      
    const lastTypingTextRef = useRef("");             

    const handleDelete = async (message) => {
        try {
            await deleteMessage(message.id);
            removeMessage(message.id);
        } catch {
            // ignore
        }
    };

    const handleEdit = async (message, content) => {
        updateMessage(await editMessage(message.id, content));
    };

    const clearTyping = useCallback((userId) => {
        clearTimeout(typingTimersRef.current.get(userId));
        typingTimersRef.current.delete(userId);
        setTypingUsers((prev) => {
            if (!(userId in prev)) return prev;
            const { [userId]: _removed, ...rest } = prev;
            return rest;
        });
    }, []);

    useEffect(() => {
        subscribe(channelId);
    }, [channelId, subscribe]);

    useEffect(() => {
        return addListener((evt) => {
            if (evt.data?.channel_id !== channelId) return;
            if (evt.type === "message.created") {
                addMessage(evt.data);
                clearTyping(evt.data.author_id);
            }
            if (evt.type === "message.updated") updateMessage(evt.data);
            if (evt.type === "message.deleted") removeMessage(evt.data.id);
            if (evt.type === "typing" && evt.data.user_id !== me?.id) {
                const userId = evt.data.user_id;
                setTypingUsers((prev) => ({ ...prev, [userId]: evt.data.username }));
                clearTimeout(typingTimersRef.current.get(userId));
                typingTimersRef.current.set(
                    userId,
                    setTimeout(() => clearTyping(userId), TYPING_TIMEOUT),
                );
            }
        });
    }, [addListener, channelId, me, addMessage, updateMessage, removeMessage, clearTyping]);

    useEffect(() => {
        if (reconnectCount !== initialReconnectRef.current) {
            initialReconnectRef.current = reconnectCount;
            refresh();
        }
    }, [reconnectCount, refresh]);

    useEffect(() => {
        if (!messagesLoading) bottomRef.current?.scrollIntoView();
    }, [messagesLoading]);

    useEffect(() => {
        const timers = typingTimersRef.current;
        return () => timers.forEach(clearTimeout);
    }, []);

    useEffect(() => {
        if (!nextCursor || !topRef.current) return undefined;
        const observer = new IntersectionObserver(([entry]) => {
            if (entry.isIntersecting) {
                prevHeightRef.current = listRef.current.scrollHeight;
                loadOlder();
            }
        });
        observer.observe(topRef.current);

        return () => observer.disconnect();
    }, [nextCursor, loadOlder, messagesLoading]);

    useLayoutEffect(() => {
        if (scrollToBottomRef.current) {
            scrollToBottomRef.current = false;
            bottomRef.current?.scrollIntoView();
            return;
        }
        if (prevHeightRef.current === null || !listRef.current) return;
        listRef.current.scrollTop += listRef.current.scrollHeight - prevHeightRef.current;
        prevHeightRef.current = null;
    }, [messages]);

    const handleSent = (message) => {
        addMessage(message);
        scrollToBottomRef.current = true;
    };

    const names = Object.values(typingUsers);
    let typingText = "";
    if (names.length === 1) typingText = `${names[0]} is typing`;
    else if (names.length === 2) typingText = `${names[0]} and ${names[1]} are typing`;
    else if (names.length > 2) typingText = "Several people are typing";

    if (typingText) lastTypingTextRef.current = typingText;

    return (
        <div className="thread">
            {messagesLoading && <p className="thread-status">Loading...</p>}
            {error && <p className="thread-status thread-status-error">{error}</p>}

            {!messagesLoading && !error && (
                <>
                    <div className="messages-list" ref={listRef}>
                        {nextCursor ? (
                            <div ref={topRef}>
                                {olderError ? (
                                    <p className="thread-status thread-status-error">{olderError}</p>
                                ) : (
                                    <Loader fullScreen={false} label="Loading older messages…" />
                                )}
                            </div>
                        ) : (
                            <div className="welcome-channel">
                                <h2 className="welcome-title">Welcome to {label}!</h2>
                                <p className="welcome-text">This is the start of {label}.</p>
                            </div>
                        )}

                        {messages.map((msg) => (
                            <Message key={msg.id} message={msg} isMine={msg.author_id === me?.id} onDelete={handleDelete} onEdit={handleEdit} />
                        ))}
                        <div ref={bottomRef} />
                    </div>

                    <div className="composer">
                        <p
                            className={typingText ? "typing-indicator typing-indicator-visible" : "typing-indicator"}
                            aria-live="polite"
                        >
                            {typingText || lastTypingTextRef.current}
                            <span className="typing-dots" aria-hidden="true">
                                <i /><i /><i />
                            </span>
                        </p>
                        <MessageInput channelId={channelId} channelName={channelName} onSent={handleSent} sendTyping={sendTyping} />
                    </div>
                </>
            )}
        </div>
    );
}