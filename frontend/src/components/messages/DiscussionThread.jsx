import { useMessages } from "../../hooks/useMessages";
import { Message } from "./Message";
import { useEffect, useRef, useLayoutEffect, version } from "react";
import "./DiscussionThread.css";
import Loader from "../Loader";
import { MessageInput } from "./MessageInput";

export function DiscussionThread({ channelId, channelName, subscribe, lastEvent, reconnectCount }) {
    const { messages, messagesLoading, error, nextCursor, loadOlder, olderError, addMessage, refresh} = useMessages(channelId);
    const label = channelName ? `#${channelName}` : "this channel";
    const bottomRef = useRef(null);
    const topRef = useRef(null);
    const listRef = useRef(null);
    const prevHeightRef = useRef(null);
    const scrollToBottomRef = useRef(false);
    const initialReconnectRef = useRef(reconnectCount);

    useEffect(() =>{
        subscribe(channelId);
    }, [channelId, subscribe]);

    useEffect(() => {
        if (!lastEvent) return;
        if (lastEvent.type === "message.created" && lastEvent.data?.channel_id === channelId) {
            addMessage(lastEvent.data);
        }
    }, [lastEvent]);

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
        if(!nextCursor || !topRef.current) return undefined; 
        const observer = new IntersectionObserver(([entry]) => {
            if (entry.isIntersecting){
                prevHeightRef.current = listRef.current.scrollHeight;
                loadOlder();
            }
        });
        observer.observe(topRef.current)

        return() => observer.disconnect();
    },[nextCursor, loadOlder, messagesLoading]);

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
                            <Message key={msg.id} message={msg} />
                        ))}
                        <div ref={bottomRef} />
                    </div>

                    <MessageInput channelId={channelId} channelName={channelName} onSent={handleSent} />
                </>
            )}
            
        </div>
    );
}