import { useEffect, useState, useCallback } from "react";
import { getMessages } from "../services/messages";

export function useMessages(channelId){
    const [messages, setMessage] = useState([]);
    const [nextCursor, setNextCursor] = useState(null);
    const [messagesLoading, setMessagesLoading] = useState(true);
    const [error, setError] = useState("");
    const [loadingOlder, setLoadingOlder] =useState(false);
    const [olderError, setOlderError] = useState("");

    const loadOlder = useCallback(async () => {
            if(!nextCursor || loadingOlder || olderError) return;
            
            setLoadingOlder(true);
            try{
                const data = await getMessages(channelId, nextCursor);
                setMessage((prev) => [...data.messages.toReversed(), ...prev]);
                setNextCursor(data.next_cursor);
            } catch (err ){
                setOlderError(err.message)
            }finally{
                setLoadingOlder(false);
            }
    }, [channelId, nextCursor, loadingOlder, olderError]);
    
    const refresh = useCallback(async() => {
        try {
            const data = await getMessages(channelId);
            setMessage(data.messages.toReversed());
            setNextCursor(data.next_cursor);
        } catch {
            // ignored
        }

    }, [channelId])

    useEffect(() =>{
        if (!channelId) return undefined;
        let ignore = false;
        
        const fetchMessage = async () => {

            try {
                const data = await getMessages(channelId);
                if(!ignore){
                    const oldestFirst = data.messages.toReversed();
                    setMessage(oldestFirst);
                    setNextCursor(data.next_cursor);
                }
            } catch (err){
                if (!ignore) setError(err.message);
            } finally{
                if (!ignore) setMessagesLoading(false);
            } 
        };

        fetchMessage();
        
        return() => {
            ignore = true;
        }
    }, [channelId]);

    const addMessage = useCallback((message) =>{
        setMessage((prev) => 
            prev.some((m) => m.id === message.id) ? prev : [...prev, message]
        );
    }, []);

    const updateMessage = useCallback((message) => {
        setMessage((prev) => prev.map((m) => (m.id === message.id ? message : m)));
    }, []);

    const removeMessage = useCallback((messageId) => {
        setMessage((prev) => prev.filter((m) => m.id !== messageId));
    }, []);

    return { messages, messagesLoading, error, nextCursor, loadOlder, loadingOlder, olderError, addMessage, updateMessage, removeMessage, refresh};
}